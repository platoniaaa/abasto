""".xls (BIFF8) sintéticos: valores, fechas, textos de la SST con CONTINUE, combinadas y topes (compras/xls.py y lector)."""

import struct
from datetime import datetime

import pytest

from abasto_api.compras import lector, xls

_FIN = 0xFFFFFFFE
_LIBRE = 0xFFFFFFFF


def _reg(tipo: int, datos: bytes) -> bytes:
    return struct.pack("<HH", tipo, len(datos)) + datos


def _bof(clase: int) -> bytes:
    return _reg(0x0809, struct.pack("<HHHHII", 0x0600, clase, 0, 0, 0, 0))


def _texto_corto(t: str) -> bytes:
    return struct.pack("<BB", len(t), 0) + t.encode("latin-1")


def _texto_largo(t: str, ancho: bool = False) -> bytes:
    if ancho:
        return struct.pack("<HB", len(t), 1) + t.encode("utf-16-le")
    return struct.pack("<HB", len(t), 0) + t.encode("latin-1")


def _workbook(
    celdas: list[bytes], sst: list[str], *, cortar_sst_en: int | None = None, extra_globales: bytes = b"", nombre: str = "Ventas"
) -> bytes:
    xfs = b"".join(_reg(0x00E0, struct.pack("<HHH", 0, fmt, 0) + b"\x00" * 14) for fmt in (0, 14, 164))
    formato = _reg(0x041E, struct.pack("<H", 164) + _texto_largo("dd/mm/yyyy"))
    sst_datos = struct.pack("<II", len(sst), len(sst)) + b"".join(_texto_largo(t) for t in sst)
    if cortar_sst_en is None:
        sst_regs = _reg(0x00FC, sst_datos)
    else:  # el texto se parte en un CONTINUE, que repite el byte de opciones (aquí, en UTF-16)
        corte = cortar_sst_en
        resto = sst_datos[corte:].decode("latin-1").encode("utf-16-le")
        sst_regs = _reg(0x00FC, sst_datos[:corte]) + _reg(0x003C, b"\x01" + resto)
    hoja = _bof(0x10) + b"".join(celdas) + _reg(0x000A, b"")

    def globales(pos: int) -> bytes:
        return (
            _bof(0x05)
            + extra_globales
            + formato
            + xfs
            + _reg(0x0085, struct.pack("<IBB", pos, 0, 0) + _texto_corto(nombre))
            + sst_regs
            + _reg(0x000A, b"")
        )

    g = globales(0)
    return globales(len(g)) + hoja


