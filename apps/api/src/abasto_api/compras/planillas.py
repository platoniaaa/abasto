"""Lectura y plantillas de las planillas del prototipo: reconoce encabezados por alias y da errores por fila en palabras simples.

Es puro: recibe bytes y devuelve filas limpias. Lo que depende de la base (un producto que no existe) lo revisa `compras.cargas`.
"""

import io
import re
import unicodedata
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Final, Literal

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils.exceptions import InvalidFileException

from abasto_api.rut import RutInvalido, normalizar_rut

TipoPlanilla = Literal["productos", "proveedores", "ventas", "stock"]
TIPOS: Final[tuple[TipoPlanilla, ...]] = ("proveedores", "productos", "ventas", "stock")
FILAS_DE_BUSQUEDA: Final = 10
"""El encabezado se busca en las primeras filas: muchas exportaciones traen un título arriba."""


@dataclass(frozen=True)
class ErrorFila:
    """Un problema de una fila: `fila` es la de Excel (la primera es 1)."""

    fila: int
    columna: str
    mensaje: str


@dataclass(frozen=True)
class Campo:
    """Una columna de una planilla."""

    nombre: str
    encabezado: str
    leer: Callable[[Any], Any]
    obligatorio: bool = True
    alias: tuple[str, ...] = ()
    ayuda: str = ""


@dataclass
class Lectura:
    """Lo que salió de un archivo."""

    filas: list[tuple[int, dict[str, Any]]] = field(default_factory=list)
    errores: list[ErrorFila] = field(default_factory=list)
    columnas_ignoradas: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    """Lo que se hizo al guardar y la persona debe saber (por ejemplo, una sucursal reconocida por su nombre corregido)."""


class ValorInvalido(ValueError):  # noqa: N818 -- el nombre dice lo que pasó
    """El mensaje es el que ve la persona."""


LARGO_NORMALIZADO: Final = 4096
"""Letras de un texto que se normalizan. NFKD crece con el cuadrado del largo en algunos caracteres (U+FDFA se descompone
en 18): una celda de 200.000 tardaba 6,6 s sin soltar el GIL (cuarta vuelta, 12-12-2026). Ningún código, encabezado ni
nombre que se compare es tan largo."""


def normalizar(texto: object) -> str:
    """Minúsculas, sin tildes, solo letras y números (02 §3.4.2), de las primeras `LARGO_NORMALIZADO` letras."""
    sin_tildes = unicodedata.normalize("NFKD", str(texto)[:LARGO_NORMALIZADO]).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", sin_tildes.lower())


def leer_texto(valor: Any) -> str:
    """Un texto; un código que Excel guardó como número pierde el `.0`."""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


def leer_numero(valor: Any) -> Decimal:
    """Un número de Excel o escrito a la chilena: `1.200,5`, `1200.5`, `$ 1.200`, `-1.234` o `(1.234)` (negativo contable).

    Con punto y coma a la vez manda el último como decimal (`1,234.5` también se lee). Una coma sola es decimal (02 RF-DAT-052).
    Un punto seguido de grupos de tres dígitos es de miles (`1.000` es mil), salvo detrás de un cero (`0.125` es una fracción).
    Es el lector de toda entrada escrita por una persona: planillas, parámetros del motor y reglas del cálculo.
    """
    if isinstance(valor, bool):
        raise ValorInvalido("debe ser un número")
    if isinstance(valor, int | float | Decimal):
        numero = Decimal(str(valor))
    else:
        texto = re.sub(r"[\s$ ]|CLP|clp", "", str(valor))
        negativo = texto.startswith("(") and texto.endswith(")")
        texto = texto.strip("()")
        if "," in texto and "." in texto and texto.rfind(".") > texto.rfind(","):
            texto = texto.replace(",", "")
        elif "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        elif re.fullmatch(r"-?[1-9]\d{0,2}(\.\d{3})+", texto):
            texto = texto.replace(".", "")
        try:
            numero = Decimal(texto)
        except InvalidOperation:
            raise ValorInvalido(f"«{valor}» no es un número") from None
        if negativo:
            numero = -numero
    if not numero.is_finite():
        raise ValorInvalido(f"«{valor}» no es un número")
    return numero


def _no_negativo(valor: Any) -> Decimal:
    numero = leer_numero(valor)
    if numero < 0:
        raise ValorInvalido("no puede ser negativo")
    return numero


def _positivo(valor: Any) -> Decimal:
    numero = leer_numero(valor)
    if numero <= 0:
        raise ValorInvalido("debe ser mayor que cero")
    return numero


MONTO_MAXIMO: Final = Decimal("999999999999")
"""El tope de un monto en pesos: `abasto.monto_clp` es numeric(16,4), así que 1e12 ya no cabe (un valor mayor era un 500)."""
CANTIDAD_MAXIMA: Final = Decimal("9999999999.9999")
"""El tope de una cantidad: `abasto.cantidad` es numeric(14,4)."""
DIAS_MAXIMOS: Final = 32767
"""El tope de unos días: lo que cabe en un smallint; un plazo de más de ochenta años no es un plazo."""


def _acotado(numero: Decimal, tope: Decimal) -> Decimal:
    if numero > tope:
        raise ValorInvalido(f"es demasiado grande (el máximo es {tope:,.0f})".replace(",", "."))
    return numero


