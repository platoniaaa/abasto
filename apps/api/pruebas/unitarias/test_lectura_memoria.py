"""Un archivo chico no puede pedir gigas de memoria al leerse (revisión 12-12-2026 #4), sin base de datos."""

import io
import time
import tracemalloc
import zipfile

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
    for fila in range(1, 10_001):
        hoja.cell(fila, 1, fila)
    for n in range(4):  # openpyxl junta los rangos que se pisan: 4 rangos de 2.500 × 256 son 2,56 millones de escrituras
        hoja.merged_cells.add(f"A{1 + 2500 * n}:IV{2500 * (n + 1)}")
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


# --- Tercera vuelta (12-12-2026) -----------------------------------------------------------------------------------------------


def _pico(funcion: object) -> tuple[int, BaseException | None]:
    """El pico de memoria (tracemalloc) al correr `funcion`, y el error que lanzó."""
    tracemalloc.start()
    error: BaseException | None = None
    try:
        funcion()  # type: ignore[operator]
    except lector.ArchivoInvalido as e:
        error = e
    finally:
        _, pico = tracemalloc.get_traced_memory()
        tracemalloc.stop()
    return pico, error


def _con_entradas(contenido: bytes, cambios: dict[str, bytes]) -> bytes:
    """El mismo .xlsx con algunas entradas del zip cambiadas o agregadas."""
    import zipfile  # noqa: PLC0415

    salida = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(contenido)) as origen, zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as destino:
        for info in origen.infolist():
            if info.filename not in cambios:
                destino.writestr(info, origen.read(info))
        for nombre, datos in cambios.items():
            destino.writestr(nombre, datos)
    return salida.getvalue()


def test_muchas_hojas_con_un_dato_en_la_ultima_fila_se_rechazan_sin_llenar_la_memoria() -> None:
    """Las filas vacías del medio no sumaban: 40 hojas con A1 y A1048576 eran 340 MB contando 80 celdas."""
    libro = Workbook()
    for n in range(6):
        hoja = libro.active if n == 0 else libro.create_sheet(f"H{n}")
        assert hoja is not None
        hoja["A1"] = "Código"
        hoja["A1048576"] = "x"
    salida = io.BytesIO()
    libro.save(salida)
    inicio = time.monotonic()
    pico, error = _pico(lambda: lector.abrir(salida.getvalue(), "ventas.xlsx", tipo="ventas"))
    assert isinstance(error, lector.ArchivoInvalido) and error.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert "trae más datos" in str(error)
    assert pico < 60_000_000
    assert time.monotonic() - inicio < 60


def test_una_exportacion_de_erp_de_40000_por_30_se_acepta() -> None:
    """Con el tope de 1 millón de celdas se rechazaba; pesada por lo que ocupa, entra y la memoria se mide."""
    encabezado = ";".join(["codigo", "nombre", "costo"] + [f"dato{n}" for n in range(27)])
    filas = "\n".join(f"P-{n};Producto {n};{n};" + ";".join(str(n + c) for c in range(27)) for n in range(40_000))
    contenido = f"{encabezado}\n{filas}\n".encode()
    resultado: list[tuple[list[lector.Hoja], lector.Limpieza]] = []
    pico, error = _pico(lambda: resultado.append(lector.abrir(contenido, "productos.csv", tipo="productos")))
    assert error is None
    hoja = resultado[0][0][0]
    assert len(hoja.filas) == 40_001 and len(hoja.filas[1]) == 30
    assert pico < 150_000_000


def test_los_textos_largos_pesan_lo_que_ocupan(monkeypatch: pytest.MonkeyPatch) -> None:
    """El tope contaba celdas y no bytes: un millón de celdas con 140 letras y un emoji eran unos 600 MB."""
    monkeypatch.setattr(lector, "MAX_PESO_LIBRO", 2_000_000)
    cortos = ("codigo;cantidad\n" + "P-1;1\n" * 5000).encode()
    lector.abrir(cortos, "ventas.csv", tipo="ventas")  # 10.000 celdas cortas entran
    largos = ("codigo;cantidad\n" + ("P-" + "😀" * 140 + ";1\n") * 5000).encode()
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(largos, "ventas.csv", tipo="ventas")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"


