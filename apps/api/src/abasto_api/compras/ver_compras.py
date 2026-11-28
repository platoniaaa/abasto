"""La vista de Compras (especificación del 26-11-2026, secciones 4, 5.3 y 6): órdenes, productos pedidos y recepciones.

Solo `SELECT`: quien llama abre la transacción con `abrir_lectura`, así las filas, los totales y los conteos salen de la misma
foto de la base. Los números los calcula la base, en `numeric`; pasan a `float` solo al serializar. Es una compra lo que se
envió: ni un borrador, ni lo que espera aprobación o envío, ni lo anulado. El historial visible del plan recorta por la fecha de
cierre con la misma condición de Órdenes de compra; la base guarda todo.

Las sucursales de cada persona las limita la RLS de `orden_compra` y de `recepcion` (y la de sus líneas, que cuelga de ellas):
el Encargado ve los montos solo de las suyas. En cada lista, la consulta del filtro corre una sola vez y de ella salen la página
y los totales; lo que es de una fila (sus líneas, sus productos) se busca solo para las de la página, salvo lo que suman los
totales.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from sqlalchemy import (
    Boolean,
    ColumnElement,
    Date,
    DateTime,
    FromClause,
    Integer,
    Numeric,
    Select,
    Text,
    Uuid,
    and_,
    any_,
    column,
    func,
    literal,
    null,
    select,
    table,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY, aggregate_order_by
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import CTE, Subquery

from abasto_api import planes
from abasto_api.claves import ClavesPlataforma
from abasto_api.compras import servicio
from abasto_api.compras.frescura import sucursales_visibles
from abasto_api.compras.ver import Historial
from abasto_api.compras.ver_ventas import TEXTO_FUERA_DEL_PLAN
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_CAMPO
from abasto_api.esquemas.base import ModeloSalida
from abasto_api.esquemas.tipos import Instante
from abasto_api.paginacion import (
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

TEXTO_COMPRAS_RECORTADAS: Final = "Incluye las órdenes abiertas y las cerradas desde el {desde}. No es el total de un período."

ESTADOS_DE_COMPRA: Final = ("enviada", "recepcion_parcial", "cerrada", "cerrada_con_faltante")
_ESTADOS_SIN_ENVIAR: Final = ("borrador", "por_aprobar", "aprobada")

BUSQUEDA_ACOTADA: Final = 100
"""Hasta cuántos productos que calzan se entra a las líneas por su índice (orden y producto). Con más, buscarlos uno por uno
en cada orden no termina dentro del límite: conviene recorrer las líneas una vez y descartar las demás."""


class FilaCompra(ModeloSalida):
    orden_id: UUID
    numero: int
    fecha: date
    proveedor: str
    sucursal: str
    estado: str
    estado_texto: str
    lineas: int
    lineas_sin_costo: int
    monto_estimado_clp: float
    es_atrasada: bool
    entrega_confirmada: date | None
    cerrada_en: Instante | None


class TotalesCompra(ModeloSalida):
    ordenes: int
    monto_estimado_clp: float
    lineas_sin_costo: int


class ComprasSalida(RespuestaLista[FilaCompra]):
    totales: TotalesCompra
    sin_enviar: int
    historial: Historial
    consultado_en: Instante


class FilaCompraLinea(ModeloSalida):
    linea_id: UUID
    orden_id: UUID
    numero: int
    fecha: date
    proveedor: str
    sucursal: str
    estado_texto: str
    producto_id: UUID
    codigo: str
    descripcion: str | None
    unidad: str
    pedido: float
    recibido: float
    cancelado: float
    pendiente: float
    recibido_de_mas: float
    """Lo recibido por sobre lo pedido (0 si no hay): la web no resta."""
    costo_unitario_clp: float | None
    """Nulo si la línea no tiene costo."""
    monto_estimado_clp: float | None


class TotalUnidadCompra(ModeloSalida):
    unidad: str
    pedido: float
    recibido: float
    cancelado: float
    pendiente: float
    recibido_de_mas: float


class ComprasLineasSalida(RespuestaLista[FilaCompraLinea]):
    totales: list[TotalUnidadCompra]
    monto_estimado_clp: float
    lineas_sin_costo: int
    historial: Historial
    consultado_en: Instante


class CantidadProducto(ModeloSalida):
    producto_id: UUID
    codigo: str
    unidad: str
    cantidad: float


class FilaRecepcion(ModeloSalida):
    recepcion_id: UUID
    fecha: date
    numero_documento: str | None
    orden_id: UUID
    numero_oc: int
    proveedor: str
    sucursal: str
    registrada_por: str | None
    productos: int
    coincidencias: list[CantidadProducto]
    """Solo al buscar un producto (`q`): lo recibido de cada uno de los que calzan."""


class RecepcionesSalida(RespuestaLista[FilaRecepcion]):
    total_recepciones: int
    historial: Historial
    consultado_en: Instante


# --- Las consultas base ----------------------------------------------------------------------------------------------------

# Qué órdenes se ven como compra: las enviadas, con el recorte del plan sobre las cerradas (`:desde` nulo es sin límite).
_ESTADOS_SQL: Final = ", ".join(f"'{e}'" for e in ESTADOS_DE_COMPRA)
_VISIBLES: Final = f"o.estado IN ({_ESTADOS_SQL}) AND (CAST(:desde AS date) IS NULL OR {servicio.RECORTE_DE_ORDENES})"
_FECHA: Final = "coalesce(o.fecha_envio, (o.creado_en AT TIME ZONE 'America/Santiago')::date)"

_ORDENES: Final[Subquery] = (
    text(
        f"""
        SELECT o.id AS orden_id, o.numero, {_FECHA} AS fecha, o.proveedor_id, pv.nombre AS proveedor,
               o.sucursal_destino_id AS sucursal_id, s.nombre AS sucursal, o.estado, o.monto_total_clp AS monto,
               o.es_atrasada, o.proveedor_fecha_entrega AS entrega_confirmada, o.cerrada_en
          FROM abasto.orden_compra o
          JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
          JOIN abasto.sucursal s ON s.id = o.sucursal_destino_id
         WHERE {_VISIBLES}
        """  # noqa: S608 -- solo une fragmentos fijos; los datos van como parámetros
    )
    .columns(
        column("orden_id", Uuid),
        column("numero", Integer),
        column("fecha", Date),
        column("proveedor_id", Uuid),
        column("proveedor", Text),
        column("sucursal_id", Uuid),
        column("sucursal", Text),
        column("estado", Text),
        column("monto", Numeric),
        column("es_atrasada", Boolean),
        column("entrega_confirmada", Date),
        column("cerrada_en", DateTime(timezone=True)),
    )
    .subquery("compras")
)

# Sin los datos del producto ni los nombres del proveedor y la sucursal: se buscan solo para las filas de la página y los
# totales. Juntar el producto con cada línea del historial y guardar esos textos tarda segundos a escala de diseño.
_LINEAS: Final[Subquery] = (
    text(
        f"""
        SELECT l.id AS linea_id, lpad(o.numero::text, 10, '0') || l.id::text AS desempate,
               o.id AS orden_id, o.numero, {_FECHA} AS fecha, o.proveedor_id,
               o.sucursal_destino_id AS sucursal_id, o.estado, l.producto_id, l.cantidad AS pedido,
               l.cantidad_recibida AS recibido,
               l.cantidad_cancelada AS cancelado, l.saldo AS pendiente, l.costo_unitario_clp AS costo,
               l.monto_linea_clp AS monto
          FROM abasto.orden_compra o
          JOIN abasto.orden_compra_linea l ON l.orden_compra_id = o.id
         WHERE {_VISIBLES}
        """  # noqa: S608 -- solo une fragmentos fijos; los datos van como parámetros
    )
    .columns(
        column("linea_id", Uuid),
        column("desempate", Text),
        column("orden_id", Uuid),
        column("numero", Integer),
        column("fecha", Date),
        column("proveedor_id", Uuid),
        column("sucursal_id", Uuid),
        column("estado", Text),
        column("producto_id", Uuid),
        column("pedido", Numeric),
        column("recibido", Numeric),
        column("cancelado", Numeric),
        column("pendiente", Numeric),
        column("costo", Numeric),
        column("monto", Numeric),
    )
    .subquery("lineas_pedidas")
)

# Las recepciones de las órdenes visibles, todas: así cuadran con lo recibido de cada línea.
_RECEPCIONES: Final[Subquery] = (
    text(
        f"""
        SELECT r.id AS recepcion_id, r.fecha_recepcion AS fecha, r.numero_documento, r.registrada_por,
               o.id AS orden_id, o.numero AS numero_oc, o.proveedor_id, r.sucursal_id
          FROM abasto.recepcion r
          JOIN abasto.orden_compra o ON o.id = r.orden_compra_id
         WHERE {_VISIBLES}
        """  # noqa: S608 -- solo une fragmentos fijos; los datos van como parámetros
    )
    .columns(
        column("recepcion_id", Uuid),
        column("fecha", Date),
        column("numero_documento", Text),
        column("registrada_por", Uuid),
        column("orden_id", Uuid),
        column("numero_oc", Integer),
        column("proveedor_id", Uuid),
        column("sucursal_id", Uuid),
    )
    .subquery("recibidas")
)

_ORDEN_COMPRA_LINEA: Final = table(
    "orden_compra_linea",
    column("id", Uuid),
    column("orden_compra_id", Uuid),
    column("producto_id", Uuid),
    column("costo_unitario_clp", Numeric),
    schema="abasto",
)
_RECEPCION: Final = table("recepcion", column("id", Uuid), column("orden_compra_id", Uuid), schema="abasto")
_RECEPCION_LINEA: Final = table(
    "recepcion_linea",
    column("recepcion_id", Uuid),
    column("orden_compra_linea_id", Uuid),
    column("producto_id", Uuid),
    column("cantidad", Numeric),
    schema="abasto",
)
_PRODUCTO: Final = table(
    "producto",
    column("id", Uuid),
    column("codigo", Text),
    column("descripcion", Text),
    column("unidad_base", Text),
    schema="abasto",
)
_PROVEEDOR: Final = table("proveedor", column("id", Uuid), column("nombre", Text), schema="abasto")
_SUCURSAL: Final = table("sucursal", column("id", Uuid), column("nombre", Text), schema="abasto")
_USUARIO: Final = table("usuario", column("id", Uuid), column("nombre", Text), schema="abasto")


def _especificacion(
    base: Subquery,
    ordenes: tuple[str, ...],
    campos_q: tuple[ColumnElement[Any], ...],
    columna_id: str,
    *,
    estado: bool = True,
    otros_ordenes: Mapping[str, ColumnElement[Any]] | None = None,
    campo_numero: ColumnElement[Any] | None = None,
) -> EspecificacionLista:
    filtros = {"proveedor_id": base.c.proveedor_id, "sucursal_id": base.c.sucursal_id}
    if estado:
        filtros["estado"] = base.c.estado
    return EspecificacionLista(
        campos_orden={**{nombre: base.c[nombre] for nombre in ordenes}, **(otros_ordenes or {})},
        orden_defecto="-fecha",
        filtros=filtros,
        rangos={"fecha": base.c.fecha},
        campos_q=campos_q,
        columna_id=base.c[columna_id],
        campo_numero=campo_numero,
    )


# Dentro de una misma fecha las órdenes salen por su número (único en la empresa), no por su id, que es aleatorio.
ESPECIFICACION_COMPRAS: Final = _especificacion(
    _ORDENES, ("fecha", "numero"), (_ORDENES.c.numero, _ORDENES.c.proveedor), "numero", campo_numero=_ORDENES.c.numero
)
# En las otras dos listas se busca por producto: `q` se aplica sobre su tabla (`_productos_buscados`), no sobre la base.
_POR_PRODUCTO: Final = (_PRODUCTO.c.codigo, _PRODUCTO.c.descripcion)
# El código no está en la base de las líneas: el producto se junta a todas ellas solo si se ordena por él.
# `desempate` es el número de la orden y el id de la línea: las líneas de una orden salen juntas.
ESPECIFICACION_LINEAS: Final = _especificacion(
    _LINEAS, ("fecha",), _POR_PRODUCTO, "desempate", otros_ordenes={"codigo": _PRODUCTO.c.codigo}
)
ESPECIFICACION_RECEPCIONES: Final = _especificacion(_RECEPCIONES, ("fecha",), _POR_PRODUCTO, "recepcion_id", estado=False)


# --- Parámetros y comprobaciones ---------------------------------------------------------------------------------------------


def _invalido(campo: str, codigo: CodigoCampo) -> CampoInvalido:
    return CampoInvalido(campo=campo, codigo=codigo, mensaje=MENSAJE_POR_CAMPO[codigo])


def parametros_de_compras(
    consulta: Mapping[str, str], especificacion: EspecificacionLista, claves: ClavesPlataforma
) -> ParametrosLista:
    """La consulta HTTP de una de las tres listas validada: 422 `VALIDACION` con todos los campos malos. A lo común de las
    listas se suman un `estado` que no es de compra y un `fecha_desde` posterior a `fecha_hasta`."""
    errores: list[CampoInvalido] = []
    parametros: ParametrosLista | None = None
    try:
        parametros = leer_parametros(consulta, especificacion, claves)
    except ErrorAbasto as error:
        errores = list(error.campos)
    malos = {e.campo for e in errores}
    estados = consulta.get("estado")
    if "estado" in especificacion.filtros and estados is not None and "estado" not in malos:
        if not set(estados.split(",")) <= set(ESTADOS_DE_COMPRA):
            errores.append(_invalido("estado", CodigoCampo.VALOR_NO_PERMITIDO))
    if parametros is not None:
        desde, hasta = parametros.desde.get("fecha"), parametros.hasta.get("fecha")
        if desde is not None and hasta is not None and date.fromisoformat(desde) > date.fromisoformat(hasta):
            errores.append(_invalido("fecha_desde", CodigoCampo.FUERA_DE_RANGO))
    if errores or parametros is None:
        raise ErrorAbasto(CodigoError.VALIDACION, campos=errores)
    return parametros


_PROVEEDORES_VISTOS: Final = text("SELECT count(*) FROM abasto.proveedor WHERE id = ANY(CAST(:ids AS uuid[]))")


async def _comprobar_pedidos(sesion: AsyncSession, parametros: ParametrosLista) -> None:
    """404 `NO_ENCONTRADO` si se pide una sucursal que no es de la persona o un proveedor que la base no le deja ver."""
    sucursales = parametros.filtros.get("sucursal_id")
    if sucursales is not None:
        await sucursales_visibles(sesion, [UUID(s) for s in sucursales])
    proveedores = parametros.filtros.get("proveedor_id")
    if proveedores is not None:
        ids = list({UUID(p) for p in proveedores})
        if (await sesion.execute(_PROVEEDORES_VISTOS, {"ids": ids})).scalar_one() != len(ids):
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje="No encontramos ese proveedor.")


@dataclass(frozen=True)
class _Corte:
    desde: date | None
    historial: Historial


async def _corte(sesion: AsyncSession, parametros: ParametrosLista) -> _Corte:
    """El corte del plan y el bloque `historial`: `recortado` si lo pedido empieza antes (o no tiene comienzo)."""
    corte = await planes.desde_historial(sesion)
    if corte is None:
        return _Corte(None, Historial(desde=None, recortado=False, texto=None))
    desde, hasta = parametros.desde.get("fecha"), parametros.hasta.get("fecha")
    if desde is not None and date.fromisoformat(desde) >= corte:
        return _Corte(corte, Historial(desde=corte, recortado=False, texto=None))
    if hasta is not None and date.fromisoformat(hasta) < corte:
        meses = (await planes.plan_efectivo(sesion)).limites[planes.ClaveLimite.HISTORIAL_MESES]
        texto = TEXTO_FUERA_DEL_PLAN.format(meses=meses)
    else:
        texto = TEXTO_COMPRAS_RECORTADAS.format(desde=f"{corte:%d-%m-%Y}")
    return _Corte(corte, Historial(desde=corte, recortado=True, texto=texto))


def _pagina(filtradas: FromClause, parametros: ParametrosLista, especificacion: EspecificacionLista, clave_hmac: bytes) -> CTE:
    """Las filas de la página (y la de más), numeradas en su orden."""
    cortada = aplicar_a_filtradas(filtradas, parametros, especificacion, clave_hmac).subquery("cortada")
    posicion = func.row_number().over(order_by=orden_de(cortada, parametros, especificacion))
    return select(*cortada.c, posicion.label("posicion")).cte("pagina").prefix_with("MATERIALIZED")


def _de_todo_el_filtro(consulta: Select[Any]) -> CTE:
    """Las filas de todo el filtro, calculadas una sola vez: de ellas salen la página y los totales."""
    return consulta.cte("filtradas").prefix_with("MATERIALIZED")


async def _productos_buscados(
    sesion: AsyncSession, parametros: ParametrosLista, especificacion: EspecificacionLista
) -> list[UUID] | None:
    """Los productos que calzan con `q` (código o nombre), o `None` sin búsqueda.

    Se leen antes y van a la sentencia como una lista: como subconsulta, el planificador estima tan pocas líneas que puede
    volver a buscarlos línea por línea, y a escala de diseño una búsqueda amplia no terminaba dentro del límite.
    """
    if not parametros.q:
        return None
    solo_q = parametros.model_copy(update={"filtros": {}, "desde": {}, "hasta": {}})
    return list((await sesion.execute(filtrada(select(_PRODUCTO.c.id), solo_q, especificacion))).scalars())


def _es_alguno(columna: ColumnElement[Any], ids: list[UUID]) -> ColumnElement[bool]:
    """`columna` es uno de `ids`. Sobre `BUSQUEDA_ACOTADA` la condición va envuelta en `IS TRUE`, que PostgreSQL no usa para
    entrar por un índice (y la sigue resolviendo por dispersión)."""
    condicion: ColumnElement[bool] = columna == any_(literal(ids, ARRAY(Uuid)))
    return condicion if len(ids) <= BUSQUEDA_ACOTADA else condicion.self_group().is_(true())


# --- Órdenes -----------------------------------------------------------------------------------------------------------------


def _lista_de_ordenes(parametros: ParametrosLista, clave_hmac: bytes) -> Select[Any]:
    """Una fila por orden de la página, con los totales repetidos; sin órdenes en la página llega una con `posicion` nula.

    Las líneas se cuentan una vez para todas las órdenes del filtro, porque los totales suman las que no tienen costo.
    """
    filtradas = _de_todo_el_filtro(filtrada(select(_ORDENES), parametros, ESPECIFICACION_COMPRAS))
    lineas_oc = _ORDEN_COMPRA_LINEA
    cuentas = (
        select(
            lineas_oc.c.orden_compra_id,
            func.count().label("lineas"),
            func.count().filter(lineas_oc.c.costo_unitario_clp == 0).label("lineas_sin_costo"),
        )
        .select_from(lineas_oc.join(filtradas, filtradas.c.orden_id == lineas_oc.c.orden_compra_id))
        .group_by(lineas_oc.c.orden_compra_id)
        .cte("cuentas")
        .prefix_with("MATERIALIZED")
    )
    pagina = _pagina(filtradas, parametros, ESPECIFICACION_COMPRAS, clave_hmac)
    totales = select(
        select(func.count()).select_from(filtradas).scalar_subquery().label("total_ordenes"),
        select(func.coalesce(func.sum(filtradas.c.monto), 0)).scalar_subquery().label("total_monto"),
        select(func.coalesce(func.sum(cuentas.c.lineas_sin_costo), 0)).scalar_subquery().label("total_sin_costo"),
        func.now().label("consultado_en"),
    ).subquery("totales")
    return (
        select(
            *pagina.c,
            func.coalesce(cuentas.c.lineas, 0).label("lineas"),
            func.coalesce(cuentas.c.lineas_sin_costo, 0).label("lineas_sin_costo"),
            *totales.c,
        )
        .select_from(totales.outerjoin(pagina, true()).outerjoin(cuentas, cuentas.c.orden_compra_id == pagina.c.orden_id))
        .order_by(pagina.c.posicion)
    )


_SIN_ENVIAR: Final = text(
    "SELECT count(*) FROM abasto.orden_compra o WHERE o.estado = ANY(CAST(:estados AS text[])) "
    "AND (CAST(:sucursales AS uuid[]) IS NULL OR o.sucursal_destino_id = ANY(CAST(:sucursales AS uuid[])))"
)


async def compras(sesion: AsyncSession, parametros: ParametrosLista, clave_hmac: bytes) -> ComprasSalida:
    """Una página de las órdenes de compra enviadas, con los totales de todo el filtro. `sin_enviar` cuenta las que todavía
    no son compra en las sucursales elegidas.

    Una sucursal o un proveedor que no es de la persona es 404 `NO_ENCONTRADO`.
    """
    await _comprobar_pedidos(sesion, parametros)
    corte = await _corte(sesion, parametros)
    juntas = (await sesion.execute(_lista_de_ordenes(parametros, clave_hmac), {"desde": corte.desde})).all()
    filas = [f for f in juntas if f.posicion is not None]
    total = juntas[0]
    sucursales = parametros.filtros.get("sucursal_id")
    valores = {
        "estados": list(_ESTADOS_SIN_ENVIAR),
        "sucursales": None if sucursales is None else [UUID(s) for s in sucursales],
    }
    sin_enviar = (await sesion.execute(_SIN_ENVIAR, valores)).scalar_one()
    return ComprasSalida(
        datos=[
            FilaCompra(
                orden_id=f.orden_id,
                numero=f.numero,
                fecha=f.fecha,
                proveedor=f.proveedor,
                sucursal=f.sucursal,
                estado=f.estado,
                estado_texto=servicio.TEXTO_ESTADO_ORDEN[f.estado],
                lineas=f.lineas,
                lineas_sin_costo=f.lineas_sin_costo,
                monto_estimado_clp=f.monto,
                es_atrasada=f.es_atrasada,
                entrega_confirmada=f.entrega_confirmada,
                cerrada_en=f.cerrada_en,
            )
            for f in filas_de_la_pagina(filas, parametros)
        ],
        pagina=armar_pagina(filas, parametros, ESPECIFICACION_COMPRAS, clave_hmac, total.total_ordenes),
        totales=TotalesCompra(
            ordenes=total.total_ordenes, monto_estimado_clp=total.total_monto, lineas_sin_costo=total.total_sin_costo
        ),
        sin_enviar=sin_enviar,
        historial=corte.historial,
        consultado_en=total.consultado_en,
    )


# --- Productos pedidos -------------------------------------------------------------------------------------------------------


def _lista_de_lineas(parametros: ParametrosLista, clave_hmac: bytes, buscados: list[UUID] | None) -> Select[Any]:
    """La página y los totales por unidad en una sola sentencia: cada fila del resultado junta la fila número `posicion` de la
    página (nula si ya no quedan) con la unidad número `total_posicion` de los totales (nula igual).

    Las líneas se suman primero por producto y de ahí por unidad: así el producto se junta una vez por producto y no por línea.
    """
    base = filtrada(select(_LINEAS), parametros.model_copy(update={"q": None}), ESPECIFICACION_LINEAS)
    if buscados is not None:
        base = base.where(_es_alguno(_LINEAS.c.producto_id, buscados))
    todas = _de_todo_el_filtro(base)
    ordenables: FromClause = todas
    if parametros.orden.removeprefix("-") == "codigo":
        con_producto = todas.join(_PRODUCTO, _PRODUCTO.c.id == todas.c.producto_id)
        ordenables = select(*todas.c, _PRODUCTO.c.codigo).select_from(con_producto).subquery("con_codigo")
    pagina = _pagina(ordenables, parametros, ESPECIFICACION_LINEAS, clave_hmac)
    sumas = ("pedido", "recibido", "cancelado", "pendiente", "recibido_de_mas", "monto", "filas", "sin_costo")
    por_producto = (
        select(
            todas.c.producto_id,
            func.sum(todas.c.pedido).label("pedido"),
            func.sum(todas.c.recibido).label("recibido"),
            func.sum(todas.c.cancelado).label("cancelado"),
            func.sum(todas.c.pendiente).label("pendiente"),
            func.sum(func.greatest(todas.c.recibido - todas.c.pedido, 0)).label("recibido_de_mas"),
            func.sum(todas.c.monto).label("monto"),
            func.count().label("filas"),
            func.count().filter(todas.c.costo == 0).label("sin_costo"),
        )
        .group_by(todas.c.producto_id)
        .subquery("por_producto")
    )
    unidades = (
        select(_PRODUCTO.c.unidad_base.label("unidad"), *(func.sum(por_producto.c[n]).label(n) for n in sumas))
        .select_from(por_producto.join(_PRODUCTO, _PRODUCTO.c.id == por_producto.c.producto_id))
        .group_by(_PRODUCTO.c.unidad_base)
        .subquery("unidades")
    )
    totales = select(
        *(c.label(f"total_{c.name}") for c in unidades.c),
        func.row_number().over(order_by=unidades.c.unidad).label("total_posicion"),
    ).subquery("totales")
    filas = (
        select(
            *(c for c in pagina.c if c.name != "codigo"),
            _PRODUCTO.c.codigo,
            _PRODUCTO.c.descripcion,
            _PRODUCTO.c.unidad_base.label("unidad"),
            _PROVEEDOR.c.nombre.label("proveedor"),
            _SUCURSAL.c.nombre.label("sucursal"),
        )
        .select_from(
            pagina.outerjoin(_PRODUCTO, _PRODUCTO.c.id == pagina.c.producto_id)
            .outerjoin(_PROVEEDOR, _PROVEEDOR.c.id == pagina.c.proveedor_id)
            .outerjoin(_SUCURSAL, _SUCURSAL.c.id == pagina.c.sucursal_id)
        )
        .subquery("filas")
    )
    return (
        select(*filas.c, *totales.c, func.now().label("consultado_en"))
        .select_from(filas.join(totales, filas.c.posicion == totales.c.total_posicion, full=True))
        .order_by(filas.c.posicion, totales.c.total_posicion)
    )


async def lineas(sesion: AsyncSession, parametros: ParametrosLista, clave_hmac: bytes) -> ComprasLineasSalida:
    """Una página de los productos pedidos (una fila por línea de orden), con los totales de todo el filtro por unidad.

    Una sucursal o un proveedor que no es de la persona es 404 `NO_ENCONTRADO`.
    """
    await _comprobar_pedidos(sesion, parametros)
    corte = await _corte(sesion, parametros)
    buscados = await _productos_buscados(sesion, parametros, ESPECIFICACION_LINEAS)
    sentencia = _lista_de_lineas(parametros, clave_hmac, buscados)
    juntas = (await sesion.execute(sentencia, {"desde": corte.desde})).all()
    filas = [f for f in juntas if f.posicion is not None]
    unidades = [f for f in juntas if f.total_posicion is not None]
    # Sin nada en el filtro no llega ninguna fila: la hora de la foto se pregunta aparte.
    consultado: datetime = juntas[0].consultado_en if juntas else (await sesion.execute(select(func.now()))).scalar_one()
    return ComprasLineasSalida(
        datos=[
            FilaCompraLinea(
                linea_id=f.linea_id,
                orden_id=f.orden_id,
                numero=f.numero,
                fecha=f.fecha,
                proveedor=f.proveedor,
                sucursal=f.sucursal,
                estado_texto=servicio.TEXTO_ESTADO_ORDEN[f.estado],
                producto_id=f.producto_id,
                codigo=f.codigo,
                descripcion=f.descripcion,
                unidad=f.unidad,
                pedido=f.pedido,
                recibido=f.recibido,
                cancelado=f.cancelado,
                pendiente=f.pendiente,
                recibido_de_mas=max(f.recibido - f.pedido, Decimal(0)),
                costo_unitario_clp=f.costo or None,
                monto_estimado_clp=f.monto if f.costo else None,
            )
            for f in filas_de_la_pagina(filas, parametros)
        ],
        pagina=armar_pagina(filas, parametros, ESPECIFICACION_LINEAS, clave_hmac, int(sum(u.total_filas for u in unidades))),
        totales=[
            TotalUnidadCompra(
                unidad=u.total_unidad,
                pedido=u.total_pedido,
                recibido=u.total_recibido,
                cancelado=u.total_cancelado,
                pendiente=u.total_pendiente,
                recibido_de_mas=u.total_recibido_de_mas,
            )
            for u in unidades
        ],
        monto_estimado_clp=float(sum((u.total_monto for u in unidades), Decimal(0))),
        lineas_sin_costo=int(sum(u.total_sin_costo for u in unidades)),
        historial=corte.historial,
        consultado_en=consultado,
    )


# --- Recepciones -------------------------------------------------------------------------------------------------------------


def _lista_de_recepciones(parametros: ParametrosLista, clave_hmac: bytes, buscados: list[UUID] | None) -> Select[Any]:
    """Una fila por recepción de la página, con el total repetido; sin recepciones en la página llega una con `posicion` nula.

    Con búsqueda (`buscados`, los productos que calzan), las recepciones son las que traen alguno, y de cada una se cuentan y
    detallan solo esos.
    """
    sin_busqueda = parametros.model_copy(update={"q": None})
    base = filtrada(select(_RECEPCIONES), sin_busqueda, ESPECIFICACION_RECEPCIONES)
    rl = _RECEPCION_LINEA
    if buscados is not None:
        con_el_producto = select(rl.c.recepcion_id).where(_es_alguno(rl.c.producto_id, buscados))
        if len(buscados) <= BUSQUEDA_ACOTADA:
            # Se entra por las líneas de las órdenes, que tienen índice por orden y producto; las líneas recibidas no tienen
            # uno por producto, y recorrerlas todas para unos pocos tarda segundos.
            r, oc = _RECEPCION, _ORDEN_COMPRA_LINEA
            con_el_producto = (
                select(rl.c.recepcion_id)
                .select_from(
                    r.join(oc, oc.c.orden_compra_id == r.c.orden_compra_id).join(
                        rl, and_(rl.c.recepcion_id == r.c.id, rl.c.orden_compra_linea_id == oc.c.id)
                    )
                )
                .where(_es_alguno(oc.c.producto_id, buscados))
            )
        base = base.where(_RECEPCIONES.c.recepcion_id.in_(con_el_producto))
    filtradas = _de_todo_el_filtro(base)
    pagina = _pagina(filtradas, parametros, ESPECIFICACION_RECEPCIONES, clave_hmac)
    # Lo de cada recepción se busca solo para las de la página.
    por_producto = select(rl.c.recepcion_id, rl.c.producto_id, func.sum(rl.c.cantidad).label("cantidad")).where(
        rl.c.recepcion_id.in_(select(pagina.c.recepcion_id))
    )
    if buscados is not None:
        por_producto = por_producto.where(_es_alguno(rl.c.producto_id, buscados))
    recibido = por_producto.group_by(rl.c.recepcion_id, rl.c.producto_id).subquery("recibido")
    coincidencias: ColumnElement[Any] = null()
    origen: Any = recibido
    if buscados is not None:
        detalle = func.jsonb_build_object(
            "producto_id",
            _PRODUCTO.c.id,
            "codigo",
            _PRODUCTO.c.codigo,
            "unidad",
            _PRODUCTO.c.unidad_base,
            "cantidad",
            recibido.c.cantidad,
        )
        coincidencias = func.jsonb_agg(aggregate_order_by(detalle, _PRODUCTO.c.codigo, _PRODUCTO.c.id))
        origen = recibido.join(_PRODUCTO, _PRODUCTO.c.id == recibido.c.producto_id)
    cuentas = (
        select(recibido.c.recepcion_id, func.count().label("productos"), coincidencias.label("coincidencias"))
        .select_from(origen)
        .group_by(recibido.c.recepcion_id)
        .cte("cuentas")
        # Sin materializar, PostgreSQL estima una sola fila y vuelve a agregar las líneas de toda la página por cada recepción.
        .prefix_with("MATERIALIZED")
    )
    totales = select(
        select(func.count()).select_from(filtradas).scalar_subquery().label("total_recepciones"),
        func.now().label("consultado_en"),
    ).subquery("totales")
    return (
        select(
            *pagina.c,
            _PROVEEDOR.c.nombre.label("proveedor"),
            _SUCURSAL.c.nombre.label("sucursal"),
            _USUARIO.c.nombre.label("registrador"),
            func.coalesce(cuentas.c.productos, 0).label("productos"),
            cuentas.c.coincidencias,
            *totales.c,
        )
        .select_from(
            totales.outerjoin(pagina, true())
            .outerjoin(_PROVEEDOR, _PROVEEDOR.c.id == pagina.c.proveedor_id)
            .outerjoin(_SUCURSAL, _SUCURSAL.c.id == pagina.c.sucursal_id)
            .outerjoin(_USUARIO, _USUARIO.c.id == pagina.c.registrada_por)
            .outerjoin(cuentas, cuentas.c.recepcion_id == pagina.c.recepcion_id)
        )
        .order_by(pagina.c.posicion)
    )


async def recepciones(sesion: AsyncSession, parametros: ParametrosLista, clave_hmac: bytes) -> RecepcionesSalida:
    """Una página de las recepciones de las órdenes visibles, con cuántas son en todo el filtro.

    Una sucursal o un proveedor que no es de la persona es 404 `NO_ENCONTRADO`.
    """
    await _comprobar_pedidos(sesion, parametros)
    corte = await _corte(sesion, parametros)
    buscados = await _productos_buscados(sesion, parametros, ESPECIFICACION_RECEPCIONES)
    sentencia = _lista_de_recepciones(parametros, clave_hmac, buscados)
    juntas = (await sesion.execute(sentencia, {"desde": corte.desde})).all()
    filas = [f for f in juntas if f.posicion is not None]
    total = juntas[0]
    return RecepcionesSalida(
        datos=[
            FilaRecepcion(
                recepcion_id=f.recepcion_id,
                fecha=f.fecha,
                numero_documento=f.numero_documento,
                orden_id=f.orden_id,
                numero_oc=f.numero_oc,
                proveedor=f.proveedor,
                sucursal=f.sucursal,
                registrada_por=f.registrador,
                productos=f.productos,
                coincidencias=[CantidadProducto.model_validate(c) for c in f.coincidencias or []],
            )
            for f in filas_de_la_pagina(filas, parametros)
        ],
        pagina=armar_pagina(filas, parametros, ESPECIFICACION_RECEPCIONES, clave_hmac, total.total_recepciones),
        total_recepciones=total.total_recepciones,
        historial=corte.historial,
        consultado_en=total.consultado_en,
    )
