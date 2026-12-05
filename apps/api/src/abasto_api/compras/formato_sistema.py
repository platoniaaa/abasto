"""Las OC «en formato para tu sistema» (bloque 5, decisión del fundador): una fila por línea, con columnas estables, para
cargar las órdenes aprobadas en el sistema de compras o contabilidad de la empresa.

- Sale en CSV, Excel o JSON, de una OC o de un lote (rango de fechas, con filtro de sucursal y proveedor).
- El Administrador configura por empresa los nombres y el orden de las columnas, el separador del CSV, el formato de fecha, el
  separador decimal y si va encabezado (`empresa.formato_oc_sistema`; nulo = los valores de Chile). El JSON no usa esa
  configuración: claves fijas, fechas ISO y números como texto con punto.
- Los códigos son los del cliente (los de sus planillas). Si falta un dato (RUT del proveedor, código del producto en el
  proveedor), la fila sale igual con un aviso: nunca se pierde una línea en silencio. Montos y cantidades salen tal cual de la OC.
- La columna Aviso siempre va (se puede renombrar y mover, no quitar): así el CSV nunca sale con datos faltantes sin decirlo.
- Contra fórmulas: en el CSV, un texto que empieza con `= + - @` lleva un apóstrofo delante (con aviso) y toda celda con
  `; , TAB CR LF` va entre comillas; en el Excel la celda se marca como texto y el valor no cambia. Los caracteres de control
  que rompen un Excel se quitan, con aviso.

El motor no participa (no se recalcula nada) y la IA tampoco.
"""

import io
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Annotated, Any, Final, Literal, get_args
from uuid import UUID

from openpyxl import Workbook
from openpyxl.styles import Font
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras.servicio import RECORTE_DE_ORDENES
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.revision_fila import ModeloEditable
from abasto_api.seguridad_celdas import (
    empieza_como_formula,
    sin_caracteres_de_control,
    texto_seguro_al_inicio,
    tiene_caracteres_de_control,
)

# ----------------------------------------------------------------------------------------------------------------- configuración

ClaveColumna = Literal[
    "numero_oc",
    "fecha_oc",
    "sucursal_codigo",
    "sucursal_nombre",
    "proveedor_rut",
    "proveedor_codigo",
    "proveedor_nombre",
    "producto_codigo",
    "codigo_proveedor",
    "descripcion",
    "unidad",
    "cantidad",
    "precio_unitario_neto",
    "total_neto",
    "fecha_esperada",
    "tipo_linea",
    "observacion",
    "aviso",
]
CLAVES: Final[tuple[str, ...]] = get_args(ClaveColumna)
OBLIGATORIAS: Final = ("numero_oc", "producto_codigo", "cantidad", "aviso")
"""La columna Aviso es obligatoria: es la única forma de que el CSV diga qué le falta a una línea (regla 4 de la decisión)."""
_NUMERICAS: Final = frozenset({"cantidad", "precio_unitario_neto", "total_neto"})
_FECHAS: Final = frozenset({"fecha_oc", "fecha_esperada"})
LARGO_NOMBRE_MAX: Final = 40

TEXTO_CONFLICTO = "Otra persona cambió este formato recién. Revisa y vuelve a guardar."
TEXTO_COMA_Y_COMA = "Si separas las columnas con coma, los decimales deben ir con punto."
TEXTO_FALTAN_COLUMNAS = "Faltan columnas: N° OC, Código producto, Cantidad y Aviso siempre van en el archivo."


def _sin_saltos(nombre: str) -> str:
    if any(ord(c) < 32 for c in nombre):
        raise ValueError("El nombre de una columna no puede tener saltos de línea ni caracteres invisibles.")
    return nombre


class ColumnaFormatoOC(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clave: ClaveColumna
    nombre: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=LARGO_NOMBRE_MAX),
        AfterValidator(_sin_saltos),
    ]
    """Cómo se llama la columna en el archivo (de 1 a 40 caracteres)."""