def _monto(valor: Any) -> Decimal:
    """Un monto en pesos, sin negativos ni más de lo que cabe en la base."""
    return _acotado(_no_negativo(valor), MONTO_MAXIMO)


def _cantidad_no_negativa(valor: Any) -> Decimal:
    return _acotado(_no_negativo(valor), CANTIDAD_MAXIMA)


def _cantidad_positiva(valor: Any) -> Decimal:
    return _acotado(_positivo(valor), CANTIDAD_MAXIMA)


def _dias(valor: Any) -> int:
    numero = _no_negativo(valor)
    if numero != numero.to_integral_value():
        raise ValorInvalido("debe ser un número entero de días")
    if numero > DIAS_MAXIMOS:
        raise ValorInvalido(f"no puede pasar de {DIAS_MAXIMOS} días")
    return int(numero)


_FORMATOS_FECHA: Final = (
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%d.%m.%Y",
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d-%m-%y",
    "%d/%m/%y",
    "%Y%m%d",
    "%d-%m-%Y %H:%M:%S",
    "%d/%m/%Y %H:%M:%S",
    "%d-%m-%Y %H:%M",
    "%d/%m/%Y %H:%M",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
)
_MESES: Final = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11,
    "dic": 12,
}  # fmt: skip
_EXCEL_CERO: Final = date(1899, 12, 30)


def _mes_en_palabras(texto: str) -> int | None:
    clave = normalizar(texto)[:3]
    return _MESES.get(clave)


def leer_fecha(valor: Any) -> date:
    """Una fecha de Excel (también su número de serie), `dd-mm-aaaa`, `dd/mm/aa`, `aaaa-mm-dd`, `dd.mm.aaaa` o `5 mar 2026`.

    El día va antes que el mes, como en Chile: `03/04/2026` es el 3 de abril (02 RF-DAT-052).
    """
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, int | float) and not isinstance(valor, bool) and 20000 <= valor <= 80000:
        return _EXCEL_CERO + timedelta(days=int(valor))
    texto = str(valor).strip()
    for formato in _FORMATOS_FECHA:
        try:
            return datetime.strptime(texto, formato).date()  # noqa: DTZ007 -- es una fecha sin hora
        except ValueError:
            continue
    partes = re.fullmatch(r"(\d{1,2})[\s/-]+([A-Za-zÁÉÍÓÚáéíóú]+)\.?[\s/-]+(\d{2,4})", texto)
    if partes and (mes := _mes_en_palabras(partes[2])) is not None:
        anio = int(partes[3]) + (2000 if len(partes[3]) == 2 else 0)
        try:
            return date(anio, mes, int(partes[1]))
        except ValueError:
            pass
    raise ValorInvalido(f"«{texto}» no es una fecha; usa dd-mm-aaaa")


def leer_periodo(valor: Any) -> date:
    """Un mes, como su primer día: `2026-03`, `03-2026`, `03/2026`, `202603`, `mar-2026`, `marzo 2026` o una fecha de Excel."""
    if isinstance(valor, datetime | date):
        return date(valor.year, valor.month, 1)
    texto = leer_texto(valor)
    for patron, orden in ((r"(\d{4})[-/.](\d{1,2})", "am"), (r"(\d{1,2})[-/.](\d{4})", "ma"), (r"(\d{4})(\d{2})", "am")):
        partes = re.fullmatch(patron, texto)
        if partes:
            anio, mes = (int(partes[1]), int(partes[2])) if orden == "am" else (int(partes[2]), int(partes[1]))
            if 1 <= mes <= 12 and 1900 < anio < 2200:
                return date(anio, mes, 1)
    partes = re.fullmatch(r"([A-Za-zÁÉÍÓÚáéíóú]+)\.?[\s/-]*(?:de\s+)?(\d{2,4})", texto)
    if partes and (mes_texto := _mes_en_palabras(partes[1])) is not None:
        anio = int(partes[2]) + (2000 if len(partes[2]) == 2 else 0)
        return date(anio, mes_texto, 1)
    raise ValorInvalido(f"«{texto}» no es un mes; usa aaaa-mm, por ejemplo 2026-03")


def leer_correo(valor: Any) -> str:
    """Un solo correo, en minúsculas: el de pedidos del proveedor (04 RF-COM-011)."""
    from abasto_api.correo.lista_permitida import validar_destinatario  # noqa: PLC0415 -- la lectura no carga el correo si no hay
    from abasto_api.correo.mensaje import ErrorDestinatario  # noqa: PLC0415

    try:
        return validar_destinatario(str(valor))
    except ErrorDestinatario:
        raise ValorInvalido(f"«{valor}» no es un correo; escribe uno solo, por ejemplo pedidos@proveedor.cl") from None


_CANALES: Final = {
    "correo": "correo",
    "email": "correo",
    "mail": "correo",
    "whatsapp": "whatsapp",
    "wsp": "whatsapp",
    "portal": "portal",
    "portal b2b": "portal",
    "b2b": "portal",
}


def leer_canal(valor: Any) -> str:
    """Correo, WhatsApp o portal: por dónde se le manda la OC al proveedor (decisión del fundador del 18-11-2026)."""
    canal = _CANALES.get(normalizar(valor))
    if canal is None:
        raise ValorInvalido(f"«{valor}» no es un canal; escribe correo, whatsapp o portal")
    return canal


