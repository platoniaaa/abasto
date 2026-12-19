"""El lector robusto de planillas sobre el set sintético difícil de `docs/datos_prueba/dificiles/` (sin base de datos)."""

import io
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import Workbook

from abasto_api.compras import lector
from abasto_api.compras.planillas import leer_fecha, leer_numero, leer_periodo
from infra.local import planillas_dificiles
from infra.rutas import RAIZ_REPO

CARPETA = RAIZ_REPO / "docs" / "datos_prueba" / "dificiles"
HOY = planillas_dificiles.HOY_DE_LAS_PRUEBAS


def _archivo(nombre: str) -> bytes:
    return (CARPETA / nombre).read_bytes()


def _xlsx(*hojas: tuple[str, list[list[object]]]) -> bytes:
    libro = Workbook()
    libro.remove(libro.active)
    for nombre, filas in hojas:
        hoja = libro.create_sheet(nombre)
        for fila in filas:
            hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def test_el_set_sintetico_esta_al_dia(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Regenerar el set da los mismos CSV (los .xlsx llevan fechas internas de zip; basta que existan)."""
    monkeypatch.setattr(planillas_dificiles, "CARPETA", tmp_path)
    planillas_dificiles.generar()
    for archivo in tmp_path.iterdir():
        assert (CARPETA / archivo.name).exists(), archivo.name
        if archivo.suffix == ".csv":
            assert archivo.read_bytes() == (CARPETA / archivo.name).read_bytes(), archivo.name


@pytest.mark.criterio("RF-DAT-052.CA1")
@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("1.234,5", "1234.5"), ("$ 2.990", "2990"), ("1,234.5", "1234.5"), ("(1.234)", "-1234"), ("3,5", "3.5"), ("1.000", "1000")]
    + [("10.000", "10000"), ("1.000,5", "1000.5"), ("0.125", "0.125"), ("0.95", "0.95"), ("12.5", "12.5")],
)
def test_numeros_a_la_chilena(texto: str, esperado: str) -> None:
    assert leer_numero(texto) == Decimal(esperado)


@pytest.mark.criterio("RF-DAT-052.CA2")
@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("04/11/2026", date(2026, 11, 4)),
        ("2026-11-05", date(2026, 11, 5)),
        ("6 nov 2026", date(2026, 11, 6)),
        ("05.11.2026", date(2026, 11, 5)),
        ("05-11-26", date(2026, 11, 5)),
        (46333, date(2026, 11, 7)),
        ("05/11/2026 13:45", date(2026, 11, 5)),
    ],
)
def test_fechas_en_varios_formatos(texto: object, esperado: date) -> None:
    assert leer_fecha(texto) == esperado


@pytest.mark.parametrize("texto", ["2026-08", "08-2026", "08/2026", "202608", "ago-2026", "agosto 2026", "Agosto de 2026"])
def test_meses(texto: str) -> None:
    assert leer_periodo(texto) == date(2026, 8, 1)


@pytest.mark.criterio("RF-DAT-041.CA2")
def test_encabezado_fuera_de_la_fila_1_totales_vacias_y_ceros() -> None:
    elegido: dict[int, str | None] = {0: "codigo_producto", 1: "descripcion", 3: "unidad"}
    a = lector.analizar("productos", _archivo("01_productos_titulo_y_totales.xlsx"), "p.xlsx", elegido=elegido, hoy=HOY)
    assert a.fila_encabezado == 5
    assert a.faltantes == []
    assert a.lectura.errores == []
    filas = {f["codigo_producto"]: f for _, f in a.lectura.filas}
    assert list(filas) == ["000123", "000124", "CL-7", "LJ-80"]
    assert filas["000123"]["costo"] == Decimal("1234.5")
    assert filas["000124"]["costo"] == Decimal(2990)
    assert filas["000124"]["descripcion"] == "Tarugo plástico 8 mm"
    assert a.limpieza.filas_totales == [12]
    assert a.limpieza.filas_vacias == 2
    assert a.limpieza.codigos_con_ceros == 2
    resumen = " ".join(a.resumen())
    assert "fila 5" in resumen and "totales" in resumen and "ceros a la izquierda" in resumen


def test_sin_mapeo_las_columnas_desconocidas_esperan_a_la_persona() -> None:
    a = lector.analizar("productos", _archivo("01_productos_titulo_y_totales.xlsx"), "p.xlsx", hoy=HOY)
    assert a.faltantes == ["Código producto", "Descripción"]
    assert a.lectura.filas == []
    unidad = next(c for c in a.columnas if c.encabezado == "Unidad de venta")
    assert (unidad.campo, unidad.origen, unidad.propuesto) == (None, "similitud", "unidad")


@pytest.mark.criterio("RF-DAT-041.CA1")
def test_varias_hojas_combinadas_y_fechas_mezcladas() -> None:
    a = lector.analizar("ventas", _archivo("02_ventas_hojas_y_combinadas.xlsx"), "v.xlsx", hoy=HOY)
    assert a.hoja == "Detalle"
    assert [h["nombre"] for h in a.hojas] == ["Resumen", "Detalle", "Notas"]
    assert a.granularidad == "dia"
    assert a.lectura.errores == []
    assert [f["sucursal"] for _, f in a.lectura.filas] == ["Casa Matriz"] * 5
    assert [f["fecha"].day for _, f in a.lectura.filas] == [3, 4, 5, 6, 7]
    assert [f["cantidad"] for _, f in a.lectura.filas] == [3, Decimal("2.5"), 1000, 4, -1]
    assert a.limpieza.rangos_combinados == 1
    assert a.limpieza.filas_totales == [9]
    with pytest.raises(lector.ArchivoInvalido):
        lector.analizar("ventas", _archivo("02_ventas_hojas_y_combinadas.xlsx"), "v.xlsx", hoja="No existe")
    notas = lector.analizar("ventas", _archivo("02_ventas_hojas_y_combinadas.xlsx"), "v.xlsx", hoja="Notas")
    assert "No encontramos los encabezados" in notas.lectura.errores[0].mensaje


@pytest.mark.criterio("RF-DAT-032.CA3")
def test_csv_latin1_punto_y_coma_y_ventas_por_mes() -> None:
    a = lector.analizar("ventas", _archivo("03_ventas_mensuales_latin1.csv"), "v.csv", elegido={3: "cantidad"}, hoy=HOY)
    assert (a.limpieza.codificacion, a.limpieza.delimitador) == ("Latin-1 (Windows)", ";")
    assert a.granularidad == "mes"
    assert a.lectura.errores == []
    assert a.limpieza.meses_repartidos == 5
    (mes,) = [f for _, f in a.lectura.filas if f["codigo_producto"] == "000123" and f["fecha"].month == 8]
    agosto = list(lector.dias_de_venta(mes))  # los días se arman al guardar, no al leer (cuarta vuelta)
    assert len(agosto) == 31
    assert sum(cantidad for _, cantidad in agosto) == pytest.approx(Decimal(1240), abs=Decimal("0.0001"))
    assert a.limpieza.filas_totales == [8]


def test_un_mes_que_no_termina_se_rechaza() -> None:
    contenido = "Mes;Código;Cantidad\n2026-11;A1;10\n".encode()
    a = lector.analizar("ventas", contenido, "v.csv", hoy=HOY)
    assert a.lectura.errores[0].mensaje == "El mes 2026-11 no ha terminado; sube solo meses cerrados."


@pytest.mark.criterio("RF-DAT-032.CA3")
def test_csv_utf8_con_bom_y_coma() -> None:
    a = lector.analizar("stock", _archivo("04_stock_bom_coma.csv"), "s.csv", elegido={2: "stock"}, hoy=HOY)
    assert (a.limpieza.codificacion, a.limpieza.delimitador) == ("UTF-8 con BOM", ",")
    assert [f["stock"] for _, f in a.lectura.filas] == [Decimal("1234.5"), 35, 0, -2]
    assert a.columnas[0].encabezado == "SKU"


def test_csv_utf8_sin_bom_con_tildes() -> None:
    elegido: dict[int, str | None] = {0: "codigo", 1: "nombre", 2: "plazo"}
    a = lector.analizar("proveedores", _archivo("06_proveedores_utf8.csv"), "p.csv", elegido=elegido, hoy=HOY)
    assert a.limpieza.codificacion == "UTF-8"
    assert [f["nombre"] for _, f in a.lectura.filas] == ["Distribuidora Ñandú Ltda.", "Importadora Sintética Él y Ella"]
    assert [f["minimo"] for _, f in a.lectura.filas] == [1000, 0]
    propuestas = {
        c.encabezado: c.propuesto for c in lector.analizar("proveedores", _archivo("06_proveedores_utf8.csv"), "p.csv").columnas
    }
    assert propuestas["Proveedor (cód.)"] == "codigo"
    assert propuestas["Lead time días"] == "plazo"


@pytest.mark.criterio("RF-DAT-053.CA1")
def test_duplicados_casi_iguales_se_proponen_y_no_se_fusionan_solos() -> None:
    a = lector.analizar("productos", _archivo("05_productos_casi_duplicados.xlsx"), "p.xlsx", hoy=HOY)
    grupos = {d.clave: d for d in a.duplicados}
    assert grupos["ab100"].variantes == ("00AB100", "AB-100", "AB100", "ab100")
    assert grupos["4567"].propuesto == "004567"
    assert len(a.lectura.filas) == 7  # nada fusionado
    assert a.limpieza.codigos_como_numero == 1
    fusion = lector.Fusion(grupos["ab100"].variantes, "AB-100")
    fusionado = lector.analizar("productos", _archivo("05_productos_casi_duplicados.xlsx"), "p.xlsx", fusiones=[fusion])
    codigos = [f["codigo_producto"] for _, f in fusionado.lectura.filas]
    assert codigos == ["AB-100", "CD-200", "4567", "004567"]
    assert fusionado.limpieza.filas_fusionadas == 3


def test_duplicado_contra_lo_que_ya_existe() -> None:
    a = lector.analizar("productos", _archivo("05_productos_casi_duplicados.xlsx"), "p.xlsx", existentes=["cd 200"])
    grupo = next(d for d in a.duplicados if d.clave == "cd200")
    assert (grupo.propuesto, grupo.existente) == ("cd 200", True)


def test_mapeo_recordado_se_usa_y_no_usar_tambien() -> None:
    recordado = {"codarticulo": "codigo_producto", "detalle": "descripcion", "unidaddeventa": ""}
    a = lector.analizar("productos", _archivo("01_productos_titulo_y_totales.xlsx"), "p.xlsx", recordado=recordado)
    origenes = {c.encabezado: (c.campo, c.origen) for c in a.columnas}
    assert origenes["Cód. Artículo"] == ("codigo_producto", "recordado")
    assert origenes["Unidad de venta"] == (None, "recordado")
    assert a.faltantes == []


@pytest.mark.criterio("RF-DAT-032.CA1")
def test_rechazos_de_formato() -> None:
    with pytest.raises(lector.ArchivoInvalido) as xls:
        lector.analizar("ventas", b"x", "viejo.xls")
    assert xls.value.codigo == "TIPO_ARCHIVO_NO_PERMITIDO"
    with pytest.raises(lector.ArchivoInvalido):
        lector.analizar("ventas", b"no soy zip", "v.xlsx")
    macros = io.BytesIO()
    import zipfile  # noqa: PLC0415

    with zipfile.ZipFile(macros, "w") as z:
        z.writestr("xl/vbaProject.bin", b"x")
    with pytest.raises(lector.ArchivoInvalido) as con_macros:
        lector.analizar("ventas", macros.getvalue(), "v.xlsm")
    assert con_macros.value.codigo == "ARCHIVO_CON_MACROS"


def test_elegir_hoja_y_fila_de_encabezado_a_mano() -> None:
    contenido = _xlsx(("Uno", [["x"]]), ("Dos", [["nada", "que ver"], ["Producto", "Existencia"], ["A1", 3]]))
    a = lector.analizar("stock", contenido, "s.xlsx", hoja="Dos", fila_encabezado=2)
    assert (a.hoja, a.fila_encabezado) == ("Dos", 2)
    assert a.lectura.filas == [(3, {"codigo_producto": "A1", "stock": Decimal(3)})]


def test_bomba_de_zip_se_rechaza_sin_abrirla() -> None:
    """Lo descomprimido se suma de `ZipInfo.file_size`: más de 100:1 o de 200 MB no se abre."""
    import zipfile  # noqa: PLC0415

    bomba = io.BytesIO()
    with zipfile.ZipFile(bomba, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", b"0" * (5 * 1024 * 1024))
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.analizar("ventas", bomba.getvalue(), "v.xlsx")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    lector.abrir(_xlsx(("Ventas", [["Producto", "Cantidad"], ["A1", 3]])), "v.xlsx")


def test_la_lectura_se_corta_en_el_tope_de_filas_y_columnas(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lector, "MAX_COLUMNAS_HOJA", 2)
    hojas, _ = lector.abrir(_xlsx(("V", [["a", "b", "c", "d"]])), "v.xlsx")
    assert hojas[0].filas == [("a", "b")]
    monkeypatch.setattr(lector, "MAX_FILAS_HOJA", 3)
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(_xlsx(("V", [["x"]] * 4)), "v.xlsx")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"


def test_excel_de_ventas_grande_se_lee_con_memoria_acotada() -> None:
    """27.720 filas de ventas en .xlsx (~400 KB): el lector no carga el libro entero ni recorre 256 columnas por fila."""
    import tracemalloc

    filas: list[list[object]] = [["Código producto", "Fecha", "Cantidad"]]
    for i in range(27_720):
        filas.append([f"FER-{i % 120:03d}", f"{1 + i % 28:02d}-11-2024", 10 + i % 7])
    contenido = _xlsx(("Ventas", filas))
    csv_ = "\n".join(";".join(str(c) for c in fila) for fila in filas).encode("utf-8")
    tracemalloc.start()
    try:
        hojas, _ = lector.abrir(contenido, "v.xlsx")
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert pico < 60 * 1024 * 1024, f"pico de memoria {pico / 1e6:.0f} MB"
    assert hojas[0].filas[0] == ("Código producto", "Fecha", "Cantidad")
    assert len(hojas[0].filas) == len(filas)
    assert all(len(f) == 3 for f in hojas[0].filas)
    por_excel = lector.analizar("ventas", contenido, "v.xlsx")
    por_csv = lector.analizar("ventas", csv_, "v.csv")
    assert por_excel.lectura.filas == por_csv.lectura.filas
    assert por_excel.lectura.filas
