"""Ahorro medido (spec 2026-11-27): lo que de verdad cambió desde que la empresa compra con las sugerencias.

No es una simulación (esa es `abasto_motor.ahorro`): compara dos períodos reales de la empresa, sobre el mismo panel de
productos y con los mismos costos (04 RF-IND-013 a RF-IND-015).

- Línea base ("antes"): hasta 8 semanas que terminan el día anterior a la primera OC desde sugerencias que la persona aprobó
  o envió (un borrador sin aprobar no cuenta), con al menos 4 semanas
  y foto de stock en 8 de cada 10 días hábiles en cada sucursal.
- "Ahora": termina en la fecha de datos y dura lo mismo (o lo transcurrido desde el inicio, con al menos 4 semanas).

Cuatro partes, nunca sumadas en un solo número y nunca negativas (`sin_ganancia` lo avisa):

1. Días sin stock evitados = (tasa de quiebre antes − ahora) × días-par medidos ahora.
2. Plata parada de menos, una sola vez = (DOI antes − DOI ahora) × venta diaria a costo de ahora (RF-IND-014.CA4).
3. Costo de mantener que te ahorras al año = h × plata parada de menos (estimado si h es el de por defecto).
4. Horas al mes en armar pedidos = (líneas desde sugerencias × min + pedidos × min) / 60 × 30 / días del período (estimado).

Una parte sin dato queda en `None` con su motivo en `falta`. Funciones puras (RNF-MOT-005).
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Final

from abasto_motor.explicacion import fecha, n, pesos

ESTADO_MEDIDO: Final = "medido"
ESTADO_SIN_USO: Final = "sin_uso"
ESTADO_SIN_LINEA_BASE: Final = "sin_linea_base"
ESTADO_POCO_TIEMPO: Final = "poco_tiempo"
ESTADO_FALTAN_FOTOS: Final = "faltan_fotos"
ESTADO_SIN_PANEL: Final = "sin_panel"

PARTE_QUIEBRES: Final = "quiebres"
PARTE_INMOVILIZADO: Final = "inmovilizado"
PARTE_COSTO_MANTENER: Final = "costo_mantener"
PARTE_HORAS: Final = "horas"

SEMANAS_MIN: Final = 4
"""`modo_sombra_semanas_min` (04 RF-IND-011)."""
SEMANAS_MAX: Final = 8
"""`modo_sombra_semanas_max`."""
FRACCION_DIAS_CON_FOTO_MIN: Final = 0.8
"""`linea_base_dias_con_foto_min_fraccion` (04 RF-IND-011.CA5)."""
COSTO_MANTENER_ANUAL: Final = 0.25
SENSIBILIDAD_COSTO_MANTENER: Final = (0.15, 0.35)
DIAS_DEL_MES: Final = 30

TEXTO_SIN_USO: Final = (
    "Todavía no apruebas ni envías pedidos desde las sugerencias. Cuando lo hagas, mido la diferencia contra cómo comprabas "
    "antes."
)
TEXTO_POCO_TIEMPO: Final = "Llevas {d} días comprando con las sugerencias: necesito al menos 4 semanas para comparar."
TEXTO_SIN_LINEA_BASE: Final = (
    "No tengo suficientes fotos de stock de antes del {inicio} para una línea base justa: necesito 4 semanas con foto en al "
    "menos 8 de cada 10 días hábiles."
)
TEXTO_FALTAN_FOTOS: Final = "Te faltan fotos de stock en las últimas semanas para comparar de forma justa."
TEXTO_SIN_PANEL: Final = "No hay productos con fotos de stock en los dos períodos para comparar."
TEXTO_CAUSA: Final = "Esto compara lo que pasó; no prueba que el cambio se deba solo a Abasto."
TEXTO_LINEA_BASE: Final = (
    "Tu línea base sale de tu historia de antes del {inicio}, cuando aprobaste o enviaste tu primer pedido desde las "
    "sugerencias. Todavía no se congela: si corriges las cargas de esas semanas, cambia."
)
TEXTO_TEMPORADA: Final = (
    "Comparas {ahora} con {antes}. Si tu venta cambia por temporada, parte de la diferencia puede deberse a eso."
)
TEXTO_QUIEBRES_SUBIERON: Final = "Tus días sin stock subieron: {d} más que con tu forma de comprar de antes."
TEXTO_INVENTARIO_SUBIO: Final = "Comparado con tus ventas, tu inventario subió: hoy tienes {x} más que en tu línea base."
TEXTO_DISPONIBILIDAD_BAJO: Final = (
    "Ojo: bajó tu inventario, pero también tu disponibilidad. Parte de esta baja puede estar costándote ventas."
)
FALTA_SIN_VENTA_BASE: Final = "Ningún producto del panel vendió en tu línea base."
FALTA_SIN_COSTO: Final = "Tus productos no tienen costo: no puedo valorizar el inventario."
FALTA_SIN_VENTAS: Final = "Sin ventas en el período."
FALTA_SIN_CAJA: Final = "Solo lo calculo cuando bajó tu inventario sin que bajara tu disponibilidad."

FORMULA_QUIEBRES: Final = "(tasa de quiebre antes − tasa de quiebre ahora) × días medidos ahora"
FORMULA_INMOVILIZADO: Final = "(días de inventario antes − días de inventario ahora) × venta diaria a costo ahora"
FORMULA_COSTO_MANTENER: Final = "costo anual de mantener × plata parada de menos"
FORMULA_HORAS: Final = "(líneas desde sugerencias × min por producto + pedidos × min por pedido) / 60 × 30 / días del período"

MESES: Final = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip


@dataclass(frozen=True)
class Periodo:
    desde: date
    hasta: date

    @property
    def dias(self) -> int:
        return (self.hasta - self.desde).days + 1


@dataclass(frozen=True)
class Eleccion:
    estado: str
    texto: str | None
    inicio_uso: date | None
    antes: Periodo | None = None
    ahora: Periodo | None = None
    fraccion_antes: float | None = None
    fraccion_ahora: float | None = None


def _habiles(p: Periodo, feriados: set[date]) -> list[date]:
    dias = (p.desde + timedelta(days=i) for i in range(p.dias))
    return [d for d in dias if d.weekday() < 5 and d not in feriados]


def fraccion_con_foto(p: Periodo, fotos_por_sucursal: Mapping[str, Iterable[date]], feriados: set[date]) -> float:
    """La peor sucursal: días hábiles con foto / días hábiles del período, entre las sucursales con alguna foto en él."""
    habiles = _habiles(p, feriados)
    if not habiles:
        return 0.0
    fracciones = []
    for dias in fotos_por_sucursal.values():
        en_periodo = {d for d in dias if p.desde <= d <= p.hasta}
        if en_periodo:
            fracciones.append(sum(1 for d in habiles if d in en_periodo) / len(habiles))
    return min(fracciones) if fracciones else 0.0


def elegir_periodos(
    inicio_uso: date | None,
    fecha_datos: date | None,
    fotos_por_sucursal: Mapping[str, Iterable[date]],
    feriados: set[date],
) -> Eleccion:
    """La línea base y el período de ahora, o el estado que dice por qué todavía no se puede comparar."""
    if inicio_uso is None:
        return Eleccion(ESTADO_SIN_USO, TEXTO_SIN_USO, None)
    fotos = {s: sorted(set(d)) for s, d in fotos_por_sucursal.items()}
    previas = [d for dias in fotos.values() for d in dias if d < inicio_uso]
    sin_base = Eleccion(ESTADO_SIN_LINEA_BASE, TEXTO_SIN_LINEA_BASE.format(inicio=fecha(inicio_uso)), inicio_uso)
    if not previas or fecha_datos is None:
        return sin_base
    hasta_antes = inicio_uso - timedelta(days=1)
    antes = Periodo(max(min(previas), inicio_uso - timedelta(days=7 * SEMANAS_MAX)), hasta_antes)
    if antes.dias < 7 * SEMANAS_MIN:
        return sin_base
    fr_antes = fraccion_con_foto(antes, fotos, feriados)
    if fr_antes < FRACCION_DIAS_CON_FOTO_MIN:
        return Eleccion(sin_base.estado, sin_base.texto, inicio_uso, fraccion_antes=fr_antes)
    dias_uso = (fecha_datos - inicio_uso).days + 1
    if dias_uso < 7 * SEMANAS_MIN:
        return Eleccion(
            ESTADO_POCO_TIEMPO, TEXTO_POCO_TIEMPO.format(d=n(max(0, dias_uso), 0)), inicio_uso, antes, fraccion_antes=fr_antes
        )
    ahora = Periodo(max(inicio_uso, fecha_datos - timedelta(days=antes.dias - 1)), fecha_datos)
    fr_ahora = fraccion_con_foto(ahora, fotos, feriados)
    estado, texto = (ESTADO_MEDIDO, None) if fr_ahora >= FRACCION_DIAS_CON_FOTO_MIN else (ESTADO_FALTAN_FOTOS, TEXTO_FALTAN_FOTOS)
    return Eleccion(estado, texto, inicio_uso, antes, ahora, fr_antes, fr_ahora)


@dataclass(frozen=True)
class MedidaPeriodo:
    dias_par_medidos: int
    """Fotos (par × día) de los pares del panel que vendieron en la línea base."""
    dias_par_quiebre: int
    """De esas, las con stock ≤ 0."""
    inventario_promedio_clp: float | None
    """Promedio por día con foto de Σ máx(0, stock) × costo de hoy, del panel con costo; `None` si ninguno tiene costo."""
    cmv_clp: float
    """Venta a costo de hoy del panel con costo."""
    dias_habiles: int


@dataclass(frozen=True)
class EntradaMedida:
    antes: Periodo
    ahora: Periodo
    medida_antes: MedidaPeriodo
    medida_ahora: MedidaPeriodo
    pares_panel: int
    pares_con_venta: int
    pares_sin_costo: int
    pares_solo_antes: int
    pares_solo_ahora: int
    lineas_sugeridas: int
    pedidos_sugeridos: int
    minutos_por_producto: float
    minutos_por_pedido: float
    costo_mantener_anual: float = COSTO_MANTENER_ANUAL
    costo_mantener_por_defecto: bool = True


@dataclass(frozen=True)
class AhorroMedido:
    estado: str
    texto: str | None
    partes: list[dict[str, Any]] = field(default_factory=list)
    antes: dict[str, Any] = field(default_factory=dict)
    ahora: dict[str, Any] = field(default_factory=dict)
    cambio_disponibilidad_pp: float | None = None
    cambio_dias_inventario_pct: float | None = None
    supuestos: dict[str, Any] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)


def _parte(
    parte: str, valor: float | None, rotulo: str, formula: str, con_numeros: str, origen: str, **extra: Any
) -> dict[str, Any]:
    return {
        "parte": parte,
        "valor": valor,
        "rotulo": rotulo,
        "formula": formula,
        "formula_con_numeros": con_numeros,
        "origen": origen,
        "falta": extra.pop("falta", None),
        "sin_ganancia": extra.pop("sin_ganancia", False),
        "es_ahorro": extra.pop("es_ahorro", valor is not None and valor > 0),
        "texto_aviso": extra.pop("texto_aviso", None),
        "estimado": extra.pop("estimado", False),
        "rango": extra.pop("rango", None),
    }


def _tasa(m: MedidaPeriodo) -> float | None:
    return None if m.dias_par_medidos <= 0 else m.dias_par_quiebre / m.dias_par_medidos


def _doi(m: MedidaPeriodo) -> float | None:
    if m.inventario_promedio_clp is None or m.cmv_clp <= 0 or m.dias_habiles <= 0:
        return None
    return m.inventario_promedio_clp / (m.cmv_clp / m.dias_habiles)


def _dias(d: int) -> str:
    return "1 día" if d == 1 else f"{n(d, 0)} días"


def _periodo(p: Periodo) -> str:
    return f"del {fecha(p.desde)} al {fecha(p.hasta)}"


def _quiebres(e: EntradaMedida) -> dict[str, Any]:
    t_a, t_h = _tasa(e.medida_antes), _tasa(e.medida_ahora)
    origen = (
        f"Fotos de stock de {n(e.pares_con_venta, 0)} productos que vendieron en tu línea base, {_periodo(e.antes)} y "
        f"{_periodo(e.ahora)}"
    )
    if t_a is None or t_h is None:
        return _parte(PARTE_QUIEBRES, None, "en el período", FORMULA_QUIEBRES, "", origen, falta=FALTA_SIN_VENTA_BASE)
    medidos = e.medida_ahora.dias_par_medidos
    dif = round((t_a - t_h) * medidos)
    texto = (
        f"({n(t_a * 100, 1)}% − {n(t_h * 100, 1)}%) × {n(medidos, 0)} días medidos = {'−' if dif < 0 else ''}{_dias(abs(dif))}"
    )
    aviso = TEXTO_QUIEBRES_SUBIERON.format(d=_dias(-dif)) if dif < 0 else None
    return _parte(
        PARTE_QUIEBRES, max(0, dif), "en el período", FORMULA_QUIEBRES, texto, origen, sin_ganancia=dif < 0, texto_aviso=aviso
    )


def _inmovilizado(e: EntradaMedida) -> tuple[dict[str, Any], float | None]:
    """La parte y la plata parada de menos que sí es ahorro (para el costo de mantener), o `None`."""
    origen = f"Inventario a costo de hoy de tus fotos diarias y venta a costo, {_periodo(e.antes)} y {_periodo(e.ahora)}"
    falta = None
    if e.medida_antes.inventario_promedio_clp is None or e.medida_ahora.inventario_promedio_clp is None:
        falta = FALTA_SIN_COSTO
    elif _doi(e.medida_antes) is None or _doi(e.medida_ahora) is None:
        falta = FALTA_SIN_VENTAS
    doi_a, doi_h = _doi(e.medida_antes), _doi(e.medida_ahora)
    if falta is not None or doi_a is None or doi_h is None:
        return _parte(PARTE_INMOVILIZADO, None, "una sola vez", FORMULA_INMOVILIZADO, "", origen, falta=falta), None
    diaria = e.medida_ahora.cmv_clp / e.medida_ahora.dias_habiles
    caja = float(round((doi_a - doi_h) * diaria))
    texto = (
        f"({n(doi_a, 1)} − {n(doi_h, 1)} días de inventario) × {pesos(diaria)} de venta diaria a costo = "
        f"{'−' if caja < 0 else ''}{pesos(abs(caja))}"
    )
    if caja < 0:
        aviso = TEXTO_INVENTARIO_SUBIO.format(x=pesos(-caja))
        return _parte(
            PARTE_INMOVILIZADO, 0.0, "una sola vez", FORMULA_INMOVILIZADO, texto, origen, sin_ganancia=True, texto_aviso=aviso
        ), None
    t_a, t_h = _tasa(e.medida_antes), _tasa(e.medida_ahora)
    if t_a is not None and t_h is not None and t_h > t_a:
        return _parte(
            PARTE_INMOVILIZADO, caja, "una sola vez", FORMULA_INMOVILIZADO, texto, origen, es_ahorro=False,
            texto_aviso=TEXTO_DISPONIBILIDAD_BAJO,
        ), None  # fmt: skip
    return _parte(PARTE_INMOVILIZADO, caja, "una sola vez", FORMULA_INMOVILIZADO, texto, origen), caja


def _costo_mantener(e: EntradaMedida, caja: float | None) -> dict[str, Any]:
    h = e.costo_mantener_anual
    origen = f"Costo anual de mantener inventario de {n(h * 100, 0)}% de su valor (plata parada, bodega, mermas)"
    if e.costo_mantener_por_defecto:
        origen += ": es el valor por defecto, no el de tu empresa"
    if caja is None or caja <= 0:
        return _parte(PARTE_COSTO_MANTENER, None, "al año", FORMULA_COSTO_MANTENER, "", origen, falta=FALTA_SIN_CAJA)
    valor = float(round(h * caja))
    rango = [round(s * caja) for s in SENSIBILIDAD_COSTO_MANTENER] if e.costo_mantener_por_defecto else None
    texto = f"{n(h * 100, 0)}% × {pesos(caja)} = {pesos(valor)} al año"
    return _parte(
        PARTE_COSTO_MANTENER, valor, "al año", FORMULA_COSTO_MANTENER, texto, origen,
        estimado=e.costo_mantener_por_defecto, rango=rango,
    )  # fmt: skip


def _horas(e: EntradaMedida) -> dict[str, Any]:
    lineas, pedidos = max(0, e.lineas_sugeridas), max(0, e.pedidos_sugeridos)
    horas = (lineas * e.minutos_por_producto + pedidos * e.minutos_por_pedido) / 60
    al_mes = round(horas * DIAS_DEL_MES / e.ahora.dias, 1)
    texto = (
        f"({n(lineas, 0)} × {n(e.minutos_por_producto, 1)} + {n(pedidos, 0)} × {n(e.minutos_por_pedido, 1)}) / 60 = "
        f"{n(horas, 1)} horas en {_dias(e.ahora.dias)} → {n(al_mes, 1)} horas al mes"
    )
    origen = (
        f"{n(lineas, 0)} productos y {n(pedidos, 0)} pedidos desde las sugerencias que aprobaste o enviaste "
        f"{_periodo(e.ahora)}. Los "
        f"minutos que te ahorras por producto ({n(e.minutos_por_producto, 1)}) y por pedido ({n(e.minutos_por_pedido, 1)}) "
        "son un supuesto: Abasto no cronometra cuánto te demorabas antes"
    )
    return _parte(PARTE_HORAS, al_mes, "al mes", FORMULA_HORAS, texto, origen, estimado=True)


def _meses(p: Periodo) -> str:
    a = f"{MESES[p.desde.month - 1]}"
    b = f"{MESES[p.hasta.month - 1]} de {p.hasta.year}"
    if (p.desde.year, p.desde.month) == (p.hasta.year, p.hasta.month):
        return b
    return f"{a} de {p.desde.year} a {b}" if p.desde.year != p.hasta.year else f"{a} a {b}"


def _numero_meses(p: Periodo) -> set[int]:
    meses, d = set(), p.desde
    while d <= p.hasta:
        meses.add(d.month)
        d += timedelta(days=1)
    return meses


def _resumen(m: MedidaPeriodo, p: Periodo) -> dict[str, Any]:
    tasa, doi = _tasa(m), _doi(m)
    return {
        "desde": p.desde,
        "hasta": p.hasta,
        "disponibilidad": None if tasa is None else round(1 - tasa, 4),
        "tasa_quiebre": None if tasa is None else round(tasa, 4),
        "dias_inventario": None if doi is None else round(doi, 1),
        "inventario_promedio_clp": None if m.inventario_promedio_clp is None else round(m.inventario_promedio_clp),
        "venta_a_costo_clp": round(m.cmv_clp),
        "dias_habiles": m.dias_habiles,
    }


def medir_ahorro(e: EntradaMedida) -> AhorroMedido:
    """Las cuatro partes de lo que cambió, con su fórmula, sus números y sus supuestos. Ninguna es negativa."""
    if e.pares_panel <= 0:
        return AhorroMedido(ESTADO_SIN_PANEL, TEXTO_SIN_PANEL)
    inm, caja = _inmovilizado(e)
    partes = [_quiebres(e), inm, _costo_mantener(e, caja), _horas(e)]
    antes, ahora = _resumen(e.medida_antes, e.antes), _resumen(e.medida_ahora, e.ahora)
    pp = None
    if antes["disponibilidad"] is not None and ahora["disponibilidad"] is not None:
        pp = round((ahora["disponibilidad"] - antes["disponibilidad"]) * 100, 1)
    doi_pct = None
    if antes["dias_inventario"] and ahora["dias_inventario"] is not None:
        doi_pct = round((ahora["dias_inventario"] - antes["dias_inventario"]) / antes["dias_inventario"] * 100, 1)
    avisos = [TEXTO_LINEA_BASE.format(inicio=fecha(e.antes.hasta + timedelta(days=1)))]
    if _numero_meses(e.ahora) != _numero_meses(e.antes):
        avisos.append(TEXTO_TEMPORADA.format(ahora=_meses(e.ahora), antes=_meses(e.antes)))
    avisos.append(TEXTO_CAUSA)
    supuestos = {
        "pares_panel": e.pares_panel,
        "pares_con_venta": e.pares_con_venta,
        "pares_nuevos": e.pares_solo_ahora,
        "pares_que_salieron": e.pares_solo_antes,
        "pares_sin_costo": e.pares_sin_costo,
        "costo_mantener_anual": e.costo_mantener_anual,
        "costo_mantener_por_defecto": e.costo_mantener_por_defecto,
        "costos": "Los dos períodos se valorizan con el costo de hoy de cada producto.",
        "minutos_por_producto": e.minutos_por_producto,
        "minutos_por_pedido": e.minutos_por_pedido,
    }
    return AhorroMedido(ESTADO_MEDIDO, None, partes, antes, ahora, pp, doi_pct, supuestos, avisos)