def leer_whatsapp(valor: Any) -> str:
    texto = str(valor).strip()
    limpio = "".join(c for c in texto if c.isdigit() or c == "+")
    if not limpio.startswith("+") or not 9 <= len(limpio) <= 16 or not limpio[1:].isdigit() or limpio[1] == "0":
        raise ValorInvalido(f"«{texto}» no es un WhatsApp; escríbelo con código de país, por ejemplo +56 9 1234 5678")
    return limpio


def leer_portal(valor: Any) -> str:
    texto = str(valor).strip()
    if not texto.startswith(("https://", "http://")) or len(texto) > 500 or any(c.isspace() for c in texto):
        raise ValorInvalido(f"«{texto}» no es una dirección; escríbela completa, por ejemplo https://b2b.proveedor.cl")
    return texto


_SI: Final = frozenset({"si", "s", "x", "1", "verdadero", "true", "yes"})
_NO: Final = frozenset({"no", "n", "0", "falso", "false"})


def leer_si_no(valor: Any) -> bool:
    """Sí o No (también x, 1 y 0): las marcas del producto (02 T3)."""
    if isinstance(valor, bool):
        return valor
    texto = normalizar(leer_texto(valor))
    if texto in _SI:
        return True
    if texto in _NO:
        return False
    raise ValorInvalido(f"«{valor}» no es Sí ni No")


@dataclass(frozen=True)
class MarcaTemporada:
    """La celda «Temporada» de la planilla de productos (spec 2026-11-27-temporadas)."""

    estacional: bool
    """Sí: se vende solo en una temporada (`es_estacional_declarado`)."""
    meses: str | None = None
    """Meses fuertes o fechas especiales («sep x2», «Fiestas Patrias»): se leen con el calendario de la empresa al cargar."""


def leer_temporada(valor: Any) -> MarcaTemporada:
    """Sí, No, o los meses fuertes de un producto que se vende todo el año. Un número es un mes (9 = septiembre)."""
    if isinstance(valor, bool):
        return MarcaTemporada(valor)
    texto = leer_texto(valor)
    clave = normalizar(texto)
    if not clave.isdigit() and clave in _SI:
        return MarcaTemporada(True)
    if not clave.isdigit() and clave in _NO:
        return MarcaTemporada(False)
    return MarcaTemporada(False, texto)


_ESTADOS: Final = {
    "activo": "activo",
    "descontinuado": "descontinuado",
    "discontinuado": "descontinuado",
    "liquidacion": "liquidacion",
    "enliquidacion": "liquidacion",
    "soloapedido": "solo_a_pedido",
    "apedido": "solo_a_pedido",
}


def leer_estado_ciclo_vida(valor: Any) -> str:
    """Activo, Descontinuado, En liquidación o Solo a pedido (02 RF-DAT-011)."""
    estado = _ESTADOS.get(normalizar(valor))
    if estado is None:
        raise ValorInvalido(f"«{valor}» no es un estado; escribe Activo, Descontinuado, En liquidación o Solo a pedido")
    return estado


def _vida_util(valor: Any) -> int:
    dias = _dias(valor)
    if dias < 1:
        raise ValorInvalido("debe ser de al menos 1 día")
    return dias


_DIAS_SEMANA: Final = {"lu": 1, "ma": 2, "mi": 3, "ju": 4, "vi": 5, "sa": 6, "do": 7}


@dataclass(frozen=True)
class DiasPedido:
    """Los días ISO (1 = lunes) en que se le pide al proveedor, o «cada N» días hábiles; sin días ni N es cualquier día."""

    dias: tuple[int, ...] = ()
    cada: int | None = None


def leer_dias_pedido(valor: Any) -> DiasPedido:
    """«lun, mié, vie», «cualquier día» o «cada N» (02 RF-DAT-017.CA5)."""
    texto = leer_texto(valor)
    plano = normalizar(texto)
    if plano in ("cualquierdia", "todoslosdias", "todos", "diario"):
        return DiasPedido()
    cada = re.fullmatch(r"cada(\d+)(dias?|diashabiles)?", plano)
    if cada:
        if int(cada.group(1)) < 1:
            raise ValorInvalido("«cada N» pide un N de al menos 1")
        return DiasPedido(cada=int(cada.group(1)))
    dias: list[int] = []
    for parte in re.split(r"[,;/\s]+|\by\b", texto.lower()):
        clave = normalizar(parte)[:2]
        if not clave:
            continue
        if clave not in _DIAS_SEMANA:
            raise ValorInvalido(f"«{texto}» no son días de pedido; escribe por ejemplo «lun, mié», «cualquier día» o «cada 7»")
        if _DIAS_SEMANA[clave] not in dias:
            dias.append(_DIAS_SEMANA[clave])
    if not dias:
        raise ValorInvalido(f"«{texto}» no son días de pedido")
    return DiasPedido(dias=tuple(sorted(dias)))


