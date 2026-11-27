"""La vista de Ventas (especificación del 26-11-2026, secciones 4, 5.2 y 6).

Solo `SELECT`: quien llama abre la transacción con `abrir_lectura`, así las filas, el resumen, los totales, los huecos y la
frescura salen de la misma foto de la base. Todo número lo calcula la API o la base: las sumas en `numeric`, y pasan a `float`
solo al serializar. El historial visible del plan recorta aquí la vista, aunque se pida antes; la base guarda todo.

Dos grupos de sucursales. Las *elegidas* (activas y visibles, o las pedidas entre ellas) deciden la cobertura: el 0 frente a
`Sin datos`, la marca `incompleto` y los huecos. Las *inactivas* visibles solo suman lo que tienen, y solo cuando no se eligió
ninguna sucursal: así el total cuadra con lo cargado. La tabla `sucursal` no se filtra por sucursal en la base: lo que parte de
ella lleva `app.sucursal_permitida`.
"""

import calendar
import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    ColumnElement,
    Integer,
    Numeric,
    Text,
    Uuid,
    case,
    column,
    func,
    literal_column,
    select,
    table,
    text,
    true,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import CTE

from abasto_api import planes
from abasto_api.claves import ClavesPlataforma
from abasto_api.compras.frescura import Frescura, FrescuraSucursal, frescura
from abasto_api.compras.motor_entrada import calendarios
from abasto_api.compras.ver import Historial
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_CAMPO
from abasto_api.esquemas.base import ModeloSalida
from abasto_api.esquemas.tipos import Instante
from abasto_api.paginacion import (
    MAX_VALORES_POR_FILTRO,
    EspecificacionLista,
    ParametrosLista,
    RespuestaLista,
    aplicar_a_filtradas,
    armar_pagina,
    filas_de_la_pagina,
    filtrada,
    leer_parametros,
    orden_de,
)
from abasto_motor.calendario import Calendario, sumar_meses

MESES_POR_DEFECTO: Final = 3
MAXIMO_DE_MESES: Final = 12
"""Período por meses completos, hasta 12 por consulta (5.2)."""
MAXIMO_DE_MESES_VARIAS_SUCURSALES: Final = 6
"""Con más de una sucursal en la suma se muestran los últimos 6 meses del período (T12): medido a escala (5.000 productos,
10 sucursales), 12 meses tardan 7 s aun con la política de sucursal optimizada; la meta es 5 s."""
TEXTO_VARIAS_SUCURSALES: Final = (
    "Con varias sucursales se muestran hasta {maximo} meses: de {desde} a {hasta}. "
    "Para ver hasta {meses} meses, elige una sucursal."
)
_MESES_EN_TEXTO: Final = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip
MAXIMO_DE_FECHAS_DE_HUECO: Final = 31
TEXTO_TOTALES_RECORTADOS: Final = "Totales desde el {desde}. Tu plan muestra los últimos {meses} meses."
TEXTO_FUERA_DEL_PLAN: Final = "Ese período está fuera de los {meses} meses que muestra tu plan. Tus datos siguen guardados."


class CeldaMes(ModeloSalida):
    mes: str
    netas: float | None
    """Nulo es `Sin datos`: el producto no tiene filas y no todas las sucursales elegidas tienen ventas cargadas ese mes."""
    devoluciones: float | None
    devoluciones_solo_diarias: bool
    """Las devoluciones suman solo las ventas diarias: hay además ventas informadas por mes, que llegan en neto."""
    incompleto: bool


class FilaVentas(ModeloSalida):
    producto_id: UUID
    codigo: str
    descripcion: str | None
    unidad: str
    eliminado: bool
    meses: list[CeldaMes]
    netas: float
    devoluciones: float | None
    devoluciones_solo_diarias: bool


class TotalUnidadVentas(ModeloSalida):
    unidad: str
    netas: float
    devoluciones: float | None
    devoluciones_solo_diarias: bool


class ResumenMes(ModeloSalida):
    mes: str
    sucursal_id: UUID
    sucursal: str
    sucursal_inactiva: bool
    unidad: str | None
    netas: float | None
    devoluciones: float | None
    devoluciones_solo_diarias: bool
    incompleto: bool


class Hueco(ModeloSalida):
    sucursal_id: UUID
    sucursal: str
    dias: int
    fechas: list[date]
    """Las primeras 31; `mas` es cuántas quedan fuera de la lista."""
    mas: int


class VentasSalida(RespuestaLista[FilaVentas]):
    periodo_desde: date
    periodo_hasta: date
    datos_desde: date | None
    datos_hasta: date | None
    resumen: list[ResumenMes]
    totales: list[TotalUnidadVentas]
    huecos: list[Hueco]
    hay_mensuales: bool
    historial: Historial
    frescura: Frescura
    aviso_periodo: str | None
    """Si el período pedido se recortó por sumar varias sucursales, el texto que lo explica; si no, null."""


class FilaVentaProducto(ModeloSalida):
    granularidad: Literal["dia", "mes"]
    fecha: date
    """El día de la venta; en una informada por mes, el día 1 de ese mes."""
    sucursal_id: UUID
    sucursal: str
    sucursal_inactiva: bool
    netas: float
    devoluciones: float | None
    cargado_en: Instante


