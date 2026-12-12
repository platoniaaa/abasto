"""Un archivo chico no puede pedir gigas de memoria al leerse (revisión 12-12-2026 #4), sin base de datos."""

import io
import time
import tracemalloc

import pytest
from openpyxl import Workbook
from openpyxl.styles import Font

from abasto_api.compras import lector


def _xlsx(celdas: dict[str, object], con_formato: tuple[str, ...] = ()) -> bytes:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    for ref, valor in celdas.items():
        hoja[ref] = valor
    for ref in con_formato:
        hoja[ref].font = Font(bold=True)  # celda con formato, sin valor
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def test_un_xlsx_diminuto_con_una_celda_lejana_no_infla_la_memoria() -> None:
    """Antes pedía 268 millones de celdas. Sin rellenar las filas hasta el ancho (#14) y con las vacías compartidas, guarda
    unas 260 celdas y una lista de punteros."""
    contenido = _xlsx({"A1": "Código", "IV1": "x", "A1048576": "y"})
    assert len(contenido) < 10_000
    inicio = time.monotonic()
    tracemalloc.start()
    try:
        (hoja,), _ = lector.abrir(contenido, "ventas.xlsx", tipo="ventas")
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert sum(len(f) for f in hoja.filas) == 257
    assert pico < 60_000_000
    assert time.monotonic() - inicio < 60


def test_las_filas_vacias_del_final_no_se_guardan() -> None:
    """Una fila con formato al final de la hoja (algo común en planillas reales) ya no estira la hoja hasta ella."""
    contenido = _xlsx({"A1": "Código", "B1": "Cantidad", "A2": "P-1", "B2": 3, "A4": "P-2", "B4": 5}, con_formato=("T50000",))
    (hoja,), _ = lector.abrir(contenido, "ventas.xlsx", tipo="ventas")
    assert hoja.filas == [("Código", "Cantidad"), ("P-1", 3), (), ("P-2", 5)]


def test_un_csv_con_demasiadas_celdas_se_rechaza(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lector, "MAX_CELDAS_LIBRO", 100)
    contenido = ("codigo;cantidad\n" + "P-1;1\n" * 60).encode()
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(contenido, "ventas.csv", tipo="ventas")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert "Este archivo" in str(error.value)
    (hoja,), _ = lector.abrir(("codigo;cantidad\n" + "P-1;1\n" * 40).encode(), "ventas.csv", tipo="ventas")
    assert len(hoja.filas) == 41


def test_un_csv_de_mas_de_40_mb_se_rechaza_antes_de_leerlo() -> None:
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(b"a;b\n" * (lector.CSV_MAX_BYTES // 4 + 1), "ventas.csv", tipo="ventas")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"


def test_varias_hojas_suman_al_tope(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lector, "MAX_CELDAS_LIBRO", 25)  # 3 hojas de 5 × 2 = 30 celdas
    libro = Workbook()
    for n in range(3):
        hoja = libro.active if n == 0 else libro.create_sheet(f"H{n}")
        assert hoja is not None
        for fila in range(1, 6):
            hoja.append([f"a{fila}", fila])
    salida = io.BytesIO()
    libro.save(salida)
    with pytest.raises(lector.ArchivoInvalido):
        lector.abrir(salida.getvalue(), "libro.xlsx")


def test_una_nota_suelta_en_una_columna_lejana_no_multiplica_la_cuenta() -> None:
    """Revisión #14: 20.000 productos de 3 columnas y una nota en CV1 se aceptan (antes contaba 20.001 × 100 celdas)."""
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.append(["Código", "Nombre", "Costo"])
    hoja["CV1"] = "nota"
    for n in range(20_000):
        hoja.append([f"P-{n}", f"Producto {n}", n])
    salida = io.BytesIO()
    libro.save(salida)
    (leida,), _ = lector.abrir(salida.getvalue(), "productos.xlsx", tipo="productos")
    assert len(leida.filas[0]) == 100 and len(leida.filas[1]) == 3


def test_muchos_rangos_combinados_enormes_se_cortan_sin_horas_de_cpu() -> None:
    """Revisión #11: 100 rangos de A1:IV7812 en un archivo de pocos KB recorrían millones de celdas cada uno."""
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    for fila in range(1, 7813):
        hoja.cell(fila, 1, fila)
    for n in range(100):
        hoja.merged_cells.add(f"A{1 + n}:IV7812")  # rangos distintos que se pisan
    salida = io.BytesIO()
    libro.save(salida)
    inicio = time.monotonic()
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(salida.getvalue(), "ventas.xlsx", tipo="ventas")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert time.monotonic() - inicio < 20


def test_un_encabezado_gigante_se_compara_solo_por_su_comienzo() -> None:
    """Revisión #11: difflib sobre una celda de encabezado de 100 KB tardaba minutos."""
    contenido = _xlsx({"A1": "x" * 100_000, "B1": "y" * 100_000, "C1": "Código", "D1": "Cantidad"})
    inicio = time.monotonic()
    lector.analizar("ventas", contenido, "ventas.xlsx")
    assert time.monotonic() - inicio < 5


def test_el_csv_se_corta_en_256_columnas() -> None:
    linea = ";".join(f"c{n}" for n in range(1000))
    (hoja,), _ = lector.abrir(f"{linea}\n{linea}\n".encode(), "ventas.csv", tipo="ventas")
    assert {len(f) for f in hoja.filas} == {lector.MAX_COLUMNAS_HOJA}


def test_el_csv_se_lee_sin_una_copia_entera_del_texto() -> None:
    """Revisión #15: antes se decodificaba entero, se partía en líneas y se copiaba a un StringIO (4 bytes por carácter)."""
    contenido = ("ñandú;cantidad\n" + "P-1;1\n" * 1_500_000).encode()  # 9 MB; con «ñ» el texto en Python va en 2 bytes por letra
    tracemalloc.start()
    try:
        with pytest.raises(lector.ArchivoInvalido):  # 3 millones de celdas: pasa el tope
            lector.abrir(contenido, "ventas.csv", tipo="ventas")
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert pico < 150_000_000


def test_una_tabla_de_textos_gigante_se_rechaza_antes_de_cargarla(monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisión #10: openpyxl carga `sharedStrings.xml` entero antes de leer una celda."""
    monkeypatch.setattr(lector, "SHARED_STRINGS_MAX_BYTES", 10_000)
    contenido = _xlsx({"A1": "Código", "B1": "Cantidad"})
    import zipfile  # noqa: PLC0415

    salida = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(contenido)) as origen, zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as destino:
        for info in origen.infolist():
            if info.filename != "xl/sharedStrings.xml":
                destino.writestr(info, origen.read(info))
        destino.writestr("xl/sharedStrings.xml", b"<sst>" + b"<si><t>ab</t></si>" * 2000 + b"</sst>")
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(salida.getvalue(), "ventas.xlsx", tipo="ventas")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
