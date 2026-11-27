"""Las consultas de las vistas de solo lectura (especificación del 26-11-2026, secciones 5 y 6). Hoy: Stock.

Solo `SELECT`: quien llama abre la transacción con `abrir_lectura`, así las filas, los totales, los conteos y la frescura salen
de la misma foto de la base. Todo número lo calcula la base, en `numeric`; pasa a `float` solo al serializar. Abasto no suma ni
resta nada al stock informado. Las filas y los conteos se limitan a las sucursales visibles que entrega la frescura, y lo que
parte de la tabla `sucursal` lleva `app.sucursal_permitida` (la RLS no filtra esa tabla).
"""

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any, Final
from uuid import UUID

from sqlalchemy import Boolean, ColumnElement, Date, Numeric, Row, Select, Text, Uuid, column, distinct, func, or_, select, text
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
    aplicar,
    armar_pagina,
    filas_de_la_pagina,
    filtrada,
    leer_parametros,
)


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


def _desde_la_foto(movimiento: transito.Movimiento, sin_foto: str = "NULL") -> str:
    """La suma por par de lo posterior a la última foto del par; `sin_foto` es la fecha desde la que cuenta si no tiene.

    La foto se busca por índice en cada línea del movimiento y no uniendo con los pares: con RLS el planificador estima muy
    pocas filas y esa unión terminaba comparando todas las líneas con todos los pares.
    """
    foto = f"""(SELECT max(uf.fecha_datos) FROM abasto.foto_stock uf
                  WHERE uf.sucursal_id = {movimiento.sucursal} AND uf.producto_id = {movimiento.producto})"""  # noqa: S608
    return movimiento.por_par(f"coalesce({foto}, CAST({sin_foto} AS date))")


# Cada movimiento del tránsito se suma una sola vez para todas las sucursales pedidas, con las definiciones de `transito`, y
# se une a los pares: como subconsulta repetida en cada par, el costo crece como pares por recepciones. Sin foto ningún
# despacho es posterior a ella (solo sale lo aprobado o en preparación) y lo recibido no se muestra.
_MOVIMIENTOS: Final = " UNION ALL ".join(
    f"SELECT sucursal_id, producto_id, {columnas} FROM ({consulta}) m"  # noqa: S608 -- solo fragmentos fijos del código
    for columnas, consulta in (
        ("cantidad AS en_camino, 0 AS recibido, 0 AS sale", transito.ORDENES_ABIERTAS.por_par()),
        ("cantidad, 0, 0", transito.TRASLADOS_HACIA.por_par()),
        ("0, cantidad, 0", _desde_la_foto(transito.RECIBIDO_DE_ORDENES)),
        ("0, cantidad, 0", _desde_la_foto(transito.RECIBIDO_DE_TRASLADOS)),
        ("0, 0, cantidad", _desde_la_foto(transito.SALIENTE, "'infinity'")),
    )
)

# `actual` es cada par con su última foto, buscada por índice. `reservado` sigue la regla de `motor_entrada._comprometidos`
# con corte hoy.
_FILAS_DE_STOCK: Final = f"""
    WITH elegidas AS (
        SELECT * FROM unnest(CAST(:sucursales AS uuid[]), CAST(:nombres AS text[]), CAST(:ultimas AS date[]),
                             CAST(:cortes AS date[])) AS s(id, nombre, ultima_carga, corte)
    ), actual AS MATERIALIZED (
        SELECT p.id AS producto_id, p.codigo, p.descripcion, p.unidad_base AS unidad, s.id AS sucursal_id,
               s.nombre AS sucursal, s.ultima_carga, s.corte, f.stock_fisico AS stock, f.fecha_datos AS fecha_stock
          FROM abasto.producto p CROSS JOIN elegidas s
          LEFT JOIN LATERAL (
              SELECT fs.stock_fisico, fs.fecha_datos FROM abasto.foto_stock fs
               WHERE fs.sucursal_id = s.id AND fs.producto_id = p.id
               ORDER BY fs.fecha_datos DESC LIMIT 1
          ) f ON true
         WHERE p.eliminado_en IS NULL AND {_CON_DATOS}
    ), movimiento AS MATERIALIZED (
        SELECT sucursal_id, producto_id, sum(en_camino) AS en_camino, sum(recibido) AS recibido, sum(sale) AS sale
          FROM ({_MOVIMIENTOS}) t
         GROUP BY sucursal_id, producto_id
    )
    SELECT concat(par.producto_id, ':', par.sucursal_id) AS fila_id, par.producto_id, par.codigo, par.descripcion, par.unidad,
           par.sucursal_id, par.sucursal, par.stock, par.fecha_stock,
           r.cantidad AS reservado, r.fecha_datos AS reservado_fecha,
           coalesce(m.en_camino, 0) AS en_camino,
           CASE WHEN par.fecha_stock IS NOT NULL THEN coalesce(m.recibido, 0) END AS recibido_despues,
           coalesce(m.sale, 0) AS sale_en_traslado,
           coalesce(par.fecha_stock < par.ultima_carga, false) AS no_vino_en_ultima_carga,
           coalesce(par.fecha_stock <= par.corte, false) AS atrasado,
           EXISTS (SELECT 1 FROM abasto.venta v
                    WHERE v.sucursal_id = par.sucursal_id AND v.producto_id = par.producto_id
                      AND v.fecha > par.fecha_stock) AS con_ventas_posteriores,
           coalesce(par.descripcion, '') AS orden_descripcion,
           coalesce(par.fecha_stock, DATE '0001-01-01') AS orden_fecha
      FROM actual par
      LEFT JOIN movimiento m ON m.sucursal_id = par.sucursal_id AND m.producto_id = par.producto_id
      LEFT JOIN LATERAL (
          SELECT c.cantidad, c.fecha_datos FROM abasto.comprometido c
           WHERE c.sucursal_id = par.sucursal_id AND c.producto_id = par.producto_id AND c.fecha_datos <= :hoy
             AND c.fecha_datos >= coalesce(
                     (SELECT max(h.fecha_datos) FROM abasto.foto_stock h
                       WHERE h.sucursal_id = par.sucursal_id AND h.producto_id = par.producto_id AND h.fecha_datos <= :hoy),
                     c.fecha_datos)
           ORDER BY c.fecha_datos DESC LIMIT 1
      ) r ON true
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
        column("con_ventas_posteriores", Boolean),
        column("orden_descripcion", Text),
        column("orden_fecha", Date),
    ]
    return text(_FILAS_DE_STOCK).columns(*columnas).subquery("stock_actual")


_STOCK: Final = _subconsulta_de_stock()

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


def _totales(unidades: Sequence[Row[Any]]) -> TotalesStock:
    # Cada producto tiene una sola unidad: los productos distintos del filtro son la suma de los de cada una.
    conteos = {
        c: sum(u._mapping[c] for u in unidades) for c in ("filas", "productos", "en_cero", "negativos", "atrasadas", "sin_dato")
    }
    return TotalesStock(
        **conteos,
        fecha_min=min((u.fecha_min for u in unidades if u.fecha_min is not None), default=None),
        fecha_max=max((u.fecha_max for u in unidades if u.fecha_max is not None), default=None),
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
    filas = (await sesion.execute(aplicar(base, parametros, ESPECIFICACION_STOCK, clave_hmac), valores)).all()
    resumen = _totales_por_unidad(filtrada(base, parametros, ESPECIFICACION_STOCK))
    totales = _totales((await sesion.execute(resumen, valores)).all())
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