class VentaProductoSalida(ModeloSalida):
    producto_id: UUID
    codigo: str
    descripcion: str | None
    unidad: str
    eliminado: bool
    filas: list[FilaVentaProducto]
    netas: float
    devoluciones: float | None
    devoluciones_solo_diarias: bool
    huecos: list[Hueco]
    historial: Historial
    frescura: Frescura
    periodo_desde: date
    periodo_hasta: date
    datos_hasta: date | None
    """Como en la lista: hasta qué día hay ventas en las sucursales elegidas, para avisar el mes en curso."""


# --- Parámetros --------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class PeriodoPedido:
    """Meses completos: del día 1 de `desde` al último día de `hasta`."""

    desde: date
    hasta: date

    @property
    def meses(self) -> list[date]:
        """El día 1 de cada mes del período."""
        cuantos = (self.hasta.year - self.desde.year) * 12 + self.hasta.month - self.desde.month + 1
        return [date(*sumar_meses(self.desde.year, self.desde.month, i), 1) for i in range(cuantos)]

    @property
    def ultimo_dia(self) -> date:
        return date(self.hasta.year, self.hasta.month, calendar.monthrange(self.hasta.year, self.hasta.month)[1])


def _nombre_del_mes(mes: date) -> str:
    return f"{mes.year:04d}-{mes.month:02d}"


def _mes_en_texto(mes: date) -> str:
    return f"{_MESES_EN_TEXTO[mes.month - 1]} {mes.year}"


def _invalido(campo: str, codigo: CodigoCampo) -> CampoInvalido:
    return CampoInvalido(campo=campo, codigo=codigo, mensaje=MENSAJE_POR_CAMPO[codigo])


def _mes(consulta: Mapping[str, str], nombre: str, errores: list[CampoInvalido]) -> date | None:
    texto = consulta.get(nombre)
    if texto is None:
        return None
    partes = re.fullmatch(r"([0-9]{4})-([0-9]{2})", texto)
    if partes is not None:
        try:
            return date(int(partes[1]), int(partes[2]), 1)
        except ValueError:
            pass
    errores.append(_invalido(nombre, CodigoCampo.FORMATO_INVALIDO))
    return None


def _periodo(consulta: Mapping[str, str], hoy: date, errores: list[CampoInvalido]) -> PeriodoPedido:
    """`mes_desde` y `mes_hasta` (AAAA-MM). Sin `mes_hasta`, el mes en curso; sin `mes_desde`, los 3 meses que terminan en
    `mes_hasta`."""
    antes = len(errores)
    desde, hasta = _mes(consulta, "mes_desde", errores), _mes(consulta, "mes_hasta", errores)
    en_curso = hoy.replace(day=1)
    if len(errores) > antes:
        return PeriodoPedido(en_curso, en_curso)
    hasta = hasta or en_curso
    if desde is None:
        anio, mes = sumar_meses(hasta.year, hasta.month, 1 - MESES_POR_DEFECTO)
        if anio < 1:
            errores.append(_invalido("mes_hasta", CodigoCampo.FUERA_DE_RANGO))
            return PeriodoPedido(en_curso, en_curso)
        desde = date(anio, mes, 1)
    cuantos = (hasta.year - desde.year) * 12 + hasta.month - desde.month + 1
    if not 1 <= cuantos <= MAXIMO_DE_MESES:
        errores.append(_invalido("mes_desde", CodigoCampo.FUERA_DE_RANGO))
        return PeriodoPedido(en_curso, en_curso)
    return PeriodoPedido(desde, hasta)


def _sucursales_pedidas(consulta: Mapping[str, str], errores: list[CampoInvalido]) -> list[UUID] | None:
    texto = consulta.get("sucursal_id")
    if texto is None:
        return None
    valores = texto.split(",")
    codigo = CodigoCampo.FUERA_DE_RANGO
    if len(valores) <= MAX_VALORES_POR_FILTRO:
        try:
            return sorted({UUID(v) for v in valores})
        except ValueError:
            codigo = CodigoCampo.FORMATO_INVALIDO
    errores.append(_invalido("sucursal_id", codigo))
    return None


_PROPIOS: Final = ("mes_desde", "mes_hasta", "sucursal_id")


def parametros_de_ventas(consulta: Mapping[str, str], hoy: date, claves: ClavesPlataforma) -> ParametrosLista:
    """La consulta HTTP de `GET /ventas` validada: 422 `VALIDACION` con todos los campos malos. El período y las sucursales se
    separan antes de `leer_parametros` (las sucursales filtran lo que se suma, no las filas) y quedan en `propios`."""
    resto = dict(consulta)
    propias: dict[str, str] = {n: resto.pop(n) for n in list(resto) if n in _PROPIOS}
    errores: list[CampoInvalido] = []
    periodo = _periodo(propias, hoy, errores)
    sucursales = _sucursales_pedidas(propias, errores)
    try:
        parametros = leer_parametros(resto, ESPECIFICACION_VENTAS, claves)
    except ErrorAbasto as error:
        raise ErrorAbasto(CodigoError.VALIDACION, campos=[*error.campos, *errores]) from error
    if errores:
        raise ErrorAbasto(CodigoError.VALIDACION, campos=errores)
    valores = {"mes_desde": [_nombre_del_mes(periodo.desde)], "mes_hasta": [_nombre_del_mes(periodo.hasta)]}
    if sucursales is not None:
        valores["sucursal_id"] = [str(s) for s in sucursales]
    return parametros.model_copy(update={"propios": valores})


@dataclass(frozen=True)
class ParametrosVentaProducto:
    producto_id: UUID
    periodo: PeriodoPedido
    sucursales: list[UUID] | None