def leer_dias_despacho(valor: Any) -> tuple[int, ...]:
    """Los días ISO en que despacha: «mar, jue» (confianza T3). «Cualquier día» son los siete."""
    dias = leer_dias_pedido(valor)
    if dias.cada is not None:
        raise ValorInvalido("los días de despacho van con su nombre, por ejemplo «mar, jue»")
    return dias.dias or (1, 2, 3, 4, 5, 6, 7)


_FORMAS_ENVIO: Final = {
    "despacho": "despacho", "despachan": "despacho", "lotraen": "despacho", "envio": "despacho", "delivery": "despacho",
    "retiro": "retiro", "retira": "retiro", "lovoyabuscar": "retiro", "voyabuscar": "retiro", "retiroentienda": "retiro",
}  # fmt: skip


def leer_rut(valor: Any) -> str:
    """El RUT del proveedor como `76123451-K`: acepta puntos, guion y `k` minúscula (sale en las OC «para tu sistema»)."""
    try:
        return normalizar_rut(leer_texto(valor))
    except RutInvalido:
        raise ValorInvalido(f"«{valor}» no es un RUT válido; escríbelo como 76.123.451-K") from None


def rut_es_opcional_en_la_columna(encabezado: Any) -> bool:
    """Un encabezado «RUT» a secas sirvió siempre para el código del proveedor: si hay otra columna de código, el RUT es solo un
    dato opcional y uno mal escrito no puede bloquear la planilla (se ignora y se avisa). Con «RUT proveedor» sí es un error."""
    return normalizar(encabezado) == "rut"


def aviso_de_ruts_ignorados(filas: list[int]) -> str:
    final = "no se guardó ese RUT y quedó el que tenía."
    if len(filas) == 1:
        return f"La fila {filas[0]} traía un RUT que no es válido: {final}"
    muestra = ", ".join(str(f) for f in filas[:5]) + ("…" if len(filas) > 5 else "")
    return f"{len(filas)} filas traían un RUT que no es válido (filas {muestra}): {final}"


LARGO_CODIGO_PROVEEDOR: Final = 60


def leer_codigo_proveedor(valor: Any) -> str:
    """El código del producto en el proveedor (02 RF-DAT-014): hasta 60 caracteres."""
    texto = leer_texto(valor).strip()
    if len(texto) > LARGO_CODIGO_PROVEEDOR:
        raise ValorInvalido(f"es muy largo; usa hasta {LARGO_CODIGO_PROVEEDOR} caracteres")
    return texto


def leer_forma_envio(valor: Any) -> str:
    """Si te lo despachan o lo vas a buscar (confianza T3)."""
    forma = _FORMAS_ENVIO.get(normalizar(valor))
    if forma is None:
        raise ValorInvalido(f"«{valor}» no es una forma de envío; escribe despacho o retiro")
    return forma


def _texto_corto(largo: int) -> Callable[[Any], str]:
    def leer(valor: Any) -> str:
        texto = leer_texto(valor)
        if len(texto) > largo:
            raise ValorInvalido(f"es muy largo; usa hasta {largo} caracteres")
        return texto

    return leer


def leer_telefono(valor: Any) -> str:
    texto = leer_texto(valor)
    digitos = sum(c.isdigit() for c in texto)
    if len(texto) > 30 or not 8 <= digitos <= 12 or any(not (c.isdigit() or c in "+ ()-.") for c in texto):
        raise ValorInvalido(f"«{texto}» no es un teléfono; escríbelo completo, por ejemplo +56 9 1234 5678")
    return texto


_REGIONES: Final = {
    "aricayparinacota": "CL-AP", "tarapaca": "CL-TA", "antofagasta": "CL-AN", "atacama": "CL-AT", "coquimbo": "CL-CO",
    "valparaiso": "CL-VS", "metropolitana": "CL-RM", "metropolitanadesantiago": "CL-RM", "santiago": "CL-RM", "rm": "CL-RM",
    "ohiggins": "CL-LI", "libertadorgeneralbernardoohiggins": "CL-LI", "maule": "CL-ML", "nuble": "CL-NB", "biobio": "CL-BI",
    "araucania": "CL-AR", "laaraucania": "CL-AR", "losrios": "CL-LR", "loslagos": "CL-LL", "aysen": "CL-AI",
    "magallanes": "CL-MA", "magallanesyantartica": "CL-MA",
}  # fmt: skip


def leer_region(valor: Any) -> str:
    """El código ISO 3166-2:CL (CL-RM) o el nombre de la región (00 §5.1)."""
    codigo = leer_texto(valor).upper().replace(" ", "")
    if codigo in _REGIONES.values():
        return codigo
    plano = normalizar(valor)
    for prefijo in ("regiondela", "regiondel", "regionde", "region"):
        if plano.startswith(prefijo) and plano[len(prefijo) :] in _REGIONES:
            plano = plano[len(prefijo) :]
            break
    if plano not in _REGIONES:
        raise ValorInvalido(f"«{valor}» no es una región de Chile; escribe su nombre o su código, por ejemplo CL-RM")
    return _REGIONES[plano]


_CODIGO_PRODUCTO = Campo("codigo_producto", "Código producto", leer_texto, alias=("producto", "codigo", "sku", "item"))
_SUCURSAL = Campo(
    "sucursal",
    "Sucursal",
    leer_texto,
    obligatorio=False,
    alias=("sucursal id", "sucursalid", "nombre sucursal", "local", "tienda"),
    ayuda="Código o nombre. Si la dejas vacía, va a la primera sucursal activa.",
)