def _cfb(flujo: bytes, nombre: str = "Workbook") -> bytes:
    flujo = flujo + b"\x00" * max(0, 4096 - len(flujo))
    n_flujo = -(-len(flujo) // 512)
    # Sectores: 0 = FAT, 1 = directorio, 2.. = flujo.
    fat = [0xFFFFFFFD, _FIN] + [3 + i for i in range(n_flujo - 1)] + [_FIN]
    fat += [_LIBRE] * (128 - len(fat))
    cabecera = bytearray(512)
    cabecera[:8] = xls.FIRMA
    struct.pack_into("<HHHH", cabecera, 0x18, 0x3E, 3, 0xFFFE, 9)
    struct.pack_into("<H", cabecera, 0x20, 6)
    struct.pack_into("<IIII", cabecera, 0x2C, 1, 1, 0, 4096)
    struct.pack_into("<IIII", cabecera, 0x3C, _FIN, 0, _FIN, 0)
    struct.pack_into("<109I", cabecera, 0x4C, 0, *([_LIBRE] * 108))

    def entrada(n: str, tipo: int, inicio: int, tamano: int) -> bytes:
        e = bytearray(128)
        bruto = (n + "\x00").encode("utf-16-le")
        e[: len(bruto)] = bruto
        struct.pack_into("<HBB", e, 64, len(bruto), tipo, 1)
        struct.pack_into("<III", e, 68, _LIBRE, _LIBRE, _LIBRE)
        struct.pack_into("<II", e, 116, inicio, tamano)
        return bytes(e)

    bruto = entrada("Root Entry", 5, _FIN, 0) + entrada(nombre, 2, 2, len(flujo))
    directorio = bytearray(bruto + b"\x00" * (512 - len(bruto)))
    struct.pack_into("<I", directorio, 76, 1)  # hijo de la raíz
    return bytes(cabecera) + struct.pack("<128I", *fat) + bytes(directorio) + flujo + b"\x00" * (n_flujo * 512 - len(flujo))


def _numero(f: int, c: int, v: float, xf: int = 0) -> bytes:
    return _reg(0x0203, struct.pack("<HHHd", f, c, xf, v))


def _sst(f: int, c: int, i: int) -> bytes:
    return _reg(0x00FD, struct.pack("<HHHI", f, c, 0, i))


def _rk_entero(n: int) -> int:
    return (n << 2) | 2


def _libro_ventas() -> bytes:
    celdas = [
        _sst(0, 0, 0),
        _sst(0, 1, 1),
        _sst(0, 2, 2),
        _sst(0, 3, 3),
        _sst(1, 0, 4),
        _sst(1, 1, 5),
        _numero(1, 2, 46326, xf=1),  # 2026-10-31 con formato interno 14
        _reg(0x027E, struct.pack("<HHHI", 1, 3, 0, _rk_entero(7))),
        _sst(2, 0, 4),
        _numero(2, 2, 46327, xf=2),  # formato propio dd/mm/yyyy
        _reg(0x00BD, struct.pack("<HH", 2, 3) + struct.pack("<HI", 0, _rk_entero(3)) + struct.pack("<H", 3)),
        _reg(0x00E5, struct.pack("<H", 1) + struct.pack("<HHHH", 1, 2, 1, 1)),  # B2:B3 combinada (la sucursal)
    ]
    return _cfb(_workbook(celdas, ["Producto", "Local", "Fecha", "Unidades", "A1", "Centro"]))


def test_lee_valores_fechas_y_rellena_combinadas() -> None:
    (hoja,) = xls.leer(_libro_ventas(), max_bytes=10**7, max_filas=1000, max_columnas=50)
    assert hoja.nombre == "Ventas"
    assert hoja.rangos_combinados == 1
    assert hoja.filas == [
        ("Producto", "Local", "Fecha", "Unidades"),
        ("A1", "Centro", datetime(2026, 10, 31), 7),
        ("A1", "Centro", datetime(2026, 11, 1), 3),
    ]


def test_texto_de_la_sst_partido_en_un_continue() -> None:
    celdas = [_sst(0, 0, 0)]
    libro = _workbook(celdas, ["Código producto"], cortar_sst_en=8 + 3 + 4)
    (hoja,) = xls.leer(_cfb(libro), max_bytes=10**7, max_filas=10, max_columnas=10)
    assert hoja.filas == [("Código producto",)]


def test_topes_de_filas_columnas_y_tamano() -> None:
    celdas = [_numero(f, 0, f) for f in range(20)] + [_numero(0, 30, 1)]
    contenido = _cfb(_workbook(celdas, []))
    (hoja,) = xls.leer(contenido, max_bytes=10**7, max_filas=100, max_columnas=5)
    assert len(hoja.filas[0]) == 1  # la columna 31 no se lee
    with pytest.raises(xls.XlsInvalido) as error:
        xls.leer(contenido, max_bytes=10**7, max_filas=10, max_columnas=5)
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    with pytest.raises(xls.XlsInvalido) as error:
        xls.leer(contenido, max_bytes=1000, max_filas=10, max_columnas=5)
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"


def test_rechaza_cifrado_antiguo_y_basura() -> None:
    cifrado = _cfb(_workbook([], [], extra_globales=_reg(0x002F, b"\x00" * 6)))
    with pytest.raises(xls.XlsInvalido) as error:
        xls.leer(cifrado, max_bytes=10**7, max_filas=10, max_columnas=10)
    assert "contraseña" in str(error.value)
    with pytest.raises(xls.XlsInvalido) as error:
        xls.leer(_cfb(b"\x00" * 100, nombre="Book"), max_bytes=10**7, max_filas=10, max_columnas=10)
    assert "muy antigua" in str(error.value)
    for basura in (b"no soy excel", xls.FIRMA + b"\xff" * 600):
        with pytest.raises(xls.XlsInvalido):
            xls.leer(basura, max_bytes=10**7, max_filas=10, max_columnas=10)


def test_el_lector_abre_xls_como_un_excel_mas() -> None:
    hojas, _ = lector.abrir(_libro_ventas(), "ventas viejas.xls")
    assert hojas[0].filas[1] == ("A1", "Centro", datetime(2026, 10, 31), 7)
    assert hojas[0].rangos_combinados == 1


def test_xlsx_en_solo_lectura_tambien_rellena_combinadas() -> None:
    import io

    from openpyxl import Workbook

    libro = Workbook()
    hoja = libro.active
    hoja.append(["Producto", "Local", "Unidades"])
    hoja.append(["A1", "Centro", 3])
    hoja.append(["A2", None, 4])
    hoja.merge_cells("B2:B3")
    salida = io.BytesIO()
    libro.save(salida)
    (leida,), _ = lector.abrir(salida.getvalue(), "grande.xlsx")
    assert leida.filas[2][:3] == ("A2", "Centro", 4)
    assert leida.rangos_combinados == 1


def test_el_tope_de_celdas_se_mira_mientras_se_lee_la_hoja(monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisión #16: antes se armaba el diccionario con todas las celdas y recién después se comparaba con el tope."""
    fila_mulrk = b"".join(struct.pack("<HI", 0, _rk_entero(c)) for c in range(50))
    celdas = [_reg(0x00BD, struct.pack("<HH", f, 0) + fila_mulrk + struct.pack("<H", 49)) for f in range(150)]
    contenido = _cfb(_workbook(celdas, []))
    cortes: list[str] = []
    original = xls._hoja

    def espia(*args: object, **kwargs: object) -> object:
        try:
            return original(*args, **kwargs)  # type: ignore[arg-type]
        except xls.XlsInvalido:
            cortes.append("dentro de la hoja")
            raise

    monkeypatch.setattr(xls, "_hoja", espia)
    with pytest.raises(xls.XlsInvalido) as error:
        xls.leer(contenido, max_bytes=10**7, max_filas=1000, max_columnas=256, max_celdas=1000)
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert cortes == ["dentro de la hoja"]  # se cortó al leer, sin armar las 7.500 celdas
    (hoja,) = xls.leer(contenido, max_bytes=10**7, max_filas=1000, max_columnas=256, max_celdas=7500)
    assert len(hoja.filas) == 150


def test_los_rangos_combinados_repetidos_o_enormes_tienen_tope() -> None:
    rangos = [(0, 0, 999, 199)] * 50 + [(n, 0, 999, 199) for n in range(10)]
    filas: list[tuple[object, ...]] = [(1,)] * 1000
    with pytest.raises(xls.XlsInvalido):
        xls.rellenar_combinados(filas, rangos, 256, 1_000_000)
    filas = [(1,)] * 1000
    assert xls.rellenar_combinados(filas, [(0, 0, 999, 1)] * 50, 256, 1_000_000) == 1000  # los repetidos se ignoran


# --- Tercera vuelta (12-12-2026) -----------------------------------------------------------------------------------------------


def test_un_mergedcells_que_declara_rangos_que_no_trae_no_da_vueltas() -> None:
    """Un registro de 6 bytes que declaraba 65.535 rangos daba 65.535 vueltas: 1 MB de esos eran minutos de CPU."""
    import time  # noqa: PLC0415

    vacios = [_reg(0x00E5, struct.pack("<H", 0xFFFF))] * 5000
    contenido = _cfb(_workbook([_numero(0, 0, 1), *vacios], []))
    inicio = time.monotonic()
    (hoja,) = xls.leer(contenido, max_bytes=10**7, max_filas=100, max_columnas=10)
    assert time.monotonic() - inicio < 2
    assert hoja.rangos_combinados == 0 and hoja.filas == [(1,)]


def test_una_hoja_que_no_empieza_en_un_bof_no_se_lee() -> None:
    flujo = bytearray(_workbook([_numero(0, 0, 1)], []))
    pos = flujo.index(struct.pack("<H", 0x0809), 4)  # el BOF de la hoja (el primero es el del libro)
    flujo[pos : pos + 2] = struct.pack("<H", 0x0203)
    with pytest.raises(xls.XlsInvalido) as error:
        xls.leer(_cfb(bytes(flujo)), max_bytes=10**7, max_filas=100, max_columnas=10)
    assert error.value.codigo == "TIPO_ARCHIVO_NO_PERMITIDO"


def test_la_tabla_de_textos_cuenta_lo_que_ocupa_en_memoria() -> None:
    """La SST se arma entera antes de leer una celda: 4 millones de textos de 2 letras eran unos 250 MB."""
    contenido = _cfb(_workbook([_sst(0, 0, 0)], [f"t{n}" for n in range(2000)]))
    with pytest.raises(xls.XlsInvalido) as error:
        xls.leer(contenido, max_bytes=10**7, max_filas=100, max_columnas=10, max_peso=50_000)
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert error.value.causa == xls.CAUSA_DEMASIADOS_DATOS
    (hoja,) = xls.leer(contenido, max_bytes=10**7, max_filas=100, max_columnas=10, max_peso=10**6)
    assert hoja.filas == [("t0",)]


def test_las_filas_vacias_del_medio_suman_lo_que_ocupan() -> None:
    """Antes no sumaban: 600 hojas con una celda en la fila 65.535 eran 315 MB de listas sin contar."""
    contenido = _cfb(_workbook([_numero(60_000, 0, 1)], []))
    with pytest.raises(xls.XlsInvalido) as error:
        xls.leer(contenido, max_bytes=10**7, max_filas=65_536, max_columnas=10, max_peso=300_000)
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    (hoja,) = xls.leer(contenido, max_bytes=10**7, max_filas=65_536, max_columnas=10, max_peso=10**6)
    assert len(hoja.filas) == 60_001


def test_las_filas_anchas_se_miden_antes_de_armarlas(monkeypatch: pytest.MonkeyPatch) -> None:
    """Dos celdas por fila, en las columnas 0 y 255: la hoja pasa al leerla, pero sus filas de 256 ranuras no se arman."""
    celdas = [_reg(0x0205, struct.pack("<HHHBB", f, c, 0, 1, 0)) for f in range(1000) for c in (0, 255)]  # BOOLERR: verdadero
    contenido = _cfb(_workbook(celdas, []))
    armadas: list[int] = []
    original = xls.rellenar_combinados

    def espia(filas: list[tuple[object, ...]], *args: object) -> int:
        armadas.append(len(filas))
        return original(filas, *args)  # type: ignore[arg-type]

    monkeypatch.setattr(xls, "rellenar_combinados", espia)
    with pytest.raises(xls.XlsInvalido):
        xls.leer(contenido, max_bytes=10**7, max_filas=2000, max_columnas=256, max_peso=1_000_000)
    assert armadas == []  # se rechazó antes de armar las 1.000 tuplas de 256
    (hoja,) = xls.leer(contenido, max_bytes=10**7, max_filas=2000, max_columnas=256, max_peso=5_000_000)
    assert len(hoja.filas[0]) == 256


def test_el_peso_de_una_fila_cuenta_lo_largo_de_sus_textos() -> None:
    corto, largo, emoji = xls.peso_fila(("a",)), xls.peso_fila(("a" * 1000,)), xls.peso_fila(("😀" * 1000,))
    assert corto < largo < emoji
    assert xls.peso_fila(()) == xls.PESO_PUNTERO


def _globales_con_continue(continues: bytes, sst: bytes = struct.pack("<II", 0, 0)) -> bytearray:
    return bytearray(_bof(0x05) + _reg(0x00FC, sst) + continues + _reg(0x000A, b""))


def test_los_continue_vacios_no_pesan_64_bytes_y_cuentan_en_el_peso() -> None:
    """Cuarta vuelta: con el flujo en un bytearray, cada CONTINUE vacío era un bytearray propio de 64 B y no contaba en el
    peso (3 M en un .xls de 12 MB subían +232 MB). Ahora es el mismo `bytes` vacío y suma al peso de la SST."""
    import tracemalloc  # noqa: PLC0415

    n = 200_000
    flujo = _globales_con_continue(_reg(0x003C, b"") * n)
    tracemalloc.start()
    try:
        xls._globales(flujo, 100 * 1024 * 1024)  # noqa: SLF001
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert pico / n < 20, f"{pico / n:.0f} B por CONTINUE"
    with pytest.raises(xls.XlsInvalido) as error:
        xls._globales(flujo, 1024 * 1024)  # noqa: SLF001 -- 200.000 × 41 B pasan 1 MB
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"


def test_saltar_lo_que_sobra_de_un_texto_no_copia_los_trozos() -> None:
    """`extra` = 0xFFFFFFFF con CONTINUE de 1 byte: juntar lo saltado con `+=` crecía con el cuadrado."""
    import time  # noqa: PLC0415

    texto = struct.pack("<HB", 0, 0x04) + struct.pack("<I", 0xFFFFFFFF)

    def tarda(m: int) -> float:
        flujo = _globales_con_continue(_reg(0x003C, b"x") * m, struct.pack("<II", 1, 1) + texto)
        inicio = time.perf_counter()
        with pytest.raises(xls.XlsInvalido):
            xls._globales(flujo, 100 * 1024 * 1024)  # noqa: SLF001
        return time.perf_counter() - inicio

    tarda(1_000)
    assert tarda(160_000) < 6 * max(tarda(40_000), 0.01)  # cuatro veces más trozos, no dieciséis veces más tiempo
