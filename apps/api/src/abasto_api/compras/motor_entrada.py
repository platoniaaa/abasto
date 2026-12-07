"""La foto de entrada del motor (03 RF-MOT-001) leída de la base, dentro de la transacción de la ruta (la RLS aísla la empresa).

El motor no toca la base (RNF-MOT-005): esto lee ventas, fotos de stock, recepciones, OC, maestros, feriados y el calendario
de cada sucursal, y arma `abasto_motor.motor.Entrada`.

También lee el comprometido (02 RF-DAT-110), las equivalencias (03 RF-MOT-031), las políticas asignadas (RF-MOT-075) y la
versión vigente de `configuracion_motor` (RF-MOT-140), que reemplaza los valores por defecto sobre la tabla de CSL de OB15.
Un ciclo de equivalencias no se aplica y sus productos llevan REEMPLAZO_CICLO (RF-MOT-031.CA4).
TODO(definitiva): días especiales.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date, timedelta
from typing import Any, Final, NamedTuple

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api import planes
from abasto_api.compras import fechas_especiales
from abasto_motor.arbol import (
    MOTIVO_FUERA_DEL_PLAN,
    NO_COMPRAR,
    Asignada,
    Configuracion,
    Politica,
    configuracion_desde,
)
from abasto_motor.calendario import Calendario, Feriado, feriados_de_sucursal
from abasto_motor.demanda import HistoriaDia
from abasto_motor.equivalencias import Equivalencia, aplicar
from abasto_motor.frecuencia import ENVIOS_OC_DIAS
from abasto_motor.motor import Entrada, Item, Proveedor
from abasto_motor.plazo import lt_oc
from abasto_motor.servicio import TABLA_CSL, tabla_desde_nivel

_DIAS_HISTORIA = 760
"""24 meses cerrados más el mes en curso."""


def _f(valor: Any) -> float | None:
    return None if valor is None else float(valor)


def _iso_a_weekday(dias: list[int] | None) -> frozenset[int] | None:
    return None if not dias else frozenset(d - 1 for d in dias)


async def calendarios(sesion: AsyncSession) -> dict[str, Calendario]:
    """El calendario hábil de cada sucursal: días de atención, feriados de Chile que le aplican (02 RF-DAT-021.CA2)."""
    feriados = [
        Feriado(f.fecha, f.tipo, f.region_codigo, f.comuna)
        for f in await sesion.execute(text("SELECT fecha, tipo, region_codigo, comuna FROM abasto.feriado"))
    ]
    anios = frozenset(f.fecha.year for f in feriados)
    sucursales = await sesion.execute(
        text(
            "SELECT id, region_codigo, comuna, dias_semana_atencion, abre_feriados FROM abasto.sucursal "
            "WHERE eliminado_en IS NULL"
        )
    )
    return {
        str(s.id): Calendario(
            dias_semana=_iso_a_weekday(list(s.dias_semana_atencion)) or frozenset({0, 1, 2, 3, 4}),
            feriados=feriados_de_sucursal(feriados, s.region_codigo, s.comuna),
            abre_feriados=s.abre_feriados,
            anios_con_feriados=anios,
        )
        for s in sucursales
    }


_ALCANCES_DEL_PRODUCTO = ("producto", "producto_sucursal")


def _fijado_por_la_persona(item: Item) -> bool:
    """El producto es crítico o la persona le fijó un piso o un mínimo (en el producto o en una política del producto)."""
    return (
        item.es_critico
        or bool(item.piso)
        or any(a.alcance in _ALCANCES_DEL_PRODUCTO and (a.piso or a.minimo_fijo) for a in item.asignadas)
    )


def marcar_fuera_del_plan(items: Sequence[Item], limite_productos: int, valor_anual: Mapping[str, float]) -> list[Item]:
    """Deja calcular solo `limite_productos` productos (Gratis, T2 de confianza); el resto queda en `NO_COMPRAR` con motivo
    `FUERA_DEL_PLAN` y sugerido 0. Nada se borra: la carga guarda todos los productos.

    Orden determinista: primero los críticos y los que tienen piso o mínimo fijado por la persona, después por valor de venta
    anual (desc) y el código (asc) para desempatar. Así un crítico de poco valor nunca queda fuera por uno caro. El límite es
    por producto: todas sus sucursales entran o quedan fuera juntas.
    """
    prioridad: dict[str, tuple[bool, str]] = {}
    for item in items:
        antes = prioridad.get(item.producto_id)
        fijado = _fijado_por_la_persona(item) or (antes is not None and antes[0])
        prioridad[item.producto_id] = (fijado, item.codigo)
    orden = sorted(prioridad, key=lambda p: (not prioridad[p][0], -valor_anual.get(p, 0.0), prioridad[p][1]))
    dentro = set(orden[: max(limite_productos, 0)])
    fuera = Politica(modo=NO_COMPRAR, origen_modo="producto", motivo=MOTIVO_FUERA_DEL_PLAN)
    return [item if item.producto_id in dentro else replace(item, politica=fuera) for item in items]


async def leer_entrada(
    sesion: AsyncSession,
    base: list[Any],
    nivel_servicio: float,
    parametros_propuestos: Mapping[str, Any] | None = None,
    *,
    dias_historia: int = _DIAS_HISTORIA,
) -> Entrada:
    """`base`: las filas de `servicio._ITEMS` (una por producto × sucursal con su stock disponible y su tránsito).

    `parametros_propuestos` reemplaza la versión vigente de la configuración (la vista previa de RF-MOT-142).
    El límite de productos del plan (C6; `None` = sin límite) deja fuera del cálculo a los que pasan del plan gratis. Solo la
    corrida real deja el aviso del mes (`cupo_suave` escribe); la vista previa solo lee el límite, porque promete no guardar
    nada y podría correr en una transacción de solo lectura. `dias_historia`: cuántos días de ventas y fotos lee (la prueba con
    el pasado de confianza T5 lee más, para que el motor de hace 3 meses también vea 24 meses).
    """
    if parametros_propuestos is None:
        limite_productos = (await planes.cupo_suave(sesion, planes.ClaveLimite.LIMITE_PRODUCTOS, 0)).limite
    else:
        tope = await planes.limite(sesion, planes.ClaveLimite.LIMITE_PRODUCTOS)
        limite_productos = None if tope is None else int(tope)
    limites = (
        await sesion.execute(
            text(
                "SELECT (SELECT max(fecha_datos) FROM abasto.foto_stock) AS foto, "
                "(SELECT max(fecha) FROM abasto.venta) AS venta, "
                "(SELECT min(fecha) FROM abasto.venta) AS inicio"
            )
        )
    ).one()
    fecha_datos: date = limites.foto or limites.venta  # RF-MOT-001.CA4
    if limites.venta is not None and limites.venta > fecha_datos:
        fecha_datos = limites.venta  # TODO(definitiva): el prototipo calcula hasta la última venta aunque la foto sea anterior
    desde = fecha_datos - timedelta(days=dias_historia)
    cals = await calendarios(sesion)
    # Las ventas mensuales llegan repartidas en los días del mes con `granularidad = 'mes'` (02 §3.4.1): esos meses van en
    # `meses_resumidos` y el motor no busca quiebres diarios en ellos.
    resumidos: dict[tuple[str, str], set[tuple[int, int]]] = defaultdict(set)
    ventas: dict[tuple[str, str], dict[str, dict[date, float]]] = defaultdict(lambda: defaultdict(dict))
    for v in await sesion.execute(
        text(
            """
            SELECT producto_id, sucursal_id, fecha,
                   sum(cantidad) FILTER (WHERE cantidad > 0 AND NOT es_venta_especial) AS base,
                   sum(-cantidad) FILTER (WHERE cantidad < 0) AS devolucion,
                   sum(cantidad) FILTER (WHERE cantidad > 0 AND es_venta_especial) AS especial,
                   bool_or(granularidad = 'mes') AS mensual
              FROM abasto.venta WHERE fecha BETWEEN :desde AND :hasta GROUP BY 1, 2, 3
            """
        ),
        {"desde": desde, "hasta": fecha_datos},
    ):
        clave = (str(v.producto_id), str(v.sucursal_id))
        if v.mensual:
            resumidos[clave].add((v.fecha.year, v.fecha.month))
        for campo in ("base", "devolucion", "especial"):
            valor = getattr(v, campo)
            if valor:
                ventas[clave][campo][v.fecha] = float(valor)
    separar_ventas_calzadas(ventas, await _calzadas_entregadas(sesion, desde, fecha_datos))
    fotos: dict[tuple[str, str], dict[date, float]] = defaultdict(dict)
    for f in await sesion.execute(
        text("SELECT producto_id, sucursal_id, fecha_datos, stock_fisico FROM abasto.foto_stock WHERE fecha_datos >= :desde"),
        {"desde": desde},
    ):
        fotos[(str(f.producto_id), str(f.sucursal_id))][f.fecha_datos] = float(f.stock_fisico)
    recepciones: dict[tuple[str, str], dict[date, float]] = defaultdict(lambda: defaultdict(float))
    for r in await sesion.execute(
        text(
            """
            SELECT rl.producto_id, r.sucursal_id, r.fecha_recepcion, sum(rl.cantidad) AS cantidad
              FROM abasto.recepcion r JOIN abasto.recepcion_linea rl ON rl.recepcion_id = r.id
             WHERE r.fecha_recepcion >= :desde GROUP BY 1, 2, 3
            """
        ),
        {"desde": desde},
    ):
        recepciones[(str(r.producto_id), str(r.sucursal_id))][r.fecha_recepcion] += float(r.cantidad)
    proveedores = await leer_proveedores(sesion, cals, fecha_datos)
    productos = {
        str(p.id): p
        for p in await sesion.execute(
            text(
                """
                SELECT p.id, p.es_critico, p.estado_ciclo_vida, p.es_estacional_declarado, p.es_fraccionable, p.es_kit_virtual,
                       p.es_importado, p.precio_venta_clp, p.venta_mensual_esperada, p.piso, p.vida_util_dias_corridos,
                       p.meses_alta, p.fechas_alta, p.factor_alta_declarado,
                       pp.factor, pp.unidad_compra, pp.costo_compra_clp, pp.moq, pp.multiplo, pv.moq_defecto, pv.multiplo_defecto
                  FROM abasto.producto p
                  LEFT JOIN abasto.producto_proveedor pp ON pp.producto_id = p.id AND pp.es_principal AND pp.eliminado_en IS NULL
                  LEFT JOIN abasto.proveedor pv ON pv.id = pp.proveedor_id AND pv.eliminado_en IS NULL
                 WHERE p.eliminado_en IS NULL
                """
            )
        )
    }
    comprometidos = await _comprometidos(sesion, fecha_datos)
    calzados = await _comprometidos_calzados(sesion)
    from abasto_api.compras.servicio import hoy  # noqa: PLC0415 -- servicio importa este módulo

    asignadas = await _politicas(sesion, fecha_de_vigencia(fecha_datos, hoy()))
    nombres = {str(s.id): s.nombre for s in await sesion.execute(text("SELECT id, nombre FROM abasto.sucursal"))}
    codigos = {str(p.id): p.codigo for p in await sesion.execute(text("SELECT id, codigo FROM abasto.producto"))}
    items = []
    valor_anual: dict[str, float] = defaultdict(float)
    hace_un_anio = fecha_datos - timedelta(days=365)
    for fila in base:
        clave = (str(fila.producto_id), str(fila.sucursal_id))
        p = productos.get(clave[0])
        venta_par = ventas.get(clave, {})
        precio = (_f(p.precio_venta_clp) if p else None) or _f(fila.costo) or 0.0
        unidades = sum(q for f, q in venta_par.get("base", {}).items() if f > hace_un_anio and q > 0)
        valor_anual[clave[0]] += unidades * precio
        historia = HistoriaDia(
            ventas_base=dict(venta_par.get("base", {})),
            devoluciones=dict(venta_par.get("devolucion", {})),
            especiales=dict(venta_par.get("especial", {})),
            fotos=fotos.get(clave, {}),
            recepciones=dict(recepciones.get(clave, {})),
            meses_resumidos=frozenset(resumidos.get(clave, ())),
        )
        moq = p.moq if p is not None and p.moq is not None else (p.moq_defecto if p is not None else None)
        multiplo = p.multiplo if p is not None and p.multiplo is not None else (p.multiplo_defecto if p is not None else None)
        items.append(
            Item(
                producto_id=clave[0],
                sucursal_id=clave[1],
                codigo=codigos.get(clave[0], clave[0]),
                historia=historia,
                stock=None if fila.stock is None else float(fila.stock - fila.saliente),
                transito=float(fila.transito or 0),
                proveedor_id=None if fila.proveedor_id is None else str(fila.proveedor_id),
                factor=_f(p.factor) if p else None,
                multiplo=_f(multiplo),
                moq=_f(moq),
                unidad_compra=p.unidad_compra if p else None,
                costo=_f(fila.costo),
                costo_compra=_f(p.costo_compra_clp) if p else None,
                precio_venta=_f(p.precio_venta_clp) if p else None,
                es_critico=bool(p and p.es_critico),
                estado_ciclo_vida=p.estado_ciclo_vida if p else "activo",
                es_kit_virtual=bool(p and p.es_kit_virtual),
                es_fraccionable=bool(p and p.es_fraccionable),
                es_importado=bool(p and p.es_importado),
                es_estacional_declarado=bool(p and p.es_estacional_declarado),
                meses_alta=tuple(p.meses_alta or ()) if p else (),
                fechas_alta=tuple(p.fechas_alta or ()) if p else (),
                factor_alta_declarado=_f(p.factor_alta_declarado) if p else None,
                venta_mensual_esperada=_f(p.venta_mensual_esperada) if p else None,
                piso=_f(p.piso) if p else None,
                vida_util_dias_corridos=p.vida_util_dias_corridos if p else None,
                comprometido=comprometidos.get(clave, 0.0),
                comprometido_informado=clave in comprometidos,
                comprometido_calzado=calzados.get(clave, 0.0),
                asignadas=_asignadas_del_item(asignadas, clave[0], clave[1], fila.proveedor_id),
            )
        )
    items, _ciclo = aplicar(items, await _equivalencias(sesion))
    if limite_productos is not None:
        items = marcar_fuera_del_plan(items, limite_productos, valor_anual)
    configuracion = Configuracion(tabla_csl=tabla_desde_nivel(TABLA_CSL, nivel_servicio))
    vigente = await configuracion_vigente(sesion)
    parametros = parametros_propuestos if parametros_propuestos is not None else (None if vigente is None else vigente[1])
    if parametros is not None:
        configuracion = configuracion_desde(parametros, configuracion)
    return Entrada(
        fecha_datos, items, proveedores, cals, limites.inicio, configuracion, nombres_sucursal=nombres,
        fechas_especiales=await fechas_especiales.vigentes(sesion),
    )  # fmt: skip


async def configuracion_vigente(sesion: AsyncSession) -> tuple[int, dict[str, Any]] | None:
    """La última versión de `configuracion_motor` (RF-MOT-140): (versión, parámetros). Cada versión rige desde que se crea."""
    fila = (
        await sesion.execute(text("SELECT version, parametros FROM abasto.configuracion_motor ORDER BY version DESC LIMIT 1"))
    ).first()
    return None if fila is None else (int(fila.version), dict(fila.parametros))


async def _comprometidos(sesion: AsyncSession, fecha_datos: date) -> dict[tuple[str, str], float]:
    """El comprometido de la última fecha de datos de cada producto × sucursal, hasta la fecha de la corrida.

    No vale uno anterior a la última foto de stock del par: una foto nueva sin comprometido queda sin ese dato
    (02 RF-DAT-110.CA3), no hereda el de la foto anterior, que ya se pudo haber retirado.
    """
    filas = await sesion.execute(
        text(
            "SELECT DISTINCT ON (c.producto_id, c.sucursal_id) c.producto_id, c.sucursal_id, c.cantidad "
            "FROM abasto.comprometido c WHERE c.fecha_datos <= :d AND c.fecha_datos >= coalesce((SELECT max(f.fecha_datos) "
            "FROM abasto.foto_stock f WHERE f.producto_id = c.producto_id AND f.sucursal_id = c.sucursal_id "
            "AND f.fecha_datos <= :d), c.fecha_datos) ORDER BY c.producto_id, c.sucursal_id, c.fecha_datos DESC"
        ),
        {"d": fecha_datos},
    )
    return {(str(f.producto_id), str(f.sucursal_id)): float(f.cantidad) for f in filas}


ESTADOS_OC_CALZADA_COMPROMETIDA = ("enviada", "recepcion_parcial", "cerrada", "cerrada_con_faltante")
"""La calzada suma al comprometido desde que su orden se envía (y su línea suma al tránsito) hasta que se marca entregada."""


async def _comprometidos_calzados(sesion: AsyncSession) -> dict[tuple[str, str], float]:
    """Lo reservado para compras calzadas en órdenes ya enviadas y aún no entregadas al cliente, por producto × sucursal."""
    filas = await sesion.execute(
        text(
            "SELECT cc.producto_id, cc.sucursal_id, sum(cc.cantidad) AS cantidad FROM abasto.compra_calzada cc "
            "JOIN abasto.orden_compra_linea l ON l.id = cc.orden_compra_linea_id "
            "JOIN abasto.orden_compra o ON o.id = l.orden_compra_id "
            "WHERE cc.estado = 'en_orden' AND o.estado = ANY(:estados) GROUP BY 1, 2"
        ),
        {"estados": list(ESTADOS_OC_CALZADA_COMPROMETIDA)},
    )
    return {(str(f.producto_id), str(f.sucursal_id)): float(f.cantidad) for f in filas}


DIAS_ANTES_DE_LA_ENTREGA: Final = 60
"""Hasta cuántos días antes de la entrega se busca la venta de una calzada (nunca antes de registrarla)."""
DIAS_DESPUES_DE_LA_ENTREGA: Final = 3
"""La boleta o la factura puede quedar registrada unos días después de que el cliente retiró."""


class EntregaCalzada(NamedTuple):
    clave: tuple[str, str]
    fecha_entrega: date
    cantidad: float
    registrada_en: date
    """El día en que se registró la calzada: el pedido del cliente ya estaba confirmado, así que la venta no es anterior."""

    def ventana(self) -> tuple[date, date]:
        desde = max(self.registrada_en, self.fecha_entrega - timedelta(days=DIAS_ANTES_DE_LA_ENTREGA))
        return min(desde, self.fecha_entrega), self.fecha_entrega + timedelta(days=DIAS_DESPUES_DE_LA_ENTREGA)


async def _calzadas_entregadas(sesion: AsyncSession, desde: date, hasta: date) -> list[EntregaCalzada]:
    filas = await sesion.execute(
        text(
            "SELECT producto_id, sucursal_id, fecha_entrega, cantidad, "
            "CAST(creado_en AT TIME ZONE 'America/Santiago' AS date) AS registrada_en FROM abasto.compra_calzada "
            "WHERE estado = 'entregada' AND fecha_entrega BETWEEN :desde AND :hasta ORDER BY fecha_entrega, id"
        ),
        # Una entrega marcada después de los últimos datos cuenta igual: su venta puede estar en días ya cargados.
        {
            "desde": desde - timedelta(days=DIAS_DESPUES_DE_LA_ENTREGA),
            "hasta": hasta + timedelta(days=DIAS_ANTES_DE_LA_ENTREGA),
        },
    )
    return [
        EntregaCalzada((str(f.producto_id), str(f.sucursal_id)), f.fecha_entrega, float(f.cantidad), f.registrada_en)
        for f in filas
    ]


def separar_ventas_calzadas(
    ventas: Mapping[tuple[str, str], dict[str, dict[date, float]]], entregas: Sequence[EntregaCalzada]
) -> None:
    """La venta de una compra calzada es del cliente que la encargó, no demanda normal: pasa a ventas especiales.

    La venta no siempre cae el día en que se marcó la entrega (el cliente paga al confirmar, o la entrega se marca días
    después; con ventas mensuales llega repartida en el mes). Se busca en la ventana de la entrega (desde que se registró la
    calzada, hasta 60 días antes, y hasta 3 días después) y se mueven en total mín(cantidad entregada, venta base de la
    ventana), primero de los días con más venta base (el pedido del cliente es el pico) y, a igual venta, del más cercano a
    la entrega. Se calcula al leer, así sobrevive a una recarga de ventas.
    """
    for entrega in entregas:
        par = ventas.get(entrega.clave)
        if par is None:
            continue
        base = par.get("base", {})
        desde, hasta = entrega.ventana()
        dias = sorted(
            (d for d in base if desde <= d <= hasta and base[d] > 0),
            key=lambda d: (-base[d], abs((d - entrega.fecha_entrega).days), d),
        )
        falta = entrega.cantidad
        especiales = par.setdefault("especial", {})
        for dia in dias:
            if falta <= 0:
                break
            mover = min(falta, base[dia])
            falta -= mover
            resto = base[dia] - mover
            if resto > 0:
                base[dia] = resto
            else:
                del base[dia]
            especiales[dia] = especiales.get(dia, 0.0) + mover
        if not especiales:
            del par["especial"]


async def _equivalencias(sesion: AsyncSession) -> list[Equivalencia]:
    filas = await sesion.execute(
        text("SELECT producto_antiguo_id, producto_nuevo_id, factor FROM abasto.producto_equivalencia WHERE eliminado_en IS NULL")
    )
    return [Equivalencia(str(f.producto_antiguo_id), str(f.producto_nuevo_id), float(f.factor)) for f in filas]


async def _politicas(sesion: AsyncSession, fecha_datos: date) -> list[Any]:
    filas = await sesion.execute(
        text(
            "SELECT alcance, sucursal_id, segmento_codigo, proveedor_id, producto_id, modo, csl_objetivo, minimo_fijo, "
            "piso, motivo, motivo_codigo, vigente_desde FROM abasto.politica_asignada WHERE eliminado_en IS NULL "
            "ORDER BY creado_en, id"
        )
    )
    return politicas_vigentes(list(filas), fecha_datos)


def fecha_de_vigencia(fecha_datos: date, hoy: date) -> date:
    """La fecha contra la que se mira `vigente_desde`: el día en que se decide la compra, no el de los últimos datos.

    Los datos casi siempre son de ayer o antes (la carga es diaria, semanal o mensual). Una marca «No reponer» hecha hoy con la
    fecha propuesta (hoy) debe regir en el cálculo de hoy; si se comparara con la fecha de los datos, el producto se seguiría
    sugiriendo hasta la próxima carga.
    """
    return max(fecha_datos, hoy)


def politicas_vigentes(politicas: Sequence[Any], fecha_datos: date) -> list[Any]:
    """Una regla con `vigente_desde` posterior a la fecha de los datos aún no rige en esa corrida («No reponer desde…»).

    `politica_asignada` no es una tabla versionada (cada alcance tiene una sola regla vigente): la fecha solo pospone la regla.
    """

    def rige(p: Any) -> bool:
        desde: date | None = getattr(p, "vigente_desde", None)
        return desde is None or fecha_datos >= desde

    return [p for p in politicas if rige(p)]


def _asignadas_del_item(politicas: list[Any], producto_id: str, sucursal_id: str, proveedor_id: Any) -> tuple[Asignada, ...]:
    """Las políticas que pueden aplicar al ítem, con el alcance de RF-MOT-075 (con o sin sucursal)."""
    salida = []
    for p in politicas:
        suc = None if p.sucursal_id is None else str(p.sucursal_id)
        if suc is not None and suc != sucursal_id:
            continue
        if p.alcance == "producto":
            if str(p.producto_id) != producto_id:
                continue
            alcance = "producto_sucursal" if suc else "producto"
        elif p.alcance == "proveedor":
            if proveedor_id is None or str(p.proveedor_id) != str(proveedor_id):
                continue
            alcance = "proveedor_sucursal" if suc else "proveedor"
        else:
            alcance = p.alcance
        salida.append(
            Asignada(
                alcance=alcance,
                modo=p.modo,
                csl=_f(p.csl_objetivo),
                piso=_f(p.piso),
                minimo_fijo=_f(p.minimo_fijo),
                motivo=p.motivo,
                segmento_codigo=p.segmento_codigo,
                motivo_codigo=getattr(p, "motivo_codigo", None),
                vigente_desde=getattr(p, "vigente_desde", None),
            )
        )
    return tuple(salida)


async def leer_proveedores(sesion: AsyncSession, cals: dict[str, Calendario], fecha_datos: date) -> dict[str, Proveedor]:
    """Los proveedores con su plazo medido en días hábiles de la sucursal de destino (03 RF-MOT-050 a RF-MOT-052)."""
    observados: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    abiertas: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    ultima: dict[str, dict[str, date]] = defaultdict(dict)
    envios: dict[str, dict[str, list[date]]] = defaultdict(lambda: defaultdict(list))
    fechados: dict[str, dict[str, list[tuple[date, float]]]] = defaultdict(lambda: defaultdict(list))
    por_oc: dict[Any, list[tuple[float, int]]] = defaultdict(list)
    ocs = (
        await sesion.execute(
            text(
                """
                SELECT o.id, o.proveedor_id, o.sucursal_destino_id, o.fecha_envio, o.estado
                  FROM abasto.orden_compra o
                 WHERE o.fecha_envio IS NOT NULL AND o.fecha_envio >= :desde AND o.estado <> 'anulada'
                """
            ),
            {"desde": fecha_datos - timedelta(days=730)},
        )
    ).all()
    recibido = await sesion.execute(
        text(
            """
            SELECT r.orden_compra_id, r.fecha_recepcion, sum(rl.cantidad) AS cantidad
              FROM abasto.recepcion r JOIN abasto.recepcion_linea rl ON rl.recepcion_id = r.id
             WHERE r.origen IN ('marcada', 'carga', 'inferida_confirmada') GROUP BY 1, 2
            """
        )
    )
    fechas_rec: dict[Any, list[tuple[date, float]]] = defaultdict(list)
    for r in recibido:
        fechas_rec[r.orden_compra_id].append((r.fecha_recepcion, float(r.cantidad)))
    for o in ocs:
        prov, suc = str(o.proveedor_id), str(o.sucursal_destino_id)
        cal = cals.get(suc, Calendario())
        if o.fecha_envio > ultima[prov].get(suc, date.min):
            ultima[prov][suc] = o.fecha_envio
        if o.fecha_envio > fecha_datos - timedelta(days=ENVIOS_OC_DIAS):
            envios[prov][suc].append(o.fecha_envio)
        for fecha, q in fechas_rec.get(o.id, []):
            por_oc[o.id].append((q, cal.duracion(o.fecha_envio, fecha)))
        lt = lt_oc(por_oc[o.id]) if por_oc[o.id] else None
        if lt is not None:
            observados[prov][suc].append(lt)
            fechados[prov][suc].append((max(f for f, _ in fechas_rec[o.id]), lt))
        elif not fechas_rec.get(o.id) and o.estado in ("enviada", "recepcion_parcial"):
            abiertas[prov][suc].append(cal.duracion(o.fecha_envio, fecha_datos))
    salida = {}
    for p in await sesion.execute(
        text(
            """
            SELECT id, nombre, plazo_declarado_dias_corridos, dias_pedido, cada_dias_habiles, monto_minimo_clp, costo_flete_clp,
                   es_importado
              FROM abasto.proveedor WHERE eliminado_en IS NULL
            """
        )
    ):
        clave = str(p.id)
        salida[clave] = Proveedor(
            id=clave,
            nombre=p.nombre,
            plazo_declarado_dias_corridos=float(p.plazo_declarado_dias_corridos),
            dias_pedido=_iso_a_weekday(p.dias_pedido),
            cada_dias_habiles=int(p.cada_dias_habiles) if p.cada_dias_habiles else None,
            ultima_oc_enviada=dict(ultima.get(clave, {})),
            monto_minimo_clp=float(p.monto_minimo_clp),
            costo_flete_clp=_f(p.costo_flete_clp),
            es_importado=p.es_importado,
            plazos_observados={k: list(v) for k, v in observados.get(clave, {}).items()},
            edades_abiertas={k: list(v) for k, v in abiertas.get(clave, {}).items()},
            envios_oc={k: sorted(v) for k, v in envios.get(clave, {}).items()},
            plazos_fechados={k: sorted(v) for k, v in fechados.get(clave, {}).items()},
        )
    return salida