class FormatoOC(BaseModel):
    """Cómo salen las OC «para tu sistema» en CSV y Excel."""

    model_config = ConfigDict(extra="forbid")

    plantilla: Literal["chile", "generica"]
    columnas: Annotated[list[ColumnaFormatoOC], Field(min_length=len(OBLIGATORIAS), max_length=len(CLAVES))]
    """Las que salen, en este orden; `numero_oc`, `producto_codigo`, `cantidad` y `aviso` son obligatorias."""
    separador: Literal[";", ","]
    formato_fecha: Literal["dd-mm-aaaa", "aaaa-mm-dd"]
    separador_decimal: Literal[",", "."]
    encabezado: bool


def problema_del_formato(formato: FormatoOC) -> str | None:
    """Lo que impide usar el formato, en palabras para la persona; `None` si sirve. Va aparte del modelo para que el 422
    lleve este texto (los mensajes de Pydantic no llegan a la persona)."""
    claves = [c.clave for c in formato.columnas]
    repetidas = [c for c in CLAVES if claves.count(c) > 1]  # type: ignore[arg-type]
    if repetidas:
        nombre = next(c.nombre for c in formato.columnas if c.clave == repetidas[0])
        return f"La columna «{nombre}» está repetida: cada columna va una vez."
    if any(c not in claves for c in OBLIGATORIAS):
        return TEXTO_FALTAN_COLUMNAS
    vistos: set[str] = set()
    for columna in formato.columnas:
        nombre = columna.nombre.strip().casefold()
        if nombre in vistos:
            return (
                f"Dos columnas se llaman «{columna.nombre}». Ponle un nombre distinto a cada una para que tu sistema no las "
                "confunda."
            )
        vistos.add(nombre)
    if formato.separador == "," and formato.separador_decimal == ",":
        return TEXTO_COMA_Y_COMA
    return None


_NOMBRES_CHILE: Final[dict[str, str]] = {
    "numero_oc": "N° OC",
    "fecha_oc": "Fecha OC",
    "sucursal_codigo": "Código sucursal",
    "sucursal_nombre": "Sucursal",
    "proveedor_rut": "RUT proveedor",
    "proveedor_codigo": "Código proveedor",
    "proveedor_nombre": "Proveedor",
    "producto_codigo": "Código producto",
    # El código del producto en el catálogo del proveedor; «Código proveedor» es el código del proveedor mismo.
    "codigo_proveedor": "Código del producto en el proveedor",
    "descripcion": "Descripción",
    "unidad": "Unidad",
    "cantidad": "Cantidad",
    "precio_unitario_neto": "Precio unitario neto",
    "total_neto": "Total neto",
    "fecha_esperada": "Fecha esperada",
    "tipo_linea": "Tipo de línea",
    "observacion": "Observación",
    "aviso": "Aviso",
}

PLANTILLA_CHILE: Final = FormatoOC(
    plantilla="chile",
    columnas=[ColumnaFormatoOC(clave=c, nombre=_NOMBRES_CHILE[c]) for c in CLAVES],  # type: ignore[arg-type]
    separador=";",
    formato_fecha="dd-mm-aaaa",
    separador_decimal=",",
    encabezado=True,
)
"""Por defecto: punto y coma, dd-mm-aaaa y coma decimal, como abre Excel en Chile."""

PLANTILLA_GENERICA: Final = FormatoOC(
    plantilla="generica",
    columnas=[ColumnaFormatoOC(clave=c, nombre=c) for c in CLAVES],  # type: ignore[arg-type]
    separador=",",
    formato_fecha="aaaa-mm-dd",
    separador_decimal=".",
    encabezado=True,
)
"""Para sistemas que leen CSV «internacional»: coma, fechas ISO, punto decimal y las claves como nombres. No nombra sistemas."""


class Plantillas(BaseModel):
    chile: FormatoOC
    generica: FormatoOC


class FormatoSalida(ModeloEditable):
    formato: FormatoOC
    es_por_defecto: bool
    """`true` si la empresa no ha guardado un formato propio (se usa el de Chile)."""
    plantillas: Plantillas


class CambioFormato(ModeloEntrada):
    formato: FormatoOC | None
    """El formato completo; `null` vuelve a la plantilla de Chile."""


