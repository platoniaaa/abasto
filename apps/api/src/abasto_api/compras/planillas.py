"""Lectura y plantillas de las planillas del prototipo: reconoce encabezados por alias y da errores por fila en palabras simples.

Es puro: recibe bytes y devuelve filas limpias. Lo que depende de la base (un producto que no existe) lo revisa `compras.cargas`.
"""

import io
import re
import unicodedata
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Final, Literal

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils.exceptions import InvalidFileException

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


class ValorInvalido(ValueError):  # noqa: N818 -- el nombre dice lo que pasó
    """El mensaje es el que ve la persona."""


def normalizar(texto: object) -> str:
    """Minúsculas, sin tildes, solo letras y números (02 §3.4.2)."""
    sin_tildes = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", sin_tildes.lower())


def leer_texto(valor: Any) -> str:
    """Un texto; un código que Excel guardó como número pierde el `.0`."""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


def leer_numero(valor: Any) -> Decimal:
    """Un número de Excel o escrito a la chilena: `1.200,5`, `1200.5` o `$ 1.200`."""
    if isinstance(valor, bool):
        raise ValorInvalido("debe ser un número")
    if isinstance(valor, int | float | Decimal):
        numero = Decimal(str(valor))
    else:
        texto = re.sub(r"[\s$]", "", str(valor))
        if "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", texto):
            texto = texto.replace(".", "")
        try:
            numero = Decimal(texto)
        except InvalidOperation:
            raise ValorInvalido(f"«{valor}» no es un número") from None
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


def _dias(valor: Any) -> int:
    numero = _no_negativo(valor)
    if numero != numero.to_integral_value():
        raise ValorInvalido("debe ser un número entero de días")
    return int(numero)


def leer_fecha(valor: Any) -> date:
    """Una fecha de Excel, `dd-mm-aaaa`, `dd/mm/aaaa` o `aaaa-mm-dd`."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    for formato in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato).date()  # noqa: DTZ007 -- es una fecha sin hora
        except ValueError:
            continue
    raise ValorInvalido(f"«{texto}» no es una fecha; usa dd-mm-aaaa")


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
            "plazo", "Plazo (días)", _dias, alias=("plazo", "plazo entrega", "lead time", "dias entrega"), ayuda="Días corridos."
        ),
        Campo(
            "minimo",
            "Mínimo de compra",
            _no_negativo,
            obligatorio=False,
            alias=("minimo", "moq", "pedido minimo", "cantidad minima"),
            ayuda="En unidades, por producto.",
        ),
        Campo(
            "multiplo",
            "Múltiplo",
            _positivo,
            obligatorio=False,
            alias=("multiplo compra", "caja", "unidades por caja", "empaque"),
            ayuda="En unidades, por producto.",
        ),
        Campo(
            "correo",
            "Correo de pedidos",
            leer_correo,
            obligatorio=False,
            alias=("correo", "email", "e-mail", "mail", "correo pedidos", "correo proveedor", "correo electronico", "contacto"),
            ayuda="A este correo Abastin le envía las órdenes aprobadas.",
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
    ),
    "productos": (
        _CODIGO_PRODUCTO,
        Campo("descripcion", "Descripción", leer_texto, alias=("descripcion producto", "glosa", "nombre", "nombre producto")),
        Campo("costo", "Costo unitario", _no_negativo, alias=("costo", "costo neto", "precio compra"), ayuda="CLP sin IVA."),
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
            "minimo",
            "Mínimo de compra",
            _no_negativo,
            obligatorio=False,
            alias=("minimo", "moq"),
            ayuda="Si lo dejas vacío, vale el del proveedor.",
        ),
        Campo(
            "multiplo",
            "Múltiplo",
            _positivo,
            obligatorio=False,
            alias=("multiplo compra", "caja", "unidades por caja"),
            ayuda="Si lo dejas vacío, vale el del proveedor.",
        ),
    ),
    "ventas": (
        _CODIGO_PRODUCTO,
        _SUCURSAL,
        Campo("fecha", "Fecha", leer_fecha, alias=("fecha documento", "fecha emision", "dia")),
        Campo(
            "cantidad",
            "Cantidad",
            leer_numero,
            alias=("cantidad vendida", "venta", "ventas", "unidades"),
            ayuda="Unidades; una devolución va en negativo.",
        ),
    ),
    "stock": (
        _CODIGO_PRODUCTO,
        _SUCURSAL,
        Campo("stock", "Stock", leer_numero, alias=("stock fisico", "cantidad", "existencia", "saldo")),
        Campo(
            "fecha",
            "Fecha",
            leer_fecha,
            obligatorio=False,
            alias=("fecha stock", "fecha datos"),
            ayuda="Si la dejas vacía, vale la de hoy.",
        ),
    ),
}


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
    try:
        libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError:
        raise ValorInvalido("El archivo no se pudo abrir. Súbelo como Excel (.xlsx).") from None
    try:
        return [tuple(fila) for fila in libro.worksheets[0].iter_rows(values_only=True)]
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
    alias = _alias_de(tipo)
    columnas: dict[int, Campo] = {}
    for posicion, celda in enumerate(filas[indice]):
        if celda is None or str(celda).strip() == "":
            continue
        campo = alias.get(normalizar(celda))
        if campo is None or campo in columnas.values():
            lectura.columnas_ignoradas.append(str(celda))
        else:
            columnas[posicion] = campo
    faltantes = [c.encabezado for c in CAMPOS[tipo] if c.obligatorio and c not in columnas.values()]
    if faltantes:
        lectura.errores.append(ErrorFila(indice + 1, "", f"Falta la columna: {', '.join(faltantes)}."))
        return lectura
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
                lectura.errores.append(ErrorFila(numero, campo.encabezado, f"{campo.encabezado}: {error}."))
        lectura.filas.append((numero, limpia))
    if not lectura.filas and not lectura.errores:
        lectura.errores.append(ErrorFila(0, "", "La planilla no trae filas con datos."))
    return lectura


def plantilla(tipo: TipoPlanilla) -> bytes:
    """El .xlsx vacío de un tipo: la hoja de datos solo con encabezados y las instrucciones en otra hoja (02 RF-DAT-031)."""
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.title = tipo.capitalize()
    negrita = Font(bold=True)
    for posicion, campo in enumerate(CAMPOS[tipo], start=1):
        celda = hoja.cell(row=1, column=posicion, value=campo.encabezado)
        celda.font = negrita
        hoja.column_dimensions[celda.column_letter].width = max(16, len(campo.encabezado) + 4)
    ayuda = libro.create_sheet("Instrucciones")
    ayuda.append(["Columna", "¿Obligatoria?", "Qué poner"])
    for celda in ayuda[1]:
        celda.font = negrita
    for campo in CAMPOS[tipo]:
        ayuda.append([campo.encabezado, "Sí" if campo.obligatorio else "No", campo.ayuda])
    ayuda.column_dimensions["A"].width = 22
    ayuda.column_dimensions["C"].width = 70
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