def parametros_de_venta_producto(consulta: Mapping[str, str], hoy: date) -> ParametrosVentaProducto:
    """La consulta HTTP de `GET /ventas/producto` validada."""
    conocidos = ("producto_id", "mes_desde", "mes_hasta", "sucursal_id")
    errores = [_invalido(n, CodigoCampo.CAMPO_NO_PERMITIDO) for n in consulta if n not in conocidos]
    producto: UUID | None = None
    texto = consulta.get("producto_id")
    if texto is None:
        errores.append(_invalido("producto_id", CodigoCampo.REQUERIDO))
    else:
        try:
            producto = UUID(texto)
        except ValueError:
            errores.append(_invalido("producto_id", CodigoCampo.FORMATO_INVALIDO))
    periodo = _periodo(consulta, hoy, errores)
    sucursales = _sucursales_pedidas(consulta, errores)
    if errores or producto is None:
        raise ErrorAbasto(CodigoError.VALIDACION, campos=errores)
    return ParametrosVentaProducto(producto, periodo, sucursales)


# --- Las ventas agrupadas ------------------------------------------------------------------------------------------------


def _sql_grupos(*, por_dia: bool) -> str:
    """Las ventas del período por sucursal, producto, mes y granularidad, ya con el redondeo de lo mensual (5.2).

    Se agrupa dos veces en una sola lectura. Primero, lo diario por mes y lo mensual por día: con eso se reconoce la huella del
    reparto antiguo (todos los días del mes, con la misma suma y la misma cantidad de filas). Después, por mes: si la huella
    está, la tolerancia `filas x 0,00005` es menor que 0,005 y la suma queda dentro de ella respecto de su redondeo a 2
    decimales, vale ese redondeo (así 99,9998 vuelve a ser 100). `dias` es una máscara con los días del mes que tienen filas.
    `por_dia` es el detalle de un producto: lo diario queda un renglón por día, con la carga más reciente.
    """
    dia = "v.fecha" if por_dia else "CASE WHEN v.granularidad = 'mes' THEN v.fecha END"
    producto = "AND v.producto_id = :producto" if por_dia else ""
    cargado = ", max(v.creado_en) AS cargado_en" if por_dia else ""
    fecha = ", CASE WHEN NOT mensual THEN dia END AS fecha, max(cargado_en) AS cargado_en" if por_dia else ""
    por_fecha = ", CASE WHEN NOT mensual THEN dia END" if por_dia else ""
    return f"""
        SELECT sucursal_id, producto_id, mes, mensual,
               CASE WHEN mensual
                         AND count(*) = (CAST(:largos AS integer[]))[mes]
                         AND min(filas) = max(filas) AND min(suma) = max(suma)
                         AND sum(filas) * 0.00005 < 0.005
                         AND abs(sum(suma) - round(sum(suma), 2)) <= sum(filas) * 0.00005
                    THEN round(sum(suma), 2)
                    ELSE sum(suma) END AS netas,
               CASE WHEN NOT mensual THEN coalesce(sum(negativas), 0) END AS devoluciones,
               bit_or(dias) AS dias{fecha}
          FROM (SELECT v.sucursal_id, v.producto_id, width_bucket(v.fecha, CAST(:meses AS date[])) AS mes,
                       v.granularidad = 'mes' AS mensual, {dia} AS dia, sum(v.cantidad) AS suma,
                       sum(v.cantidad) FILTER (WHERE v.cantidad < 0) AS negativas, count(*) AS filas,
                       bit_or(1 << (CAST(extract(day FROM v.fecha) AS integer) - 1)) AS dias{cargado}
                  FROM abasto.venta v
                 WHERE v.sucursal_id = ANY(CAST(:sucursales AS uuid[])) AND v.fecha >= :desde AND v.fecha <= :hasta
                       {producto}
                 GROUP BY 1, 2, 3, 4, 5) d
         GROUP BY sucursal_id, producto_id, mes, mensual{por_fecha}
    """  # noqa: S608 -- solo une fragmentos fijos; los datos van como parámetros


# Los grupos de la lista: una CTE materializada de la que salen las filas, las celdas, el resumen, los totales y los días con
# datos, así las ventas del período se leen y se agrupan una sola vez.
_GRUPOS: Final[CTE] = (
    text(_sql_grupos(por_dia=False))
    .columns(
        column("sucursal_id", Uuid),
        column("producto_id", Uuid),
        column("mes", Integer),
        column("mensual", Boolean),
        column("netas", Numeric),
        column("devoluciones", Numeric),
        column("dias", Integer),
    )
    .cte("grupos")
    .prefix_with("MATERIALIZED")
)

_PRODUCTO: Final = table(
    "producto",
    column("id", Uuid),
    column("codigo", Text),
    column("descripcion", Text),
    column("unidad_base", Text),
    column("eliminado_en"),
    schema="abasto",
)

_POR_PRODUCTO: Final = (
    select(
        _GRUPOS.c.producto_id,
        func.sum(_GRUPOS.c.netas).label("netas"),
        func.sum(_GRUPOS.c.devoluciones).label("devoluciones"),
        func.bool_or(_GRUPOS.c.mensual).label("con_mensual"),
    )
    .group_by(_GRUPOS.c.producto_id)
    .subquery("por_producto")
)