async def _fila_formato(sesion: AsyncSession, *, bloquear: bool = False) -> Any:
    consulta = (
        "SELECT id, formato_oc_sistema, formato_oc_sistema_revision AS revision FROM abasto.empresa "
        "WHERE id = app.empresa_actual()"
    )
    fila = (await sesion.execute(text(consulta + (" FOR UPDATE" if bloquear else "")))).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


def _de_la_base(guardado: dict[str, Any] | None) -> FormatoOC:
    """El formato guardado; si es nulo o ya no se puede leer (por ejemplo, tras un cambio de versión), el de Chile."""
    if guardado is None:
        return PLANTILLA_CHILE
    columnas = guardado.get("columnas")
    if isinstance(columnas, list) and not any(isinstance(c, dict) and c.get("clave") == "aviso" for c in columnas):
        # Guardado antes de que la columna Aviso fuera obligatoria: se agrega al final, sin perder el resto del formato.
        nombre = "aviso" if guardado.get("plantilla") == "generica" else _NOMBRES_CHILE["aviso"]
        guardado = {**guardado, "columnas": [*columnas, {"clave": "aviso", "nombre": nombre}]}
    try:
        formato = FormatoOC.model_validate(guardado)
    except ValueError:
        return PLANTILLA_CHILE
    return PLANTILLA_CHILE if problema_del_formato(formato) else formato


def _salida(fila: Any) -> FormatoSalida:
    return FormatoSalida(
        formato=_de_la_base(fila.formato_oc_sistema),
        es_por_defecto=fila.formato_oc_sistema is None,
        plantillas=Plantillas(chile=PLANTILLA_CHILE, generica=PLANTILLA_GENERICA),
        revision=int(fila.revision),
    )


async def ver_formato(sesion: AsyncSession) -> FormatoSalida:
    return _salida(await _fila_formato(sesion))


async def leer_formato(sesion: AsyncSession) -> FormatoOC:
    """El formato con que salen las descargas de la empresa."""
    return _de_la_base((await _fila_formato(sesion)).formato_oc_sistema)


async def cambiar_formato(sesion: AsyncSession, revision: int, cambio: CambioFormato) -> FormatoSalida:
    """Guarda el formato entero (o vuelve al de Chile con `null`). Sin cambio real no toca la fila ni audita."""
    actual = await _fila_formato(sesion, bloquear=True)
    if int(actual.revision) != revision:
        raise ErrorAbasto(
            CodigoError.REVISION_DESACTUALIZADA, mensaje=TEXTO_CONFLICTO, detalle={"revision_actual": int(actual.revision)}
        )
    if cambio.formato is not None and (problema := problema_del_formato(cambio.formato)):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=problema)
    nuevo = None if cambio.formato is None else cambio.formato.model_dump(mode="json")
    if nuevo == actual.formato_oc_sistema:
        return _salida(actual)
    await sesion.execute(
        text(
            "UPDATE abasto.empresa SET formato_oc_sistema = CAST(:v AS jsonb), "
            "formato_oc_sistema_revision = formato_oc_sistema_revision + 1 WHERE id = app.empresa_actual()"
        ),
        {"v": None if nuevo is None else json.dumps(nuevo, ensure_ascii=False)},
    )
    await registrar_auditoria(
        sesion,
        AccionAuditada.EMPRESA_DATOS_ACTUALIZADOS,
        "empresa",
        actual.id,
        {"formato_oc_sistema": actual.formato_oc_sistema},
        {"formato_oc_sistema": nuevo},
    )
    return _salida(await _fila_formato(sesion))


# ------------------------------------------------------------------------------------------------------------------------ datos

ESTADOS_DESCARGABLES: Final = ("aprobada", "enviada", "recepcion_parcial", "cerrada", "cerrada_con_faltante")
"""Los de 04 RF-COM-009.CA1: una OC aprobada o que ya siguió su camino."""
TOPE_DIAS: Final = 92
TOPE_LINEAS: Final = 20_000

