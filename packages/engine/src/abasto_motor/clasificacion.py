"""Segmentación y estados del producto (03 §3.5, RF-MOT-040 a RF-MOT-046).

    Frecuencia (por sucursal): m_k = redondeo_comercial(k × con_venta_k / |confiables_k|), k ∈ {3, 6, 12}
        confiables = meses cerrados de los últimos k con disponibilidad y no censurados
        F-A si m6 ≥ 5; F-B si 4 ≤ m6 < 5; F-C si 3 ≤ m6 < 4 y (m3 ≥ 2 o m12 > 6); F-D el resto
        sin meses confiables: F-D con CLASE_EN_OBSERVACION
    Valor (en la red): w = v × Σ 12 meses de D; Pareto por el acumulado ANTES del producto: V-A < 0,80; V-B < 0,95; V-C
    Patrón: T = meses confiables de 12; z = D_m > 0; n⁺ < 4 → insuficiente; ADI = |T| / n⁺; CV² = (s / media)²
        regular (ADI < 1,32 y CV² < 0,49), erratico, esporadico, grumoso
    Estados: nuevo, sin movimiento (F > 0, DUV ≥ 180 días corridos, ningún día censurado en el lapso), estacional
        IC_y = máx de 4 meses seguidos (circular) / total del año; candidato si IC ≥ 0,6 en los 2 últimos años
    Histéresis: un cambio de clase se aplica solo si la candidata se repite 2 meses seguidos.

Los cortes se comparan con fracciones exactas (N4).
"""

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from typing import Final

from abasto_motor.calendario import Calendario, mes_anterior, meses_cerrados, sumar_meses, sumar_meses_fecha, ultimo_dia
from abasto_motor.demanda import Demanda, MesDemanda, fraccion

FRECUENCIA_UMBRALES: Final = (5, 4, 3, 2, 6)
PATRON_REGULAR: Final = "regular"
PATRON_ERRATICO: Final = "erratico"
PATRON_ESPORADICO: Final = "esporadico"
PATRON_GRUMOSO: Final = "grumoso"
PATRON_INSUFICIENTE: Final = "insuficiente"
TEXTO_PATRON: Final = {
    PATRON_REGULAR: "se vende parejo",
    PATRON_ERRATICO: "se vende seguido pero en cantidades muy distintas",
    PATRON_ESPORADICO: "se vende de vez en cuando, en cantidades parecidas",
    PATRON_GRUMOSO: "se vende pocas veces y en cantidades muy distintas",
    PATRON_INSUFICIENTE: "todavía no hay ventas suficientes para saberlo",
}
NOMBRE_MES: Final = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip


def redondeo_comercial(x: Fraction) -> int:
    """N1: piso(x + 0,5), exacto."""
    return math.floor(x + Fraction(1, 2))


@dataclass(frozen=True)
class Frecuencia:
    clase: str
    m3: int | None
    m6: int | None
    m12: int | None
    en_observacion: bool


def _m(meses: Sequence[MesDemanda], k: int) -> int | None:
    confiables = [m for m in meses[-k:] if not m.censurado]
    if not confiables:
        return None
    return redondeo_comercial(Fraction(k * sum(1 for m in confiables if m.con_venta), len(confiables)))


def clase_por_m(m3: int | None, m6: int | None, m12: int | None, umbrales: Sequence[int] = FRECUENCIA_UMBRALES) -> str:
    a, b, c, c_m3, c_m12 = umbrales
    if m6 is None:
        return "F-D"
    if m6 >= a:
        return "F-A"
    if m6 >= b:
        return "F-B"
    if m6 >= c and ((m3 is not None and m3 >= c_m3) or (m12 is not None and m12 > c_m12)):
        return "F-C"
    return "F-D"


def frecuencia(meses_12: Sequence[MesDemanda], umbrales: Sequence[int] = FRECUENCIA_UMBRALES) -> Frecuencia:
    """`meses_12`: los meses cerrados de los últimos 12 con disponibilidad (los de antes de existir no cuentan)."""
    m3, m6, m12 = _m(meses_12, 3), _m(meses_12, 6), _m(meses_12, 12)
    return Frecuencia(clase_por_m(m3, m6, m12, umbrales), m3, m6, m12, m6 is None)


def clases_de_valor(
    pesos: Mapping[str, float], codigos: Mapping[str, str], corte_a: float = 0.80, corte_b: float = 0.95
) -> dict[str, str]:
    """Pareto exacto por el acumulado antes del producto; empate por código (RF-MOT-041). Total 0: todos V-C."""
    exactos = {k: Fraction(str(round(w, 6))) for k, w in pesos.items()}
    total = sum(exactos.values(), Fraction(0))
    orden = sorted(exactos, key=lambda k: (-exactos[k], codigos.get(k, k)))
    salida: dict[str, str] = {}
    antes = Fraction(0)
    for k in orden:
        if total == 0:
            salida[k] = "V-C"
            continue
        if antes < fraccion(corte_a) * total:
            salida[k] = "V-A"
        elif antes < fraccion(corte_b) * total:
            salida[k] = "V-B"
        else:
            salida[k] = "V-C"
        antes += exactos[k]
    return salida


