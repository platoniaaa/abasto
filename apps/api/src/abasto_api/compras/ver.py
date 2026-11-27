"""Las consultas de las vistas de solo lectura (especificación del 26-11-2026, secciones 5 y 6). Hoy: Stock; Ventas está en
`ver_ventas`.

Solo `SELECT`: quien llama abre la transacción con `abrir_lectura`, así las filas, los totales, los conteos y la frescura salen
de la misma foto de la base. Todo número lo calcula la base, en `numeric`; pasa a `float` solo al serializar. Abasto no suma ni
resta nada al stock informado. Las filas y los conteos se limitan a las sucursales visibles que entrega la frescura, y lo que
parte de la tabla `sucursal` lleva `app.sucursal_permitida` (la RLS no filtra esa tabla).
"""

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any, Final
from uuid import UUID

from sqlalchemy import (
    Boolean,
    ColumnElement,
    Date,
    Numeric,
    Select,
    Text,
    Uuid,
    column,
    distinct,
    exists,
    func,
    or_,
    select,
    table,
    text,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import Subquery

from abasto_api.claves import ClavesPlataforma
from abasto_api.compras import servicio, transito
from abasto_api.compras.frescura import Frescura, cortes_de_atraso, frescura
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_CAMPO
from abasto_api.esquemas.base import ModeloSalida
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


class Historial(ModeloSalida):
    """Lo que el plan deja ver (sección 4): `desde` es el corte (nulo sin límite) y `recortado` dice si lo pedido empezaba
    antes. `texto` es lo que la pantalla muestra junto a los totales en ese caso."""

    desde: date | None
    recortado: bool
    texto: str | None


class FilaStock(ModeloSalida):
    producto_id: UUID
    codigo: str
    descripcion: str | None
    unidad: str
    sucursal_id: UUID
    sucursal: str
    stock: float | None
    fecha_stock: date | None
    reservado: float | None
    reservado_fecha: date | None
    en_camino: float
    recibido_despues: float | None
    sale_en_traslado: float
    no_vino_en_ultima_carga: bool
    atrasado: bool
    con_ventas_posteriores: bool


class TotalUnidadStock(ModeloSalida):
    unidad: str
    filas: int
    stock: float | None
    reservado: float | None
    filas_con_reservado: int
    en_camino: float
    recibido_despues: float
    sale_en_traslado: float


class TotalesStock(ModeloSalida):
    filas: int
    productos: int
    en_cero: int
    negativos: int
    atrasadas: int
    sin_dato: int
    fecha_min: date | None
    """La fecha de stock más antigua entre las filas atrasadas."""
    fecha_max: date | None
    """La fecha de stock más reciente entre las filas atrasadas."""
    por_unidad: list[TotalUnidadStock]


class StockSalida(RespuestaLista[FilaStock]):
    totales: TotalesStock
    frescura: Frescura
    eliminados_con_stock: int
    productos_sin_datos: int
    en_sucursales_inactivas: int
    fecha_calculo: date | None


# Un producto en una sucursal es una fila si tiene alguna venta o foto de stock: los mismos pares de `servicio._ITEMS`. Se
# pregunta con subconsultas de un valor y no con `EXISTS`: con `EXISTS` el planificador puede preferir leer una vez toda la
# tabla de ventas, y con RLS eso tarda segundos.
_CON_DATOS: Final = """((SELECT true FROM abasto.foto_stock fs WHERE fs.producto_id = p.id AND fs.sucursal_id = s.id LIMIT 1)
             IS NOT NULL
            OR (SELECT true FROM abasto.venta v WHERE v.producto_id = p.id AND v.sucursal_id = s.id LIMIT 1) IS NOT NULL)"""


# La fecha de foto más antigua entre los pares: nada anterior o de ese día es posterior a la foto de alguno, así que no se
# lee. Basta un par con una foto vieja para que este piso no ahorre nada: por eso cada línea leída se descarta por la foto de
# su propio par antes de agrupar.
_PISO: Final = "(SELECT min(a.fecha_stock) FROM actual a)"

# Cada movimiento del tránsito se lee una sola vez para todas las sucursales pedidas, con las definiciones de `transito`:
# como subconsulta repetida en cada par, el costo crece como pares por recepciones.
_MOVIMIENTOS: Final = " UNION ALL ".join(
    f"SELECT sucursal_id, producto_id, fecha, {columnas} FROM ({consulta}) m"  # noqa: S608 -- solo fragmentos fijos del código
    for columnas, consulta in (
        ("cantidad AS en_camino, 0 AS recibido, 0 AS sale", transito.ORDENES_ABIERTAS.lineas()),
        ("cantidad, 0, 0", transito.TRASLADOS_HACIA.lineas()),
        ("0, cantidad, 0", transito.RECIBIDO_DE_ORDENES.lineas(_PISO)),
        ("0, cantidad, 0", transito.RECIBIDO_DE_TRASLADOS.lineas(_PISO)),
        ("0, 0, cantidad", transito.SALIENTE.lineas(_PISO)),
    )
)

# `actual` es cada par con su última foto y su reservado, buscados por índice una sola vez; `reservado` sigue la regla de
# `motor_entrada._comprometidos` con corte hoy. Cada línea de movimiento cuenta si no tiene fecha (lo pendiente de llegar y lo
# aprobado o en preparación) o si es posterior a la foto de su par; sin foto, nada con fecha es posterior. Las líneas se
# juntan con su par con un `FULL JOIN`, que PostgreSQL solo sabe hacer por hash o por mezcla: con RLS el planificador estima
# muy pocas filas (menos aún con los filtros de afuera) y con otro `JOIN` comparaba cada par con cada movimiento. La
# condición va dentro de `coalesce` para que no lo convierta en otro `JOIN`. Lo que cuenta se apila con los pares y se agrupa
# por par.
_FILAS_DE_STOCK: Final = f"""
    WITH elegidas AS (
        SELECT * FROM unnest(CAST(:sucursales AS uuid[]), CAST(:nombres AS text[]), CAST(:ultimas AS date[]),
                             CAST(:cortes AS date[])) AS s(id, nombre, ultima_carga, corte)
    ), actual AS MATERIALIZED (
        SELECT p.id AS producto_id, p.codigo, p.descripcion, p.unidad_base AS unidad, s.id AS sucursal_id,
               s.nombre AS sucursal, s.ultima_carga, s.corte, f.stock_fisico AS stock, f.fecha_datos AS fecha_stock,
               r.cantidad AS reservado, r.fecha_datos AS reservado_fecha
          FROM abasto.producto p CROSS JOIN elegidas s
          LEFT JOIN LATERAL (
              SELECT fs.stock_fisico, fs.fecha_datos FROM abasto.foto_stock fs
               WHERE fs.sucursal_id = s.id AND fs.producto_id = p.id
               ORDER BY fs.fecha_datos DESC LIMIT 1
          ) f ON true
          LEFT JOIN LATERAL (
              SELECT c.cantidad, c.fecha_datos FROM abasto.comprometido c
               WHERE c.sucursal_id = s.id AND c.producto_id = p.id AND c.fecha_datos <= :hoy
                 AND c.fecha_datos >= coalesce(
                         CASE WHEN f.fecha_datos <= :hoy THEN f.fecha_datos
                              ELSE (SELECT max(h.fecha_datos) FROM abasto.foto_stock h
                                     WHERE h.sucursal_id = s.id AND h.producto_id = p.id AND h.fecha_datos <= :hoy) END,
                         c.fecha_datos)
               ORDER BY c.fecha_datos DESC LIMIT 1
          ) r ON true
         WHERE p.eliminado_en IS NULL
           AND (f.fecha_datos IS NOT NULL
                OR (SELECT true FROM abasto.venta v WHERE v.producto_id = p.id AND v.sucursal_id = s.id LIMIT 1) IS NOT NULL)
    ), junto AS (
        SELECT sucursal_id, producto_id, codigo, descripcion, unidad, sucursal, ultima_carga, corte, stock, fecha_stock,
               reservado, reservado_fecha, 0 AS en_camino, 0 AS recibido, 0 AS sale
          FROM actual
         UNION ALL
        SELECT a.sucursal_id, a.producto_id, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
               NULL, NULL, m.en_camino, m.recibido, m.sale
          FROM ({_MOVIMIENTOS}) m
          FULL JOIN (SELECT sucursal_id, producto_id, fecha_stock FROM actual) a
            ON a.sucursal_id = m.sucursal_id AND a.producto_id = m.producto_id
         WHERE coalesce(a.producto_id = m.producto_id AND (m.fecha IS NULL OR m.fecha > a.fecha_stock), false)
    ), par AS (
        SELECT sucursal_id, producto_id, max(codigo) AS codigo, max(descripcion) AS descripcion, max(unidad) AS unidad,
               max(sucursal) AS sucursal, max(ultima_carga) AS ultima_carga, max(corte) AS corte, max(stock) AS stock,
               max(fecha_stock) AS fecha_stock, max(reservado) AS reservado, max(reservado_fecha) AS reservado_fecha,
               sum(en_camino) AS en_camino, sum(recibido) AS recibido, sum(sale) AS sale
          FROM junto
         GROUP BY sucursal_id, producto_id
    )
    SELECT concat(producto_id, ':', sucursal_id) AS fila_id, producto_id, codigo, descripcion, unidad, sucursal_id, sucursal,
           stock, fecha_stock, reservado, reservado_fecha, en_camino,
           CASE WHEN fecha_stock IS NOT NULL THEN recibido END AS recibido_despues,
           sale AS sale_en_traslado,
           coalesce(fecha_stock < ultima_carga, false) AS no_vino_en_ultima_carga,
           coalesce(fecha_stock <= corte, false) AS atrasado,
           coalesce(descripcion, '') AS orden_descripcion,
           coalesce(fecha_stock, DATE '0001-01-01') AS orden_fecha
      FROM par
    """  # noqa: S608 -- solo une fragmentos fijos; los datos van como parámetros


def _subconsulta_de_stock() -> Subquery:
    columnas: list[ColumnElement[Any]] = [
        column("fila_id", Text),
        column("producto_id", Uuid),
        column("codigo", Text),
        column("descripcion", Text),
        column("unidad", Text),
        column("sucursal_id", Uuid),
        column("sucursal", Text),
        column("stock", Numeric),
        column("fecha_stock", Date),
        column("reservado", Numeric),
        column("reservado_fecha", Date),
        column("en_camino", Numeric),
        column("recibido_despues", Numeric),
        column("sale_en_traslado", Numeric),
        column("no_vino_en_ultima_carga", Boolean),
        column("atrasado", Boolean),
        column("orden_descripcion", Text),
        column("orden_fecha", Date),
    ]
    return text(_FILAS_DE_STOCK).columns(*columnas).subquery("stock_actual")


_STOCK: Final = _subconsulta_de_stock()

_VENTA: Final = table("venta", column("sucursal_id", Uuid), column("producto_id", Uuid), column("fecha", Date), schema="abasto")

ESPECIFICACION_STOCK: Final = EspecificacionLista(
    campos_orden={"codigo": _STOCK.c.codigo, "descripcion": _STOCK.c.orden_descripcion, "fecha_stock": _STOCK.c.orden_fecha},
    orden_defecto="codigo",
    filtros={"sucursal_id": _STOCK.c.sucursal_id},
    rangos={},
    campos_q=(_STOCK.c.codigo, _STOCK.c.descripcion),
    columna_id=_STOCK.c.fila_id,
)

# Las casillas de la pantalla, que se combinan con "o". Sin foto el stock es nulo: no es cero ni negativo.
_SITUACIONES: Final[Mapping[str, ColumnElement[bool]]] = {
    "cero": _STOCK.c.stock == 0,
    "negativo": _STOCK.c.stock < 0,
    "atrasado": _STOCK.c.atrasado.is_(True),
    "sin_dato": _STOCK.c.stock.is_(None),
}

# Lo que la vista no muestra: productos eliminados con stock en las sucursales elegidas, productos sin ninguna venta ni foto en
# las que la persona ve, y los pares de sus sucursales inactivas o eliminadas.
_NO_MOSTRADOS: Final = text(
    f"""
    SELECT (SELECT count(*) FROM abasto.producto p
             WHERE p.eliminado_en IS NOT NULL
               AND EXISTS (SELECT 1 FROM abasto.foto_stock fs
                            WHERE fs.producto_id = p.id AND fs.sucursal_id = ANY(CAST(:sucursales AS uuid[]))))
           AS eliminados_con_stock,
           (SELECT count(*) FROM abasto.producto p
             WHERE p.eliminado_en IS NULL
               AND NOT EXISTS (SELECT 1 FROM abasto.sucursal s WHERE app.sucursal_permitida(s.id) AND {_CON_DATOS}))
           AS productos_sin_datos,
           (SELECT count(*) FROM abasto.producto p CROSS JOIN abasto.sucursal s
             WHERE p.eliminado_en IS NULL AND (NOT s.activa OR s.eliminado_en IS NOT NULL)
               AND app.sucursal_permitida(s.id) AND {_CON_DATOS})
           AS en_sucursales_inactivas
    """  # noqa: S608 -- solo une un fragmento fijo
)


def _invalido(campo: str, codigo: CodigoCampo) -> CampoInvalido:
    return CampoInvalido(campo=campo, codigo=codigo, mensaje=MENSAJE_POR_CAMPO[codigo])


def parametros_de_stock(consulta: Mapping[str, str], claves: ClavesPlataforma) -> ParametrosLista:
    """La consulta HTTP de `GET /stock` validada: 422 `VALIDACION` con todos los campos malos. `situacion` (las casillas, una
    lista separada por comas) se separa antes de `leer_parametros`, que no la conoce, y queda en `propios`."""
    resto = dict(consulta)
    situacion = resto.pop("situacion", None)
    casillas = [] if situacion is None else sorted(set(situacion.split(",")))
    errores = [] if set(casillas) <= set(_SITUACIONES) else [_invalido("situacion", CodigoCampo.VALOR_NO_PERMITIDO)]
    try:
        parametros = leer_parametros(resto, ESPECIFICACION_STOCK, claves)
    except ErrorAbasto as error:
        raise ErrorAbasto(CodigoError.VALIDACION, campos=[*error.campos, *errores]) from error
    if errores:
        raise ErrorAbasto(CodigoError.VALIDACION, campos=errores)
    return parametros.model_copy(update={"propios": {"situacion": casillas}}) if casillas else parametros


def _totales_por_unidad(base: Select[Any]) -> Select[Any]:
    """Los conteos y las sumas de todo el filtro, por unidad: nunca se suman unidades distintas."""
    t = base.subquery()
    atrasada = t.c.atrasado.is_(True)
    return (
        select(
            t.c.unidad,
            func.count().label("filas"),
            func.count(distinct(t.c.producto_id)).label("productos"),
            func.count().filter(t.c.stock == 0).label("en_cero"),
            func.count().filter(t.c.stock < 0).label("negativos"),
            func.count().filter(atrasada).label("atrasadas"),
            func.count().filter(t.c.stock.is_(None)).label("sin_dato"),
            func.min(t.c.fecha_stock).filter(atrasada).label("fecha_min"),
            func.max(t.c.fecha_stock).filter(atrasada).label("fecha_max"),
            func.sum(t.c.stock).label("stock"),
            func.sum(t.c.reservado).label("reservado"),
            func.count(t.c.reservado).label("filas_con_reservado"),
            func.sum(t.c.en_camino).label("en_camino"),
            func.coalesce(func.sum(t.c.recibido_despues), 0).label("recibido_despues"),
            func.sum(t.c.sale_en_traslado).label("sale_en_traslado"),
        )
        .group_by(t.c.unidad)
        .order_by(t.c.unidad)
    )


def _pagina_y_totales(base: Select[Any], parametros: ParametrosLista, clave_hmac: bytes) -> Select[Any]:
    """La página y los totales por unidad en una sola sentencia: las filas del filtro se calculan una vez y de ellas salen las
    dos cosas. Cada fila del resultado junta la fila número `posicion` de la página (nula si ya no quedan) con la unidad número
    `total_posicion` de los totales (nula igual), en las columnas `total_*`.

    `con_ventas_posteriores` se busca solo para las filas de la página: ni los filtros ni los totales la usan.
    """
    filtradas = filtrada(base, parametros, ESPECIFICACION_STOCK).cte("filtradas").prefix_with("MATERIALIZED")
    cortada = aplicar_a_filtradas(filtradas, parametros, ESPECIFICACION_STOCK, clave_hmac).subquery("cortada")
    posicion = func.row_number().over(order_by=orden_de(cortada, parametros, ESPECIFICACION_STOCK))
    pagina = select(*cortada.c, posicion.label("posicion")).subquery("pagina")
    con_ventas = exists().where(
        _VENTA.c.sucursal_id == pagina.c.sucursal_id,
        _VENTA.c.producto_id == pagina.c.producto_id,
        _VENTA.c.fecha > pagina.c.fecha_stock,
    )
    unidades = _totales_por_unidad(select(filtradas)).subquery("unidades")
    totales = select(
        *(c.label(f"total_{c.name}") for c in unidades.c),
        func.row_number().over(order_by=unidades.c.unidad).label("total_posicion"),
    ).subquery("totales")
    return (
        select(*pagina.c, con_ventas.label("con_ventas_posteriores"), *totales.c)
        .select_from(pagina.join(totales, pagina.c.posicion == totales.c.total_posicion, full=True))
        .order_by(pagina.c.posicion, totales.c.total_posicion)
    )


def _totales(unidades: Sequence[Mapping[str, Any]]) -> TotalesStock:
    # Cada producto tiene una sola unidad: los productos distintos del filtro son la suma de los de cada una.
    conteos = {c: sum(u[c] for u in unidades) for c in ("filas", "productos", "en_cero", "negativos", "atrasadas", "sin_dato")}
    return TotalesStock(
        **conteos,
        fecha_min=min((u["fecha_min"] for u in unidades if u["fecha_min"] is not None), default=None),
        fecha_max=max((u["fecha_max"] for u in unidades if u["fecha_max"] is not None), default=None),
        por_unidad=[TotalUnidadStock.model_validate(u) for u in unidades],
    )


async def stock(sesion: AsyncSession, hoy: date, parametros: ParametrosLista, clave_hmac: bytes) -> StockSalida:
    """Una página de la vista de Stock con los totales de todo el filtro y la frescura de las sucursales elegidas.

    Una sucursal de `sucursal_id` que no es de la persona es 404 `NO_ENCONTRADO`. No se recorta por el historial del plan: la
    última foto es el estado conocido, aunque sea antigua.
    """
    pedidas = parametros.filtros.get("sucursal_id")
    fechas = await frescura(sesion, hoy, None if pedidas is None else [UUID(s) for s in pedidas])
    ids = [s.sucursal_id for s in fechas.sucursales]
    cortes = await cortes_de_atraso(sesion, hoy, ids)
    valores = {
        "sucursales": ids,
        "nombres": [s.sucursal for s in fechas.sucursales],
        "ultimas": [s.stock_fecha for s in fechas.sucursales],
        "cortes": [cortes[i] for i in ids],
        "hoy": hoy,
    }
    base = select(_STOCK)
    casillas = parametros.propios.get("situacion")
    if casillas:
        base = base.where(or_(*(_SITUACIONES[c] for c in casillas)))
    juntas = (await sesion.execute(_pagina_y_totales(base, parametros, clave_hmac), valores)).all()
    filas = [f for f in juntas if f.posicion is not None]
    totales = _totales(
        [
            {n.removeprefix("total_"): v for n, v in f._mapping.items() if n.startswith("total_")}
            for f in juntas
            if f.total_posicion is not None
        ]
    )
    no_mostrados = (await sesion.execute(_NO_MOSTRADOS, {"sucursales": ids})).one()
    corrida = (await sesion.execute(servicio._CORRIDA_VIGENTE)).first()  # noqa: SLF001 -- la misma corrida de Sugerencias
    return StockSalida(
        datos=[FilaStock.model_validate(f) for f in filas_de_la_pagina(filas, parametros)],
        pagina=armar_pagina(filas, parametros, ESPECIFICACION_STOCK, clave_hmac, totales.filas),
        totales=totales,
        frescura=fechas,
        eliminados_con_stock=no_mostrados.eliminados_con_stock,
        productos_sin_datos=no_mostrados.productos_sin_datos,
        en_sucursales_inactivas=no_mostrados.en_sucursales_inactivas,
        fecha_calculo=None if corrida is None else corrida.fecha_corte,
    )