TEXTO_NO_APROBADA = "Esta OC todavía no está aprobada."
TEXTO_ANULADA = "Esta OC está anulada."
TEXTO_DEMASIADAS = "Son demasiadas órdenes para un solo archivo. Elige un rango de fechas más corto."
TEXTO_SIN_ORDENES = "No hay órdenes aprobadas en ese rango."
TEXTO_SIN_ORDENES_ENCARGADO = " (solo se buscan las de tus sucursales)"

AVISO_SIN_RUT: Final = "Falta el RUT del proveedor"
AVISO_SIN_CODIGO_PROVEEDOR: Final = "Falta el código del proveedor para este producto"
AVISO_FORMULA: Final = (
    "Un texto empieza con = + - o @ y se le puso un apóstrofo delante para que tu planilla no lo tome como fórmula"
)
AVISO_CONTROL: Final = "Se quitaron caracteres invisibles que tu planilla no acepta"
_SEPARADOR_AVISOS: Final = " · "
_PRIORIDAD: Final[dict[str, int]] = {AVISO_FORMULA: 0, AVISO_CONTROL: 1, AVISO_SIN_RUT: 2, AVISO_SIN_CODIGO_PROVEEDOR: 3}
"""Primero lo que cambió un texto del archivo, después los datos que faltan (el código del proveedor es opcional)."""
_TEXTOS: Final = (
    "sucursal_codigo",
    "sucursal_nombre",
    "proveedor_rut",
    "proveedor_codigo",
    "proveedor_nombre",
    "producto_codigo",
    "codigo_proveedor",
    "descripcion",
    "unidad",
    "observacion",
)


@dataclass(frozen=True)
class FilaSistema:
    """Una línea de OC tal como sale en el archivo: los datos vienen tal cual de la OC, sin recalcular."""

    numero_oc: int
    fecha_oc: date
    sucursal_codigo: str
    sucursal_nombre: str
    proveedor_rut: str | None
    proveedor_codigo: str
    proveedor_nombre: str
    producto_codigo: str
    codigo_proveedor: str | None
    descripcion: str
    unidad: str
    cantidad: Decimal
    precio_unitario_neto: Decimal
    total_neto: Decimal
    fecha_esperada: date | None
    observacion: str | None
    avisos: tuple[str, ...] = field(default=())
    """Los datos que faltan (la fila sale igual)."""
    tipo_linea: str = "reposicion"
    """`reposicion`, `calzada` o `pedido_sucursal` (04 RF-COM-037 y RF-COM-036). Sale una fila por línea de la OC, aunque el
    PDF y el Excel para el proveedor sumen por producto: el sistema de la pyme ve a qué va cada parte, sin la referencia del
    cliente."""

    def avisos_de_planilla(self, *, apostrofo: bool, claves: Sequence[str] = CLAVES) -> tuple[str, ...]:
        """Los avisos del CSV (`apostrofo=True`) o el Excel, mirando solo los textos de las columnas que salen (`claves`):
        primero lo que cambió en el archivo (apóstrofo, caracteres invisibles) y después los datos que faltan."""
        textos = [t for t in (getattr(self, c) for c in _TEXTOS if c in claves) if t]
        cambios: list[str] = []
        if apostrofo and any(empieza_como_formula(sin_caracteres_de_control(t)) for t in textos):
            cambios.append(AVISO_FORMULA)
        if any(tiene_caracteres_de_control(t) for t in textos):
            cambios.append(AVISO_CONTROL)
        return (*cambios, *self.avisos)


def avisos_de_datos(rut: str | None, codigo_proveedor: str | None) -> tuple[str, ...]:
    avisos = []
    if not rut:
        avisos.append(AVISO_SIN_RUT)
    if not codigo_proveedor:
        avisos.append(AVISO_SIN_CODIGO_PROVEEDOR)
    return tuple(avisos)