CAMPOS: Final[dict[TipoPlanilla, tuple[Campo, ...]]] = {
    "proveedores": (
        Campo("codigo", "Código proveedor", leer_texto, alias=("codigo", "proveedor", "id proveedor", "rut")),
        Campo("nombre", "Nombre", leer_texto, alias=("razon social", "nombre proveedor")),
        Campo(
            "rut",
            "RUT proveedor",
            leer_rut,
            obligatorio=False,
            alias=("rut del proveedor", "rut empresa"),
            ayuda="Opcional: sale en las órdenes de compra que bajas para tu sistema. Si lo dejas vacío, queda el que tenía.",
        ),
        Campo(
            "plazo", "Plazo (días)", _dias, alias=("plazo", "plazo entrega", "lead time", "dias entrega"), ayuda="Días corridos."
        ),
        Campo(
            "minimo",
            "Mínimo de compra",
            _cantidad_no_negativa,
            obligatorio=False,
            alias=("minimo", "moq", "pedido minimo", "cantidad minima"),
            ayuda="En unidades, por producto. Si lo dejas vacío, queda el que tenía (0 al empezar).",
        ),
        Campo(
            "multiplo",
            "Múltiplo",
            _cantidad_positiva,
            obligatorio=False,
            alias=("multiplo compra", "caja", "unidades por caja", "empaque"),
            ayuda="En unidades, por producto. Si lo dejas vacío, queda el que tenía (1 al empezar).",
        ),
        Campo(
            "correo",
            "Correo de pedidos",
            leer_correo,
            obligatorio=False,
            alias=("correo", "email", "e-mail", "mail", "correo pedidos", "correo proveedor", "correo electronico"),
            ayuda="A este correo Abasto le envía las órdenes aprobadas.",
        ),
        Campo(
            "canal",
            "Canal de pedido",
            leer_canal,
            obligatorio=False,
            alias=("canal", "canal pedido", "medio de pedido", "como pedir"),
            ayuda="correo, whatsapp o portal. Si lo dejas vacío, queda el que tenía (correo al empezar).",
        ),
        Campo(
            "whatsapp",
            "WhatsApp de pedidos",
            leer_whatsapp,
            obligatorio=False,
            alias=("whatsapp", "wsp", "celular pedidos", "whatsapp pedidos"),
            ayuda="Con código de país, por ejemplo +56 9 1234 5678.",
        ),
        Campo(
            "portal",
            "Portal B2B",
            leer_portal,
            obligatorio=False,
            alias=("portal", "url portal", "portal b2b", "portal proveedor"),
            ayuda="La dirección donde se cargan los pedidos de este proveedor.",
        ),
        Campo(
            "monto_minimo",
            "Monto mínimo de pedido",
            _monto,
            obligatorio=False,
            alias=("monto minimo", "monto minimo pedido", "pedido minimo clp", "minimo clp", "compra minima"),
            ayuda="CLP sin IVA, por orden. Si lo dejas vacío, queda el que tenía.",
        ),
        Campo(
            "dias_pedido",
            "Días de pedido",
            leer_dias_pedido,
            obligatorio=False,
            alias=("dias pedido", "dias de compra", "dia de pedido", "frecuencia pedido", "frecuencia"),
            ayuda="«lun, mié», «cualquier día» o «cada 7» (días hábiles). Si lo dejas vacío, queda el que tenía.",
        ),
        Campo(
            "costo_pedir",
            "Costo de pedir",
            _monto,
            obligatorio=False,
            alias=("costo pedir", "costo de pedido", "costo por pedido", "flete", "costo flete", "costo despacho"),
            ayuda="CLP por pedido: el flete, o lo que gastas en ir a buscarlo. Si lo dejas vacío, queda el que tenía.",
        ),
        Campo(
            "contacto",
            "Nombre de contacto",
            _texto_corto(120),
            obligatorio=False,
            alias=("nombre contacto", "contacto nombre", "vendedor", "ejecutivo", "ejecutivo de ventas"),
            ayuda="Con quién hablas allá. Si lo dejas vacío, queda el que tenía.",
        ),
        Campo(
            "telefono",
            "Teléfono de contacto",
            leer_telefono,
            obligatorio=False,
            alias=("telefono", "fono", "telefono contacto", "celular contacto"),
            ayuda="Por ejemplo +56 9 1234 5678. Si lo dejas vacío, queda el que tenía.",
        ),
        Campo(
            "dias_despacho",
            "Días de despacho",
            leer_dias_despacho,
            obligatorio=False,
            alias=("dias despacho", "despacha"),
            ayuda="«mar, jue». Si lo dejas vacío, queda el que tenía.",
        ),
        Campo(
            "forma_envio",
            "Forma de envío",
            leer_forma_envio,
            obligatorio=False,
            alias=("forma envio", "despacho o retiro"),
            ayuda="despacho (te lo traen) o retiro (lo vas a buscar). Si lo dejas vacío, queda el que tenía.",
        ),
    ),
    "productos": (
        _CODIGO_PRODUCTO,
        Campo("descripcion", "Descripción", leer_texto, alias=("descripcion producto", "glosa", "nombre", "nombre producto")),
        Campo("costo", "Costo unitario", _monto, alias=("costo", "costo neto", "precio compra"), ayuda="CLP sin IVA."),
        Campo("unidad", "Unidad", leer_texto, obligatorio=False, alias=("unidad base", "um", "unidad medida")),
        Campo(
            "proveedor",
            "Proveedor",
            leer_texto,
            obligatorio=False,
            alias=("codigo proveedor", "proveedor principal"),
            ayuda="Código del proveedor; súbelo antes en la planilla de proveedores.",
        ),
        Campo(
            "codigo_proveedor",
            "Código en el proveedor",
            leer_codigo_proveedor,
            obligatorio=False,
            alias=(
                "codigo del proveedor",
                "sku proveedor",
                "sku del proveedor",
                "codigo producto proveedor",
                "codigo articulo proveedor",
            ),
            ayuda="Opcional: cómo llama el proveedor a este producto. Sale en las órdenes de compra que bajas para tu sistema.",
        ),  # fmt: skip
        Campo(
            "minimo",
            "Mínimo de compra",
            _cantidad_no_negativa,
            obligatorio=False,
            alias=("minimo", "moq"),
            ayuda="Si lo dejas vacío, vale el del proveedor.",
        ),
        Campo(
            "multiplo",
            "Múltiplo",
            _cantidad_positiva,
            obligatorio=False,
            alias=("multiplo compra", "caja"),
            ayuda="Si lo dejas vacío, vale el del proveedor.",
        ),
        Campo(
            "unidad_compra",
            "Unidad de compra",
            leer_texto,
            obligatorio=False,
            alias=("unidad de compra", "um compra", "formato compra", "envase"),
            ayuda="Caja, rollo, saco. Si la dejas vacía, se compra en la unidad.",
        ),
        Campo(
            "factor",
            "Unidades por unidad de compra",
            _cantidad_positiva,
            obligatorio=False,
            alias=("factor", "factor compra", "unidades por caja", "unidades por envase", "contenido"),
            ayuda="Cuántas unidades trae la unidad de compra (1 si la dejas vacía).",
        ),
        Campo(
            "critico",
            "Crítico",
            leer_si_no,
            obligatorio=False,
            alias=("critico", "es critico", "producto critico", "no puede faltar", "imprescindible"),
            ayuda="Sí o No: «no me puede faltar nunca».",
        ),
        Campo(
            "estado",
            "Estado",
            leer_estado_ciclo_vida,
            obligatorio=False,
            alias=("estado", "estado ciclo vida", "ciclo de vida", "estado producto", "vigencia"),
            ayuda="Activo, Descontinuado, En liquidación o Solo a pedido.",
        ),
        Campo(
            "vida_util",
            "Vida útil (días)",
            _vida_util,
            obligatorio=False,
            alias=("vida util", "vida util dias", "duracion", "dias de vencimiento", "caducidad"),
            ayuda="Días corridos que dura el producto; vacía si no vence.",
        ),
        Campo(
            "fraccionable",
            "Se vende fraccionado",
            leer_si_no,
            obligatorio=False,
            alias=("fraccionable", "es fraccionable", "venta fraccionada", "a granel"),
            ayuda="Sí o No: metro, kilo, litro.",
        ),
        Campo(
            "temporada",
            "Temporada",
            leer_temporada,
            obligatorio=False,
            alias=("de temporada", "estacional", "es estacional", "meses fuertes", "temporada alta", "peak"),
            ayuda="Sí si se vende solo en una temporada; o los meses en que vende más («sep x2», «Fiestas Patrias»); No para "
            "quitarla. Si la dejas vacía, queda la que tenía.",
        ),
    ),
    "ventas": (
        _CODIGO_PRODUCTO,
        _SUCURSAL,
        Campo(
            "fecha",
            "Fecha",
            leer_fecha,
            obligatorio=False,
            alias=("fecha documento", "fecha emision", "dia", "fecha venta"),
            ayuda="Obligatoria si no viene la columna Mes.",
        ),
        Campo(
            "periodo",
            "Mes",
            leer_periodo,
            obligatorio=False,
            alias=("periodo", "mes", "anio mes", "ano mes", "mes venta"),
            ayuda="En lugar de Fecha, para ventas resumidas por mes (aaaa-mm). Solo meses ya terminados.",
        ),
        Campo(
            "numero_documento",
            "N° documento",
            leer_texto,
            obligatorio=False,
            alias=("n documento", "no documento", "numero documento", "folio", "nro documento", "boleta", "factura"),
            ayuda="Opcional: con él la venta queda por documento.",
        ),
        Campo(
            "cantidad",
            "Cantidad",
            leer_numero,
            alias=("cantidad vendida", "venta", "ventas", "unidades"),
            ayuda="Unidades; una devolución va en negativo. Si una fila viene sin cantidad, al subir eliges si la omitimos o "
            "la dejamos en cero.",
        ),
    ),
    "stock": (
        _CODIGO_PRODUCTO,
        _SUCURSAL,
        Campo("stock", "Stock", leer_numero, alias=("stock fisico", "cantidad", "existencia", "saldo")),
        Campo(
            "comprometido",
            "Comprometido",
            _no_negativo,
            obligatorio=False,
            alias=("stock comprometido", "reservado", "por retirar", "vendido por retirar", "por entregar"),
            ayuda="Opcional: unidades vendidas por retirar o reservadas. Se restan del stock disponible (02 RF-DAT-110).",
        ),
        Campo(
            "fecha",
            "Fecha",
            leer_fecha,
            obligatorio=False,
            alias=("fecha stock", "fecha datos"),
            ayuda="El día en que contaste el stock. Si la dejas vacía, usamos la fecha de hoy.",
        ),
        Campo(
            "region",
            "Región",
            leer_region,
            obligatorio=False,
            alias=("region sucursal", "codigo region"),
            ayuda="De la sucursal, para sus feriados regionales. Si la dejas vacía, queda la que tenía.",
        ),
        Campo(
            "comuna",
            "Comuna",
            leer_texto,
            obligatorio=False,
            alias=("comuna sucursal",),
            ayuda="De la sucursal. Si la dejas vacía, queda la que tenía.",
        ),
    ),
}