_BASE: Final = (
    select(
        _POR_PRODUCTO.c.producto_id,
        _PRODUCTO.c.codigo,
        _PRODUCTO.c.descripcion,
        _PRODUCTO.c.unidad_base.label("unidad"),
        _PRODUCTO.c.eliminado_en.is_not(None).label("eliminado"),
        _POR_PRODUCTO.c.netas,
        _POR_PRODUCTO.c.devoluciones,
        _POR_PRODUCTO.c.con_mensual,
        func.coalesce(_PRODUCTO.c.descripcion, "").label("orden_descripcion"),
    )
    .select_from(_POR_PRODUCTO.join(_PRODUCTO, _PRODUCTO.c.id == _POR_PRODUCTO.c.producto_id))
    .subquery("ventas_producto")
)

ESPECIFICACION_VENTAS: Final = EspecificacionLista(
    campos_orden={"netas": _BASE.c.netas, "codigo": _BASE.c.codigo, "descripcion": _BASE.c.orden_descripcion},
    orden_defecto="-netas",
    filtros={},
    rangos={},
    campos_q=(_BASE.c.codigo, _BASE.c.descripcion),
    columna_id=_BASE.c.producto_id,
)


def _en_json(filas: Any) -> Any:
    """Las filas de una consulta como una lista JSON, en un solo valor (nulo si no hay ninguna)."""
    t = filas.subquery()
    pares: list[ColumnElement[Any]] = []
    for c in t.c:
        pares += [literal_column(f"'{c.name}'"), c]
    return select(func.jsonb_agg(func.jsonb_build_object(*pares))).scalar_subquery()


def _lista(parametros: ParametrosLista, clave_hmac: bytes) -> Any:
    """La sentencia de la lista: una fila por producto de la página. Los anexos (totales, resumen, días con datos, estos sin la
    búsqueda, y las celdas de la página) vienen solo en la primera: repetidos en cada fila, lo que envía la base crecía con el
    cuadrado del límite. Si la página no tiene filas, igual llega una, con `posicion` nula y los anexos."""
    filtradas = filtrada(select(_BASE), parametros, ESPECIFICACION_VENTAS).cte("filtradas").prefix_with("MATERIALIZED")
    cortada = aplicar_a_filtradas(filtradas, parametros, ESPECIFICACION_VENTAS, clave_hmac).subquery("cortada")
    posicion = func.row_number().over(order_by=orden_de(cortada, parametros, ESPECIFICACION_VENTAS))
    pagina = select(*cortada.c, posicion.label("posicion")).cte("pagina").prefix_with("MATERIALIZED")
    g = _GRUPOS
    totales = select(
        filtradas.c.unidad,
        func.count().label("productos"),
        func.sum(filtradas.c.netas).label("netas"),
        func.sum(filtradas.c.devoluciones).label("devoluciones"),
        func.bool_or(filtradas.c.con_mensual).label("con_mensual"),
    ).group_by(filtradas.c.unidad)
    resumen = (
        select(
            g.c.mes,
            g.c.sucursal_id,
            filtradas.c.unidad,
            func.sum(g.c.netas).label("netas"),
            func.sum(g.c.devoluciones).label("devoluciones"),
            func.bool_or(g.c.mensual).label("con_mensual"),
        )
        .select_from(g.join(filtradas, filtradas.c.producto_id == g.c.producto_id))
        .group_by(g.c.mes, g.c.sucursal_id, filtradas.c.unidad)
    )
    dias = select(
        g.c.mes,
        g.c.sucursal_id,
        func.bit_or(g.c.dias).label("dias"),
        func.bool_or(g.c.mensual).label("con_mensual"),
    ).group_by(g.c.mes, g.c.sucursal_id)
    celdas = (
        select(
            g.c.producto_id,
            g.c.mes,
            func.sum(g.c.netas).label("netas"),
            func.sum(g.c.devoluciones).label("devoluciones"),
            func.bool_or(g.c.mensual).label("con_mensual"),
        )
        .where(g.c.producto_id.in_(select(pagina.c.producto_id)))
        .group_by(g.c.producto_id, g.c.mes)
    )
    anexos = select(
        _en_json(totales).label("anexo_totales"),
        _en_json(resumen).label("anexo_resumen"),
        _en_json(dias).label("anexo_dias"),
        _en_json(celdas).label("anexo_celdas"),
    ).subquery("anexos")
    primera = func.coalesce(pagina.c.posicion, 1) == 1
    una_vez = [case((primera, a)).label(a.name) for a in anexos.c]
    return select(*una_vez, *pagina.c).select_from(anexos.outerjoin(pagina, true())).order_by(pagina.c.posicion)


# Solo para la sentencia de la lista, medido a escala de diseño (5.000 productos y 12 meses): el planificador estima casi tantos
# grupos como ventas y, para agruparlas, las recorre en el orden del índice (un acceso suelto a la tabla por venta) o las
# ordena en disco. Los grupos reales son pocos: agrupando por tabla de dispersión, con la memoria para ello, tarda cerca de un
# 40 % menos. Vale hasta que se reponen o termina la transacción.
_AGRUPAR_SIN_ORDENAR: Final = text("SELECT set_config('enable_sort', 'off', true), set_config('work_mem', '32MB', true)")
_REPONER: Final = (text("SET LOCAL enable_sort TO DEFAULT"), text("SET LOCAL work_mem TO DEFAULT"))


# --- Sucursales, historial y huecos --------------------------------------------------------------------------------------


_INACTIVAS: Final = text(
    "SELECT s.id, s.nombre FROM abasto.sucursal s "
    "WHERE (NOT s.activa OR s.eliminado_en IS NOT NULL) AND app.sucursal_permitida(s.id) ORDER BY s.nombre, s.id"
)