_LINEAS_SISTEMA: Final = """
    SELECT o.id AS orden_id, o.numero,
           (coalesce(o.aprobada_en, o.creado_en) AT TIME ZONE 'America/Santiago')::date AS fecha_oc,
           s.codigo AS sucursal_codigo, s.nombre AS sucursal_nombre,
           pv.rut AS proveedor_rut, pv.codigo AS proveedor_codigo, pv.nombre AS proveedor_nombre,
           p.codigo AS producto_codigo, pp.codigo_proveedor, coalesce(p.descripcion, '') AS descripcion,
           p.unidad_base AS unidad, l.cantidad, l.costo_unitario_clp, l.monto_linea_clp,
           coalesce(l.fecha_esperada, o.proveedor_fecha_entrega) AS fecha_esperada, l.motivo_cambio,
           l.tipo_linea
      FROM abasto.orden_compra o
      JOIN abasto.orden_compra_linea l ON l.orden_compra_id = o.id
      JOIN abasto.producto p ON p.id = l.producto_id
      JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
      JOIN abasto.sucursal s ON s.id = o.sucursal_destino_id
      -- El código del producto en el proveedor de la OC: uno solo, para no duplicar la línea si hubiera dos vínculos.
      LEFT JOIN LATERAL (
        SELECT x.codigo_proveedor FROM abasto.producto_proveedor x
         WHERE x.producto_id = l.producto_id AND x.proveedor_id = o.proveedor_id AND x.eliminado_en IS NULL
         ORDER BY x.codigo_proveedor IS NULL, x.es_principal DESC, x.creado_en
         LIMIT 1
      ) pp ON true
     WHERE o.estado IN ('aprobada', 'enviada', 'recepcion_parcial', 'cerrada', 'cerrada_con_faltante')
"""
_ORDEN: Final = " ORDER BY o.numero, p.codigo, l.tipo_linea <> 'reposicion', l.tipo_linea, l.id"


def _fila(x: Any) -> FilaSistema:
    return FilaSistema(
        numero_oc=int(x.numero),
        fecha_oc=x.fecha_oc,
        sucursal_codigo=x.sucursal_codigo,
        sucursal_nombre=x.sucursal_nombre,
        proveedor_rut=x.proveedor_rut,
        proveedor_codigo=x.proveedor_codigo,
        proveedor_nombre=x.proveedor_nombre,
        producto_codigo=x.producto_codigo,
        codigo_proveedor=x.codigo_proveedor,
        descripcion=x.descripcion,
        unidad=x.unidad,
        cantidad=x.cantidad,
        precio_unitario_neto=x.costo_unitario_clp,
        total_neto=x.monto_linea_clp,
        fecha_esperada=x.fecha_esperada,
        observacion=x.motivo_cambio,
        avisos=avisos_de_datos(x.proveedor_rut, x.codigo_proveedor),
        tipo_linea=x.tipo_linea,
    )


@dataclass(frozen=True)
class OrdenSistema:
    numero: int
    filas: list[FilaSistema]


async def filas_de_orden(sesion: AsyncSession, orden_id: UUID) -> OrdenSistema:
    """Las líneas de una OC descargable. 404 si no se ve (otra empresa o, para el Encargado, otra sucursal); 409 si no está
    aprobada o está anulada. Una OC importada desde el sistema del cliente (`origen = 'externa'`) también se puede bajar."""
    fila = (await sesion.execute(text("SELECT numero, estado FROM abasto.orden_compra WHERE id = :id"), {"id": orden_id})).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if fila.estado == "anulada":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=TEXTO_ANULADA)
    if fila.estado not in ESTADOS_DESCARGABLES:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=TEXTO_NO_APROBADA)
    lineas = await sesion.execute(text(_LINEAS_SISTEMA + " AND o.id = :id" + _ORDEN), {"id": orden_id})
    return OrdenSistema(int(fila.numero), [_fila(x) for x in lineas])


def rango_santiago(desde: date, hasta: date) -> tuple[datetime, datetime]:
    """`[desde 00:00, hasta + 1 00:00)` en hora de Santiago."""
    return (
        datetime.combine(desde, time(), tzinfo=ZONA_SANTIAGO),
        datetime.combine(hasta + timedelta(days=1), time(), tzinfo=ZONA_SANTIAGO),
    )


