"""Depuración de la demanda por producto × sucursal (03 §3.4, RF-MOT-030 a RF-MOT-037).

Orden fijo: venta base sin ventas especiales → estado de cada día → reconstrucción de los días censurados → meses
censurados → winsorización corregida → piso 0 → demanda diaria con los días hábiles reales de cada mes.

    V(d)       = venta base del día: líneas > 0 de efecto venta, sin las confirmadas como venta especial
    Estado(d)  = DESCONOCIDO si falta la foto de d o del día hábil anterior, o alguna es negativa
                 CENSURADO   si máx(0, F(d−1)) + Rec(d) ≤ 0 o máx(0, F(d)) ≤ 0
                 CON_STOCK   en otro caso
    W          = últimos 120 días hábiles hasta D (240 si N_NC < 20 o N_CEN / (N_NC + N_CEN) > 0,5)
    tasa       = Σ V(d) de los días CON_STOCK de W / N_NC
    V*(d)      = V(d) + c × máx(0, tasa − V(d)) en los días CENSURADO de W de meses cerrados   (c = 0,5)
    x_m        = Σ V*(d) − devoluciones del mes
    mes censurado: días CENSURADO ≥ 0,70 × H_m (no cuenta en frecuencia, patrón, winsorización ni σ)
    Winsor     = con los meses de la ventana de σ con x_m > 0 y no censurados (n⁺ ≥ 4):
                 Tope⁺ = M⁺ + 3 × máx(1,4826 × MAD⁺; 0,5 × M⁺; 1)
    D_m        = máx(0, x_w,m);   DD_m = D_m / H_m^disp
    DD         = promedio de DD_m en la ventana de media (6 meses para F-A y F-B; 12 para F-C y F-D)
    σ_m        = H̄ × desviación muestral de DD_m en la ventana de σ (12), sin meses censurados

El stock negativo cuenta como 0 en la posición (RF-MOT-020.CA3) y deja el día DESCONOCIDO: un día con stock negativo no
sirve para saber si hubo quiebre. Las ventas de esos días siguen en la demanda.
"""

import statistics
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from fractions import Fraction
from typing import Final

from abasto_motor.calendario import Calendario, mes_cerrado, meses_cerrados, sumar_meses, ultimo_mes_cerrado

CON_STOCK: Final = "CON_STOCK"
CENSURADO: Final = "CENSURADO"
DESCONOCIDO: Final = "DESCONOCIDO"
HISTORIA_IDEAL_MESES: Final = 24


def fraccion(valor: float | str) -> Fraction:
    """N4: un umbral decimal como fracción exacta (0,70 → 7/10, no 0,6999…)."""
    return Fraction(str(valor))


@dataclass(frozen=True)
class ParametrosDemanda:
    censura_factor_c: float = 0.5
    censura_ventana_dias_habiles: int = 120
    censura_ventana_max_dias_habiles: int = 240
    censura_max_fraccion_ventana: float = 0.5
    dias_minimos_con_stock: int = 20
    mes_censurado_fraccion_quiebre: float = 0.70
    winsor_k: float = 3.0
    winsor_escala_mad: float = 1.4826
    winsor_min_meses_con_venta: int = 4
    ventana_media_ab_meses: int = 6
    ventana_cd_meses: int = 12
    ventana_sigma_meses: int = 12


PARAMETROS_DEMANDA: Final = ParametrosDemanda()


@dataclass(frozen=True)
class HistoriaDia:
    """Lo cargado de un producto × sucursal, por día. Todo en unidades base."""

    ventas_base: Mapping[date, float] = field(default_factory=dict)
    devoluciones: Mapping[date, float] = field(default_factory=dict)
    """Unidades devueltas (positivas), imputadas al mes del día."""
    especiales: Mapping[date, float] = field(default_factory=dict)
    """Ventas confirmadas como especiales: no entran a la demanda; se guardan para la explicación."""
    fotos: Mapping[date, float] = field(default_factory=dict)
    recepciones: Mapping[date, float] = field(default_factory=dict)
    meses_resumidos: frozenset[tuple[int, int]] = frozenset()
    """(año, mes) cuya venta llegó como total mensual repartido en los días: sus días quedan DESCONOCIDO (no se buscan quiebres
    diarios dentro de un mes resumido, 02 §3.4.1); la venta sí entra a la demanda."""