def test_la_tabla_de_textos_renombrada_tambien_tiene_tope(monkeypatch: pytest.MonkeyPatch) -> None:
    """openpyxl busca la tabla por el tipo que declara [Content_Types].xml: renombrarla a xl/t.xml saltaba el tope."""
    monkeypatch.setattr(lector, "SHARED_STRINGS_MAX_BYTES", 10_000)
    contenido = _xlsx({"A1": "Código", "B1": "Cantidad"})
    import zipfile  # noqa: PLC0415

    with zipfile.ZipFile(io.BytesIO(contenido)) as zip_:
        tipos = zip_.read("[Content_Types].xml").decode()
    tipos = tipos.replace("/xl/sharedStrings.xml", "/xl/otra.xml").replace(
        "</Types>", f'<Override PartName="/xl/t.xml" ContentType="{lector._TIPO_TABLA_DE_TEXTOS}"/></Types>'
    )
    renombrado = _con_entradas(
        contenido,
        {
            "[Content_Types].xml": tipos.encode(),
            "xl/t.xml": b"<sst>" + b"<si><t>ab</t></si>" * 2000 + b"</sst>",
        },
    )
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(renombrado, "ventas.xlsx", tipo="ventas")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"


def test_muchos_textos_cortos_pesan_mas_que_su_xml(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cada texto de la tabla cuesta en memoria unos 64 bytes más que sus letras: se cuentan sin cargarla."""
    monkeypatch.setattr(lector, "MAX_PESO_LIBRO", 200_000)
    contenido = _xlsx({"A1": "Código", "B1": "Cantidad"})
    tabla = b'<sst xmlns="x">' + b"<si><t>ab</t></si>" * 5000 + b"</sst>"  # 90 KB de XML: bajo el tope por bytes
    abiertos: list[int] = []
    original = getattr(lector, "load_workbook")  # noqa: B009

    def espia(*args: object, **kwargs: object) -> object:
        abiertos.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(lector, "load_workbook", espia)
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(_con_entradas(contenido, {"xl/sharedStrings.xml": tabla}), "ventas.xlsx", tipo="ventas")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert abiertos == []  # se rechazó antes de que openpyxl cargara la tabla


def test_una_fila_con_millones_de_celdas_sin_r_se_rechaza_antes_de_openpyxl() -> None:
    """openpyxl junta los <c> de la fila antes de cortarla en 256 columnas: 2,5 millones de <c/> eran unos 800 MB."""
    import os  # noqa: PLC0415

    contenido = _xlsx({"A1": "Código", "B1": "Cantidad"})
    hoja = (
        b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1">'
        + b"<c/>" * 300_000
        + b"</row></sheetData></worksheet>"
    )
    armado = _con_entradas(contenido, {"xl/worksheets/sheet1.xml": hoja, "xl/media/relleno.bin": os.urandom(20_000)})
    inicio = time.monotonic()
    pico, error = _pico(lambda: lector.abrir(armado, "ventas.xlsx", tipo="ventas"))
    assert isinstance(error, lector.ArchivoInvalido) and error.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert pico < 30_000_000
    assert time.monotonic() - inicio < 10


def test_una_linea_de_csv_gigante_se_rechaza_sin_armar_la_fila() -> None:
    """csv arma la fila entera antes del corte de 256: una línea de 15 MB con 'ab;ab;…' eran 5 millones de textos."""
    contenido = b"ab;" * 2_000_000 + b"\n"
    pico, error = _pico(lambda: lector.abrir(contenido, "ventas.csv", tipo="ventas"))
    assert isinstance(error, lector.ArchivoInvalido) and error.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert "línea demasiado larga" in str(error)
    assert pico < 40_000_000


def test_un_encabezado_largo_con_letras_mal_guardadas_no_se_recorre_entero() -> None:
    """reparar_texto recorre letra por letra si ve «Ã»: 256 celdas de 100.000 letras eran minutos por hoja."""
    fila = ("Ã" + "a" * 100_000,) * 256
    inicio = time.monotonic()
    lector._puntaje_encabezado(fila, "ventas", {})
    lector.proponer_columnas(fila, "ventas", {})
    assert time.monotonic() - inicio < 10


def test_las_comparaciones_con_difflib_tienen_cupo_por_libro(monkeypatch: pytest.MonkeyPatch) -> None:
    """Con el cupo gastado, una celda desconocida ya no se compara con difflib (97 hojas de 40 × 256 eran horas)."""
    llamadas: list[str] = []

    def contar(texto: str, _campo: object) -> float:
        llamadas.append(texto)
        return 0.0

    monkeypatch.setattr(lector, "similitud", contar)
    filas = [tuple(f"zz{f}_{c}" for c in range(10)) for f in range(5)]
    lector.fila_de_encabezado(filas, "ventas", {}, [0])
    assert llamadas == []
    lector.fila_de_encabezado(filas, "ventas", {}, [3])
    assert len(set(llamadas)) == 3


def test_la_hoja_que_se_revisa_tiene_tope_de_filas(monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisar cuesta por fila (hasta 1,3 KB cada una): 250.000 ventas con errores subían la memoria 336 MB."""
    monkeypatch.setattr(lector, "MAX_FILAS_ANALISIS", 10)
    contenido = ("codigo;cantidad\n" + "P-1;1\n" * 20).encode()
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.analizar("ventas", contenido, "ventas.csv")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert "tiene más de 10 filas" in str(error.value)
    lector.analizar("ventas", ("codigo;cantidad\n" + "P-1;1\n" * 5).encode(), "ventas.csv")


def test_una_celda_de_u_fdfa_no_congela_la_lectura() -> None:
    """Cuarta vuelta: NFKD crece con el cuadrado del largo con U+FDFA (se descompone en 18 letras) y no suelta el GIL. Una
    celda de 200.000 tardaba 6,6 s en `_es_total`. Ahora se normaliza solo el comienzo."""
    import time  # noqa: PLC0415

    from abasto_api.compras.planillas import normalizar  # noqa: PLC0415

    inicio = time.perf_counter()
    assert normalizar("\ufdfa" * 200_000) == ""  # letras árabes: sin equivalente en ASCII
    contenido = ("Código producto;Descripción;Costo unitario\nP1;" + "\ufdfa" * 100_000 + ";10\n").encode()
    analisis = lector.analizar("productos", contenido, "p.csv")
    assert time.perf_counter() - inicio < 2
    assert len(analisis.lectura.filas) == 1


def test_un_numero_de_mas_de_4300_cifras_es_un_archivo_invalido_y_no_un_500() -> None:
    """Cuarta vuelta (T61): openpyxl hace int() del número y lanzaba ValueError, que la API respondía con 500."""
    import openpyxl  # noqa: PLC0415

    libro = openpyxl.Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.append(["Código producto", "Descripción", "Costo unitario"])
    hoja.append(["P1", "Uno", 1234567])
    salida = io.BytesIO()
    libro.save(salida)
    origen = zipfile.ZipFile(io.BytesIO(salida.getvalue()))
    nuevo = io.BytesIO()
    with zipfile.ZipFile(nuevo, "w", zipfile.ZIP_DEFLATED) as destino:
        for parte in origen.infolist():
            datos = origen.read(parte.filename)
            if parte.filename == "xl/worksheets/sheet1.xml":
                datos = datos.replace(b"<v>1234567</v>", b"<v>" + b"9" * 5_000 + b"</v>")
            destino.writestr(parte.filename, datos)
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.analizar("productos", nuevo.getvalue(), "p.xlsx")
    assert error.value.codigo == "TIPO_ARCHIVO_NO_PERMITIDO"
    assert "4.300" in str(error.value)