def validar_rango(desde: date, hasta: date) -> None:
    if desde > hasta:
        raise ErrorAbasto(
            CodigoError.VALIDACION,
            mensaje="La fecha de inicio debe ser anterior a la de término.",
            detalle={"motivo": "rango_invertido"},
        )
    if (hasta - desde).days + 1 > TOPE_DIAS:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El rango máximo es de 3 meses.", detalle={"motivo": "rango_largo"})


async def filas_de_lote(
    sesion: AsyncSession,
    desde: date,
    hasta: date,
    sucursal_id: UUID | None,
    proveedor_id: UUID | None,
    historial_desde: date | None,
) -> list[FilaSistema]:
    """Las líneas de las OC descargables cuya fecha (aprobación o, si falta, creación) cae en el rango, en hora de Santiago.

    Deja fuera las importadas desde el sistema del cliente (reimportarlas las duplicaría) y respeta el historial visible del
    plan (`historial_desde`). La RLS recorta al Encargado a sus sucursales. Más de 20.000 líneas: 422 con el texto del tope.
    """
    validar_rango(desde, hasta)
    inicio, fin = rango_santiago(desde, hasta)
    filtros = [
        "coalesce(o.aprobada_en, o.creado_en) >= :inicio",
        "coalesce(o.aprobada_en, o.creado_en) < :fin",
        "o.origen <> 'externa'",
    ]
    parametros: dict[str, Any] = {"inicio": inicio, "fin": fin, "tope": TOPE_LINEAS + 1}
    if sucursal_id is not None:
        filtros.append("o.sucursal_destino_id = :sucursal")
        parametros["sucursal"] = sucursal_id
    if proveedor_id is not None:
        filtros.append("o.proveedor_id = :proveedor")
        parametros["proveedor"] = proveedor_id
    if historial_desde is not None:
        filtros.append(RECORTE_DE_ORDENES)
        parametros["desde"] = historial_desde
    consulta = _LINEAS_SISTEMA + "".join(f" AND {f}" for f in filtros) + _ORDEN + " LIMIT :tope"
    filas = [_fila(x) for x in await sesion.execute(text(consulta), parametros)]
    if len(filas) > TOPE_LINEAS:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_DEMASIADAS, detalle={"motivo": "demasiadas"})
    return filas


def cuantas_ordenes(filas: Sequence[FilaSistema]) -> int:
    return len({f.numero_oc for f in filas})


def cuantas_con_aviso(filas: Sequence[FilaSistema], formato_archivo: str, formato: FormatoOC) -> int:
    """Las líneas que salen con aviso en ese archivo (el JSON no cambia textos: solo cuentan los datos que faltan)."""
    if formato_archivo == "json":
        return sum(1 for f in filas if f.avisos)
    claves = [c.clave for c in formato.columnas]
    return sum(1 for f in filas if f.avisos_de_planilla(apostrofo=formato_archivo == "csv", claves=claves))


# ------------------------------------------------------------------------------------------------------------------- escritores


def _numero(valor: Decimal, separador_decimal: str) -> str:
    """Sin ceros sobrantes ni notación científica: `12.500` → `12,5`, `10` → `10`."""
    texto = format(valor.normalize(), "f")
    return texto.replace(".", separador_decimal) if separador_decimal != "." else texto


def _fecha(valor: date | None, formato: str) -> str:
    if valor is None:
        return ""
    return valor.strftime("%d-%m-%Y" if formato == "dd-mm-aaaa" else "%Y-%m-%d")


def _texto(valor: Any) -> str:
    return "" if valor is None else sin_caracteres_de_control(str(valor))


TEXTO_TIPO_LINEA: Final[dict[str, str]] = {
    "reposicion": "Reposición",
    "calzada": "Para cliente",
    "pedido_sucursal": "Pedido de sucursal",
}
"""La columna «Tipo de línea» en el CSV y el Excel; el JSON lleva la clave (`reposicion`, `calzada`, `pedido_sucursal`)."""


