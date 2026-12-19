"""Lectura robusta de planillas de clientes reales (02 RF-DAT-032, RF-DAT-041 a RF-DAT-046, RF-DAT-052, RF-DAT-053, RF-DAT-063).

Es puro, como `planillas`: recibe bytes y devuelve un `Analisis` con lo que se leyó, cómo se reconocieron las columnas, qué se
limpió y qué se propone fusionar. Nada se guarda aquí; la base la toca `compras.cargas_previas` y solo al confirmar.

Lo que resuelve:

- Excel (.xlsx, .xlsm sin macros, y .xls 97-2003 con `compras.xls`) con varias hojas: se elige la hoja; por omisión, la que
  tiene más encabezados reconocidos. El .xls tiene los mismos topes que el .xlsx (tamaño, filas y columnas).
- CSV y .txt delimitado: coma, punto y coma, tabulación o barra; UTF-8 con o sin BOM, o Latin-1 (Windows-1252).
- Encabezado que no está en la fila 1 (título, logo o filtros arriba), filas vacías y filas de totales (se omiten y se informan).
- Celdas combinadas: el valor de la celda de arriba a la izquierda se copia a todo el rango (una sucursal combinada en vertical).
- Números a la chilena (1.234,5), fechas en varios formatos, códigos con ceros a la izquierda (se leen como texto).
- Columnas no reconocidas: se propone un campo por similitud y la persona confirma; el mapeo confirmado se recuerda por empresa.
- Códigos casi iguales (mayúsculas, espacios, guiones, ceros a la izquierda): se proponen para fusionar, nunca se fusionan solos.
- Ventas por mes (`periodo`): cada mes cerrado se reparte en partes iguales en sus días (decisión de 02 §3.4.1, ver abajo);
  el último día lleva lo que falta para que las partes sumen exactamente el total.

TODO(definitiva): la propuesta de Abasto (RF-DAT-043) cuando el plan la incluya.
Las ventas mensuales repartidas se marcan `granularidad = 'mes'` y el motor no busca quiebres diarios en esos meses.
"""

import calendar
import codecs
import csv
import difflib
import io
import itertools
import re
import zipfile
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Any, Final, Literal
from xml.parsers import expat

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from abasto_api.compras import xls
from abasto_api.compras.planillas import (
    CAMPOS,
    CANTIDAD_MAXIMA,
    Campo,
    ErrorFila,
    Lectura,
    TipoPlanilla,
    ValorInvalido,
    alias_ajustados,
    aviso_de_ruts_ignorados,
    campos_faltantes,
    completar_rut,
    normalizar,
    rut_es_opcional_en_la_columna,
)

FILAS_DE_BUSQUEDA: Final = 40
"""El encabezado se busca en las primeras 40 filas (`carga_filas_escaneo_encabezado`, RF-DAT-041.CA2)."""
SIMILITUD_MINIMA: Final = 0.72
"""Desde esta similitud (0 a 1) un encabezado desconocido trae un campo propuesto; la persona lo confirma."""
# El .xlsx siempre se lee en modo de solo lectura (por partes, sin cargar el libro entero): un libro de 400 KB en modo completo
# llegaba a 1,6 GB. openpyxl no expone las celdas combinadas en ese modo: se leen de los `<mergeCell>` del XML de la hoja, por
# trozos (`_combinadas_del_xml`).
FILAS_VISTA_PREVIA: Final = 15
DESCOMPRIMIDO_MAX_BYTES: Final = 200 * 1024 * 1024
"""Tope de lo que ocupa el .xlsx descomprimido (suma de `ZipInfo.file_size`): una bomba de zip se rechaza sin abrirla.

No se sube (revisado el 04-12-2026): el libro se lee por partes, pero todas sus filas quedan en memoria (`Hoja.filas` y después
`Lectura.filas`), unos 760 bytes por fila de ventas de 4 columnas. 200 MB descomprimidos son cerca de 1 millón de filas, ya
más que los 512 MB de la API en Render Free; 600 MB serían unos 3 millones. Subirlo exige leer y guardar por tandas."""
RAZON_COMPRESION_MAX: Final = 100
"""Tope de la razón descomprimido / comprimido del .xlsx (100:1)."""
MAX_FILAS_HOJA: Final = 1_048_576
"""El máximo de filas de una hoja de Excel: la lectura se corta ahí, sin leer el resto."""
MAX_COLUMNAS_HOJA: Final = 256
"""Columnas que se leen de cada fila; las que siguen no se leen."""
MAX_CELDAS_LIBRO: Final = 2_000_000
"""Tope de celdas guardadas (sumando las hojas) al leer un archivo (revisión 12-12-2026 #4 y #15). Acota la CPU; la memoria la
acota `MAX_PESO_LIBRO`, que pesa cada celda por lo que ocupa.

Lo deciden los datos y no el archivo: cada fila llega hasta su última celda con dato (no se rellena hasta el ancho de la hoja)
y las filas vacías del final no se guardan. Sin tope, un .xlsx de 2 KB con una celda en IV1 y otra en A1048576 pedía 268
millones de celdas y botaba la API. Con 1 millón se rechazaban exportaciones normales de un ERP (40.000 × 30); vuelve a 2."""
MAX_PESO_LIBRO: Final = 100 * 1024 * 1024
"""Tope de lo que ocupan en memoria las filas guardadas de todas las hojas, más la tabla de textos (tercera vuelta, 12-12-2026).

Cada fila pesa su tupla, sus ranuras y sus valores (`xls.peso_fila`): un texto largo o con emojis pesa lo que ocupa, y una fila
vacía del medio pesa su lugar en la lista (40 hojas con datos en A1 y A1048576 eran 340 MB sin contar). Medido el 12-12-2026
con tracemalloc: un ERP de 40.000 × 30 (5 columnas de texto) pesa unos 75 MB y abrirlo sube la memoria 62 MB; 250.000 ventas
de 4 columnas suben 85 MB. Solo importar la API ocupa unos 220 MB de los 512 de Render Free; revisar la hoja elegida suma
después lo de `MAX_FILAS_ANALISIS`. Pendiente: medirlo en Render con la app cargada."""
MAX_FILAS_ANALISIS: Final = 150_000
"""Tope de filas de la hoja que se revisa (tercera vuelta). Revisar cuesta por fila, no por celda: medido el 12-12-2026, 60.000
ventas limpias suben la memoria 42 MB (0,7 KB por fila) y 250.000 con errores, 336 MB (1,3 KB por fila). Con 150.000 la
revisión queda bajo unos 200 MB."""
MAX_HOJAS_LIBRO: Final = 255
"""Hojas que se leen de un libro: más es un archivo armado (Excel no deja crear un libro así sin esfuerzo)."""
MAX_FILAS_LEIDAS_LIBRO: Final = 4 * 1_048_576
"""Filas que se recorren sumando las hojas (vacías incluidas): acota la CPU de muchas hojas con una celda en la última fila."""
MAX_ELEMENTOS_FILA: Final = 65_536
"""Elementos XML dentro de una fila de un .xlsx. openpyxl arma la fila entera antes de que se corte en `MAX_COLUMNAS_HOJA`: una
fila con millones de `<c/>` sin `r` eran cientos de MB (tercera vuelta). Excel guarda a lo más 16.384 columnas (4 elementos
por celda: `c`, `v`, `f`, `is`)."""
MAX_ELEMENTOS_FUERA_DE_FILAS: Final = 1_000_000
"""Elementos XML de la hoja fuera de las filas (formatos condicionales, validaciones, hipervínculos)."""
MAX_LINEA_CSV: Final = 512 * 1024
"""Caracteres de una línea de CSV: `csv` arma la fila entera antes del corte de 256 columnas, y una sola línea de 15 MB con
'ab;ab;…' eran 5 millones de textos (unos 300 MB; tercera vuelta). 256 columnas de 2.000 caracteres caben."""
CSV_MAX_BYTES: Final = 15 * 1024 * 1024
"""Tope del CSV antes de decodificarlo (revisión #15): 15 MB de texto ya pasan `MAX_CELDAS_LIBRO` con filas normales de ventas.
Se decodifica por partes, sin tener el texto entero en memoria."""
SHARED_STRINGS_MAX_BYTES: Final = 20 * 1024 * 1024
"""Tope de la tabla de textos descomprimida (revisión #10): openpyxl la carga entera antes de leer una celda. 74 MB de XML en un
archivo de 1 MB subían la memoria 600 MB. Se busca por el tipo que declara `[Content_Types].xml` (lo que usa openpyxl), no por
el nombre: renombrarla a `xl/t.xml` la saltaba (tercera vuelta). Además, lo que ocupa (`_peso_tabla_de_textos`) suma al tope
`MAX_PESO_LIBRO`."""
_TIPO_TABLA_DE_TEXTOS: Final = "application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"
CONTENT_TYPES_MAX_BYTES: Final = 1024 * 1024
PESO_TEXTO_TABLA: Final = 64
"""Lo que ocupa en memoria cada texto de la tabla, además de sus letras (objeto `str` y su lugar en la lista)."""
MAX_SIMILITUDES_ENCABEZADO: Final = 4_000
"""Celdas de un libro que se comparan con difflib al buscar el encabezado (tercera vuelta): cada una tarda 1,5 a 3 ms, y 97 hojas
de 40 × 256 eran horas. Las que siguen solo se reconocen por su nombre exacto o recordado."""
LARGO_ENCABEZADO_COMPARADO: Final = 100
"""Caracteres de un encabezado que se comparan con los campos (revisión #11): difflib con una celda de 100 KB tardaba minutos."""
MAX_ERRORES_ANALISIS: Final = 100
_DECIMALES_DE_CANTIDAD: Final = Decimal("0.0001")
"""Los 4 decimales que guarda la base (`abasto.cantidad`)."""
_CANTIDAD_MAXIMA: Final = CANTIDAD_MAXIMA
"""Lo mayor que cabe en `abasto.cantidad`, `numeric(14,4)`."""
EXTENSIONES: Final = (".xlsx", ".xlsm", ".xls", ".csv", ".txt")
_PALABRAS_TOTAL: Final = ("total", "subtotal", "totales", "totalgeneral", "sumatotal", "granto")
_DELIMITADORES: Final = ";,\t|"

Origen = Literal["plantilla", "recordado", "similitud", "persona", "ninguno"]
SinCantidad = Literal["error", "omitir", "cero"]
"""Qué pasa con una venta sin Cantidad. En la carga a mano la persona elige `omitir` (lo que se propone) o `cero`."""
MAX_EJEMPLOS_FILAS: Final = 5