def campos_faltantes(tipo: TipoPlanilla, asignados: set[str]) -> list[str]:
    """Los encabezados de los campos obligatorios sin columna; en ventas hace falta Fecha o Mes (02 §3.4.1)."""
    faltantes = [c.encabezado for c in CAMPOS[tipo] if c.obligatorio and c.nombre not in asignados]
    if tipo == "ventas" and not {"fecha", "periodo"} & asignados:
        faltantes.append("Fecha (o Mes)")
    return faltantes


_ENCABEZADOS_RUT: Final = frozenset({"rut", "rutproveedor", "rutdelproveedor"})


def alias_ajustados(tipo: TipoPlanilla, alias: dict[str, Campo], claves: set[str]) -> dict[str, Campo]:
    """«RUT» es alias del código del proveedor (hay planillas que lo identifican por RUT); si además viene otra columna que es
    el código, «RUT» pasa a ser el RUT. `claves` son los encabezados normalizados de la planilla."""
    if tipo == "productos":
        return _codigo_del_proveedor_ajustado(alias, claves)
    if tipo != "proveedores" or "rut" not in claves:
        return alias
    codigo = alias.get("rut")
    if any(clave != "rut" and alias.get(clave) is codigo for clave in claves):
        return {**alias, "rut": next(c for c in CAMPOS[tipo] if c.nombre == "rut")}
    return alias