def _valor(fila: FilaSistema, clave: str, avisos: tuple[str, ...]) -> Any:
    if clave == "aviso":
        return _SEPARADOR_AVISOS.join(avisos)
    if clave == "tipo_linea":
        return TEXTO_TIPO_LINEA.get(fila.tipo_linea, fila.tipo_linea)
    return getattr(fila, clave)


_A_COMILLAS: Final = frozenset(';,"\t\r\n')


def _celda_csv(texto: str) -> str:
    """Entre comillas toda celda con `; , " TAB CR LF` (con cualquiera de los dos separadores), para que ninguna planilla la
    parta y un signo a mitad del texto no quede al comienzo de otra celda."""
    if any(c in _A_COMILLAS for c in texto):
        return '"' + texto.replace('"', '""') + '"'
    return texto


def a_csv(filas: Sequence[FilaSistema], formato: FormatoOC) -> bytes:
    """CSV con BOM UTF-8 y CRLF, con el separador, las fechas y los decimales de la empresa; textos a prueba de fórmulas."""
    claves = [c.clave for c in formato.columnas]
    renglones: list[str] = []
    if formato.encabezado:
        renglones.append(formato.separador.join(_celda_csv(texto_seguro_al_inicio(c.nombre)) for c in formato.columnas))
    for fila in filas:
        avisos = fila.avisos_de_planilla(apostrofo=True, claves=claves)
        celdas: list[str] = []
        for columna in formato.columnas:
            valor = _valor(fila, columna.clave, avisos)
            if columna.clave in _NUMERICAS:
                celdas.append(_numero(valor, formato.separador_decimal))
            elif columna.clave in _FECHAS:
                celdas.append(_fecha(valor, formato.formato_fecha))
            elif columna.clave == "numero_oc":
                celdas.append(str(valor))
            else:
                celdas.append(_celda_csv(texto_seguro_al_inicio(_texto(valor))))
        renglones.append(formato.separador.join(celdas))
    return ("﻿" + "".join(r + "\r\n" for r in renglones)).encode("utf-8")


_FORMATO_FECHA_EXCEL: Final = {"dd-mm-aaaa": "DD-MM-YYYY", "aaaa-mm-dd": "YYYY-MM-DD"}


def _texto_excel(hoja: Any, fila: int, columna: int, valor: Any) -> Any:
    """Una celda de texto: marcada como texto, así la planilla no la lee como fórmula y el valor sale tal cual."""
    celda = hoja.cell(row=fila, column=columna, value=_texto(valor))
    celda.data_type = "s"
    return celda