# Por sucursal: su primera venta de toda la historia (desde ahí se buscan huecos), la primera que el plan deja ver y, solo para
# las inactivas (de las activas ya la trae la frescura), la última. Cada una se busca por producto con `LIMIT 1` sobre el índice
# (empresa, sucursal, producto, fecha): no se recorre la tabla.
_EXTREMOS: Final = text(
    """
    SELECT s.id AS sucursal_id, min(a.fecha) AS primera,
           min(CASE WHEN a.fecha >= :corte THEN a.fecha
                    ELSE (SELECT v.fecha FROM abasto.venta v
                           WHERE v.sucursal_id = s.id AND v.producto_id = p.id AND v.fecha >= :corte
                           ORDER BY v.fecha LIMIT 1) END) AS visible,
           max(CASE WHEN s.id = ANY(CAST(:inactivas AS uuid[]))
                    THEN (SELECT v.fecha FROM abasto.venta v
                           WHERE v.sucursal_id = s.id AND v.producto_id = p.id AND v.fecha >= :corte
                           ORDER BY v.fecha DESC LIMIT 1) END) AS ultima
      FROM unnest(CAST(:sucursales AS uuid[])) AS s(id)
     CROSS JOIN abasto.producto p
     CROSS JOIN LATERAL (SELECT v.fecha FROM abasto.venta v
                          WHERE v.sucursal_id = s.id AND v.producto_id = p.id
                          ORDER BY v.fecha LIMIT 1) a
     GROUP BY s.id
    """
)

_VENDIA_ANTES: Final = text(
    """
    SELECT s.id AS sucursal_id FROM unnest(CAST(:sucursales AS uuid[])) AS s(id)
     WHERE (SELECT true FROM abasto.venta v
             WHERE v.sucursal_id = s.id AND v.producto_id = :producto AND v.fecha < :desde LIMIT 1) IS NOT NULL
    """
)


@dataclass(frozen=True)
class _Alcance:
    """Lo común a la lista y al detalle: sucursales, período visible, calendarios y las primeras ventas."""

    frescura: Frescura
    elegidas: list[FrescuraSucursal]
    nombres: dict[UUID, str]
    """Las sucursales que se suman, en su orden: primero las elegidas, después las inactivas."""
    desde: date
    """Desde qué día se muestra: el inicio del período o, si es posterior, el corte del plan."""
    historial: Historial
    calendarios: dict[str, Calendario]
    corte: date
    inactivas: list[UUID]


async def _historial(sesion: AsyncSession, periodo: PeriodoPedido) -> tuple[Historial, date]:
    """El bloque `historial` y el día desde el que se muestra."""
    corte = await planes.desde_historial(sesion)
    if corte is None:
        return Historial(desde=None, recortado=False, texto=None), periodo.desde
    recortado = periodo.desde < corte
    texto = None
    if recortado:
        meses = (await planes.plan_efectivo(sesion)).limites[planes.ClaveLimite.HISTORIAL_MESES]
        plantilla = TEXTO_FUERA_DEL_PLAN if periodo.ultimo_dia < corte else TEXTO_TOTALES_RECORTADOS
        texto = plantilla.format(desde=f"{corte:%d-%m-%Y}", meses=meses)
    return Historial(desde=corte, recortado=recortado, texto=texto), max(periodo.desde, corte)


async def _alcance(sesion: AsyncSession, hoy: date, periodo: PeriodoPedido, pedidas: Sequence[UUID] | None) -> _Alcance:
    # La frescura va primero: rechaza con 404 una sucursal que no es de la persona.
    fechas = await frescura(sesion, hoy, pedidas)
    inactivas = [] if pedidas is not None else list(await sesion.execute(_INACTIVAS))
    historial, desde = await _historial(sesion, periodo)
    nombres = {s.sucursal_id: s.sucursal for s in fechas.sucursales}
    nombres.update({s.id: str(s.nombre) for s in inactivas})
    return _Alcance(
        frescura=fechas,
        elegidas=fechas.sucursales,
        nombres=nombres,
        desde=desde,
        historial=historial,
        calendarios=await calendarios(sesion),
        corte=historial.desde or date.min,
        inactivas=[s.id for s in inactivas],
    )


async def _extremos(sesion: AsyncSession, alcance: _Alcance, sucursales: Sequence[UUID]) -> dict[UUID, Any]:
    valores = {"sucursales": list(sucursales), "inactivas": alcance.inactivas, "corte": alcance.corte}
    return {f.sucursal_id: f for f in await sesion.execute(_EXTREMOS, valores)}


async def _primeras_para_huecos(sesion: AsyncSession, alcance: _Alcance, producto: UUID) -> dict[UUID, date]:
    """La primera venta de cada sucursal elegida, hasta donde importa para los huecos: si el producto ya vendía antes de lo
    visible, la sucursal también, y no hace falta buscar su primera venta producto por producto."""
    candidatas = [s.sucursal_id for s in alcance.elegidas if s.ventas_hasta is not None]
    valores = {"sucursales": candidatas, "producto": producto, "desde": alcance.desde}
    primeras = {f.sucursal_id: alcance.desde for f in await sesion.execute(_VENDIA_ANTES, valores)}
    resto = [s for s in candidatas if s not in primeras]
    if resto:
        primeras.update({s: e.primera for s, e in (await _extremos(sesion, alcance, resto)).items()})
    return primeras