_CODIGO_DEL_PROVEEDOR: Final = "codigodelproveedor"


def _codigo_del_proveedor_ajustado(alias: dict[str, Campo], claves: set[str]) -> dict[str, Campo]:
    """«Código del proveedor» es ambiguo en una planilla de productos: con una columna Proveedor es el código del producto en el
    proveedor; si la planilla no trae Proveedor, es el proveedor (como siempre) y no se asigna solo a otro campo."""
    if _CODIGO_DEL_PROVEEDOR not in claves:
        return alias
    proveedor = next(c for c in CAMPOS["productos"] if c.nombre == "proveedor")
    if any(clave != _CODIGO_DEL_PROVEEDOR and alias.get(clave) is proveedor for clave in claves):
        return alias
    return {**alias, _CODIGO_DEL_PROVEEDOR: proveedor}


def completar_rut(tipo: TipoPlanilla, encabezado_codigo: str | None, hay_columna_rut: bool, fila: dict[str, Any]) -> None:
    """Si el código del proveedor viene en una columna «RUT» y no hay otra de RUT, el código también se guarda como RUT cuando
    es uno válido (el comportamiento de siempre se mantiene: sigue siendo el código)."""
    if tipo != "proveedores" or hay_columna_rut or encabezado_codigo is None:
        return
    if normalizar(encabezado_codigo) not in _ENCABEZADOS_RUT or not isinstance(fila.get("codigo"), str):
        return
    try:
        fila["rut"] = normalizar_rut(fila["codigo"])
    except RutInvalido:
        return


def _alias_de(tipo: TipoPlanilla) -> dict[str, Campo]:
    """Encabezado normalizado → campo. El encabezado de la plantilla y el nombre siempre son alias de su campo."""
    mapa: dict[str, Campo] = {}
    for campo in CAMPOS[tipo]:
        for texto in (campo.encabezado, campo.nombre, *campo.alias):
            mapa.setdefault(normalizar(texto), campo)
    return mapa


def _fila_de_encabezado(filas: list[tuple[Any, ...]], tipo: TipoPlanilla) -> int | None:
    """La fila, entre las primeras, con más encabezados reconocidos; hacen falta al menos dos."""
    alias = _alias_de(tipo)
    mejor, puntos = None, 1
    for indice, fila in enumerate(filas[:FILAS_DE_BUSQUEDA]):
        reconocidos = len({alias[normalizar(c)].nombre for c in fila if c is not None and normalizar(c) in alias})
        if reconocidos > puntos:
            mejor, puntos = indice, reconocidos
    return mejor


