"""Lectura de Excel 97-2003 (.xls, BIFF8) sin dependencias: valores de las hojas y celdas combinadas (02 RF-DAT-032.CA1).

Es puro y acotado, como `lector`. El .xls es un archivo compuesto (OLE2/CFB) con el flujo `Workbook` en registros BIFF8. Se
leen solo los registros de valores: números (NUMBER, RK, MULRK), textos (LABELSST con la tabla SST, LABEL), booleanos, el
resultado guardado de las fórmulas (nunca se evalúa una fórmula) y los rangos combinados (MERGEDCELLS). Las fechas se reconocen
por el formato de la celda (XF → FORMAT) y se convierten con el sistema de fechas del libro (1900 o 1904).

Topes de seguridad, los mismos de .xlsx: el archivo y el flujo `Workbook` no pasan de `DESCOMPRIMIDO_MAX_BYTES` (un .xls no
está comprimido: lo que pesa es lo que ocupa), las cadenas de sectores no pueden dar vueltas, y cada hoja se corta en
`MAX_FILAS_HOJA` filas y `MAX_COLUMNAS_HOJA` columnas. Se rechazan los libros cifrados (FILEPASS), los que traen macros
(`_VBA_PROJECT_CUR`) y los BIFF5 o anteriores (flujo `Book`).
"""

import math
import re
import struct
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final

FIRMA: Final = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_FIN_DE_CADENA: Final = 0xFFFFFFFE
_LIBRE: Final = 0xFFFFFFFF
_FECHAS_INTERNAS: Final = frozenset({14, 15, 16, 17, 18, 19, 20, 21, 22, 45, 46, 47})
_SIN_LITERALES = re.compile(r'"[^"]*"|\[[^\]]*\]|\\.|_.|\*.')
_COMO_DIVIDIR: Final = {
    "ventas": (
        "Divídelo en varios archivos más chicos y súbelos uno por uno, cada uno con la fila de títulos y con fechas que no se "
        "repitan en los otros: por ejemplo, las ventas de 3 en 3 meses. Cada archivo de ventas reemplaza las ventas de las "
        "fechas que trae, así que si repites fechas el último que subas pisa al anterior. En Excel: filtra la columna Fecha "
        "(o Mes) por un rango, copia esas filas junto con la fila de títulos a un libro nuevo y guárdalo."
    ),
    "stock": (
        "Divídelo en varios archivos más chicos y súbelos uno por uno, cada uno con la fila de títulos: por ejemplo, un archivo "
        "por sucursal. Las filas de un mismo producto en una misma sucursal (y fecha) tienen que ir en el mismo archivo: si las "
        "separas, el archivo que subas después reemplaza el stock del anterior en vez de sumarlo."
    ),
    "productos": (
        "Divídelo en varios archivos más chicos, cada uno con la fila de títulos y con otras filas, y súbelos uno por uno. "
        "Deja cada código de producto en un solo archivo."
    ),
    "proveedores": (
        "Divídelo en varios archivos más chicos, cada uno con la fila de títulos y con otras filas, y súbelos uno por uno. "
        "Deja cada código de proveedor en un solo archivo."
    ),
}
_COMO_DIVIDIR_SIN_TIPO: Final = (
    "Divídelo en varios archivos más chicos y súbelos uno por uno, cada uno con la fila de títulos. En ventas, no repitas "
    "fechas entre archivos (cada archivo reemplaza las fechas que trae); en stock, no separes las filas de un mismo producto "
    "y sucursal; en productos y proveedores, deja cada código en un solo archivo."
)


def como_dividir(tipo: str | None = None) -> str:
    """Cómo partir un archivo demasiado grande según la planilla que se sube (`None`: un consejo para todas)."""
    return _COMO_DIVIDIR.get(tipo or "", _COMO_DIVIDIR_SIN_TIPO)


def mensaje_libro_grande(tipo: str | None = None) -> str:
    """Lo que ve la persona cuando un libro pasa el tope (.xlsx descomprimido o .xls). No sugiere CSV: revisar el CSV de los
    mismos datos ocupa la misma memoria (medido el 04-12-2026, unos 760 bytes por fila); dividir sí la acota.

    Los consejos salen del guardado: ventas reemplaza por sucursal las fechas que trae el archivo (`_borrar_ventas`), y el
    stock suma las filas de un producto, sucursal y fecha dentro de un archivo, pero un archivo posterior pisa al anterior
    (`ON CONFLICT ... DO UPDATE` de `_cargar_stock`)."""
    return "Este Excel es demasiado grande para revisarlo de una sola vez. " + como_dividir(tipo)