class ArchivoInvalido(ValueError):  # noqa: N818 -- el nombre dice lo que pasó
    """El archivo no se puede leer. `codigo` es el de 02 §3.6.1; el mensaje lo ve la persona."""

    def __init__(self, codigo: str, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo


@dataclass
class Hoja:
    nombre: str
    filas: list[tuple[Any, ...]]
    rangos_combinados: int = 0
    combinadas_sin_rellenar: bool = False


@dataclass(frozen=True)
class Columna:
    posicion: int
    encabezado: str
    campo: str | None
    origen: Origen
    similitud: float | None = None
    propuesto: str | None = None
    """El campo que se propone por similitud cuando no se asignó solo (la persona lo confirma)."""


@dataclass
class Limpieza:
    """Lo que se limpió, para el resumen "qué limpiamos" antes de confirmar (02 RF-DAT-055: nunca en silencio)."""

    fila_encabezado: int = 0
    filas_antes_del_encabezado: int = 0
    filas_vacias: int = 0
    filas_totales: list[int] = field(default_factory=list)
    rangos_combinados: int = 0
    combinadas_sin_rellenar: bool = False
    numeros_con_formato: int = 0
    fechas_en_texto: int = 0
    codigos_con_ceros: int = 0
    codigos_como_numero: int = 0
    espacios_recortados: int = 0
    meses_repartidos: int = 0
    filas_fusionadas: int = 0
    codificacion: str | None = None
    delimitador: str | None = None
    textos_reparados: int = 0
    """Celdas con letras mal guardadas («DAÃ‘ADOS») que se corrigieron (`reparar_texto`)."""
    ejemplos_reparados: list[str] = field(default_factory=list)
    claves_mal_guardadas: int = 0
    """Celdas de códigos (producto, proveedor) que parecen tener letras mal guardadas y que NO se tocaron: una empresa que ya
    guardó «CAÃ‘O-1» dejaría de reconocerlo si el archivo de hoy trajera «CAÑO-1»."""
    ejemplos_claves: list[str] = field(default_factory=list)
    filas_sin_cantidad: int = 0
    """Ventas: filas sin Cantidad que se omitieron o se dejaron en cero, según `sin_cantidad`."""
    ejemplos_sin_cantidad: list[int] = field(default_factory=list)
    sin_cantidad: str | None = None


@dataclass(frozen=True)
class Duplicado:
    """Códigos que parecen el mismo: misma clave sin mayúsculas, espacios, guiones ni ceros a la izquierda (RF-DAT-053)."""

    clave: str
    variantes: tuple[str, ...]
    filas: tuple[int, ...]
    propuesto: str
    """El que se propone conservar: el que ya existe en Abasto o, si no, el más repetido; entre iguales, el primero del archivo
    (y si todos son números, el más largo: conserva los ceros a la izquierda)."""
    existente: bool = False


@dataclass(frozen=True)
class Fusion:
    """Lo que la persona confirmó fusionar: cada variante pasa a ser `destino`."""

    variantes: tuple[str, ...]
    destino: str


@dataclass
class Analisis:
    tipo: TipoPlanilla
    hojas: list[dict[str, Any]]
    hoja: str
    fila_encabezado: int
    columnas: list[Columna]
    faltantes: list[str]
    granularidad: str | None
    lectura: Lectura
    limpieza: Limpieza
    duplicados: list[Duplicado]
    vista_previa: list[dict[str, Any]]

    def resumen(self) -> list[str]:
        return resumen_limpieza(self.limpieza, self.lectura.columnas_ignoradas)

    def a_json(self) -> dict[str, Any]:
        """Lo que guarda `carga_previa.analisis` y devuelve la API: sin las filas completas."""
        return {
            "tipo": self.tipo,
            "hojas": self.hojas,
            "hoja": self.hoja,
            "fila_encabezado": self.fila_encabezado,
            "columnas": [asdict(c) for c in self.columnas],
            "campos": [
                {"nombre": c.nombre, "encabezado": c.encabezado, "obligatorio": c.obligatorio, "ayuda": c.ayuda}
                for c in CAMPOS[self.tipo]
            ],
            "faltantes": self.faltantes,
            "granularidad": self.granularidad,
            "filas_leidas": len(self.lectura.filas),
            "total_errores": len(self.lectura.errores),
            "errores": [asdict(e) for e in self.lectura.errores[:MAX_ERRORES_ANALISIS]],
            "grupos_errores": agrupar_errores(self.lectura.errores),
            "sin_cantidad": (
                {"filas": self.limpieza.filas_sin_cantidad, "eleccion": self.limpieza.sin_cantidad}
                if self.tipo == "ventas" and self.limpieza.filas_sin_cantidad
                else None
            ),
            "columnas_ignoradas": self.lectura.columnas_ignoradas,
            "limpieza": asdict(self.limpieza),
            "resumen": self.resumen(),
            "duplicados": [asdict(d) for d in self.duplicados],
            "vista_previa": self.vista_previa,
        }


# --- Apertura ----------------------------------------------------------------------------------------------------------------


def extension(nombre: str) -> str:
    punto = nombre.rfind(".")
    return nombre[punto:].lower() if punto >= 0 else ""


def _se_decodifica(contenido: bytes, codificacion: str) -> bool:
    """Si todo el contenido se decodifica, mirándolo por trozos y sin guardar el texto (revisión 12-12-2026 #15)."""
    decodificador = codecs.getincrementaldecoder(codificacion)()
    try:
        for inicio in range(0, len(contenido), 1 << 20):
            decodificador.decode(contenido[inicio : inicio + (1 << 20)])
        decodificador.decode(b"", final=True)
    except UnicodeDecodeError:
        return False
    return True


def _codificacion(contenido: bytes) -> tuple[str, str, int]:
    """La codificación de Python, el nombre que ve la persona y los bytes del BOM que se saltan."""
    if contenido.startswith(b"\xef\xbb\xbf"):
        return "utf-8", "UTF-8 con BOM", 3
    if _se_decodifica(contenido, "utf-8"):
        return "utf-8", "UTF-8", 0
    if _se_decodifica(contenido, "cp1252"):
        return "cp1252", "Latin-1 (Windows)", 0
    return "latin-1", "Latin-1", 0


def _texto_por_partes(contenido: bytes, codificacion: str, desde: int) -> io.TextIOWrapper:
    """El texto del CSV leído de a poco (sin una copia decodificada entera ni `StringIO`, que guarda 4 bytes por carácter)."""
    return io.TextIOWrapper(io.BytesIO(memoryview(contenido)[desde:]), encoding=codificacion, errors="replace", newline="")


_MARCAS_MAL_GUARDADO: Final = ("Ã", "Â", "â€")
"""Lo que deja un texto UTF-8 leído como Windows-1252: «Ñ» se ve «Ã‘», «°» se ve «Â°» y «“» se ve «â€œ»."""
_LETRAS_DEL_ESPANOL: Final = frozenset("áéíóúÁÉÍÓÚñÑüÜ¿¡°ºª€“”‘’–—…")
MAX_EJEMPLOS_REPARADOS: Final = 3
_CAMPOS_DESCRIPTIVOS: Final = frozenset({"descripcion", "nombre", "unidad", "unidad_compra", "contacto", "region", "comuna"})
"""Los textos libres donde se corrigen las letras mal guardadas. Las claves (códigos, sucursal) no se tocan: con ellas se
reconoce lo que la empresa ya tiene."""
_CAMPOS_CLAVE_CON_AVISO: Final = frozenset({"codigo_producto", "codigo", "proveedor"})
"""Claves que, si parecen mal guardadas, se dejan como vienen y se avisa. La sucursal se resuelve al guardar (`servicio`)."""


def _byte_windows(caracter: str) -> int:
    """El byte que Windows-1252 le dio a `caracter`; los 5 bytes que esa tabla no usa quedaron como su código (Latin-1)."""
    try:
        crudo = caracter.encode("cp1252")
    except UnicodeEncodeError:
        if ord(caracter) < 256:
            return ord(caracter)
        raise
    return crudo[0]


def reparar_texto(texto: str) -> str | None:
    """El texto corregido si se ve como UTF-8 leído como Windows-1252 («BODEGA DAÃ‘ADOS» → «BODEGA DAÑADOS»), o `None`.

    Solo se corrige si la vuelta es exacta (los bytes de Windows-1252 son un UTF-8 válido) y el resultado trae alguna letra
    del español: un texto que de verdad dice «Ã» queda como está.
    """
    if not any(marca in texto for marca in _MARCAS_MAL_GUARDADO):
        return None
    try:
        reparado = bytes(_byte_windows(c) for c in texto).decode("utf-8")
    except UnicodeError:
        return None
    if reparado == texto or not any(c in _LETRAS_DEL_ESPANOL for c in reparado):
        return None
    return reparado


def _lineas_acotadas(texto: io.TextIOWrapper, tipo: str | None = None) -> Iterable[str]:
    """Las líneas del CSV, ninguna de más de `MAX_LINEA_CSV` caracteres (se lee la línea con ese tope, sin cargarla entera)."""
    while True:
        linea = texto.readline(MAX_LINEA_CSV + 1)
        if not linea:
            return
        if len(linea) > MAX_LINEA_CSV and not linea.endswith(("\n", "\r")):
            raise ArchivoInvalido(
                "ARCHIVO_DEMASIADO_GRANDE",
                "Este archivo tiene una línea demasiado larga para revisarla. Revisa que cada fila del CSV vaya en su propia "
                "línea, o guárdalo como Excel.",
            )
        yield linea


def _delimitador(texto: str | Iterable[str]) -> str:
    """El separador que más se repite igual en las primeras líneas con datos; empate: punto y coma (lo habitual en Chile)."""
    primeras = texto.splitlines()[:40] if isinstance(texto, str) else list(itertools.islice(texto, 40))
    lineas = [linea for linea in primeras if linea.strip()]
    mejor, puntos = ";", -1.0
    for candidato in _DELIMITADORES:
        cuentas = [len(next(csv.reader([linea], delimiter=candidato))) - 1 for linea in lineas]
        con = [c for c in cuentas if c > 0]
        if not con:
            continue
        moda, veces = Counter(con).most_common(1)[0]
        valor = veces + moda / 100
        if valor > puntos:
            mejor, puntos = candidato, valor
    return mejor


def _demasiados_datos(tipo: str | None, archivo: bool = False) -> ArchivoInvalido:
    mensaje = xls.mensaje_libro_grande(tipo, xls.CAUSA_DEMASIADOS_DATOS)
    return ArchivoInvalido("ARCHIVO_DEMASIADO_GRANDE", mensaje.replace("Este Excel", "Este archivo") if archivo else mensaje)


def exigir_celdas(celdas: int, tipo: str | None = None) -> None:
    """413 de la carga (`ARCHIVO_DEMASIADO_GRANDE`) si el archivo pide guardar más de `MAX_CELDAS_LIBRO` celdas."""
    if celdas > MAX_CELDAS_LIBRO:
        raise _demasiados_datos(tipo)


@dataclass
class Cuenta:
    """Lo que ya se guardó del libro, sumando las hojas: celdas (`MAX_CELDAS_LIBRO`), memoria (`MAX_PESO_LIBRO`) y filas
    recorridas (`MAX_FILAS_LEIDAS_LIBRO`)."""

    celdas: int = 0
    peso: int = 0
    filas: int = 0

    def exigir(self, tipo: str | None = None, archivo: bool = False) -> None:
        if self.celdas > MAX_CELDAS_LIBRO or self.peso > MAX_PESO_LIBRO:
            raise _demasiados_datos(tipo, archivo)


def _abrir_csv(contenido: bytes, nombre: str, tipo: str | None = None) -> tuple[list[Hoja], str, str]:
    if len(contenido) > CSV_MAX_BYTES:
        raise ArchivoInvalido("ARCHIVO_DEMASIADO_GRANDE", xls.mensaje_libro_grande(tipo).replace("Este Excel", "Este archivo"))
    python, codificacion, desde = _codificacion(contenido)
    if b"\x00" in contenido[desde : desde + 4096]:
        raise ArchivoInvalido(
            "TIPO_ARCHIVO_NO_PERMITIDO", "El archivo no parece un CSV de texto. Guárdalo como CSV o como Excel."
        )
    filas: list[tuple[str | None, ...]] = []
    lector = None
    cuenta = Cuenta()
    try:
        with _texto_por_partes(contenido, python, desde) as inicio:
            delimitador = _delimitador(_lineas_acotadas(inicio, tipo))
        with _texto_por_partes(contenido, python, desde) as texto:
            lector = csv.reader(_lineas_acotadas(texto, tipo), delimiter=delimitador)
            for fila in lector:
                fila = fila[:MAX_COLUMNAS_HOJA]  # como en Excel (revisión #11): las columnas que siguen no se leen
                guardada = tuple(c if c.strip() != "" else None for c in fila)
                cuenta.celdas += max(1, len(fila))
                cuenta.peso += xls.peso_fila(guardada)
                cuenta.exigir(tipo, archivo=True)
                filas.append(guardada)
    except csv.Error:
        # Una comilla sin cerrar vuelve el resto del archivo una sola celda gigante: se dice dónde empieza el problema.
        linea = 1 if lector is None else lector.line_num
        raise ArchivoInvalido(
            "TIPO_ARCHIVO_NO_PERMITIDO",
            f'No pudimos leer el CSV cerca de la línea {linea}: hay una comilla (") sin cerrar o una celda demasiado larga. '
            "Revisa esa línea o guarda el archivo como Excel.",
        ) from None
    return [Hoja(nombre.rsplit(".", 1)[0] or "CSV", filas)], codificacion, delimitador


_INICIO_DE_TEXTO = re.compile(rb"<(?:[A-Za-z_][\w.-]{0,15}:)?si[\s/>]")


def _tablas_de_textos(zip_: zipfile.ZipFile) -> set[str]:
    """Las partes que openpyxl puede leer como tabla de textos: las que `[Content_Types].xml` declara con ese tipo (así las
    busca openpyxl) y, por si acaso, las que se llaman `sharedStrings.xml`."""
    nombres = {i.filename for i in zip_.infolist() if i.filename.lower().endswith("sharedstrings.xml")}
    try:
        info = zip_.getinfo("[Content_Types].xml")
    except KeyError:
        return nombres
    if info.file_size > CONTENT_TYPES_MAX_BYTES:
        raise ArchivoInvalido("TIPO_ARCHIVO_NO_PERMITIDO", "El archivo no se pudo abrir como Excel. Súbelo como .xlsx o .csv.")
    partes: list[str] = []

    def al_abrir(nombre: str, atributos: dict[str, str]) -> None:
        if nombre.rsplit(" ", 1)[-1] == "Override" and atributos.get("ContentType", "").strip() == _TIPO_TABLA_DE_TEXTOS:
            partes.append(atributos.get("PartName", ""))

    analizador = expat.ParserCreate(namespace_separator=" ")
    analizador.StartElementHandler = al_abrir
    try:
        analizador.Parse(zip_.read(info), True)
    except expat.ExpatError:
        raise ArchivoInvalido(
            "TIPO_ARCHIVO_NO_PERMITIDO", "El archivo no se pudo abrir como Excel. Súbelo como .xlsx o como .csv."
        ) from None
    return nombres | {parte.lstrip("/") for parte in partes}


def _peso_tabla_de_textos(zip_: zipfile.ZipFile, nombres: set[str]) -> int:
    """Lo que ocupará en memoria la tabla de textos: sus letras más `PESO_TEXTO_TABLA` por texto (`<si>`), contados por trozos
    sin cargarla. 4 millones de textos de 2 letras son 70 MB de XML y unos 250 MB en memoria."""
    peso = 0
    for nombre in nombres:
        try:
            info = zip_.getinfo(nombre)
        except KeyError:
            continue
        peso += info.file_size
        with zip_.open(info) as xml:
            cola = b""
            while trozo := xml.read(_TROZO_XML):
                datos = cola + trozo
                peso += PESO_TEXTO_TABLA * sum(1 for m in _INICIO_DE_TEXTO.finditer(datos) if m.end() > len(cola))
                cola = datos[-24:]
    return peso


def _revisar_zip(contenido: bytes, tipo: str | None = None) -> int:
    """Macros, vínculos externos y bombas de zip se rechazan antes de abrir (RF-DAT-032.CA1). Devuelve lo que ocupará en memoria
    la tabla de textos (`_peso_tabla_de_textos`), que suma al tope del libro."""
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as zip_:
            nombres = zip_.namelist()
            descomprimido = sum(i.file_size for i in zip_.infolist())
            grande = descomprimido > DESCOMPRIMIDO_MAX_BYTES or descomprimido > RAZON_COMPRESION_MAX * max(1, len(contenido))
            if grande:
                raise ArchivoInvalido("ARCHIVO_DEMASIADO_GRANDE", xls.mensaje_libro_grande(tipo))
            tablas = _tablas_de_textos(zip_)
            textos = sum(i.file_size for i in zip_.infolist() if i.filename in tablas)
            if textos > SHARED_STRINGS_MAX_BYTES:
                raise ArchivoInvalido("ARCHIVO_DEMASIADO_GRANDE", xls.mensaje_libro_grande(tipo))
            peso_textos = _peso_tabla_de_textos(zip_, tablas)
    except zipfile.BadZipFile, zipfile.LargeZipFile, NotImplementedError, OSError, EOFError:
        raise ArchivoInvalido(
            "TIPO_ARCHIVO_NO_PERMITIDO", "El archivo no se pudo abrir como Excel. Súbelo como .xlsx o como .csv."
        ) from None
    if peso_textos > MAX_PESO_LIBRO:
        raise _demasiados_datos(tipo)
    if any(n == "xl/vbaProject.bin" or n.startswith(("xl/macrosheets/", "xl/dialogsheets/")) for n in nombres):
        raise ArchivoInvalido("ARCHIVO_CON_MACROS", "El libro trae macros. Guárdalo como .xlsx sin macros y súbelo de nuevo.")
    if any(n.startswith(("xl/externalLinks/", "xl/queryTables/")) or n == "xl/connections.xml" for n in nombres):
        raise ArchivoInvalido(
            "ARCHIVO_CON_VINCULOS",
            "El libro tiene vínculos a otros archivos o conexiones de datos. Copia y pega como valores y súbelo de nuevo.",
        )
    return peso_textos


def revisar_hoja_xml(contenido: bytes, ruta: str, tipo: str | None = None) -> None:
    """Recorre el XML de la hoja por trozos, antes de que openpyxl la lea, y la rechaza si una fila trae más de
    `MAX_ELEMENTOS_FILA` elementos o la hoja más de `MAX_ELEMENTOS_FUERA_DE_FILAS` fuera de las filas (tercera vuelta).

    openpyxl junta todos los `<c>` de una fila antes de procesarla y sube la columna sin límite cuando `<c>` no trae `r`: 2,5
    millones de `<c/>` en una fila (10 MB de XML en un archivo de 110 KB) eran unos 800 MB."""
    en_fila = 0  # profundidad dentro de una <row>
    dentro = 0
    fuera = 0

    def al_abrir(nombre: str, _atributos: object) -> None:
        nonlocal en_fila, dentro, fuera
        if en_fila:
            en_fila += 1
            dentro += 1
            if dentro > MAX_ELEMENTOS_FILA:
                raise _demasiados_datos(tipo)
        elif nombre.rsplit(" ", 1)[-1] == "row":
            en_fila, dentro = 1, 0
        else:
            fuera += 1
            if fuera > MAX_ELEMENTOS_FUERA_DE_FILAS:
                raise _demasiados_datos(tipo)

    def al_cerrar(_nombre: str) -> None:
        nonlocal en_fila
        if en_fila:
            en_fila -= 1

    analizador = expat.ParserCreate(namespace_separator=" ")
    analizador.StartElementHandler = al_abrir
    analizador.EndElementHandler = al_cerrar
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as zip_, zip_.open(ruta.lstrip("/")) as xml:
            while trozo := xml.read(_TROZO_XML):
                analizador.Parse(trozo, False)
            analizador.Parse(b"", True)
    except KeyError, zipfile.BadZipFile, OSError, expat.ExpatError:
        return  # openpyxl dirá que no se puede abrir


def filas_acotadas(hoja: Any, tipo: str | None = None, cuenta: Cuenta | None = None) -> list[tuple[Any, ...]]:
    """Las filas de la hoja, hasta `MAX_FILAS_HOJA` y `MAX_COLUMNAS_HOJA`: la iteración se corta, no se lee todo para cortar.

    En solo lectura se olvida la dimensión declarada (puede venir mal) y cada fila llega hasta su última celda con dato, cortada
    en `MAX_COLUMNAS_HOJA`, sin rellenar hasta el ancho de la hoja: una nota suelta en la columna CV no multiplica la cuenta
    (revisión 12-12-2026 #14). Las filas vacías del final no se guardan y las del medio comparten una sola tupla. Las celdas
    guardadas, sumadas en `cuenta` con las de las hojas anteriores, no pasan `MAX_CELDAS_LIBRO` (#4) ni lo que ocupan
    `MAX_PESO_LIBRO`: cada fila vacía del medio suma su lugar en la lista (tercera vuelta)."""
    cuenta = cuenta if cuenta is not None else Cuenta()
    if hasattr(hoja, "reset_dimensions"):
        hoja.reset_dimensions()
        iterador = hoja.iter_rows(values_only=True)
    else:
        iterador = hoja.iter_rows(values_only=True, max_col=min(MAX_COLUMNAS_HOJA, hoja.max_column or MAX_COLUMNAS_HOJA))
    filas: list[tuple[Any, ...]] = []
    leidas = 0
    vacias_pendientes = 0
    for fila in iterador:
        if leidas >= MAX_FILAS_HOJA:
            raise ArchivoInvalido(
                "ARCHIVO_DEMASIADO_GRANDE",
                f"La hoja tiene más de {MAX_FILAS_HOJA:,} filas. ".replace(",", ".") + xls.como_dividir(tipo),
            )
        leidas += 1
        cuenta.filas += 1
        if cuenta.filas > MAX_FILAS_LEIDAS_LIBRO:
            raise _demasiados_datos(tipo)
        acotada = tuple(fila[:MAX_COLUMNAS_HOJA])
        fin = len(acotada)
        while fin and acotada[fin - 1] is None:
            fin -= 1
        if fin == 0:
            vacias_pendientes += 1  # solo se guarda si después viene una fila con datos
            continue
        if vacias_pendientes:
            cuenta.peso += xls.PESO_PUNTERO * vacias_pendientes
            cuenta.exigir(tipo)
            filas.extend([()] * vacias_pendientes)
            vacias_pendientes = 0
        guardada = acotada[:fin] if fin != len(acotada) else acotada
        cuenta.celdas += fin
        cuenta.peso += xls.peso_fila(guardada)
        cuenta.exigir(tipo)
        filas.append(guardada)
    return filas


_MERGE_CELL = re.compile(rb'<(?:\w+:)?mergeCell\b[^>]*\bref="([A-Z]{1,3})([0-9]{1,7})(?::([A-Z]{1,3})([0-9]{1,7}))?"')
_TROZO_XML: Final = 1024 * 1024
MAX_RANGOS_COMBINADOS: Final = xls.MAX_RANGOS_COMBINADOS


def _columna(letras: bytes) -> int:
    n = 0
    for b in letras:
        n = n * 26 + (b - 64)
    return n


def _combinadas_del_xml(contenido: bytes, ruta: str) -> list[tuple[int, int, int, int]]:
    """Los `<mergeCell ref>` de la hoja leídos por trozos del zip (sin cargar el XML entero): (fila, col, fila, col) desde 1.

    El zip ya pasó `_revisar_zip`, así que lo descomprimido está acotado. Un `ref` partido entre dos trozos se conserva
    porque cada trozo arrastra el final del anterior."""
    rangos: list[tuple[int, int, int, int]] = []
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as zip_, zip_.open(ruta.lstrip("/")) as xml:
            cola = b""
            while len(rangos) < MAX_RANGOS_COMBINADOS:
                trozo = xml.read(_TROZO_XML)
                if not trozo:
                    break
                datos = cola + trozo
                ultimo = 0
                for m in _MERGE_CELL.finditer(datos):
                    c1, f1, c2, f2 = m.groups()
                    rangos.append((int(f1), _columna(c1), int(f2 or f1), _columna(c2 or c1)))
                    ultimo = m.end()
                cola = datos[max(ultimo, len(datos) - 256) :]
    except KeyError, zipfile.BadZipFile, OSError:
        return []
    return rangos[:MAX_RANGOS_COMBINADOS]


def _abrir_xlsx(contenido: bytes, progreso: Callable[[int], None] | None, tipo: str | None = None) -> list[Hoja]:
    cuenta = Cuenta(peso=_revisar_zip(contenido, tipo))
    try:
        libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError, TypeError:
        raise ArchivoInvalido(
            "TIPO_ARCHIVO_NO_PERMITIDO", "El archivo no se pudo abrir como Excel. Súbelo como .xlsx o como .csv."
        ) from None
    hojas: list[Hoja] = []
    try:
        visibles = [h for h in libro.worksheets if getattr(h, "sheet_state", "visible") == "visible"] or libro.worksheets
        if len(visibles) > MAX_HOJAS_LIBRO:
            raise _demasiados_datos(tipo)
        for numero, hoja in enumerate(visibles):
            ruta = str(getattr(hoja, "_worksheet_path", ""))
            revisar_hoja_xml(contenido, ruta, tipo)
            try:
                filas = filas_acotadas(hoja, tipo, cuenta)
            except ArchivoInvalido:
                raise
            except ValueError:
                # openpyxl hace int() de cada número: uno de más de 4.300 dígitos lanza ValueError y daba un error 500
                # (cuarta vuelta, T61). Es un archivo que no se puede leer, no una falla de Abasto.
                raise ArchivoInvalido(
                    "TIPO_ARCHIVO_NO_PERMITIDO",
                    f"La hoja «{hoja.title}» trae un número que no se puede leer (más de 4.300 cifras). "
                    "Corrígelo y súbelo de nuevo.",
                ) from None
            rangos_hoja = _combinadas_del_xml(contenido, ruta)
            desde_cero = ((f0 - 1, c0 - 1, f1 - 1, c1 - 1) for f0, c0, f1, c1 in rangos_hoja)
            try:  # lo que escriben los rangos tiene tope (revisión #11); lo que alargan también suma a las celdas
                agregadas = xls.rellenar_combinados(filas, desde_cero, MAX_COLUMNAS_HOJA, MAX_CELDAS_LIBRO)
            except xls.XlsInvalido:
                raise _demasiados_datos(tipo) from None
            cuenta.celdas += agregadas
            cuenta.peso += xls.PESO_PUNTERO * agregadas
            cuenta.exigir(tipo)
            hojas.append(Hoja(hoja.title, filas, len(rangos_hoja)))
            if progreso is not None:
                progreso(int(40 * (numero + 1) / len(visibles)))
    finally:
        libro.close()
    return hojas


def _abrir_xls(contenido: bytes, progreso: Callable[[int], None] | None, tipo: str | None = None) -> list[Hoja]:
    if not contenido.startswith(xls.FIRMA):
        raise ArchivoInvalido(
            "TIPO_ARCHIVO_NO_PERMITIDO", "El archivo no se pudo abrir como Excel. Súbelo como .xlsx o como .csv."
        )
    try:
        leidas = xls.leer(
            contenido,
            max_bytes=DESCOMPRIMIDO_MAX_BYTES,
            max_filas=MAX_FILAS_HOJA,
            max_columnas=MAX_COLUMNAS_HOJA,
            max_celdas=MAX_CELDAS_LIBRO,
            max_peso=MAX_PESO_LIBRO,
            progreso=progreso,
        )
    except xls.XlsInvalido as error:
        mensaje = xls.mensaje_libro_grande(tipo, error.causa) if error.codigo == "ARCHIVO_DEMASIADO_GRANDE" else str(error)
        raise ArchivoInvalido(error.codigo, mensaje) from None
    return [Hoja(h.nombre, h.filas, h.rangos_combinados) for h in leidas]


def abrir(
    contenido: bytes, nombre: str, progreso: Callable[[int], None] | None = None, tipo: str | None = None
) -> tuple[list[Hoja], Limpieza]:
    """Las hojas del archivo y lo que se supo al abrirlo (codificación y separador del CSV). `tipo` es la planilla que se
    sube: solo cambia el consejo de un libro demasiado grande."""
    ext = extension(nombre)
    limpieza = Limpieza()
    if ext not in EXTENSIONES:
        raise ArchivoInvalido("TIPO_ARCHIVO_NO_PERMITIDO", "Sube un Excel (.xlsx o .xls) o un CSV (.csv o .txt).")
    if ext in (".csv", ".txt"):
        hojas, limpieza.codificacion, limpieza.delimitador = _abrir_csv(contenido, nombre, tipo)
    elif ext == ".xls" or contenido.startswith(xls.FIRMA):
        hojas = _abrir_xls(contenido, progreso, tipo)
    else:
        hojas = _abrir_xlsx(contenido, progreso, tipo)
    return hojas, limpieza


# --- Reconocimiento de columnas ----------------------------------------------------------------------------------------------


def _textos_de(campo: Campo) -> list[str]:
    return [normalizar(t) for t in (campo.encabezado, campo.nombre, *campo.alias) if normalizar(t)]


def _alias(tipo: TipoPlanilla) -> dict[str, Campo]:
    mapa: dict[str, Campo] = {}
    for campo in CAMPOS[tipo]:
        for texto in _textos_de(campo):
            mapa.setdefault(texto, campo)
    return mapa


def similitud(encabezado: str, campo: Campo) -> float:
    """0 a 1: lo mejor entre la razón de difflib y la inclusión de un alias de 4 o más letras en el encabezado."""
    texto = normalizar(encabezado[: LARGO_ENCABEZADO_COMPARADO * 2])[:LARGO_ENCABEZADO_COMPARADO]
    if not texto:
        return 0.0
    mejor = 0.0
    for alias in _textos_de(campo):
        razon = difflib.SequenceMatcher(None, texto, alias).ratio()
        if len(alias) >= 4 and (alias in texto or texto in alias):
            razon = max(razon, 0.8 if len(texto) >= 4 else 0.6)
        mejor = max(mejor, razon)
    return round(mejor, 3)


def _vacia(celda: Any) -> bool:
    return celda is None or (isinstance(celda, str) and celda.strip() == "")


def _comienzo(texto: str) -> str:
    """Lo que se mira de una celda al buscar encabezados: un encabezado es corto, y `reparar_texto` y `normalizar` recorren
    letra por letra (una celda de 100.000 letras con «Ã» tardaba 40 ms; tercera vuelta)."""
    return texto[: LARGO_ENCABEZADO_COMPARADO * 2]


def _puntaje_encabezado(
    fila: tuple[Any, ...], tipo: TipoPlanilla, recordado: dict[str, str], similitudes: list[int] | None = None
) -> float:
    """`similitudes` es el cupo de comparaciones con difflib que le queda al libro (`MAX_SIMILITUDES_ENCABEZADO`)."""
    alias = _alias(tipo)
    reconocidos: set[str] = set()
    parecidos = 0.0
    textos = 0
    for celda in fila:
        if _vacia(celda) or not isinstance(celda, str):
            continue
        textos += 1
        celda = _comienzo(celda)
        celda = reparar_texto(celda) or celda
        clave = normalizar(celda)
        if clave in recordado and recordado[clave]:
            reconocidos.add(recordado[clave])
        elif clave in alias:
            reconocidos.add(alias[clave].nombre)
        elif similitudes is not None and similitudes[0] <= 0:
            continue
        else:
            if similitudes is not None:
                similitudes[0] -= 1
            if max((similitud(celda, c) for c in CAMPOS[tipo]), default=0) >= SIMILITUD_MINIMA:
                parecidos += 0.5
    if textos < 2:
        return 0.0
    return len(reconocidos) + parecidos


def fila_de_encabezado(
    filas: list[tuple[Any, ...]], tipo: TipoPlanilla, recordado: dict[str, str], similitudes: list[int] | None = None
) -> int | None:
    """La fila (desde 0), entre las primeras 40, con más encabezados reconocidos o parecidos. `None` si ninguna sirve."""
    mejor, puntos = None, 0.9
    for indice, fila in enumerate(filas[:FILAS_DE_BUSQUEDA]):
        valor = _puntaje_encabezado(fila, tipo, recordado, similitudes)
        if valor > puntos:
            mejor, puntos = indice, valor
    return mejor


def proponer_columnas(
    encabezados: tuple[Any, ...],
    tipo: TipoPlanilla,
    recordado: dict[str, str],
    elegido: dict[int, str | None] | None = None,
) -> list[Columna]:
    """El campo de cada columna. Orden: lo que eligió la persona, lo recordado de la empresa, el alias; si nada, una propuesta.

    Un campo se asigna a una sola columna: la primera que lo reclama. Las propuestas por similitud no se asignan solas.
    """
    claves = {
        normalizar(reparar_texto(_comienzo(str(c).strip())) or _comienzo(str(c).strip())) for c in encabezados if not _vacia(c)
    }
    alias = alias_ajustados(tipo, _alias(tipo), claves)
    por_nombre = {c.nombre: c for c in CAMPOS[tipo]}
    elegido = elegido or {}
    usados: set[str] = {c for c in elegido.values() if c}
    salida: list[Columna] = []
    for posicion, celda in enumerate(encabezados):
        if _vacia(celda):
            continue
        texto = _comienzo(str(celda).strip())
        texto = reparar_texto(texto) or texto
        clave = normalizar(texto)
        if posicion in elegido:
            campo = elegido[posicion]
            salida.append(Columna(posicion, texto, campo if campo in por_nombre else None, "persona"))
            continue
        if clave in recordado:
            campo = recordado[clave] or None
            if campo is None or (campo in por_nombre and campo not in usados):
                if campo:
                    usados.add(campo)
                salida.append(Columna(posicion, texto, campo, "recordado"))
                continue
        if clave in alias and alias[clave].nombre not in usados:
            usados.add(alias[clave].nombre)
            salida.append(Columna(posicion, texto, alias[clave].nombre, "plantilla"))
            continue
        salida.append(Columna(posicion, texto, None, "ninguno"))
    # Propuestas por similitud para las que quedaron sin campo, con los campos que siguen libres.
    final: list[Columna] = []
    for columna in salida:
        if columna.campo is None and columna.origen == "ninguno":
            libres = [c for c in CAMPOS[tipo] if c.nombre not in usados]
            puntajes = sorted(((similitud(columna.encabezado, c), c.nombre) for c in libres), reverse=True)
            if puntajes and puntajes[0][0] >= SIMILITUD_MINIMA:
                columna = Columna(columna.posicion, columna.encabezado, None, "similitud", puntajes[0][0], puntajes[0][1])
        final.append(columna)
    return final


# --- Lectura de filas ---------------------------------------------------------------------------------------------------------


def _es_total(fila: tuple[Any, ...], posicion_codigo: int | None) -> bool:
    """Una fila de totales: alguna celda de texto empieza con "total" y la del código está vacía o es esa misma palabra."""
    for posicion, celda in enumerate(fila):
        # Solo el comienzo: basta para ver si empieza con «total», y la celda entera podía tardar segundos (cuarta vuelta).
        if isinstance(celda, str) and normalizar(_comienzo(celda)).startswith(_PALABRAS_TOTAL):
            codigo = fila[posicion_codigo] if posicion_codigo is not None and posicion_codigo < len(fila) else None
            return _vacia(codigo) or posicion == posicion_codigo
    return False


_LECTORES_NUMERICOS: Final = frozenset(
    ("_no_negativo", "_positivo", "_dias", "_monto", "_cantidad_no_negativa", "_cantidad_positiva")
)


def _contar_formato(campo: Campo, valor: Any, limpieza: Limpieza) -> None:
    nombre = campo.leer.__name__
    if isinstance(valor, str):
        if valor != valor.strip():
            limpieza.espacios_recortados += 1
        if "numero" in nombre or nombre in _LECTORES_NUMERICOS:
            if re.search(r"[.,$]", valor):
                limpieza.numeros_con_formato += 1
        elif nombre == "leer_fecha":
            limpieza.fechas_en_texto += 1
    if campo.nombre in ("codigo_producto", "codigo"):
        if isinstance(valor, str) and re.fullmatch(r"0+\d+", valor.strip()):
            limpieza.codigos_con_ceros += 1
        elif isinstance(valor, int | float) and not isinstance(valor, bool):
            limpieza.codigos_como_numero += 1


def _partes_del_mes(total: Decimal, dias: int) -> list[Decimal]:
    """`dias` cantidades de 4 decimales que suman exactamente el total, como lo guardaría la base.

    Las partes se redondean hacia cero y el último día lleva lo que falta: así ninguna cambia de signo (no se inventa una
    devolución) y la base no vuelve a redondear (especificación del 26-11-2026, 7.2).
    """
    total = total.quantize(_DECIMALES_DE_CANTIDAD, ROUND_HALF_UP)
    # `or`: un cero negativo se mostraría como «-0».
    parte = (total / dias).quantize(_DECIMALES_DE_CANTIDAD, ROUND_DOWN) or Decimal("0.0000")
    resto = total - parte * (dias - 1) or Decimal("0.0000")
    return [parte] * (dias - 1) + [resto]


ANOS_DE_HISTORIA: Final = 10
"""Una fecha de ventas o stock de hace más de esto es un año mal escrito, como `0026` (especificación del 26-11-2026, 7.3)."""
_CANTIDADES_DE_STOCK: Final = frozenset(("stock", "comprometido"))


def fecha_minima(hoy: date) -> date:
    """El mismo día de hace `ANOS_DE_HISTORIA` años (un 29 de febrero pasa al 28)."""
    dia = 28 if (hoy.month, hoy.day) == (2, 29) else hoy.day
    return hoy.replace(year=hoy.year - ANOS_DE_HISTORIA, day=dia)


def _en_rango(campo: Campo, valor: Any, minima: date | None) -> Any:
    """Ventas y stock: una fecha (o mes) de hace más de 10 años o una cantidad que no cabe en la base es error de su fila."""
    if minima is None:
        return valor
    if campo.nombre == "fecha" and valor < minima:
        raise ValorInvalido(f"no puede ser anterior al {minima:%d-%m-%Y}: son más de {ANOS_DE_HISTORIA} años")
    if campo.nombre == "periodo" and valor < date(minima.year, minima.month, 1):
        raise ValorInvalido(f"no puede ser anterior al {minima:%d-%m-%Y}: son más de {ANOS_DE_HISTORIA} años")
    # `copy_abs`: `abs` usa el contexto decimal y un exponente enorme lo desborda. La venta mensual se revisa al repartirla.
    if campo.nombre in _CANTIDADES_DE_STOCK and valor.copy_abs() > _CANTIDAD_MAXIMA:
        raise ValorInvalido("es un número demasiado grande")
    return valor


def ultimo_dia_de_venta(fila: dict[str, Any]) -> date:
    """La última fecha que cubre una fila de ventas: la suya, o el último día del mes si es una venta mensual."""
    fecha: date = fila["fecha"]
    if fila.get("granularidad") == "mes":
        return date(fecha.year, fecha.month, calendar.monthrange(fecha.year, fecha.month)[1])
    return fecha


def dias_de_venta(fila: dict[str, Any]) -> Iterable[tuple[date, Any]]:
    """Cada día que guarda una fila de ventas, con su cantidad. Una venta mensual se reparte en partes iguales en los días
    del mes (decisión de 02 §3.4.1 para el prototipo) recién aquí, al guardar y de a poco: antes se repartía al leer y un
    CSV de 1 MB (2.500 productos × 12 meses) eran 912.500 filas y +360 MB (cuarta vuelta, 12-12-2026)."""
    fecha: date = fila["fecha"]
    if fila.get("granularidad") != "mes":
        yield fecha, fila.get("cantidad")
        return
    dias = calendar.monthrange(fecha.year, fecha.month)[1]
    cantidad = fila.get("cantidad")
    partes: list[Any] = [None] * dias if cantidad is None else _partes_del_mes(Decimal(cantidad), dias)
    for dia, parte in enumerate(partes, start=1):
        yield date(fecha.year, fecha.month, dia), parte


def _repartir_meses(lectura: Lectura, limpieza: Limpieza, hoy: date) -> None:
    """Cada venta mensual queda como una fila con `granularidad = 'mes'` y la fecha del primer día del mes. Los días se
    arman recién al guardar (`dias_de_venta`), sin multiplicar las filas en memoria."""
    nuevas: list[tuple[int, dict[str, Any]]] = []
    inicio_mes_actual = date(hoy.year, hoy.month, 1)
    for numero, fila in lectura.filas:
        periodo = fila.get("periodo")
        if periodo is None or fila.get("fecha") is not None:
            nuevas.append((numero, fila))
            continue
        if periodo >= inicio_mes_actual:
            lectura.errores.append(ErrorFila(numero, "Mes", f"El mes {periodo:%Y-%m} no ha terminado; sube solo meses cerrados."))
            nuevas.append((numero, fila))  # sin fecha: no se guarda, pero se sabe de qué producto era
            continue
        cantidad = fila.get("cantidad")
        # `copy_abs`: `abs` usa el contexto decimal y un exponente enorme lo desborda.
        if cantidad is not None and Decimal(cantidad).copy_abs() > _CANTIDAD_MAXIMA:
            lectura.errores.append(ErrorFila(numero, "Cantidad", "Cantidad: es un número demasiado grande."))
            nuevas.append((numero, fila))  # sin fecha, como el mes sin terminar
            continue
        limpieza.meses_repartidos += 1
        nuevas.append((numero, {**fila, "fecha": date(periodo.year, periodo.month, 1), "granularidad": "mes"}))
    lectura.filas = nuevas


def leer_filas(
    tipo: TipoPlanilla,
    filas: list[tuple[Any, ...]],
    indice_encabezado: int,
    columnas: list[Columna],
    limpieza: Limpieza,
    hoy: date | None = None,
    *,
    con_totales: bool = True,
    sin_cantidad: SinCantidad = "error",
) -> Lectura:
    """Las filas bajo el encabezado, leídas con el campo de cada columna. Vacías y totales se omiten y se cuentan.

    `con_totales=False` es para filas que ya vienen estructuradas (conectores): ahí no hay filas de totales y un código que
    empieza con «total» es un producto. `sin_cantidad` dice qué pasa con una venta sin Cantidad: es error de su fila, se omite
    o queda en cero (lo elige la persona al revisar; cuántas fueron queda en `limpieza`). Los textos descriptivos mal guardados
    se corrigen; los códigos no (se avisa), para no separar lo que la empresa ya guardó.
    """
    lectura = Lectura()
    if tipo == "ventas" and sin_cantidad != "error":
        limpieza.sin_cantidad = sin_cantidad
    minima = fecha_minima(hoy or date.today()) if tipo in ("ventas", "stock") else None
    por_nombre = {c.nombre: c for c in CAMPOS[tipo]}
    asignadas = {c.posicion: por_nombre[c.campo] for c in columnas if c.campo in por_nombre}
    lectura.columnas_ignoradas = [c.encabezado for c in columnas if c.campo not in por_nombre]
    codigo_pos = next((p for p, c in asignadas.items() if c.nombre in ("codigo_producto", "codigo")), None)
    encabezado_codigo = next((c.encabezado for c in columnas if c.campo == "codigo"), None)
    hay_columna_rut = any(c.nombre == "rut" for c in asignadas.values())
    encabezados = {c.posicion: c.encabezado for c in columnas}
    ruts_ignorados: list[int] = []
    limpieza.fila_encabezado = indice_encabezado + 1
    limpieza.filas_antes_del_encabezado = indice_encabezado
    for numero, fila in enumerate(filas[indice_encabezado + 1 :], start=indice_encabezado + 2):
        if all(_vacia(c) for c in fila):
            limpieza.filas_vacias += 1
            continue
        if con_totales and _es_total(fila, codigo_pos):
            limpieza.filas_totales.append(numero)
            continue
        limpia: dict[str, Any] = {}
        errores: list[ErrorFila] = []
        falta_cantidad = False
        for posicion, campo in asignadas.items():
            valor = fila[posicion] if posicion < len(fila) else None
            if _vacia(valor):
                if tipo == "ventas" and campo.nombre == "cantidad" and sin_cantidad != "error":
                    falta_cantidad = True
                elif campo.obligatorio:
                    errores.append(ErrorFila(numero, campo.encabezado, f"Falta {campo.encabezado}."))
                limpia[campo.nombre] = None
                continue
            if isinstance(valor, str) and campo.nombre in _CAMPOS_DESCRIPTIVOS and (reparado := reparar_texto(valor)) is not None:
                limpieza.textos_reparados += 1
                if len(limpieza.ejemplos_reparados) < MAX_EJEMPLOS_REPARADOS:
                    limpieza.ejemplos_reparados.append(f"«{valor.strip()}» → «{reparado.strip()}»")
                valor = reparado
            elif isinstance(valor, str) and campo.nombre in _CAMPOS_CLAVE_CON_AVISO and reparar_texto(valor) is not None:
                limpieza.claves_mal_guardadas += 1
                if len(limpieza.ejemplos_claves) < MAX_EJEMPLOS_REPARADOS and valor.strip() not in limpieza.ejemplos_claves:
                    limpieza.ejemplos_claves.append(valor.strip())
            _contar_formato(campo, valor, limpieza)
            try:
                limpia[campo.nombre] = _en_rango(campo, campo.leer(valor), minima)
            except ValorInvalido as error:
                if campo.nombre == "rut" and rut_es_opcional_en_la_columna(encabezados.get(posicion)):
                    ruts_ignorados.append(numero)  # un RUT opcional mal escrito no bloquea la planilla
                    limpia[campo.nombre] = None
                    continue
                errores.append(ErrorFila(numero, campo.encabezado, f"{campo.encabezado}: {error}."))
        if falta_cantidad:
            limpieza.filas_sin_cantidad += 1
            if len(limpieza.ejemplos_sin_cantidad) < MAX_EJEMPLOS_FILAS:
                limpieza.ejemplos_sin_cantidad.append(numero)
            if sin_cantidad == "omitir":
                continue  # la fila no se usa: sus otros problemas no importan
            limpia["cantidad"] = Decimal(0)
        cantidad = limpia.get("cantidad")
        diaria = limpia.get("fecha") is not None or limpia.get("periodo") is None
        if tipo == "ventas" and diaria and cantidad is not None and cantidad.copy_abs() > _CANTIDAD_MAXIMA:
            errores.append(ErrorFila(numero, "Cantidad", "Cantidad: es un número demasiado grande."))
            limpia["cantidad"] = None
        if tipo == "ventas" and limpia.get("fecha") is None and limpia.get("periodo") is None:
            ya_explicado = any(e.columna in ("Fecha", "Mes") for e in errores)
            if not ya_explicado and any(c.nombre in ("fecha", "periodo") for c in asignadas.values()):
                errores.append(ErrorFila(numero, "Fecha", "Falta Fecha (o Mes)."))
        completar_rut(tipo, encabezado_codigo, hay_columna_rut, limpia)
        lectura.errores.extend(errores)
        lectura.filas.append((numero, limpia))
    if ruts_ignorados:
        lectura.avisos.append(aviso_de_ruts_ignorados(ruts_ignorados))
    if tipo == "ventas" and "periodo" in {c.nombre for c in asignadas.values()}:
        _repartir_meses(lectura, limpieza, hoy or date.today())
    if not lectura.filas and not lectura.errores:
        mensaje = (
            "Ninguna fila trae Cantidad, así que no hay ventas que guardar. Revisa la columna Cantidad o elige dejarlas en cero."
            if limpieza.filas_sin_cantidad
            else "La planilla no trae filas con datos."
        )
        lectura.errores.append(ErrorFila(0, "", mensaje))
    return lectura


# --- Duplicados casi iguales ---------------------------------------------------------------------------------------------------


def clave_de_codigo(codigo: str) -> str:
    """Sin mayúsculas, espacios, guiones ni ceros a la izquierda: `00A-12 ` y `a12` dan la misma clave."""
    return normalizar(codigo).lstrip("0") or "0"


def campo_codigo(tipo: TipoPlanilla) -> str:
    return "codigo" if tipo == "proveedores" else "codigo_producto"


def detectar_duplicados(tipo: TipoPlanilla, lectura: Lectura, existentes: Iterable[str] = ()) -> list[Duplicado]:
    """Grupos de códigos distintos con la misma clave, en el archivo o contra lo que ya está en Abasto. No fusiona nada."""
    campo = campo_codigo(tipo)
    por_clave: dict[str, Counter[str]] = {}
    filas_de: dict[str, list[int]] = {}
    for numero, fila in lectura.filas:
        valor = fila.get(campo)
        if not isinstance(valor, str) or not valor:
            continue
        clave = clave_de_codigo(valor)
        por_clave.setdefault(clave, Counter())[valor] += 1
        filas_de.setdefault(clave, [])
        if numero not in filas_de[clave]:
            filas_de[clave].append(numero)
    ya: dict[str, str] = {}
    for codigo in existentes:
        ya.setdefault(clave_de_codigo(codigo), codigo)
    salida: list[Duplicado] = []
    for clave, cuenta in sorted(por_clave.items()):
        variantes = set(cuenta)
        existente = ya.get(clave)
        if existente is not None and existente not in variantes:
            variantes.add(existente)
        if len(variantes) < 2:
            continue
        orden = list(cuenta)
        numericos = all(v.isdigit() for v in orden)
        propuesto = (
            existente
            if existente is not None
            else max(orden, key=lambda v: (cuenta[v], len(v) if numericos else 0, -orden.index(v)))
        )
        salida.append(Duplicado(clave, tuple(sorted(variantes)), tuple(filas_de[clave][:20]), propuesto, existente is not None))
    return salida


def aplicar_fusiones(tipo: TipoPlanilla, lectura: Lectura, fusiones: Iterable[Fusion], limpieza: Limpieza) -> None:
    """Cambia cada variante por su destino. En maestros (productos, proveedores) queda la primera fila de cada código."""
    campo = campo_codigo(tipo)
    reemplazo = {v: f.destino for f in fusiones for v in f.variantes if v != f.destino}
    if not reemplazo:
        return
    vistos: set[str] = set()
    nuevas: list[tuple[int, dict[str, Any]]] = []
    for numero, fila in lectura.filas:
        valor = fila.get(campo)
        fusionada = isinstance(valor, str) and valor in reemplazo
        if isinstance(valor, str) and fusionada:
            fila = {**fila, campo: reemplazo[valor]}
        codigo = fila.get(campo)
        if tipo in ("productos", "proveedores") and isinstance(codigo, str):
            if codigo in vistos and (fusionada or any(codigo == d for d in reemplazo.values())):
                limpieza.filas_fusionadas += 1
                continue
            vistos.add(codigo)
        elif fusionada:
            limpieza.filas_fusionadas += 1
        nuevas.append((numero, fila))
    lectura.filas = nuevas


# --- Problemas agrupados ------------------------------------------------------------------------------------------------------

_TIPOS_DE_ERROR: Final = (
    ("producto", re.compile(r"El producto (?P<v>.+) no existe\. ")),
    ("sucursal", re.compile(r"No encontramos la sucursal (?P<v>.+)\.")),
    ("proveedor", re.compile(r"El proveedor (?P<v>.+) no existe\. ")),
    ("repetido", re.compile(r"El código (?P<v>.+) ya viene en la fila \d+\.")),
    ("falta", re.compile(r"Falta (?P<v>.+)\.")),
)
MAX_EJEMPLOS_VALORES: Final = 5
MAX_GRUPOS_ERRORES: Final = 50
"""Tope de grupos de problemas que se guardan y se muestran; el resto se junta en «Otros problemas»."""
_MAX_GRUPOS_ACUMULADOS: Final = 200
"""Grupos que se conservan en memoria mientras se recorren los problemas. Al llegar al doble se queda con los más repetidos y
el resto pasa a «Otros problemas»."""
_LARGO_EJEMPLO: Final = 200
"""Lo más largo que se cita de un texto del archivo en un ejemplo."""
_TITULO_OTROS: Final = "Otros problemas"

_PASO_SUCURSALES: Final = (
    "Sucursales: revisa que estén creadas en Configuración › Sucursales, con el mismo nombre que usa tu sistema."
)
_PASO_PRODUCTOS: Final = "Productos: sube tu planilla de productos completa, con los mismos códigos que usa este archivo."
_PASO_PROVEEDORES: Final = (
    "Proveedores (si vas a usarlos): sube tu planilla de proveedores, con los mismos códigos que usa este archivo."
)
PASOS_DEL_ORDEN: Final = {"sucursal": _PASO_SUCURSALES, "producto": _PASO_PRODUCTOS, "proveedor": _PASO_PROVEEDORES}
"""Lo que se puede hacer antes de volver a subir un archivo, según lo que Abasto no conoce. Cada aviso trae solo los pasos de
lo que falló y nunca la planilla que se está subiendo. Las sucursales no son planilla: se crean en Configuración; los
proveedores son opcionales (la columna Proveedor de productos puede ir vacía) y ventas y stock no los usan."""
_UMBRAL_ORDEN: Final = 0.5
"""Desde esta parte de las filas con un producto, sucursal o proveedor desconocido, el problema es el orden, no el archivo."""


def _tipo_de_error(error: ErrorFila) -> tuple[str, str]:
    """(tipo, valor) de un problema, leído de su mensaje: así se agrupan miles de filas con el mismo problema."""
    for tipo, patron in _TIPOS_DE_ERROR:
        if (m := patron.fullmatch(error.mensaje) or patron.match(error.mensaje)) is not None:
            return tipo, m["v"]
    if error.columna == "Temporada":  # «No entiendo «…»»: un texto distinto por fila, un solo grupo por columna
        return "valor", error.mensaje
    if error.columna and error.mensaje.startswith(f"{error.columna}: "):
        return "valor", error.mensaje[len(error.columna) + 2 :].rstrip(".")
    return "otro", error.mensaje


def _corto(valor: str, largo: int = 40) -> str:
    return valor if len(valor) <= largo else valor[: largo - 1] + "…"


def _lista(valores: Sequence[str], largo: int = 40) -> str:
    """«A», «B» y «C»."""
    citados = [f"«{_corto(v, largo)}»" for v in valores]
    return citados[0] if len(citados) == 1 else ", ".join(citados[:-1]) + " y " + citados[-1]


def _filas_de_ejemplo(filas: Sequence[int]) -> str:
    numeros = [f"{n:,}".replace(",", ".") for n in filas]
    if len(numeros) == 1:
        return f"la fila {numeros[0]}"
    return "por ejemplo las filas " + ", ".join(numeros[:-1]) + " y " + numeros[-1]


def _texto_del_grupo(
    tipo: str, columna: str, cantidad: int, valores: list[str], distintos: int, filas: list[int]
) -> tuple[str, str]:
    filas_n = _plural(cantidad, "fila", "filas")
    if tipo == "producto":
        verbo = "está" if distintos == 1 else "están"
        return "Productos que no están en Abasto", (
            f"{filas_n} con {_plural(distintos, 'código', 'códigos')} que todavía no {verbo} en tus productos, por ejemplo "
            f"{_lista(valores)}. Súbelos en la planilla de productos o corrige el código en el archivo."
        )
    if tipo == "sucursal":
        verbo = "existe" if distintos == 1 else "existen"
        return "Sucursales que no están creadas", (
            f"{filas_n} de {_plural(distintos, 'sucursal', 'sucursales')} que no {verbo} en Abasto: {_lista(valores, 100)}. "
            "Créalas en Configuración › Sucursales con ese mismo nombre, o corrige el nombre en el archivo."
        )
    if tipo == "proveedor":
        verbo = "está" if distintos == 1 else "están"
        return "Proveedores que no están en Abasto", (
            f"{filas_n} con {_plural(distintos, 'proveedor', 'proveedores')} que todavía no {verbo} en Abasto, por ejemplo "
            f"{_lista(valores)}. Súbelos en la planilla de proveedores o deja vacía la columna Proveedor."
        )
    if tipo == "repetido":
        return "Códigos repetidos", (
            f"{filas_n} repiten un código que ya venía más arriba, por ejemplo {_lista(valores)}. Deja cada código una sola vez."
        )
    donde = f" ({_filas_de_ejemplo(filas)})" if filas else ""
    if tipo == "falta":
        return f"Falta {valores[0]}", f"{filas_n} sin {valores[0]}{donde}."
    if tipo == "valor":
        return f"{columna}: valores que no pudimos leer", f"{filas_n}{donde}. Por ejemplo: {valores[0]}."
    titulo = _corto(valores[0], _LARGO_EJEMPLO)
    return titulo, f"{filas_n}{donde}." if filas else ""


def _grupo_vacio(tipo: str, columna: str) -> dict[str, Any]:
    return {"tipo": tipo, "columna": columna, "cantidad": 0, "filas": [], "valores": {}}


def _terminar_grupo(grupo: dict[str, Any]) -> dict[str, Any]:
    valores = list(grupo["valores"])
    titulo, texto = _texto_del_grupo(
        grupo["tipo"], grupo["columna"], grupo["cantidad"], valores[:MAX_EJEMPLOS_VALORES], len(valores), grupo["filas"]
    )
    return {
        "tipo": grupo["tipo"],
        "columna": grupo["columna"],
        "cantidad": grupo["cantidad"],
        "filas": grupo["filas"],
        "titulo": titulo,
        "texto": texto,
        "distintos": len(valores),
    }


def _compactar(grupos: dict[tuple[str, str], dict[str, Any]], resto: dict[str, Any]) -> None:
    """Deja los `_MAX_GRUPOS_ACUMULADOS` grupos más repetidos y pasa los demás a `resto` (cuenta, filas y unos ejemplos)."""
    ordenados = sorted(grupos.items(), key=lambda par: -par[1]["cantidad"])
    for clave, grupo in ordenados[_MAX_GRUPOS_ACUMULADOS:]:
        del grupos[clave]
        resto["cantidad"] += grupo["cantidad"]
        resto["filas"].extend(grupo["filas"][: MAX_EJEMPLOS_FILAS - len(resto["filas"])])
        if len(resto["valores"]) < 3:
            resto["valores"][_terminar_grupo(grupo)["titulo"]] = None


def _grupo_de_otros(grupos: Sequence[dict[str, Any]], resto: dict[str, Any]) -> dict[str, Any]:
    """«Otros problemas»: lo que no cupo entre los grupos que se muestran, con su cuenta y unos pocos ejemplos."""
    cantidad = sum(g["cantidad"] for g in grupos) + resto["cantidad"]
    filas: list[int] = []
    for g in [*grupos, resto]:
        filas.extend(g["filas"][: MAX_EJEMPLOS_FILAS - len(filas)])
    ejemplos = [_corto(_terminar_grupo(g)["titulo"], 80) for g in grupos[:3]] or list(resto["valores"])[:3]
    donde = f" ({_filas_de_ejemplo(filas)})" if filas else ""
    texto = f"{_plural(cantidad, 'fila', 'filas')} con otros problemas que no se muestran por separado{donde}."
    if ejemplos:
        texto += " Por ejemplo: " + "; ".join(_corto(e, 80) for e in ejemplos) + "."
    return {
        "tipo": "otro",
        "columna": "",
        "cantidad": cantidad,
        "filas": filas,
        "titulo": _TITULO_OTROS,
        "texto": texto,
        "distintos": len(grupos) + (1 if resto["cantidad"] else 0),
    }


def agrupar_errores(errores: Sequence[ErrorFila]) -> list[dict[str, Any]]:
    """Los problemas agrupados por tipo, del más repetido al menos, con cuántas filas y unos ejemplos (no una línea por fila).

    Cada grupo trae `tipo` (producto, sucursal, proveedor, repetido, falta, valor u otro), `columna`, `titulo`, `texto` (lo
    que ve la persona, con los números a la chilena), `cantidad` de filas, `distintos` (códigos o nombres distintos) y hasta
    `MAX_EJEMPLOS_FILAS` `filas` de ejemplo. Nunca hay más de `MAX_GRUPOS_ERRORES` grupos: los que no caben se juntan en uno
    llamado «Otros problemas» (así un archivo con miles de textos distintos no llena la base ni la pantalla).
    """
    grupos: dict[tuple[str, str], dict[str, Any]] = {}
    resto = _grupo_vacio("otro", "")
    for error in errores:
        tipo, valor = _tipo_de_error(error)
        clave = (tipo, error.columna if tipo in ("falta", "valor") else valor if tipo == "otro" else "")
        grupo = grupos.get(clave)
        if grupo is None:
            if len(grupos) >= 2 * _MAX_GRUPOS_ACUMULADOS:
                _compactar(grupos, resto)
            grupo = grupos[clave] = _grupo_vacio(tipo, error.columna)
        grupo["cantidad"] += 1
        if error.fila > 0 and len(grupo["filas"]) < MAX_EJEMPLOS_FILAS:
            grupo["filas"].append(error.fila)
        if tipo in ("producto", "sucursal", "proveedor", "repetido"):
            grupo["valores"][valor] = None  # un dict guarda el orden y no repite
        elif not grupo["valores"]:
            ejemplo = f"fila {error.fila}: {valor}" if tipo == "valor" and error.fila > 0 else valor
            grupo["valores"][_corto(ejemplo, _LARGO_EJEMPLO)] = None
    ordenados = sorted(grupos.values(), key=lambda g: -g["cantidad"])  # `sorted` es estable: entre iguales, el primero
    if len(ordenados) + (1 if resto["cantidad"] else 0) <= MAX_GRUPOS_ERRORES:
        salida = [_terminar_grupo(g) for g in ordenados]
        if resto["cantidad"]:
            salida.append(_grupo_de_otros([], resto))
        return salida
    salida = [_terminar_grupo(g) for g in ordenados[: MAX_GRUPOS_ERRORES - 1]]
    salida.append(_grupo_de_otros(ordenados[MAX_GRUPOS_ERRORES - 1 :], resto))
    return salida


def aviso_de_orden(
    tipo: TipoPlanilla, errores: Sequence[ErrorFila], filas_leidas: int, *, productos: int, proveedores: int
) -> dict[str, Any] | None:
    """Un solo aviso con lo que falta dejar listo en Abasto cuando el problema no es el archivo sino lo que no conoce.

    Vale si la empresa aún no tiene productos (ventas y stock) o proveedores (productos) y el archivo los nombra, o si la
    mitad o más de las filas nombran un producto, sucursal o proveedor que Abasto no conoce. Solo trae los pasos de lo que
    falló (una sucursal que no existe no habla de productos, ni al revés) y nunca la planilla que se sube. `None` si no aplica.
    """
    buscados: tuple[str, ...]
    if tipo in ("ventas", "stock"):
        buscados, vacia = ("producto", "sucursal"), {"producto": productos == 0}
    elif tipo == "productos":
        buscados, vacia = ("proveedor",), {"proveedor": proveedores == 0}
    else:
        return None
    por_tipo: dict[str, set[int]] = {k: set() for k in buscados}
    for e in errores:
        if e.fila > 0 and (k := _tipo_de_error(e)[0]) in por_tipo:
            por_tipo[k].add(e.fila)
    fallan = [
        k for k in buscados if por_tipo[k] and (vacia.get(k, False) or len(por_tipo[k]) >= _UMBRAL_ORDEN * max(1, filas_leidas))
    ]
    if not fallan:
        return None
    filas = set().union(*(por_tipo[k] for k in fallan))
    sin_nada = [k for k in fallan if vacia.get(k, False)]
    pasos = [PASOS_DEL_ORDEN[k] for k in ("sucursal", "producto", "proveedor") if k in fallan]
    if fallan == ["proveedor"]:
        if sin_nada:
            titulo = "Todavía no tienes proveedores en Abasto"
            texto = (
                "No puedo reconocer el proveedor de estos productos. No es un problema del archivo. Si vas a usar proveedores, "
                "súbelos y después vuelve a subir este mismo archivo; si no, deja vacía la columna Proveedor y complétala más "
                "adelante."
            )
        else:
            titulo = "Casi todos los proveedores de este archivo no están en Abasto"
            texto = "Revisa esto y vuelve a subir este mismo archivo (o deja vacía la columna Proveedor):"
    elif fallan == ["sucursal"]:
        titulo = "Casi todas las filas son de sucursales que Abasto no conoce"
        texto = "No es un problema de los datos del archivo. Revisa esto y vuelve a subir este mismo archivo:"
    elif fallan == ["producto"]:
        if sin_nada:
            titulo = "Primero sube tus productos"
            texto = (
                "Todavía no tienes productos en Abasto, así que no puedo reconocer ningún código de este archivo. No es un "
                "problema del archivo: súbelos y después vuelve a subir este mismo archivo:"
            )
        else:
            titulo = "Casi todos los productos de este archivo no están en Abasto"
            texto = "Revisa esto y vuelve a subir este mismo archivo:"
    else:
        titulo = (
            "Primero sube tus productos y crea tus sucursales"
            if sin_nada
            else ("Casi todas las filas son de productos o sucursales que Abasto no conoce")
        )
        texto = "No es un problema de los datos del archivo. Deja esto listo y vuelve a subir este mismo archivo:"
    return {"titulo": titulo, "texto": texto, "pasos": pasos, "filas": len(filas)}


# --- Todo junto ---------------------------------------------------------------------------------------------------------------


def _granularidad(tipo: TipoPlanilla, columnas: list[Columna]) -> str | None:
    if tipo != "ventas":
        return None
    asignados = {c.campo for c in columnas}
    if "periodo" in asignados:
        return "mes"
    if "numero_documento" in asignados:
        return "documento"
    return "dia"


def _texto_vista(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, datetime | date):
        return valor.strftime("%d-%m-%Y")
    if isinstance(valor, Decimal):
        # Con un exponente enorme se muestra en notación científica: `normalize` se desborda y escribirlo entero llena la memoria.
        return str(valor) if abs(valor.adjusted()) > 30 else format(valor.normalize(), "f")
    return str(valor)


def analizar(
    tipo: TipoPlanilla,
    contenido: bytes,
    nombre: str,
    *,
    hoja: str | None = None,
    fila_encabezado: int | None = None,
    elegido: dict[int, str | None] | None = None,
    recordado: dict[str, str] | None = None,
    fusiones: Iterable[Fusion] = (),
    existentes: Iterable[str] = (),
    hoy: date | None = None,
    progreso: Callable[[int], None] | None = None,
    sin_cantidad: SinCantidad = "error",
) -> Analisis:
    """Abre, elige hoja y encabezado, reconoce columnas, lee y limpia. `fila_encabezado` es la de Excel (desde 1).

    Lanza `ArchivoInvalido` si el archivo no se puede leer o la hoja pedida no existe.
    """
    recordado = recordado or {}
    hojas, limpieza = abrir(contenido, nombre, progreso, tipo)
    similitudes = [MAX_SIMILITUDES_ENCABEZADO]
    candidatas = [(h, fila_de_encabezado(h.filas, tipo, recordado, similitudes)) for h in hojas]
    if hoja is not None:
        elegidas = [(h, i) for h, i in candidatas if h.nombre == hoja]
        if not elegidas:
            raise ArchivoInvalido("HOJA_NO_ENCONTRADA", f"El archivo no tiene la hoja «{hoja}».")
        actual, indice = elegidas[0]
    else:
        con_puntaje = [
            (_puntaje_encabezado(h.filas[i], tipo, recordado, [MAX_SIMILITUDES_ENCABEZADO]) if i is not None else 0.0, -n, h, i)
            for n, (h, i) in enumerate(candidatas)
        ]
        _, _, actual, indice = max(con_puntaje, key=lambda t: (t[0], t[1]))
    if len(actual.filas) > MAX_FILAS_ANALISIS:
        raise ArchivoInvalido(
            "ARCHIVO_DEMASIADO_GRANDE",
            xls.mensaje_libro_grande(
                tipo, f"la hoja «{actual.nombre[:60]}» tiene más de {MAX_FILAS_ANALISIS:,} filas".replace(",", ".")
            ),
        )
    if fila_encabezado is not None:
        indice = max(0, min(fila_encabezado - 1, len(actual.filas) - 1)) if actual.filas else None
    limpieza.rangos_combinados = actual.rangos_combinados
    limpieza.combinadas_sin_rellenar = actual.combinadas_sin_rellenar
    resumen_hojas = [{"nombre": h.nombre, "filas": len(h.filas), "reconoce": i is not None} for h, i in candidatas]
    if indice is None:
        lectura = Lectura()
        esperados = ", ".join(c.encabezado for c in CAMPOS[tipo] if c.obligatorio)
        lectura.errores.append(
            ErrorFila(0, "", f"No encontramos los encabezados en «{actual.nombre}». Esta planilla necesita: {esperados}.")
        )
        return Analisis(tipo, resumen_hojas, actual.nombre, 0, [], [], None, lectura, limpieza, [], [])
    columnas = proponer_columnas(actual.filas[indice], tipo, recordado, elegido)
    faltantes = campos_faltantes(tipo, {c.campo for c in columnas if c.campo})
    if progreso is not None:
        progreso(50)
    if faltantes:
        lectura = Lectura(columnas_ignoradas=[c.encabezado for c in columnas if c.campo is None])
        lectura.errores.append(ErrorFila(indice + 1, "", f"Falta asignar: {', '.join(faltantes)}."))
        duplicados: list[Duplicado] = []
    else:
        lectura = leer_filas(tipo, actual.filas, indice, columnas, limpieza, hoy, sin_cantidad=sin_cantidad)
        duplicados = detectar_duplicados(tipo, lectura, existentes)
        aplicar_fusiones(tipo, lectura, fusiones, limpieza)
    if progreso is not None:
        progreso(80)
    vista = []
    ultimo = None
    for numero, fila in lectura.filas:
        if numero == ultimo:  # un mes repartido se muestra una vez
            continue
        ultimo = numero
        vista.append({"fila": numero, "valores": {k: _texto_vista(v) for k, v in fila.items()}})
        if len(vista) >= FILAS_VISTA_PREVIA:
            break
    if not vista and not faltantes:
        vista = [
            {"fila": indice + 2 + n, "valores": {str(c.posicion): _texto_vista(f[c.posicion] if c.posicion < len(f) else None)
                                                  for c in columnas}}
            for n, f in enumerate(actual.filas[indice + 1 : indice + 1 + FILAS_VISTA_PREVIA])
        ]  # fmt: skip
    return Analisis(
        tipo,
        resumen_hojas,
        actual.nombre,
        indice + 1,
        columnas,
        faltantes,
        _granularidad(tipo, columnas),
        lectura,
        limpieza,
        duplicados,
        vista,
    )


def _plural(n: int, uno: str, varios: str) -> str:
    return f"{n:,}".replace(",", ".") + " " + (uno if n == 1 else varios)


def resumen_limpieza(limpieza: Limpieza, ignoradas: list[str]) -> list[str]:
    """Las frases del resumen "qué limpiamos" (02 RF-DAT-055): cada arreglo dicho en simple."""
    frases: list[str] = []
    if limpieza.codificacion:
        nombre = {";": "punto y coma", ",": "coma", "\t": "tabulación", "|": "barra"}.get(limpieza.delimitador or "", "?")
        frases.append(f"Leímos el CSV como {limpieza.codificacion}, separado por {nombre}.")
    if limpieza.filas_antes_del_encabezado:
        frases.append(
            f"Los encabezados estaban en la fila {limpieza.fila_encabezado}: saltamos "
            f"{_plural(limpieza.filas_antes_del_encabezado, 'fila', 'filas')} de arriba."
        )
    if limpieza.filas_vacias:
        frases.append(f"Omitimos {_plural(limpieza.filas_vacias, 'fila vacía', 'filas vacías')}.")
    if limpieza.filas_totales:
        lista = ", ".join(str(n) for n in limpieza.filas_totales[:10])
        frases.append(f"Omitimos {_plural(len(limpieza.filas_totales), 'fila de totales', 'filas de totales')} (fila {lista}).")
    if limpieza.rangos_combinados:
        frases.append(
            f"Separamos {_plural(limpieza.rangos_combinados, 'celda combinada', 'celdas combinadas')}: "
            "cada fila quedó con el valor de la celda."
        )
    if limpieza.combinadas_sin_rellenar:
        frases.append("El archivo es grande: si tiene celdas combinadas, sepáralas en Excel antes de subirlo.")
    if limpieza.numeros_con_formato:
        frases.append(
            f"Convertimos {_plural(limpieza.numeros_con_formato, 'número escrito', 'números escritos')} "
            "con puntos, comas o $ (por ejemplo 1.234,5)."
        )
    if limpieza.fechas_en_texto:
        frases.append(f"Leímos {_plural(limpieza.fechas_en_texto, 'fecha escrita', 'fechas escritas')} como texto.")
    if limpieza.codigos_con_ceros:
        frases.append(f"Respetamos los ceros a la izquierda de {_plural(limpieza.codigos_con_ceros, 'código', 'códigos')}.")
    if limpieza.codigos_como_numero:
        frases.append(
            f"Excel guardó {_plural(limpieza.codigos_como_numero, 'código', 'códigos')} como número: si tenían ceros "
            "a la izquierda, se perdieron. Revisa los duplicados propuestos o da formato de texto a la columna."
        )
    if limpieza.espacios_recortados:
        frases.append(f"Quitamos espacios sobrantes en {_plural(limpieza.espacios_recortados, 'celda', 'celdas')}.")
    if limpieza.meses_repartidos:
        frases.append(
            f"Repartimos {_plural(limpieza.meses_repartidos, 'venta mensual', 'ventas mensuales')} "
            "en partes iguales en los días de su mes."
        )
    if limpieza.filas_fusionadas:
        frases.append(
            f"Juntamos {_plural(limpieza.filas_fusionadas, 'fila', 'filas')} de códigos que eran el mismo producto escrito "
            "distinto."
        )
    if limpieza.textos_reparados:
        ejemplos = f" (por ejemplo {', '.join(limpieza.ejemplos_reparados)})" if limpieza.ejemplos_reparados else ""
        frases.append(
            f"Corregimos {_plural(limpieza.textos_reparados, 'texto', 'textos')} con letras mal guardadas{ejemplos}: pasa "
            "cuando un archivo se guardó con otra codificación."
        )
    if limpieza.claves_mal_guardadas:
        resto = (
            f" (en total {_plural(limpieza.claves_mal_guardadas, 'celda', 'celdas')})"
            if limpieza.claves_mal_guardadas > len(limpieza.ejemplos_claves)
            else ""
        )
        frases.append(
            f"Estos códigos parecen tener letras mal guardadas: {_lista(limpieza.ejemplos_claves)}{resto}. No los cambié para "
            "no separarlos de los que ya tienes; si quieres corregirlos, arréglalos en tu sistema y vuelve a subir."
        )
    if limpieza.filas_sin_cantidad and limpieza.sin_cantidad in ("omitir", "cero"):
        donde = _filas_de_ejemplo(limpieza.ejemplos_sin_cantidad) if limpieza.ejemplos_sin_cantidad else ""
        cuantas = _plural(limpieza.filas_sin_cantidad, "fila de ventas sin Cantidad", "filas de ventas sin Cantidad")
        if limpieza.sin_cantidad == "omitir":
            frases.append(f"Omitimos {cuantas} ({donde}): esas filas no se guardan.")
        else:
            frases.append(f"Dejamos en cero {cuantas} ({donde}).")
    if ignoradas:
        frases.append(f"No usaremos las columnas: {', '.join(ignoradas)}.")
    return frases