async def _datos_hasta(sesion: AsyncSession, alcance: _Alcance) -> date | None:
    """La última venta visible de las sucursales elegidas, con el mismo cálculo que `datos_hasta` de la lista."""
    ultimas = [s.ventas_hasta for s in alcance.elegidas if s.ventas_hasta is not None and s.ventas_hasta >= alcance.corte]
    extremos = await _extremos(sesion, alcance, list(alcance.nombres))
    ultimas += [e.ultima for e in extremos.values() if e.ultima is not None]
    return max(ultimas, default=None)


def _dias_entre(desde: date, hasta: date) -> Iterable[date]:
    return (desde + timedelta(days=i) for i in range((hasta - desde).days + 1))


def _calendario(alcance: _Alcance, sucursal: UUID) -> Calendario:
    # Una sucursal eliminada no tiene calendario: se usa el de lunes a viernes.
    return alcance.calendarios.get(str(sucursal), Calendario())


def _habiles_a_revisar(alcance: _Alcance, hoy: date, hasta: date, primeras: Mapping[UUID, date]) -> dict[UUID, list[date]]:
    """Por sucursal elegida, los días hábiles en que debería haber alguna venta: desde su primera venta cargada o el inicio
    visible del período (lo posterior) hasta el menor entre ayer, su última venta y el fin del período."""
    salida = {}
    for s in alcance.elegidas:
        primera = primeras.get(s.sucursal_id)
        if primera is None or s.ventas_hasta is None:
            continue
        inicio = max(alcance.desde, primera)
        fin = min(hoy - timedelta(days=1), s.ventas_hasta, hasta)
        calendario = _calendario(alcance, s.sucursal_id)
        salida[s.sucursal_id] = [d for d in _dias_entre(inicio, fin) if calendario.es_habil(d)] if inicio <= fin else []
    return salida


def _huecos(alcance: _Alcance, sin_filas: Mapping[UUID, Sequence[date]]) -> list[Hueco]:
    """El aviso por sucursal elegida, en su orden: `sin_filas` son sus días hábiles sin ninguna venta, ordenados."""
    salida = []
    for s in alcance.elegidas:
        dias = sin_filas.get(s.sucursal_id)
        if dias:
            fechas = list(dias[:MAXIMO_DE_FECHAS_DE_HUECO])
            salida.append(
                Hueco(
                    sucursal_id=s.sucursal_id,
                    sucursal=s.sucursal,
                    dias=len(dias),
                    fechas=fechas,
                    mas=len(dias) - len(fechas),
                )
            )
    return salida


def _solo_diarias(fila: Mapping[str, Any]) -> bool:
    return fila["devoluciones"] is not None and bool(fila["con_mensual"])


def _con_datos(mascara: int, dia: date) -> bool:
    return bool(mascara >> (dia.day - 1) & 1)


def _incompleto(
    alcance: _Alcance, hoy: date, mes: date, sucursales: Collection[UUID], mascaras: Mapping[tuple[UUID, date], int]
) -> bool:
    """Si el mes está incompleto en alguna de esas sucursales: en curso (o futuro), sin ventas, con un día hábil sin ninguna
    fila, o con el último día parcial (2.1)."""
    if mes >= hoy.replace(day=1) or not sucursales:
        return True
    ultimo = mes.replace(day=calendar.monthrange(mes.year, mes.month)[1])
    parciales = {s.sucursal_id: s.ventas_hasta for s in alcance.elegidas if s.ventas_ultimo_dia_parcial}
    for sucursal in sucursales:
        mascara = mascaras.get((sucursal, mes))
        if mascara is None:
            return True
        parcial = parciales.get(sucursal)
        if parcial is not None and mes <= parcial <= ultimo:
            return True
        habil = _calendario(alcance, sucursal).es_habil
        if any(habil(d) and not _con_datos(mascara, d) for d in _dias_entre(mes, ultimo)):
            return True
    return False


# --- La lista ----------------------------------------------------------------------------------------------------------------


def _resumen(
    alcance: _Alcance,
    hoy: date,
    meses: Sequence[date],
    por_numero: Mapping[int, date],
    filas: Sequence[Mapping[str, Any]],
    mascaras: Mapping[tuple[UUID, date], int],
) -> list[ResumenMes]:
    """Por mes y sucursal, una línea por unidad. Una sucursal elegida sin ninguna línea sale igual: con 0 si ese mes tiene
    ventas cargadas (ninguna del filtro) y sin datos si no. Una inactiva solo sale donde tiene líneas."""
    lineas: dict[tuple[date, UUID], list[Mapping[str, Any]]] = {}
    for fila in filas:
        lineas.setdefault((por_numero[fila["mes"]], UUID(fila["sucursal_id"])), []).append(fila)
    elegidas = {s.sucursal_id for s in alcance.elegidas}
    salida = []
    for mes in meses:
        for sucursal, nombre in alcance.nombres.items():
            propias = sorted(lineas.get((mes, sucursal), []), key=lambda f: str(f["unidad"]))
            if not propias and sucursal not in elegidas:
                continue
            vacia = 0 if (sucursal, mes) in mascaras else None
            comun: dict[str, Any] = {
                "mes": _nombre_del_mes(mes),
                "sucursal_id": sucursal,
                "sucursal": nombre,
                "sucursal_inactiva": sucursal not in elegidas,
                "incompleto": _incompleto(alcance, hoy, mes, [sucursal], mascaras),
            }
            sin_lineas = {"unidad": None, "netas": vacia, "devoluciones": vacia, "con_mensual": False}
            for f in propias or [sin_lineas]:
                salida.append(
                    ResumenMes(
                        unidad=f["unidad"],
                        netas=f["netas"],
                        devoluciones=f["devoluciones"],
                        devoluciones_solo_diarias=_solo_diarias(f),
                        **comun,
                    )
                )
    return salida