def _abrir(contenido: bytes) -> list[tuple[Any, ...]]:
    # Import local: `lector` importa de este módulo.
    from abasto_api.compras.lector import ArchivoInvalido, Cuenta, _revisar_zip, filas_acotadas, revisar_hoja_xml

    try:
        peso_textos = _revisar_zip(contenido)
        libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except ArchivoInvalido as error:
        raise ValorInvalido(str(error)) from None
    except InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError:
        raise ValorInvalido("El archivo no se pudo abrir. Súbelo como Excel (.xlsx).") from None
    try:
        hoja = libro.worksheets[0]
        revisar_hoja_xml(contenido, str(getattr(hoja, "_worksheet_path", "")))
        return filas_acotadas(hoja, None, Cuenta(peso=peso_textos))
    except ArchivoInvalido as error:
        raise ValorInvalido(str(error)) from None
    finally:
        libro.close()


def leer_planilla(tipo: TipoPlanilla, contenido: bytes) -> Lectura:
    """Lee la primera hoja. Las filas vacías se saltan; cada problema queda en `errores` con su fila de Excel."""
    lectura = Lectura()
    try:
        filas = _abrir(contenido)
    except ValorInvalido as error:
        lectura.errores.append(ErrorFila(0, "", str(error)))
        return lectura
    indice = _fila_de_encabezado(filas, tipo)
    if indice is None:
        esperados = ", ".join(c.encabezado for c in CAMPOS[tipo] if c.obligatorio)
        lectura.errores.append(ErrorFila(0, "", f"No encontramos los encabezados. Esta planilla necesita: {esperados}."))
        return lectura
    claves = {normalizar(c) for c in filas[indice] if c is not None}
    alias = alias_ajustados(tipo, _alias_de(tipo), claves)
    columnas: dict[int, Campo] = {}
    for posicion, celda in enumerate(filas[indice]):
        if celda is None or str(celda).strip() == "":
            continue
        campo = alias.get(normalizar(celda))
        if campo is None or campo in columnas.values():
            lectura.columnas_ignoradas.append(str(celda))
        else:
            columnas[posicion] = campo
    faltantes = campos_faltantes(tipo, {c.nombre for c in columnas.values()})
    if faltantes:
        lectura.errores.append(ErrorFila(indice + 1, "", f"Falta la columna: {', '.join(faltantes)}."))
        return lectura
    ruts_ignorados: list[int] = []
    for numero, fila in enumerate(filas[indice + 1 :], start=indice + 2):
        if all(c is None or str(c).strip() == "" for c in fila):
            continue
        limpia: dict[str, Any] = {}
        for posicion, campo in columnas.items():
            valor = fila[posicion] if posicion < len(fila) else None
            if valor is None or str(valor).strip() == "":
                if campo.obligatorio:
                    lectura.errores.append(ErrorFila(numero, campo.encabezado, f"Falta {campo.encabezado}."))
                limpia[campo.nombre] = None
                continue
            try:
                limpia[campo.nombre] = campo.leer(valor)
            except ValorInvalido as error:
                if campo.nombre == "rut" and rut_es_opcional_en_la_columna(filas[indice][posicion]):
                    ruts_ignorados.append(numero)
                    limpia[campo.nombre] = None
                    continue
                lectura.errores.append(ErrorFila(numero, campo.encabezado, f"{campo.encabezado}: {error}."))
        encabezado_codigo = next((str(filas[indice][p]) for p, c in columnas.items() if c.nombre == "codigo"), None)
        completar_rut(tipo, encabezado_codigo, any(c.nombre == "rut" for c in columnas.values()), limpia)
        lectura.filas.append((numero, limpia))
    if ruts_ignorados:
        lectura.avisos.append(aviso_de_ruts_ignorados(ruts_ignorados))
    if not lectura.filas and not lectura.errores:
        lectura.errores.append(ErrorFila(0, "", "La planilla no trae filas con datos."))
    return lectura


MARCA_OBLIGATORIA: Final = " *"
"""Lo que se agrega al encabezado de una columna obligatoria en la plantilla y en la ayuda. `normalizar` quita el `*`, así
que «Código producto *» y «Código producto» se reconocen igual."""


def encabezado_de_plantilla(campo: Campo) -> str:
    """El encabezado de la plantilla: con `*` si la columna es obligatoria."""
    return campo.encabezado + (MARCA_OBLIGATORIA if campo.obligatorio else "")


def plantilla(tipo: TipoPlanilla) -> bytes:
    """El .xlsx vacío de un tipo: la hoja de datos solo con encabezados y las instrucciones en otra hoja (02 RF-DAT-031)."""
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.title = tipo.capitalize()
    negrita = Font(bold=True)
    for posicion, campo in enumerate(CAMPOS[tipo], start=1):
        celda = hoja.cell(row=1, column=posicion, value=encabezado_de_plantilla(campo))
        celda.font = negrita
        hoja.column_dimensions[celda.column_letter].width = max(16, len(campo.encabezado) + 4)
    ayuda = libro.create_sheet("Instrucciones")
    ayuda.append(["Columna", "¿Obligatoria?", "Qué poner"])
    for celda in ayuda[1]:
        celda.font = negrita
    for campo in CAMPOS[tipo]:
        ayuda.append([encabezado_de_plantilla(campo), "Sí" if campo.obligatorio else "No", campo.ayuda])
    ayuda.append([])
    ayuda.append(["Las columnas con * son obligatorias. Puedes dejar o quitar el *: igual las reconocemos."])
    ayuda.column_dimensions["A"].width = 22
    ayuda.column_dimensions["C"].width = 70
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