MENSAJE_LIBRO_GRANDE: Final = mensaje_libro_grande()
"""El mensaje cuando no se sabe qué planilla se sube."""


class XlsInvalido(ValueError):  # noqa: N818 -- el nombre dice lo que pasó
    def __init__(self, codigo: str, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo


def _invalido() -> XlsInvalido:
    return XlsInvalido("TIPO_ARCHIVO_NO_PERMITIDO", "El archivo no se pudo abrir como Excel. Guárdalo como .xlsx y súbelo.")


@dataclass
class HojaXls:
    nombre: str
    filas: list[tuple[Any, ...]]
    rangos_combinados: int = 0


# --- Archivo compuesto (CFB) -------------------------------------------------------------------------------------------------


@dataclass
class _Compuesto:
    datos: bytes
    sector: int
    mini_sector: int
    corte_mini: int
    fat: list[int]
    minifat: list[int]
    entradas: list[tuple[str, int, int, int]] = field(default_factory=list)
    """(nombre, tipo, primer sector, tamaño)."""
    mini_flujo: bytes = b""

    def _cadena(self, inicio: int, tabla: list[int], limite: int) -> list[int]:
        sectores: list[int] = []
        actual = inicio
        while actual not in (_FIN_DE_CADENA, _LIBRE):
            if actual >= len(tabla) or len(sectores) > limite:
                raise _invalido()
            sectores.append(actual)
            actual = tabla[actual]
        return sectores

    def flujo(self, inicio: int, tamano: int, tope: int) -> bytes:
        if tamano > tope:
            raise XlsInvalido("ARCHIVO_DEMASIADO_GRANDE", MENSAJE_LIBRO_GRANDE)  # neutro: `lector` pone el de su planilla
        if tamano < self.corte_mini:
            sectores = self._cadena(inicio, self.minifat, len(self.mini_flujo) // self.mini_sector + 1)
            datos = b"".join(self.mini_flujo[s * self.mini_sector : (s + 1) * self.mini_sector] for s in sectores)
        else:
            sectores = self._cadena(inicio, self.fat, len(self.datos) // self.sector + 1)
            datos = b"".join(self.datos[(s + 1) * self.sector : (s + 2) * self.sector] for s in sectores)
        if len(datos) < tamano:
            raise _invalido()
        return datos[:tamano]


def _compuesto(datos: bytes, tope: int) -> _Compuesto:
    if len(datos) < 512 or not datos.startswith(FIRMA):
        raise _invalido()
    corrimiento, mini_corrimiento = struct.unpack_from("<HH", datos, 0x1E)
    if corrimiento not in (9, 12) or mini_corrimiento != 6:
        raise _invalido()
    sector = 1 << corrimiento
    n_fat, primer_dir = struct.unpack_from("<II", datos, 0x2C)
    corte_mini, primer_minifat, n_minifat, primer_difat, n_difat = struct.unpack_from("<IIIII", datos, 0x38)
    total_sectores = len(datos) // sector

    def sector_de(n: int) -> bytes:
        if n >= total_sectores:
            raise _invalido()
        return datos[(n + 1) * sector : (n + 2) * sector]

    difat = [x for x in struct.unpack_from("<109I", datos, 0x4C) if x != _LIBRE]
    actual, vueltas = primer_difat, 0
    while actual not in (_FIN_DE_CADENA, _LIBRE) and n_difat:
        vueltas += 1
        if vueltas > total_sectores:
            raise _invalido()
        valores = struct.unpack(f"<{sector // 4}I", sector_de(actual))
        difat.extend(x for x in valores[:-1] if x != _LIBRE)
        actual = valores[-1]
    if len(difat) < n_fat:
        raise _invalido()
    fat: list[int] = []
    for n in difat[:n_fat]:
        fat.extend(struct.unpack(f"<{sector // 4}I", sector_de(n)))
    c = _Compuesto(datos, sector, 1 << mini_corrimiento, corte_mini, fat, [])
    directorio = b"".join(sector_de(s) for s in c._cadena(primer_dir, fat, total_sectores))
    for i in range(0, len(directorio) - 127, 128):
        largo = struct.unpack_from("<H", directorio, i + 64)[0]
        nombre = directorio[i : i + max(0, min(64, largo) - 2)].decode("utf-16-le", "replace")
        tipo = directorio[i + 66]
        inicio, tamano = struct.unpack_from("<II", directorio, i + 116)
        c.entradas.append((nombre, tipo, inicio, tamano))
    if n_minifat and primer_minifat not in (_FIN_DE_CADENA, _LIBRE):
        mini = b"".join(sector_de(s) for s in c._cadena(primer_minifat, fat, total_sectores))
        c.minifat = list(struct.unpack(f"<{len(mini) // 4}I", mini))
    raiz = next((e for e in c.entradas if e[1] == 5), None)
    if raiz is not None and raiz[3]:
        sectores = c._cadena(raiz[2], fat, total_sectores)
        c.mini_flujo = b"".join(sector_de(s) for s in sectores)[: min(raiz[3], tope)]
    return c


# --- BIFF8 -------------------------------------------------------------------------------------------------------------------


def _registros(flujo: bytes, desde: int = 0) -> Any:
    pos = desde
    while pos + 4 <= len(flujo):
        tipo, largo = struct.unpack_from("<HH", flujo, pos)
        yield tipo, flujo[pos + 4 : pos + 4 + largo], pos
        pos += 4 + largo


def _rk(valor: int) -> float:
    if valor & 2:
        numero = float(valor >> 2 if valor < 0x80000000 else (valor >> 2) - (1 << 30))
    else:
        numero = struct.unpack("<d", struct.pack("<Q", (valor & 0xFFFFFFFC) << 32))[0]
    return numero / 100 if valor & 1 else numero


class _Trozos:
    """Lector de cadenas de la SST que atraviesan registros CONTINUE (cada trozo nuevo repite el byte de opciones)."""

    def __init__(self, trozos: list[bytes]) -> None:
        self.trozos, self.i, self.pos = trozos, 0, 0

    def _actual(self) -> bytes:
        while self.i < len(self.trozos) and self.pos >= len(self.trozos[self.i]):
            self.i, self.pos = self.i + 1, 0
        if self.i >= len(self.trozos):
            raise _invalido()
        return self.trozos[self.i]

    def bytes_(self, n: int) -> bytes:
        salida = b""
        while n > 0:
            trozo = self._actual()
            parte = trozo[self.pos : self.pos + n]
            salida += parte
            self.pos += len(parte)
            n -= len(parte)
        return salida

    def saltar(self, n: int) -> None:
        self.bytes_(n)

    def cadena(self) -> str:
        largo = struct.unpack("<H", self.bytes_(2))[0]
        opciones = self.bytes_(1)[0]
        corridas = struct.unpack("<H", self.bytes_(2))[0] if opciones & 0x08 else 0
        extra = struct.unpack("<I", self.bytes_(4))[0] if opciones & 0x04 else 0
        partes: list[str] = []
        ancho = 2 if opciones & 0x01 else 1
        while largo > 0:
            trozo = self._actual()
            if self.pos == 0 and partes:
                ancho = 2 if trozo[0] & 0x01 else 1  # CONTINUE en medio de la cadena: trae su propio byte de opciones
                self.pos = 1
            disponibles = (len(trozo) - self.pos) // ancho
            n = min(largo, disponibles)
            if n <= 0:
                self.i, self.pos = self.i + 1, 0
                if self.i >= len(self.trozos):
                    raise _invalido()
                partes.append("")
                continue
            dato = trozo[self.pos : self.pos + n * ancho]
            partes.append(dato.decode("utf-16-le" if ancho == 2 else "latin-1"))
            self.pos += n * ancho
            largo -= n
        self.saltar(4 * corridas + extra)
        return "".join(partes)


def _cadena_simple(datos: bytes, pos: int, largo_16: bool) -> str:
    """XLUnicodeString (LABEL, FORMAT, BOUNDSHEET) dentro de un solo registro."""
    if largo_16:
        largo, opciones, pos = struct.unpack_from("<H", datos, pos)[0], datos[pos + 2], pos + 3
    else:
        largo, opciones, pos = datos[pos], datos[pos + 1], pos + 2
    if opciones & 0x08:
        pos += 2
    if opciones & 0x04:
        pos += 4
    if opciones & 0x01:
        return datos[pos : pos + 2 * largo].decode("utf-16-le", "replace")
    return datos[pos : pos + largo].decode("latin-1")


def _es_formato_fecha(texto: str) -> bool:
    limpio = _SIN_LITERALES.sub("", texto.split(";")[0]).lower()
    return any(ch in limpio for ch in "dyh") or ("m" in limpio and "0" not in limpio and "#" not in limpio)


@dataclass
class _Globales:
    sst: list[str] = field(default_factory=list)
    xf_fecha: list[bool] = field(default_factory=list)
    fecha_1904: bool = False
    hojas: list[tuple[str, int, bool]] = field(default_factory=list)
    """(nombre, posición del BOF, visible)."""


def _globales(flujo: bytes) -> _Globales:
    g = _Globales()
    formatos: dict[int, str] = {}
    xf_formato: list[int] = []
    registros = iter(_registros(flujo))
    primero = next(registros, None)
    if primero is None or primero[0] != 0x0809 or len(primero[1]) < 4 or struct.unpack_from("<H", primero[1])[0] != 0x0600:
        raise XlsInvalido("TIPO_ARCHIVO_NO_PERMITIDO", "Este .xls es de una versión de Excel muy antigua. Guárdalo como .xlsx.")
    sst_trozos: list[bytes] | None = None
    for tipo, datos, _ in registros:
        if sst_trozos is not None and tipo == 0x003C:
            sst_trozos.append(datos)
            continue
        if sst_trozos is not None:
            lector = _Trozos(sst_trozos)
            lector.saltar(4)
            unicas = struct.unpack("<I", lector.bytes_(4))[0]
            g.sst = [lector.cadena() for _ in range(unicas)]
            sst_trozos = None
        if tipo == 0x002F:
            raise XlsInvalido("TIPO_ARCHIVO_NO_PERMITIDO", "El libro tiene contraseña. Quítala en Excel y súbelo de nuevo.")
        if tipo == 0x0022 and len(datos) >= 2:
            g.fecha_1904 = struct.unpack_from("<H", datos)[0] == 1
        elif tipo == 0x041E and len(datos) >= 5:
            formatos[struct.unpack_from("<H", datos)[0]] = _cadena_simple(datos, 2, largo_16=True)
        elif tipo == 0x00E0 and len(datos) >= 4:
            xf_formato.append(struct.unpack_from("<H", datos, 2)[0])
        elif tipo == 0x0085 and len(datos) >= 8:
            posicion, visibilidad, clase = struct.unpack_from("<IBB", datos)
            if clase == 0:  # hoja de cálculo (no gráfico ni macro)
                g.hojas.append((_cadena_simple(datos, 6, largo_16=False), posicion, visibilidad == 0))
        elif tipo == 0x00FC:
            sst_trozos = [datos]
        elif tipo == 0x000A:
            break
    g.xf_fecha = [f in _FECHAS_INTERNAS or _es_formato_fecha(formatos.get(f, "")) for f in xf_formato]
    return g


def _valor(numero: float, xf: int, g: _Globales) -> Any:
    if xf < len(g.xf_fecha) and g.xf_fecha[xf] and 0 <= numero < 2958466:
        base = datetime(1904, 1, 1) if g.fecha_1904 else datetime(1899, 12, 30)
        return base + timedelta(days=numero)
    if math.isfinite(numero) and numero == int(numero) and abs(numero) < 2**53:
        return int(numero)
    return numero


MAX_RANGOS_COMBINADOS: Final = 100_000
"""Rangos combinados que se leen de una hoja; los que siguen se ignoran (también en el .xlsx)."""


def rellenar_combinados(
    filas: list[tuple[Any, ...]], rangos: Iterable[tuple[int, int, int, int]], max_columnas: int, presupuesto: int
) -> int:
    """Copia el valor de la primera celda de cada rango combinado (fila, col, fila, col desde 0, inclusivos) a todo el rango.

    Devuelve las celdas que agregó al alargar filas. Lo que escriben todos los rangos juntos no pasa `presupuesto`: 100 rangos de
    `A1:IV7812` en un archivo de 6 KB eran millones de escrituras y horas de CPU (revisión 12-12-2026 #11). Los rangos repetidos
    se ignoran y se leen hasta `MAX_RANGOS_COMBINADOS`."""
    trabajo = 0
    agregadas = 0
    vistos: set[tuple[int, int, int, int]] = set()
    for f0, c0, f1, c1 in rangos:
        if len(vistos) >= MAX_RANGOS_COMBINADOS:
            break
        f1, c1 = min(f1, len(filas) - 1), min(c1, max_columnas - 1)
        if f0 > f1 or c0 > c1 or (f0, c0, f1, c1) in vistos:
            continue
        vistos.add((f0, c0, f1, c1))
        trabajo += (f1 - f0 + 1) * (c1 + 1)
        if trabajo > presupuesto:
            raise XlsInvalido("ARCHIVO_DEMASIADO_GRANDE", MENSAJE_LIBRO_GRANDE)
        primera = filas[f0]
        valor = primera[c0] if c0 < len(primera) else None
        for r in range(f0, f1 + 1):
            lista = list(filas[r])
            if len(lista) <= c1:
                agregadas += c1 + 1 - len(lista)
                lista.extend([None] * (c1 + 1 - len(lista)))
            lista[c0 : c1 + 1] = [valor] * (c1 - c0 + 1)
            filas[r] = tuple(lista)
    return agregadas


def _hoja(
    flujo: bytes, desde: int, g: _Globales, max_filas: int, max_columnas: int, presupuesto: int | None = None
) -> tuple[dict[int, dict[int, Any]], list[tuple[int, int, int, int]]]:
    """Las celdas de la hoja. Con `presupuesto`, se corta apenas las celdas distintas lo pasan: antes se armaba la hoja entera
    y recién después se comparaba con el tope (un .xls de 50 MB llegaba a +550 MB; revisión 12-12-2026 #16)."""
    celdas: dict[int, dict[int, Any]] = {}
    combinados: list[tuple[int, int, int, int]] = []
    pendiente: tuple[int, int] | None = None
    contadas = 0

    def poner(fila: int, col: int, valor: Any) -> None:
        nonlocal contadas
        if col >= max_columnas:
            return
        if fila >= max_filas:
            raise XlsInvalido(
                "ARCHIVO_DEMASIADO_GRANDE", f"La hoja tiene más de {max_filas:,} filas. Divídela en archivos más chicos."
            )
        de_la_fila = celdas.setdefault(fila, {})
        if col not in de_la_fila:
            contadas += 1
            if presupuesto is not None and contadas > presupuesto:
                raise XlsInvalido("ARCHIVO_DEMASIADO_GRANDE", MENSAJE_LIBRO_GRANDE)
        de_la_fila[col] = valor

    for tipo, d, _ in _registros(flujo, desde + 4 + struct.unpack_from("<H", flujo, desde + 2)[0]):
        if tipo == 0x000A:
            break
        if tipo == 0x0203 and len(d) >= 14:
            fila, col, xf = struct.unpack_from("<HHH", d)
            poner(fila, col, _valor(struct.unpack_from("<d", d, 6)[0], xf, g))
        elif tipo == 0x027E and len(d) >= 10:
            fila, col, xf, rk = struct.unpack_from("<HHHI", d)
            poner(fila, col, _valor(_rk(rk), xf, g))
        elif tipo == 0x00BD and len(d) >= 6:
            fila, primera = struct.unpack_from("<HH", d)
            for k in range((len(d) - 6) // 6):
                xf, rk = struct.unpack_from("<HI", d, 4 + 6 * k)
                poner(fila, primera + k, _valor(_rk(rk), xf, g))
        elif tipo == 0x00FD and len(d) >= 10:
            fila, col, _xf, indice = struct.unpack_from("<HHHI", d)
            poner(fila, col, g.sst[indice] if indice < len(g.sst) else None)
        elif tipo == 0x0204 and len(d) >= 9:
            fila, col, _xf = struct.unpack_from("<HHH", d)
            poner(fila, col, _cadena_simple(d, 6, largo_16=True))
        elif tipo == 0x0205 and len(d) >= 8:
            fila, col, _xf, valor, es_error = struct.unpack_from("<HHHBB", d)
            poner(fila, col, None if es_error else bool(valor))
        elif tipo == 0x0006 and len(d) >= 14:
            fila, col, xf = struct.unpack_from("<HHH", d)
            resultado = d[6:14]
            if resultado[6:8] == b"\xff\xff":
                if resultado[0] == 0:
                    pendiente = (fila, col)  # el texto llega en el registro STRING que sigue
                elif resultado[0] == 1:
                    poner(fila, col, bool(resultado[2]))
            else:
                poner(fila, col, _valor(struct.unpack("<d", resultado)[0], xf, g))
        elif tipo == 0x0207 and pendiente is not None and len(d) >= 3:
            poner(*pendiente, _cadena_simple(d, 0, largo_16=True))
            pendiente = None
        elif tipo == 0x00E5 and len(d) >= 2:
            for k in range(struct.unpack_from("<H", d)[0]):
                if 2 + 8 * (k + 1) <= len(d) and len(combinados) < MAX_RANGOS_COMBINADOS:
                    combinados.append(struct.unpack_from("<HHHH", d, 2 + 8 * k))
    return celdas, combinados


def leer(
    contenido: bytes,
    *,
    max_bytes: int,
    max_filas: int,
    max_columnas: int,
    max_celdas: int | None = None,
    progreso: Callable[[int], None] | None = None,
) -> list[HojaXls]:
    """Las hojas visibles (o todas, si ninguna lo es) con sus filas y las celdas combinadas ya rellenadas.

    Las celdas guardadas, sumando las hojas, no pasan `max_celdas` (se cuentan al leerlas), y dos hojas no pueden apuntar al
    mismo lugar del libro (varios BOUNDSHEET hacia el mismo BOF multiplicaban la memoria sin costo; revisión 12-12-2026 #4).
    Cada fila llega hasta su última celda con dato, sin rellenar hasta el ancho de la hoja (#14); las filas sin celdas comparten
    una sola tupla vacía."""
    if len(contenido) > max_bytes:
        raise XlsInvalido("ARCHIVO_DEMASIADO_GRANDE", MENSAJE_LIBRO_GRANDE)  # neutro: `lector` pone el de su planilla
    try:
        compuesto = _compuesto(contenido, max_bytes)
        nombres = {e[0] for e in compuesto.entradas}
        if "_VBA_PROJECT_CUR" in nombres or "Macros" in nombres:
            raise XlsInvalido("ARCHIVO_CON_MACROS", "El libro trae macros. Guárdalo como .xlsx sin macros y súbelo de nuevo.")
        libro = next((e for e in compuesto.entradas if e[0] == "Workbook" and e[1] == 2), None)
        if libro is None:
            if "Book" in nombres:
                raise XlsInvalido(
                    "TIPO_ARCHIVO_NO_PERMITIDO", "Este .xls es de una versión de Excel muy antigua. Guárdalo como .xlsx."
                )
            raise _invalido()
        flujo = compuesto.flujo(libro[2], libro[3], max_bytes)
        g = _globales(flujo)
        elegidas = [h for h in g.hojas if h[2]] or g.hojas
        hojas: list[HojaXls] = []
        if len({h[1] for h in elegidas}) != len(elegidas):
            raise _invalido()
        total = 0
        for numero, (nombre, posicion, _) in enumerate(elegidas):
            if posicion + 4 > len(flujo):
                raise _invalido()
            resto = None if max_celdas is None else max_celdas - total
            celdas, combinados = _hoja(flujo, posicion, g, max_filas, max_columnas, resto)
            n_filas = max(celdas, default=-1) + 1
            vacia: tuple[Any, ...] = ()
            filas: list[tuple[Any, ...]] = []
            for r in range(n_filas):
                de_la_fila = celdas.pop(r, None)
                if not de_la_fila:
                    filas.append(vacia)
                    continue
                fila = tuple(de_la_fila.get(c) for c in range(max(de_la_fila) + 1))
                total += len(fila)
                filas.append(fila)
            if max_celdas is not None and total > max_celdas:
                raise XlsInvalido("ARCHIVO_DEMASIADO_GRANDE", MENSAJE_LIBRO_GRANDE)
            # (fila, última fila, columna, última columna) de MERGEDCELLS → (fila, col, fila, col)
            rangos = ((f0, c0, f1, c1) for f0, f1, c0, c1 in combinados)
            ancho = max((len(f) for f in filas), default=0)  # como antes: un rango no alarga la hoja más allá de sus datos
            total += rellenar_combinados(filas, rangos, ancho, max_celdas if max_celdas is not None else 10**12)
            if max_celdas is not None and total > max_celdas:
                raise XlsInvalido("ARCHIVO_DEMASIADO_GRANDE", MENSAJE_LIBRO_GRANDE)
            hojas.append(HojaXls(nombre, filas, len(combinados)))
            if progreso is not None:
                progreso(int(40 * (numero + 1) / len(elegidas)))
        return hojas
    except XlsInvalido:
        raise
    except struct.error, IndexError, ValueError, UnicodeDecodeError, StopIteration:
        raise _invalido() from None