@dataclass(frozen=True)
class Patron:
    patron: str
    adi: float | None
    cv2: float | None


def patron(meses_12: Sequence[MesDemanda], adi_corte: float = 1.32, cv2_corte: float = 0.49, n_min: int = 4) -> Patron:
    confiables = [m for m in meses_12 if not m.censurado]
    z = [m.x if m.x > 0 else 0.0 for m in confiables if m.x > 0]
    if len(z) < n_min:
        return Patron(PATRON_INSUFICIENTE, None, None)
    adi = Fraction(len(confiables), len(z))
    media = statistics.fmean(z)
    cv2 = (statistics.stdev(z) / media) ** 2
    frecuente = adi < fraccion(adi_corte)
    parejo = cv2 < cv2_corte
    nombre = (PATRON_REGULAR if parejo else PATRON_ERRATICO) if frecuente else (PATRON_ESPORADICO if parejo else PATRON_GRUMOSO)
    return Patron(nombre, float(adi), cv2)


@dataclass(frozen=True)
class Estados:
    es_nuevo: bool
    historia_meses: int
    duv: int
    """Días corridos desde la última venta base."""
    es_sin_movimiento: bool
    tramo: int | None
    stock_muerto_clp: float


def estados(
    *,
    fecha_datos: date,
    primera_disp: date | None,
    inicio_historia: date | None,
    ultima_venta: date | None,
    stock: float | None,
    costo: float | None,
    dias_censurados: frozenset[date],
    estacional_fuera_de_temporada: bool = False,
    producto_nuevo_meses: int = 3,
    sin_movimiento_dias: int = 180,
    tramos: Sequence[int] = (180, 270, 360),
) -> Estados:
    """RF-MOT-044. La edad cuenta desde la primera disponibilidad, no desde la primera venta."""
    es_nuevo = False
    historia = 0
    if primera_disp is not None and inicio_historia is not None:
        fin_primer_mes = date(*sumar_meses(inicio_historia.year, inicio_historia.month, 1), 1)
        tope = sumar_meses_fecha(primera_disp, producto_nuevo_meses)
        es_nuevo = primera_disp >= fin_primer_mes and fecha_datos < tope
        desde = max(inicio_historia, primera_disp)
        historia = sum(1 for a, m in meses_cerrados(fecha_datos, 36) if (a, m) >= (desde.year, desde.month))
    base = ultima_venta or inicio_historia or fecha_datos
    duv = (fecha_datos - base).days
    quebro = any(base < d <= fecha_datos for d in dias_censurados)
    f = stock or 0.0
    sin_mov = f > 0 and duv >= sin_movimiento_dias and not quebro and not estacional_fuera_de_temporada
    tramo = max((t for t in tramos if duv >= t), default=None) if sin_mov else None
    return Estados(es_nuevo, historia, duv, sin_mov, tramo, max(0.0, f) * (costo or 0.0) if sin_mov else 0.0)


@dataclass(frozen=True)
class Estacionalidad:
    ic: tuple[float, ...]
    """IC de los últimos años móviles disponibles, del más nuevo al más antiguo."""
    candidato: bool
    temporada: tuple[int, ...]
    """Los meses del calendario (1 a 12) de la temporada."""
    es_estacional: bool
    no_validado: bool


def indice_concentracion(valores_12: Sequence[float], meses_temporada: int = 4) -> float:
    total = sum(valores_12)
    if total <= 0:
        return 0.0
    n = len(valores_12)
    return max(sum(valores_12[(i + j) % n] for j in range(meses_temporada)) for i in range(n)) / total


def estacionalidad(
    serie: Mapping[tuple[int, int], float],
    fecha_datos: date,
    declarado: bool,
    ic_min: float = 0.6,
    meses_temporada: int = 4,
) -> Estacionalidad:
    """RF-MOT-045. `serie`: (año, mes) → D_m de los meses cerrados disponibles."""
    meses = meses_cerrados(fecha_datos, 24)
    anios = [meses[12:], meses[:12]]
    ic: list[float] = []
    for anio in anios:
        if all(m in serie for m in anio):
            ic.append(indice_concentracion([serie[m] for m in anio], meses_temporada))
    candidato = bool(ic) and all(fraccion(round(x, 10)) >= fraccion(ic_min) for x in ic)
    por_mes = [sum(v for (_, m), v in serie.items() if m == k) for k in range(1, 13)]
    mejor = max(range(12), key=lambda i: (sum(por_mes[(i + j) % 12] for j in range(meses_temporada)), -i))
    temporada = tuple((mejor + j) % 12 + 1 for j in range(meses_temporada)) if sum(por_mes) > 0 else ()
    validado = bool(ic) and fraccion(round(ic[0], 10)) >= fraccion(ic_min)
    return Estacionalidad(tuple(ic), candidato, temporada, declarado and validado, declarado and not validado)