async def ventas(sesion: AsyncSession, hoy: date, parametros: ParametrosLista, clave_hmac: bytes) -> VentasSalida:
    """Una página de la vista de Ventas con el resumen por mes, los totales, los huecos y la frescura.

    Una sucursal de `sucursal_id` que no es de la persona (o está inactiva) es 404 `NO_ENCONTRADO`.
    """
    propios = parametros.propios
    periodo = PeriodoPedido(
        date.fromisoformat(propios["mes_desde"][0] + "-01"), date.fromisoformat(propios["mes_hasta"][0] + "-01")
    )
    pedidas = propios.get("sucursal_id")
    alcance = await _alcance(sesion, hoy, periodo, None if pedidas is None else [UUID(s) for s in pedidas])
    aviso_periodo = None
    if len(alcance.nombres) > 1 and len(periodo.meses) > MAXIMO_DE_MESES_VARIAS_SUCURSALES:
        anio, mes = sumar_meses(periodo.hasta.year, periodo.hasta.month, 1 - MAXIMO_DE_MESES_VARIAS_SUCURSALES)
        periodo = PeriodoPedido(date(anio, mes, 1), periodo.hasta)
        historial, desde = await _historial(sesion, periodo)
        alcance = replace(alcance, historial=historial, desde=desde)
        aviso_periodo = TEXTO_VARIAS_SUCURSALES.format(
            maximo=MAXIMO_DE_MESES_VARIAS_SUCURSALES,
            desde=_mes_en_texto(periodo.desde),
            hasta=_mes_en_texto(periodo.hasta),
            meses=MAXIMO_DE_MESES,
        )
    pedidos = periodo.meses
    valores = {
        "sucursales": list(alcance.nombres),
        "meses": pedidos,
        "largos": [calendar.monthrange(m.year, m.month)[1] for m in pedidos],
        "desde": alcance.desde,
        "hasta": periodo.ultimo_dia,
    }
    sentencia = _lista(parametros, clave_hmac)
    await sesion.execute(_AGRUPAR_SIN_ORDENAR)
    juntas = (await sesion.execute(sentencia, valores)).all()
    for reponer in _REPONER:
        await sesion.execute(reponer)
    filas = [f for f in juntas if f.posicion is not None]
    anexo = juntas[0]  # Por el orden, la única fila que trae los anexos.
    # `width_bucket` numera los meses desde 1, en el orden en que se pidieron.
    por_numero = dict(enumerate(pedidos, start=1))
    mascaras = {(UUID(f["sucursal_id"]), por_numero[f["mes"]]): int(f["dias"]) for f in anexo.anexo_dias or []}
    visibles = [m for m in pedidos if m >= alcance.desde.replace(day=1) and alcance.desde <= periodo.ultimo_dia]
    elegidas = [s.sucursal_id for s in alcance.elegidas]
    if not alcance.nombres:
        visibles = []
    cubiertos = {m: bool(elegidas) and all((s, m) in mascaras for s in elegidas) for m in visibles}
    incompletos = {m: _incompleto(alcance, hoy, m, elegidas, mascaras) for m in visibles}
    celdas = {(UUID(f["producto_id"]), por_numero[f["mes"]]): f for f in anexo.anexo_celdas or []}

    def celda(producto: UUID, mes: date) -> CeldaMes:
        f = celdas.get((producto, mes))
        if f is None:
            cero = 0 if cubiertos[mes] else None
            f = {"netas": cero, "devoluciones": cero, "con_mensual": False}
        return CeldaMes(
            mes=_nombre_del_mes(mes),
            netas=f["netas"],
            devoluciones=f["devoluciones"],
            devoluciones_solo_diarias=_solo_diarias(f),
            incompleto=incompletos[mes],
        )

    unidades = sorted(anexo.anexo_totales or [], key=lambda f: str(f["unidad"]))
    extremos = await _extremos(sesion, alcance, list(alcance.nombres))
    revisar = _habiles_a_revisar(alcance, hoy, periodo.ultimo_dia, {i: e.primera for i, e in extremos.items()})
    sin_filas = {s: [d for d in dias if not _con_datos(mascaras.get((s, d.replace(day=1)), 0), d)] for s, dias in revisar.items()}
    primeras = [e.visible for e in extremos.values() if e.visible is not None]
    ultimas = [s.ventas_hasta for s in alcance.elegidas if s.ventas_hasta is not None and s.ventas_hasta >= alcance.corte]
    ultimas += [e.ultima for e in extremos.values() if e.ultima is not None]
    total = sum(u["productos"] for u in unidades)
    return VentasSalida(
        datos=[
            FilaVentas(
                producto_id=f.producto_id,
                codigo=f.codigo,
                descripcion=f.descripcion,
                unidad=f.unidad,
                eliminado=f.eliminado,
                meses=[celda(f.producto_id, m) for m in visibles],
                netas=f.netas,
                devoluciones=f.devoluciones,
                devoluciones_solo_diarias=_solo_diarias(f._asdict()),
            )
            for f in filas_de_la_pagina(filas, parametros)
        ],
        pagina=armar_pagina(filas, parametros, ESPECIFICACION_VENTAS, clave_hmac, total),
        periodo_desde=periodo.desde,
        periodo_hasta=periodo.ultimo_dia,
        datos_desde=min(primeras, default=None),
        datos_hasta=max(ultimas, default=None),
        resumen=_resumen(alcance, hoy, visibles, por_numero, anexo.anexo_resumen or [], mascaras),
        totales=[
            TotalUnidadVentas(
                unidad=u["unidad"],
                netas=u["netas"],
                devoluciones=u["devoluciones"],
                devoluciones_solo_diarias=_solo_diarias(u),
            )
            for u in unidades
        ],
        huecos=_huecos(alcance, sin_filas),
        hay_mensuales=any(f["con_mensual"] for f in anexo.anexo_dias or []),
        historial=alcance.historial,
        frescura=alcance.frescura,
        aviso_periodo=aviso_periodo,
    )