@dataclass(frozen=True)
class MesDemanda:
    anio: int
    mes: int
    h: int
    h_disp: int
    venta_base: float
    """Σ V(d) del mes, sin reconstrucción."""
    reconstruido: float
    """Unidades sumadas por la censura."""
    devoluciones: float
    especiales: float
    x: float
    """Demanda neta antes de winsorizar."""
    x_w: float
    d: float
    """Demanda depurada D_m (piso 0)."""
    dd: float | None
    """DD_m [u/día hábil]; nulo sin días hábiles disponibles."""
    censurado: bool
    dias_censurados: int

    @property
    def etiqueta(self) -> str:
        return f"{self.mes:02d}-{self.anio}"

    @property
    def con_venta(self) -> bool:
        return self.venta_base > 0


@dataclass(frozen=True)
class Reconstruccion:
    ventana: int
    n_con_stock: int
    n_censurados: int
    tasa: float
    unidades: float
    censura_alta: bool
    fraccion_quiebre: float
    """N_CEN / (N_NC + N_CEN) en la ventana usada (0 sin días conocidos)."""


@dataclass(frozen=True)
class Winsor:
    tope: float | None
    n_positivos: int
    sin_base: bool
    recortados: tuple[tuple[str, float], ...]
    """(mes, x) de los meses recortados al tope."""


@dataclass(frozen=True)
class Demanda:
    meses: tuple[MesDemanda, ...]
    """Los meses cerrados desde la primera disponibilidad (a lo más 24), del más antiguo al más nuevo."""
    reconstruccion: Reconstruccion
    winsor: Winsor
    dias_censurados: frozenset[date]
    estados: Mapping[date, str]

    def ultimos(self, n: int) -> tuple[MesDemanda, ...]:
        return self.meses[-n:] if n else ()


def primera_disponibilidad(historia: HistoriaDia) -> date | None:
    """La menor fecha entre la primera venta base, la primera recepción y el primer día con foto > 0 (RF-MOT-044)."""
    candidatas = [min((d for d, q in historia.ventas_base.items() if q > 0), default=None)]
    candidatas.append(min((d for d, q in historia.recepciones.items() if q > 0), default=None))
    candidatas.append(min((d for d, q in historia.fotos.items() if q > 0), default=None))
    fechas = [d for d in candidatas if d is not None]
    return min(fechas) if fechas else None


def _dia_habil_anterior(cal: Calendario, d: date) -> date:
    anterior = d - timedelta(days=1)
    while not cal.es_habil(anterior):
        anterior -= timedelta(days=1)
    return anterior


def estados_de_los_dias(cal: Calendario, historia: HistoriaDia, desde: date, hasta: date) -> dict[date, str]:
    """El estado de cada día hábil entre las dos fechas (RF-MOT-032)."""
    estados: dict[date, str] = {}
    if not historia.fotos:
        return estados
    primera = min(historia.fotos)
    d = cal.siguiente_habil(max(desde, primera))
    while d <= hasta:
        anterior = _dia_habil_anterior(cal, d)
        hoy, ayer = historia.fotos.get(d), historia.fotos.get(anterior)
        if (d.year, d.month) in historia.meses_resumidos or hoy is None or ayer is None or hoy < 0 or ayer < 0:
            estados[d] = DESCONOCIDO
        elif max(0.0, ayer) + historia.recepciones.get(d, 0.0) <= 0 or max(0.0, hoy) <= 0:
            estados[d] = CENSURADO
        else:
            estados[d] = CON_STOCK
        d = cal.siguiente_habil(d + timedelta(days=1))
    return estados


def _ventana(cal: Calendario, fecha_datos: date, n: int) -> list[date]:
    """Los n últimos días hábiles hasta la fecha de datos (incluida si es hábil)."""
    dias: list[date] = []
    d = fecha_datos
    while len(dias) < n:
        if cal.es_habil(d):
            dias.append(d)
        d -= timedelta(days=1)
    return dias


def _conteos(estados: Mapping[date, str], ventana: list[date]) -> tuple[int, int]:
    return (
        sum(1 for d in ventana if estados.get(d) == CON_STOCK),
        sum(1 for d in ventana if estados.get(d) == CENSURADO),
    )