@dataclass(frozen=True)
class Temporada:
    en_ventana: bool
    inicio: date
    fin: date
    ultima_fecha_pedido: date
    factor: float
    dd_temporada: float


def temporada_vigente(
    cal: Calendario,
    temporada: Sequence[int],
    serie: Mapping[tuple[int, int], float],
    fecha_datos: date,
    pi: int,
    plazo: int,
    *,
    venta_min_dias: int = 10,
    factor_min: float = 0.7,
    factor_max: float = 1.3,
) -> Temporada:
    """Paso 3 (RF-MOT-084): ventana de compra de la próxima temporada que termina en D o después, factor F y DD_temp."""
    primero, ultimo = temporada[0], temporada[-1]
    anio = fecha_datos.year
    if primero > ultimo:  # cruza el año: entre enero y el último mes, la temporada en curso empezó el año anterior
        inicio_anio = anio - 1 if fecha_datos.month <= ultimo else anio
        fin_anio = inicio_anio + 1
    else:
        inicio_anio = anio if fecha_datos.month <= ultimo else anio + 1
        fin_anio = inicio_anio
    if ultimo_dia(fin_anio, ultimo) < fecha_datos:
        inicio_anio, fin_anio = inicio_anio + 1, fin_anio + 1
    inicio = cal.siguiente_habil(date(inicio_anio, primero, 1))
    fin = ultimo_dia(fin_anio, ultimo)
    while not cal.es_habil(fin):
        fin = date.fromordinal(fin.toordinal() - 1)
    desde = cal.sumar_habiles(inicio, -pi)
    hasta = cal.sumar_habiles(fin, -(plazo + venta_min_dias))
    tres = meses_cerrados(fecha_datos, 3)
    numerador = sum(serie.get(m, 0.0) for m in tres)
    denominador = sum(serie.get((a - 1, m), 0.0) for a, m in tres)
    factor = 1.0 if denominador == 0 else min(max(numerador / denominador, factor_min), factor_max)
    # DD_temp: días hábiles del intervalo [D + 1; D + PI] en cada mes × D(mes, año anterior) × F / H(mes, año anterior)
    total = 0.0
    d = cal.siguiente_habil(date.fromordinal(fecha_datos.toordinal() + 1))
    contados = 0
    por_mes: dict[tuple[int, int], int] = {}
    while contados < pi:
        por_mes[(d.year, d.month)] = por_mes.get((d.year, d.month), 0) + 1
        contados += 1
        d = cal.siguiente_habil(date.fromordinal(d.toordinal() + 1))
    for (a, m), n in por_mes.items():
        h_prev = cal.dias_habiles_mes(a - 1, m)
        if h_prev:
            total += n * serie.get((a - 1, m), 0.0) * factor / h_prev
    return Temporada(desde <= fecha_datos <= hasta, inicio, fin, hasta, factor, total / pi if pi else 0.0)


@dataclass(frozen=True)
class Histeresis:
    aplicada: str
    candidata: str
    meses_repetida: int

    @property
    def en_observacion(self) -> bool:
        return self.candidata != self.aplicada


def aplicar_histeresis(
    aplicada: str | None, candidata: str, candidata_anterior: str | None, meses_repetida: int, histeresis_meses: int = 2
) -> Histeresis:
    """RF-MOT-046: un cambio de clase rige solo si se repite `histeresis_meses` meses seguidos.

    TODO(definitiva): la tabla `clasificacion` guarda la aplicada, la candidata y `meses_repetida` por mes; el prototipo
    clasifica en cada corrida sin memoria, así que la API llama esto con la aplicada igual a la candidata.
    """
    if aplicada is None or candidata == aplicada:
        return Histeresis(candidata, candidata, 0)
    repetida = meses_repetida + 1 if candidata == candidata_anterior else 1
    if repetida >= histeresis_meses:
        return Histeresis(candidata, candidata, 0)
    return Histeresis(aplicada, candidata, repetida)


def serie_mensual(demanda: Demanda) -> dict[tuple[int, int], float]:
    return {(m.anio, m.mes): m.d for m in demanda.meses}


def mes_previo(anio: int, mes: int) -> tuple[int, int]:
    return mes_anterior(anio, mes)
