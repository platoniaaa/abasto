"""Prueba con el pasado: «Si hubieras seguido a Abasto los últimos 3 meses» (spec 2026-11-25 de confianza, T5).

Función pura (RNF-MOT-005): recibe la foto de entrada del motor con la historia completa y simula, día a día entre `desde` y
`hasta`, qué habría pasado si la persona hubiera pedido lo que sugería Abasto. Compara con lo que pasó de verdad.

    Revisión     = cada día de pedido del proveedor (`oportunidades`; sin días de pedido, cada `revision_defecto` hábiles)
    Decisión     = el motor con `fecha_datos = día − 1` y la historia hasta ese día (nunca mira el futuro), con la posición
                   simulada: stock simulado y lo pedido que aún no llega. En rojo, la cantidad provisional chica.
    Llegada      = día + ⌈P80 de los plazos medidos hasta ese día⌉ hábiles (o el declarado, o el por defecto): conservador
    Cada día     = llega lo pedido; se vende la venta real; si no alcanza, venta perdida y día sin stock (no se vende de más).
                   En los días que de verdad no hubo stock (CENSURADO) la venta real es 0 o poca: ahí se vende la demanda que
                   reconstruye `demanda.reconstruir` (la misma del cálculo), para no darle a Abasto días fáciles. Si la
                   reconstrucción no es confiable (mucho quiebre), queda la venta real y la nota lo dice
    Sin stock    = día hábil que termina con stock ≤ 0
    Real         = días hábiles con foto ≤ 0 o CENSURADO (`demanda.estados_de_los_dias`; DESCONOCIDO no cuenta), solo si hay
                   fotos en al menos `simulacion_min_fraccion_dias_con_foto` de los días hábiles
    Inmovilizado = promedio diario de stock × costo (real: interpolado entre fotos; simulado: el del día)
    Totales      = se comparan solo los productos que tienen el dato real
    Pedidos      = los reales solo si la empresa registra sus OC en Abasto (envíos de OC en el período); por producto, los
                   días en que llegó mercadería
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Final

from abasto_motor.arbol import MOTIVO_FUERA_DEL_PLAN, Configuracion, banda_historia, calcular_fila
from abasto_motor.calendario import Calendario, oportunidades, plazo_habil_desde_corridos, sumar_meses_fecha
from abasto_motor.demanda import CENSURADO, HistoriaDia, ParametrosDemanda, estados_de_los_dias, reconstruir
from abasto_motor.motor import Entrada, Item, Proveedor, aplicar_monto_minimo, preparar
from abasto_motor.plazo import percentil, plazo_vigente

MESES_SIMULADOS: Final = 3
DIAS_MAX_FOTO_INICIAL: Final = 7
"""La foto de stock del inicio puede ser de hasta 7 días antes de `desde` (nunca posterior: sería mirar el futuro)."""
PERCENTIL_PLAZO: Final = 0.8
CLASES_SIMULADAS: Final = ("V-A", "V-B")

NO_EVALUABLE_FUERA_DEL_PLAN: Final = "FUERA_DEL_PLAN"
NO_EVALUABLE_SIN_DATOS: Final = "SIN_DATOS"
NO_EVALUABLE_SIN_FOTO_INICIAL: Final = "SIN_FOTO_INICIAL"
TEXTO_NO_EVALUABLE: Final = {
    NO_EVALUABLE_FUERA_DEL_PLAN: "Está fuera de tu plan: no lo calculo.",
    NO_EVALUABLE_SIN_DATOS: "Hace 3 meses tenía muy pocas ventas para sugerir.",
    NO_EVALUABLE_SIN_FOTO_INICIAL: "No tengo una foto de stock de hace 3 meses.",
}
TEXTO_INSUFICIENTE: Final = (
    "Todavía no tengo historia suficiente para probar con el pasado: necesito al menos {meses} meses de ventas y una foto de "
    "stock de hace 3 meses. Súbelos y lo hago."
)


@dataclass(frozen=True)
class EntradaSimulacion:
    entrada: Entrada
    """La misma del motor, con historia completa."""
    desde: date
    """fecha_datos − 3 meses."""
    hasta: date
    """fecha_datos."""
    stock_inicial: Mapping[tuple[str, str], float]
    """(producto, sucursal) → última foto ≤ `desde` (máx. 7 días antes; ver `stock_al_inicio`)."""


@dataclass(frozen=True)
class PedidoSimulado:
    fecha: date
    cantidad: float
    llegada: date
    plazo_dias_habiles: int


@dataclass(frozen=True)
class ResultadoProducto:
    producto_id: str
    sucursal_id: str
    codigo: str
    dias_quiebre_real: int | None
    dias_quiebre_abasto: int
    venta_perdida_abasto_unidades: float
    inmovilizado_promedio_real_clp: float | None
    inmovilizado_promedio_abasto_clp: float
    pedidos_abasto: int
    pedidos_reales: int | None
    """Días en que llegó mercadería del producto en el período; `None` si la empresa no registra sus OC en Abasto."""
    evaluable: bool
    motivo_no_evaluable: str | None
    pedidos: tuple[PedidoSimulado, ...] = ()


@dataclass(frozen=True)
class ResultadoSimulacion:
    suficiente: bool
    texto_insuficiente: str | None
    productos: list[ResultadoProducto]
    dias_quiebre_real: int
    dias_quiebre_abasto: int
    """Sobre los mismos productos que tienen días sin stock reales."""
    inmovilizado_real_clp: float
    inmovilizado_abasto_clp: float
    """Sobre los mismos productos que tienen inmovilizado real."""
    pedidos_reales: int | None
    """OC enviadas en el período a los proveedores simulados; `None` si la empresa no registra sus órdenes en Abasto."""
    pedidos_abasto: int
    """Pedidos simulados distintos (proveedor × sucursal × día)."""
    n_evaluables: int
    n_total: int
    desde: date
    hasta: date
    n_comparables_quiebre: int = 0
    n_comparables_inmovilizado: int = 0


def stock_al_inicio(items: Sequence[Item], desde: date, dias_max: int = DIAS_MAX_FOTO_INICIAL) -> dict[tuple[str, str], float]:
    """La última foto de cada ítem entre `desde − dias_max` y `desde`. Nunca una foto posterior a `desde`."""
    salida: dict[tuple[str, str], float] = {}
    minimo = desde - timedelta(days=dias_max)
    for item in items:
        fechas = [f for f in item.historia.fotos if minimo <= f <= desde]
        if fechas:
            salida[(item.producto_id, item.sucursal_id)] = item.historia.fotos[max(fechas)]
    return salida


def entrada_simulacion(entrada: Entrada, meses: int = MESES_SIMULADOS) -> EntradaSimulacion:
    hasta = entrada.fecha_datos
    desde = sumar_meses_fecha(hasta, -meses)
    return EntradaSimulacion(entrada, desde, hasta, stock_al_inicio(entrada.items, desde))


def _hasta(h: HistoriaDia, dia: date) -> HistoriaDia:
    """La historia conocida al cierre de `dia`."""

    def corta(m: Mapping[date, float]) -> dict[date, float]:
        return {f: q for f, q in m.items() if f <= dia}

    return HistoriaDia(
        ventas_base=corta(h.ventas_base),
        devoluciones=corta(h.devoluciones),
        especiales=corta(h.especiales),
        fotos=corta(h.fotos),
        recepciones=corta(h.recepciones),
        meses_resumidos=frozenset(m for m in h.meses_resumidos if m <= (dia.year, dia.month)),
    )


def _plazos_hasta(prov: Proveedor, sucursal_id: str, dia: date) -> tuple[list[float], list[float]]:
    """(de la sucursal, de todo el proveedor) medidos hasta `dia`."""
    propios = [lt for f, lt in prov.plazos_fechados.get(sucursal_id, ()) if f <= dia]
    todos = [lt for obs in prov.plazos_fechados.values() for f, lt in obs if f <= dia]
    return propios, todos


def _proveedor_al(prov: Proveedor, dia: date, revision: date, sucursales: Sequence[str]) -> Proveedor:
    """El proveedor como se conocía al cierre de `dia`, con la próxima oportunidad de pedido en `revision`."""
    return replace(
        prov,
        plazos_observados={s: [lt for f, lt in obs if f <= dia] for s, obs in prov.plazos_fechados.items()},
        edades_abiertas={},
        envios_oc={},
        ultima_oc_enviada=dict.fromkeys(sucursales, revision),
    )


def plazo_conservador(prov: Proveedor | None, sucursal_id: str, cal: Calendario, dia: date) -> int:
    """Días hábiles en que llega lo pedido el día `dia`: el P80 de los plazos medidos hasta el día anterior (los de la sucursal
    si hay, si no los del proveedor), o el declarado, o el por defecto. Nunca el plazo más corto."""
    if prov is not None:
        propios, todos = _plazos_hasta(prov, sucursal_id, dia - timedelta(days=1))
        medidos = [x for x in (propios or todos) if x >= 1]
        if medidos:
            return max(1, math.ceil(percentil(medidos, PERCENTIL_PLAZO) - 1e-9))
    declarado = None
    if prov is not None and prov.plazo_declarado_dias_corridos:
        declarado = plazo_habil_desde_corridos(cal, dia, int(prov.plazo_declarado_dias_corridos))
    return max(1, math.ceil(plazo_vigente(None, None, declarado).dias_habiles))


def _revisiones(cal: Calendario, prov: Proveedor | None, desde: date, hasta: date) -> list[date]:
    """Los días de pedido entre `desde` (excluido) y `hasta`."""
    salida: list[date] = []
    dias_semana = prov.dias_pedido if prov else None
    cada = prov.cada_dias_habiles if prov else None
    o = oportunidades(cal, desde, dias_semana=dias_semana, cada_dias_habiles=cada).o1
    while o <= hasta:
        salida.append(o)
        siguiente = oportunidades(cal, o - timedelta(days=1), dias_semana=dias_semana, cada_dias_habiles=cada, ancla=o).o2
        if siguiente is None or siguiente <= o:
            break
        o = siguiente
    return salida


def demanda_del_periodo(item: Item, cal: Calendario, desde: date, hasta: date, p: ParametrosDemanda) -> dict[date, float]:
    """Lo que se vende cada día del período en la simulación: la venta real y, en los días sin stock reales (CENSURADO), lo
    que suma `demanda.reconstruir` (C × máx(0; tasa − venta)). Es la demanda del mundo simulado, no lo que ve el motor."""
    h = item.historia
    dias = [desde + timedelta(days=n) for n in range(1, (hasta - desde).days + 1)]
    venta = {d: h.ventas_base.get(d, 0.0) + h.especiales.get(d, 0.0) for d in dias}
    estados = estados_de_los_dias(cal, h, hasta - timedelta(days=400), hasta)
    reconstruccion, _ = reconstruir(cal, h, hasta, estados, p)
    if reconstruccion.tasa > 0:
        for d in dias:
            if estados.get(d) == CENSURADO:
                venta[d] += p.censura_factor_c * max(0.0, reconstruccion.tasa - h.ventas_base.get(d, 0.0))
    return venta


def _interpolado(anclas: list[tuple[date, float]], dia: date) -> float:
    """Stock real del día, lineal entre fotos y constante después de la última."""
    previa = anclas[0]
    for f, v in anclas:
        if f <= dia:
            previa = (f, v)
            continue
        f0, v0 = previa
        if f == f0:
            return max(0.0, v)
        return max(0.0, v0 + (v - v0) * (dia - f0).days / (f - f0).days)
    return max(0.0, previa[1])


@dataclass
class _Estado:
    item: Item
    cal: Calendario
    prov: Proveedor | None
    stock: float
    revisiones: frozenset[date]
    demanda: Mapping[date, float]
    pendientes: list[PedidoSimulado] = field(default_factory=list)
    pedidos: list[PedidoSimulado] = field(default_factory=list)
    dias_quiebre: int = 0
    venta_perdida: float = 0.0
    suma_valor: float = 0.0


def _seleccion(
    entrada: Entrada, desde: date, cfg: Configuracion
) -> tuple[list[Item], dict[str, str], dict[tuple[str, str], str]]:
    """Los ítems A y B por valor medidos al inicio (sin mirar el futuro), los de más valor primero, hasta el máximo; sus clases
    y la banda de historia de cada uno al inicio."""
    al_inicio = replace(
        entrada,
        fecha_datos=desde,
        items=[replace(i, historia=_hasta(i.historia, desde)) for i in entrada.items],
        configuracion=cfg,
    )
    preparadas = preparar(al_inicio)
    clases = {p.item.producto_id: p.entrada_fila.clase_valor for p in preparadas if p.entrada_fila.clase_valor}
    bandas = {(p.item.producto_id, p.item.sucursal_id): banda_historia(p.entrada_fila, cfg) for p in preparadas}
    hace_un_anio = desde - timedelta(days=365)

    def peso(i: Item) -> float:
        return (i.costo or 0.0) * sum(q for f, q in i.historia.ventas_base.items() if hace_un_anio < f <= desde and q > 0)

    candidatos = [i for i in al_inicio.items if clases.get(i.producto_id) in CLASES_SIMULADAS]
    candidatos.sort(key=lambda i: (-peso(i), i.codigo, i.sucursal_id))
    elegidos = {(i.producto_id, i.sucursal_id) for i in candidatos[: max(cfg.simulacion_max_productos, 0)]}
    items = [i for i in entrada.items if (i.producto_id, i.sucursal_id) in elegidos]
    items.sort(key=lambda i: (i.codigo, i.sucursal_id))
    return items, {k: v for k, v in clases.items() if v}, bandas


def _real(
    item: Item, cal: Calendario, desde: date, hasta: date, inicial: float | None, cfg: Configuracion
) -> tuple[int | None, float | None]:
    """(días sin stock, inmovilizado promedio) de lo que pasó de verdad; `None` sin fotos suficientes."""
    fotos = item.historia.fotos
    habiles = [desde + timedelta(days=i) for i in range(1, (hasta - desde).days + 1)]
    habiles = [d for d in habiles if cal.es_habil(d)]
    con_foto = [d for d in habiles if d in fotos]
    quiebre: int | None = None
    if habiles and len(con_foto) >= cfg.simulacion_min_fraccion_dias_con_foto * len(habiles):
        estados = estados_de_los_dias(cal, item.historia, desde + timedelta(days=1), hasta)
        quiebre = sum(1 for d in habiles if (d in fotos and fotos[d] <= 0) or estados.get(d) == CENSURADO)
    en_periodo = sorted((f, v) for f, v in fotos.items() if desde < f <= hasta)
    inmovilizado: float | None = None
    if inicial is not None and en_periodo:
        anclas = [(desde, inicial), *en_periodo]
        dias = [desde + timedelta(days=i) for i in range(1, (hasta - desde).days + 1)]
        inmovilizado = sum(_interpolado(anclas, d) for d in dias) / len(dias) * (item.costo or 0.0)
    return quiebre, inmovilizado


def _insuficiente(e: EntradaSimulacion, cfg: Configuracion, productos: list[ResultadoProducto]) -> ResultadoSimulacion:
    return ResultadoSimulacion(
        suficiente=False,
        texto_insuficiente=TEXTO_INSUFICIENTE.format(meses=cfg.simulacion_min_historia_meses),
        productos=productos,
        dias_quiebre_real=0,
        dias_quiebre_abasto=0,
        inmovilizado_real_clp=0.0,
        inmovilizado_abasto_clp=0.0,
        pedidos_reales=None,
        pedidos_abasto=0,
        n_evaluables=sum(1 for p in productos if p.evaluable),
        n_total=len(productos),
        desde=e.desde,
        hasta=e.hasta,
    )


def simular(e: EntradaSimulacion, cfg: Configuracion) -> ResultadoSimulacion:
    entrada = replace(e.entrada, configuracion=cfg)
    inicio = entrada.inicio_historia
    if inicio is None or inicio > sumar_meses_fecha(e.hasta, -cfg.simulacion_min_historia_meses):
        return _insuficiente(e, cfg, [])
    items, clases, bandas = _seleccion(entrada, e.desde, cfg)
    motivos: dict[tuple[str, str], str | None] = {}
    for i in items:
        clave = (i.producto_id, i.sucursal_id)
        if i.politica is not None and i.politica.motivo == MOTIVO_FUERA_DEL_PLAN:
            motivos[clave] = NO_EVALUABLE_FUERA_DEL_PLAN
        elif bandas.get(clave) == "sin_datos":
            motivos[clave] = NO_EVALUABLE_SIN_DATOS
        elif clave not in e.stock_inicial:
            motivos[clave] = NO_EVALUABLE_SIN_FOTO_INICIAL
        else:
            motivos[clave] = None
    candidatos = [i for i in items if motivos[(i.producto_id, i.sucursal_id)] != NO_EVALUABLE_FUERA_DEL_PLAN]
    candidatos = [i for i in candidatos if motivos[(i.producto_id, i.sucursal_id)] != NO_EVALUABLE_SIN_DATOS]
    con_foto = [i for i in candidatos if (i.producto_id, i.sucursal_id) in e.stock_inicial]
    no_evaluables = [
        ResultadoProducto(i.producto_id, i.sucursal_id, i.codigo, None, 0, 0.0, None, 0.0, 0, None, False, m)
        for i in items
        if (m := motivos[(i.producto_id, i.sucursal_id)]) is not None
    ]
    if not candidatos or len(con_foto) < cfg.simulacion_min_fraccion_evaluable * len(candidatos):
        return _insuficiente(e, cfg, no_evaluables)

    estados: list[_Estado] = []
    for i in con_foto:
        cal = entrada.calendarios.get(i.sucursal_id, Calendario())
        prov = entrada.proveedores.get(i.proveedor_id) if i.proveedor_id else None
        estados.append(
            _Estado(
                item=i,
                cal=cal,
                prov=prov,
                stock=max(0.0, e.stock_inicial[(i.producto_id, i.sucursal_id)]),
                revisiones=frozenset(_revisiones(cal, prov, e.desde, e.hasta)),
                demanda=demanda_del_periodo(i, cal, e.desde, e.hasta, entrada.demanda),
            )
        )
    dias = [e.desde + timedelta(days=n) for n in range(1, (e.hasta - e.desde).days + 1)]
    for dia in dias:
        _decidir(entrada, clases, [s for s in estados if dia in s.revisiones], dia)
        for s in estados:
            llegan = [p for p in s.pendientes if p.llegada <= dia]
            if llegan:
                s.stock += sum(p.cantidad for p in llegan)
                s.pendientes = [p for p in s.pendientes if p.llegada > dia]
            venta = s.demanda[dia]
            if venta > s.stock:
                s.venta_perdida += venta - s.stock
                s.stock = 0.0
            else:
                s.stock -= venta
            if s.cal.es_habil(dia) and s.stock <= 0:
                s.dias_quiebre += 1
            s.suma_valor += s.stock * (s.item.costo or 0.0)

    # Solo las OC enviadas dicen si la empresa registra sus pedidos en Abasto: con recepciones sueltas el total de pedidos
    # sería 0 en vez de «sin dato».
    registra = any(
        e.desde < f <= e.hasta for p in entrada.proveedores.values() for envios in p.envios_oc.values() for f in envios
    )
    evaluados: list[ResultadoProducto] = []
    for s in estados:
        i = s.item
        real_q, real_inm = _real(i, s.cal, e.desde, e.hasta, e.stock_inicial[(i.producto_id, i.sucursal_id)], cfg)
        recibidos = sum(1 for f, q in i.historia.recepciones.items() if e.desde < f <= e.hasta and q > 0)
        evaluados.append(
            ResultadoProducto(
                producto_id=i.producto_id,
                sucursal_id=i.sucursal_id,
                codigo=i.codigo,
                dias_quiebre_real=real_q,
                dias_quiebre_abasto=s.dias_quiebre,
                venta_perdida_abasto_unidades=s.venta_perdida,
                inmovilizado_promedio_real_clp=real_inm,
                inmovilizado_promedio_abasto_clp=s.suma_valor / len(dias),
                pedidos_abasto=len(s.pedidos),
                pedidos_reales=recibidos if registra else None,
                evaluable=True,
                motivo_no_evaluable=None,
                pedidos=tuple(s.pedidos),
            )
        )
    comparables_q = [p for p in evaluados if p.dias_quiebre_real is not None]
    comparables_i = [p for p in evaluados if p.inmovilizado_promedio_real_clp is not None]
    proveedores = {s.item.proveedor_id for s in estados if s.item.proveedor_id}
    sucursales = {s.item.sucursal_id for s in estados}
    pedidos_reales = (
        sum(
            1
            for pid in proveedores
            if pid in entrada.proveedores
            for suc, envios in entrada.proveedores[pid].envios_oc.items()
            if suc in sucursales
            for f in envios
            if e.desde < f <= e.hasta
        )
        if registra
        else None
    )
    pedidos_abasto = len({(s.item.proveedor_id or "", s.item.sucursal_id, p.fecha) for s in estados for p in s.pedidos})
    productos = sorted([*evaluados, *no_evaluables], key=lambda p: (not p.evaluable, p.codigo, p.sucursal_id))
    return ResultadoSimulacion(
        suficiente=True,
        texto_insuficiente=None,
        productos=productos,
        dias_quiebre_real=sum(p.dias_quiebre_real or 0 for p in comparables_q),
        dias_quiebre_abasto=sum(p.dias_quiebre_abasto for p in comparables_q),
        inmovilizado_real_clp=sum(p.inmovilizado_promedio_real_clp or 0.0 for p in comparables_i),
        inmovilizado_abasto_clp=sum(p.inmovilizado_promedio_abasto_clp for p in comparables_i),
        pedidos_reales=pedidos_reales,
        pedidos_abasto=pedidos_abasto,
        n_evaluables=len(evaluados),
        n_total=len(productos),
        desde=e.desde,
        hasta=e.hasta,
        n_comparables_quiebre=len(comparables_q),
        n_comparables_inmovilizado=len(comparables_i),
    )


def _decidir(entrada: Entrada, clases: Mapping[str, str], revisados: list[_Estado], dia: date) -> None:
    """Corre el motor con lo conocido al cierre del día anterior y deja lo que habría pedido hoy."""
    if not revisados:
        return
    ayer = dia - timedelta(days=1)
    items: list[Item] = []
    for s in revisados:
        items.append(
            replace(
                s.item,
                historia=_hasta(s.item.historia, ayer),
                stock=s.stock,
                transito=sum(p.cantidad for p in s.pendientes),
                comprometido=0.0,
                comprometido_informado=False,
            )
        )
    sucursales = sorted({s.item.sucursal_id for s in revisados})
    usados = {s.item.proveedor_id for s in revisados if s.item.proveedor_id}
    proveedores = {k: _proveedor_al(p, ayer, dia, sucursales) if k in usados else p for k, p in entrada.proveedores.items()}
    al_dia = replace(entrada, fecha_datos=ayer, items=items, proveedores=proveedores)
    filas = []
    for p in preparar(al_dia, incluir=lambda _i: True, clases_valor=clases):
        fila = calcular_fila(p.entrada_fila, al_dia.configuracion)
        fila.update(p.extra)
        filas.append(fila)
    aplicar_monto_minimo(filas, al_dia)
    for s, fila in zip(revisados, filas, strict=True):
        q = float(fila["sugerido"] or 0.0)
        if q <= 0:
            continue
        plazo = plazo_conservador(s.prov, s.item.sucursal_id, s.cal, dia)
        pedido = PedidoSimulado(dia, q, s.cal.sumar_habiles(dia, plazo), plazo)
        s.pendientes.append(pedido)
        s.pedidos.append(pedido)