def _cumple(n_nc: int, n_cen: int, p: ParametrosDemanda) -> bool:
    if n_nc < p.dias_minimos_con_stock:
        return False
    return Fraction(n_cen, n_nc + n_cen) <= fraccion(p.censura_max_fraccion_ventana)


def reconstruir(
    cal: Calendario, historia: HistoriaDia, fecha_datos: date, estados: Mapping[date, str], p: ParametrosDemanda
) -> tuple[Reconstruccion, dict[date, float]]:
    """La tasa y lo que suma cada día censurado de W (RF-MOT-033)."""
    ventana = _ventana(cal, fecha_datos, p.censura_ventana_dias_habiles)
    n_nc, n_cen = _conteos(estados, ventana)
    if n_cen and not _cumple(n_nc, n_cen, p):
        ventana = _ventana(cal, fecha_datos, p.censura_ventana_max_dias_habiles)
        n_nc, n_cen = _conteos(estados, ventana)
    fraccion_quiebre = n_cen / (n_nc + n_cen) if n_nc + n_cen else 0.0
    if n_cen == 0:
        return Reconstruccion(len(ventana), n_nc, 0, 0.0, 0.0, False, fraccion_quiebre), {}
    if not _cumple(n_nc, n_cen, p):
        return Reconstruccion(len(ventana), n_nc, n_cen, 0.0, 0.0, True, fraccion_quiebre), {}
    tasa = sum(historia.ventas_base.get(d, 0.0) for d in ventana if estados.get(d) == CON_STOCK) / n_nc
    sumas: dict[date, float] = {}
    for d in ventana:
        if estados.get(d) == CENSURADO and mes_cerrado(d.year, d.month, fecha_datos):
            extra = p.censura_factor_c * max(0.0, tasa - historia.ventas_base.get(d, 0.0))
            if extra > 0:
                sumas[d] = extra
    return Reconstruccion(len(ventana), n_nc, n_cen, tasa, sum(sumas.values()), False, fraccion_quiebre), sumas


def winsorizar(valores: list[float], censurados: list[bool], p: ParametrosDemanda) -> tuple[list[float], float | None, int]:
    """x_w de cada mes, el tope y n⁺ (RF-MOT-036). Sin recorte si n⁺ < `winsor_min_meses_con_venta`."""
    positivos = [x for x, c in zip(valores, censurados, strict=True) if x > 0 and not c]
    if len(positivos) < p.winsor_min_meses_con_venta:
        return list(valores), None, len(positivos)
    m = statistics.median(positivos)
    mad = statistics.median([abs(x - m) for x in positivos])
    tope = m + p.winsor_k * max(p.winsor_escala_mad * mad, 0.5 * m, 1.0)
    salida = [min(x, tope) if x > 0 and not c else x for x, c in zip(valores, censurados, strict=True)]
    return salida, tope, len(positivos)