# --- El detalle de un producto -------------------------------------------------------------------------------------------


_UN_PRODUCTO: Final = text(
    "SELECT p.codigo, p.descripcion, p.unidad_base AS unidad, p.eliminado_en IS NOT NULL AS eliminado "
    "FROM abasto.producto p WHERE p.id = :producto"
)

# Los renglones del detalle y sus sumas, calculadas sobre todos ellos.
_DETALLE: Final = text(
    f"""
    SELECT g.sucursal_id, g.mensual, coalesce(g.fecha, (CAST(:meses AS date[]))[g.mes]) AS fecha, g.netas, g.devoluciones,
           g.cargado_en, sum(g.netas) OVER () AS total_netas, sum(g.devoluciones) OVER () AS total_devoluciones,
           bool_or(g.mensual) OVER () AS con_mensual
      FROM ({_sql_grupos(por_dia=True)}) g
    """  # noqa: S608 -- solo une un fragmento fijo
)

# De los días por revisar, los que no tienen ninguna venta en esa sucursal: se pregunta día por día y basta la primera fila.
_SIN_NINGUNA_VENTA: Final = text(
    """
    SELECT d.sucursal_id, d.fecha
      FROM unnest(CAST(:sucursales AS uuid[]), CAST(:fechas AS date[])) AS d(sucursal_id, fecha)
     WHERE (SELECT true FROM abasto.venta v WHERE v.fecha = d.fecha AND v.sucursal_id = d.sucursal_id LIMIT 1) IS NULL
     ORDER BY d.sucursal_id, d.fecha
    """
)


async def venta_de_producto(sesion: AsyncSession, hoy: date, parametros: ParametrosVentaProducto) -> VentaProductoSalida:
    """Lo vendido de un producto por día (o por mes, si así se informó) y sucursal, sin rellenar los días sin filas.

    404 `NO_ENCONTRADO` si el producto o una sucursal pedida no es de la persona.
    """
    periodo = parametros.periodo
    alcance = await _alcance(sesion, hoy, periodo, parametros.sucursales)
    producto = (await sesion.execute(_UN_PRODUCTO, {"producto": parametros.producto_id})).first()
    if producto is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje="No encontramos ese producto.")
    pedidos = periodo.meses
    valores = {
        "producto": parametros.producto_id,
        "sucursales": list(alcance.nombres),
        "meses": pedidos,
        "largos": [calendar.monthrange(m.year, m.month)[1] for m in pedidos],
        "desde": alcance.desde,
        "hasta": periodo.ultimo_dia,
    }
    renglones = (await sesion.execute(_DETALLE, valores)).all()
    orden = list(alcance.nombres)
    renglones = sorted(renglones, key=lambda r: (r.fecha, orden.index(r.sucursal_id), not r.mensual))
    elegidas = {s.sucursal_id for s in alcance.elegidas}
    primeras = await _primeras_para_huecos(sesion, alcance, parametros.producto_id)
    revisar = _habiles_a_revisar(alcance, hoy, periodo.ultimo_dia, primeras)
    # Un día con una venta diaria de este producto ya tiene datos: no se vuelve a preguntar por él.
    sabidos = {(r.sucursal_id, r.fecha) for r in renglones if not r.mensual}
    pares = [(s, d) for s, dias in revisar.items() for d in dias if (s, d) not in sabidos]
    sin_filas: dict[UUID, list[date]] = {}
    if pares:
        preguntas = {"sucursales": [s for s, _ in pares], "fechas": [d for _, d in pares]}
        for fila in await sesion.execute(_SIN_NINGUNA_VENTA, preguntas):
            sin_filas.setdefault(fila.sucursal_id, []).append(fila.fecha)
    primero = renglones[0] if renglones else None
    devoluciones = None if primero is None else primero.total_devoluciones
    return VentaProductoSalida(
        producto_id=parametros.producto_id,
        codigo=producto.codigo,
        descripcion=producto.descripcion,
        unidad=producto.unidad,
        eliminado=producto.eliminado,
        filas=[
            FilaVentaProducto(
                granularidad="mes" if r.mensual else "dia",
                fecha=r.fecha,
                sucursal_id=r.sucursal_id,
                sucursal=alcance.nombres[r.sucursal_id],
                sucursal_inactiva=r.sucursal_id not in elegidas,
                netas=r.netas,
                devoluciones=r.devoluciones,
                cargado_en=r.cargado_en,
            )
            for r in renglones
        ],
        netas=0 if primero is None else primero.total_netas,
        devoluciones=devoluciones,
        devoluciones_solo_diarias=primero is not None and devoluciones is not None and primero.con_mensual,
        huecos=_huecos(alcance, sin_filas),
        historial=alcance.historial,
        frescura=alcance.frescura,
        periodo_desde=periodo.desde,
        periodo_hasta=periodo.ultimo_dia,
        datos_hasta=await _datos_hasta(sesion, alcance),
    )