def a_xlsx(filas: Sequence[FilaSistema], formato: FormatoOC) -> bytes:
    """Hoja «Órdenes» con las columnas de la empresa (números como número, fechas como fecha, códigos como texto) y hoja «Avisos»
    con un resumen por tipo de aviso y, debajo, el detalle (primero lo que cambió en el archivo, después los datos que faltan).

    Las cantidades y montos van como `Decimal`: openpyxl escribe su texto sin pasar por `float`, así que no pierden precisión.
    """
    claves = [c.clave for c in formato.columnas]
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.title = "Órdenes"
    negrita = Font(bold=True)
    fila_excel = 1
    if formato.encabezado:
        for posicion, columna in enumerate(formato.columnas, start=1):
            celda = _texto_excel(hoja, 1, posicion, columna.nombre)
            celda.font = negrita
            hoja.column_dimensions[celda.column_letter].width = max(12, min(40, len(columna.nombre) + 4))
        fila_excel = 2
    formato_fecha = _FORMATO_FECHA_EXCEL[formato.formato_fecha]
    detalle: list[tuple[int, int, str, str]] = []
    for fila in filas:
        avisos = fila.avisos_de_planilla(apostrofo=False, claves=claves)
        detalle.extend((_PRIORIDAD.get(a, 9), fila.numero_oc, fila.producto_codigo, a) for a in avisos)
        for posicion, columna in enumerate(formato.columnas, start=1):
            valor = _valor(fila, columna.clave, avisos)
            if columna.clave in _NUMERICAS or columna.clave == "numero_oc":
                hoja.cell(row=fila_excel, column=posicion, value=valor)
            elif columna.clave in _FECHAS:
                celda = hoja.cell(row=fila_excel, column=posicion, value=valor)
                if valor is not None:
                    celda.number_format = formato_fecha
            else:
                _texto_excel(hoja, fila_excel, posicion, valor)
        fila_excel += 1
    hoja_avisos = libro.create_sheet("Avisos")
    if detalle:
        detalle.sort(key=lambda d: d[:3])
        conteo: dict[str, int] = {}
        for _, _, _, aviso in detalle:
            conteo[aviso] = conteo.get(aviso, 0) + 1
        hoja_avisos.append(["Resumen"])
        hoja_avisos.append(["Aviso", "Líneas"])
        for aviso, lineas in sorted(conteo.items(), key=lambda par: _PRIORIDAD.get(par[0], 9)):
            hoja_avisos.append([aviso, lineas])
        hoja_avisos.append([])
        hoja_avisos.append(["N° OC", "Código producto", "Aviso"])
        for numero_fila in (1, 2, hoja_avisos.max_row):
            for celda in hoja_avisos[numero_fila]:
                celda.font = negrita
        for _, numero, codigo, aviso in detalle:
            hoja_avisos.append([numero])
            _texto_excel(hoja_avisos, hoja_avisos.max_row, 2, codigo)
            _texto_excel(hoja_avisos, hoja_avisos.max_row, 3, aviso)
        hoja_avisos.column_dimensions["A"].width = 50
        hoja_avisos.column_dimensions["B"].width = 22
        hoja_avisos.column_dimensions["C"].width = 90
    else:
        hoja_avisos.append(["Todas las líneas salieron completas."])
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _decimal_json(valor: Decimal) -> str:
    return format(valor.normalize(), "f")


def a_json(filas: Sequence[FilaSistema], ahora: datetime | None = None) -> bytes:
    """El JSON fijo (no usa la configuración de la empresa): fechas ISO y cantidades y montos como texto decimal con punto."""
    ordenes: list[dict[str, Any]] = []
    actual: dict[str, Any] | None = None
    for fila in filas:
        if actual is None or actual["numero_oc"] != fila.numero_oc:
            actual = {
                "numero_oc": fila.numero_oc,
                "fecha_oc": fila.fecha_oc.isoformat(),
                "sucursal": {"codigo": fila.sucursal_codigo, "nombre": fila.sucursal_nombre},
                "proveedor": {"rut": fila.proveedor_rut, "codigo": fila.proveedor_codigo, "nombre": fila.proveedor_nombre},
                "lineas": [],
            }
            ordenes.append(actual)
        actual["lineas"].append(
            {
                "producto_codigo": fila.producto_codigo,
                "codigo_proveedor": fila.codigo_proveedor,
                "descripcion": fila.descripcion,
                "unidad": fila.unidad,
                "cantidad": _decimal_json(fila.cantidad),
                "precio_unitario_neto": _decimal_json(fila.precio_unitario_neto),
                "total_neto": _decimal_json(fila.total_neto),
                "fecha_esperada": None if fila.fecha_esperada is None else fila.fecha_esperada.isoformat(),
                "tipo_linea": fila.tipo_linea,
                "observacion": fila.observacion,
                "avisos": list(fila.avisos),
            }
        )
    documento = {
        "generado_en": (ahora or datetime.now(ZONA_SANTIAGO)).isoformat(),
        "ordenes": ordenes,
        "avisos": sum(1 for f in filas if f.avisos),
    }
    return json.dumps(documento, ensure_ascii=False, indent=2).encode("utf-8")


FormatoArchivo = Literal["csv", "xlsx", "json"]
TIPO_DE_CONTENIDO: Final[dict[str, str]] = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "json": "application/json",
}


def archivo(filas: Sequence[FilaSistema], formato_archivo: FormatoArchivo, formato: FormatoOC) -> bytes:
    if formato_archivo == "csv":
        return a_csv(filas, formato)
    if formato_archivo == "xlsx":
        return a_xlsx(filas, formato)
    return a_json(filas)