def depurar(
    cal: Calendario,
    historia: HistoriaDia,
    fecha_datos: date,
    primera_disp: date | None,
    p: ParametrosDemanda = PARAMETROS_DEMANDA,
    *,
    es_estacional: bool = False,
) -> Demanda:
    """La serie mensual depurada de un producto × sucursal."""
    if primera_disp is None:
        vacia = Reconstruccion(0, 0, 0, 0.0, 0.0, False, 0.0)
        return Demanda((), vacia, Winsor(None, 0, True, ()), frozenset(), {})
    ultimo = ultimo_mes_cerrado(fecha_datos)
    inicio = (primera_disp.year, primera_disp.month)
    tope_meses = sumar_meses(*ultimo, -(HISTORIA_IDEAL_MESES - 1))
    inicio = max(inicio, tope_meses)
    meses: list[tuple[int, int]] = []
    m = inicio
    while m <= ultimo:
        meses.append(m)
        m = sumar_meses(*m, 1)
    # Sin ningún mes cerrado (la empresa recién empieza), el mes en curso hasta D hace de mes provisional: así hay DD
    # mientras se junta historia, con la fila en rojo por historia corta (RF-MOT-125). TODO(definitiva): 03 no lo define.
    parcial = not meses
    if parcial:
        meses.append((fecha_datos.year, fecha_datos.month))
    desde = date(meses[0][0], meses[0][1], 1) if meses else fecha_datos
    estados = estados_de_los_dias(cal, historia, min(desde, fecha_datos - timedelta(days=400)), fecha_datos)
    reconstruccion, sumas = reconstruir(cal, historia, fecha_datos, estados, p)
    filas = []
    for anio, mes in meses:
        dias = [d for d in historia.ventas_base if (d.year, d.month) == (anio, mes)]
        venta = sum(historia.ventas_base[d] for d in dias)
        extra = sum(q for d, q in sumas.items() if (d.year, d.month) == (anio, mes))
        devol = sum(q for d, q in historia.devoluciones.items() if (d.year, d.month) == (anio, mes))
        espec = sum(q for d, q in historia.especiales.items() if (d.year, d.month) == (anio, mes))
        h = cal.dias_habiles_mes(anio, mes)
        h_disp = cal.dias_habiles_mes(anio, mes, desde=primera_disp)
        if parcial:
            h_disp = cal.dh(primera_disp - timedelta(days=1), fecha_datos)
        n_cen = sum(1 for d, e in estados.items() if e == CENSURADO and (d.year, d.month) == (anio, mes))
        censurado = h > 0 and Fraction(n_cen) >= fraccion(p.mes_censurado_fraccion_quiebre) * h
        filas.append((anio, mes, h, h_disp, venta, extra, devol, espec, venta + extra - devol, censurado, n_cen))
    ventana_sigma = set(meses_cerrados(fecha_datos, p.ventana_sigma_meses))
    en_ventana = [i for i, f in enumerate(filas) if (f[0], f[1]) in ventana_sigma]
    xs = [filas[i][8] for i in en_ventana]
    cens = [filas[i][9] for i in en_ventana]
    if es_estacional:
        recortadas, tope, n_pos = list(xs), None, sum(1 for x, c in zip(xs, cens, strict=True) if x > 0 and not c)
        sin_base = False
    else:
        recortadas, tope, n_pos = winsorizar(xs, cens, p)
        sin_base = tope is None
    xw = {i: recortadas[k] for k, i in enumerate(en_ventana)}
    meses_salida = []
    recortados = []
    for i, f in enumerate(filas):
        x_w = xw.get(i, f[8])
        if x_w < f[8]:
            recortados.append((f"{f[1]:02d}-{f[0]}", f[8]))
        d_m = max(0.0, x_w)
        meses_salida.append(
            MesDemanda(f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8], x_w, d_m, d_m / f[3] if f[3] else None, f[9], f[10])
        )
    censurados = frozenset(d for d, e in estados.items() if e == CENSURADO)
    return Demanda(tuple(meses_salida), reconstruccion, Winsor(tope, n_pos, sin_base, tuple(recortados)), censurados, estados)


@dataclass(frozen=True)
class MediaSigma:
    dd: float
    sigma_mensual: float
    meses_media: int
    meses_sigma: int
    muestra_insuficiente: bool


def media_y_sigma(
    demanda: Demanda,
    clase_frecuencia: str,
    h_medio: float,
    p: ParametrosDemanda = PARAMETROS_DEMANDA,
    *,
    reemplazos: Mapping[tuple[int, int], float] | None = None,
) -> MediaSigma:
    """DD y σ_m (RF-MOT-037). La ventana de media depende de la clase de frecuencia; la de σ es siempre de 12 meses.

    `reemplazos`: (año, mes) → DD_m con que cuenta ese mes (los meses fuertes sin su alza, `temporada_alta`).
    """
    otros = reemplazos or {}

    def dd_mes(m: MesDemanda) -> float | None:
        return otros.get((m.anio, m.mes), m.dd) if m.dd is not None else None

    n_media = p.ventana_media_ab_meses if clase_frecuencia in ("F-A", "F-B") else p.ventana_cd_meses
    media = [x for m in demanda.ultimos(n_media) if (x := dd_mes(m)) is not None]
    dd = statistics.fmean(media) if media else 0.0
    para_sigma = [x for m in demanda.ultimos(p.ventana_sigma_meses) if (x := dd_mes(m)) is not None and not m.censurado]
    if len(para_sigma) < 2:
        return MediaSigma(dd, 0.0, len(media), len(para_sigma), True)
    return MediaSigma(dd, h_medio * statistics.stdev(para_sigma), len(media), len(para_sigma), False)
