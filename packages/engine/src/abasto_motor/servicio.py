"""Nivel de servicio por segmento y stock de seguridad (03 §3.7, RF-MOT-060 a RF-MOT-065; OB15 de RF-MOT-143).

    CSL     = política > crítico (0,98) > central con red A o B (0,97) > tabla[frecuencia][valor]
    k       = Φ⁻¹(CSL) a 3 decimales (redondeo comercial)
    λ       = DD × PI
    Normal  (λ ≥ 10 o fraccionable): σ_PI = σ_m × √(PI / H̄);  SS = k × σ_PI;  nivel = DD × PI + SS
    Poisson (λ < 10):  nivel = menor entero x con P(X ≤ x) ≥ CSL;  SS = nivel − λ
    quiebres al año = (1 − CSL_logrado) × ciclos;  ciclos = H_año / R (rs) o DD × H_año / Q_lote (rss y mín-máx)
    fill rate = 1 − σ_PI × G(k) / (DD × R) (rs normal), con G(k) = φ(k) − k × (1 − Φ(k))

OB15 (RF-MOT-143): CSL_N = 1 − N × R / H_año; cada celda del grupo se mueve en Δ = CSL_N − referencia, acotada a [0,80; 0,99].
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from statistics import NormalDist
from typing import Final

_N: Final = NormalDist()
FRECUENCIAS: Final = ("F-A", "F-B", "F-C", "F-D")
VALORES: Final = ("V-A", "V-B", "V-C")
CSL_CRITICO: Final = 0.98
CSL_CENTRAL: Final = 0.97

TABLA_CSL: Final[Mapping[tuple[str, str], float]] = {
    ("F-A", "V-A"): 0.95, ("F-A", "V-B"): 0.97, ("F-A", "V-C"): 0.98,
    ("F-B", "V-A"): 0.90, ("F-B", "V-B"): 0.95, ("F-B", "V-C"): 0.95,
    ("F-C", "V-A"): 0.85, ("F-C", "V-B"): 0.90, ("F-C", "V-C"): 0.90,
    ("F-D", "V-A"): 0.85, ("F-D", "V-B"): 0.90, ("F-D", "V-C"): 0.90,
}  # fmt: skip
"""00 §8.2: la fila «F-C y F-D» vale para las dos clases."""
GRUPO_IMPORTANTE: Final = frozenset({("F-A", "V-A"), ("F-A", "V-B"), ("F-B", "V-A"), ("F-B", "V-B")})


def _r(x: float, decimales: int) -> float:
    return float(Decimal(repr(x)).quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP))


def factor_seguridad(csl: float) -> float:
    """k = Φ⁻¹(CSL) a 3 decimales: 0,95 → 1,645 (RF-MOT-061)."""
    return _r(_N.inv_cdf(csl), 3)


@dataclass(frozen=True)
class Csl:
    valor: float
    origen: str
    """`politica`, `critico`, `central` o `tabla`."""


def csl_objetivo(
    frecuencia: str,
    valor: str | None,
    *,
    es_critico: bool = False,
    es_central: bool = False,
    frecuencia_red: str | None = None,
    politica: float | None = None,
    tabla: Mapping[tuple[str, str], float] = TABLA_CSL,
) -> Csl:
    if politica is not None:
        return Csl(politica, "politica")
    if es_critico:
        return Csl(CSL_CRITICO, "critico")
    if es_central and frecuencia_red in ("F-A", "F-B"):
        return Csl(CSL_CENTRAL, "central")
    return Csl(tabla[(frecuencia, valor or "V-C")], "tabla")


def tabla_desde_ob15(
    tabla: Mapping[tuple[str, str], float],
    importante: float | None = None,
    secundario: float | None = None,
    *,
    h_anio: float = 264,
    revision: int = 5,
    minimo: float = 0.80,
    maximo: float = 0.99,
) -> dict[tuple[str, str], float]:
    """RF-MOT-143 OB15: los quiebres al año aceptados por grupo mueven sus celdas en el mismo Δ."""
    if (importante is not None and importante < 0) or (secundario is not None and secundario < 0):
        raise ValueError("El número de quiebres no puede ser negativo")
    salida = dict(tabla)
    for n, referencia, grupo in (
        (importante, ("F-A", "V-A"), GRUPO_IMPORTANTE),
        (secundario, ("F-D", "V-C"), frozenset(tabla) - GRUPO_IMPORTANTE),
    ):
        if n is None:
            continue
        csl_n = _r(1 - n * revision / h_anio, 4)
        delta = csl_n - tabla[referencia]
        for celda in grupo:
            salida[celda] = _r(min(max(tabla[celda] + delta, minimo), maximo), 4)
    return salida


def tabla_desde_nivel(tabla: Mapping[tuple[str, str], float], nivel: float) -> dict[tuple[str, str], float]:
    """El prototipo guarda en OB15 un solo nivel de servicio (0,95 por defecto). Se toma como la celda F-A × V-A y toda la
    tabla se mueve en el mismo Δ, acotada a [0,80; 0,99]: con 0,95 la tabla queda igual (la de 00 §8.2).

    TODO(definitiva): OB15 pregunta quiebres al año por grupo y usa `tabla_desde_ob15`.
    """
    delta = nivel - tabla[("F-A", "V-A")]
    return {c: _r(min(max(v + delta, 0.80), 0.99), 4) for c, v in tabla.items()}


def quiebres_ob15(tabla: Mapping[tuple[str, str], float], h_anio: float = 264, revision: int = 5) -> tuple[float, float]:
    """Los números que muestra OB15: quiebres al año de un producto importante y de uno secundario."""
    return (
        (1 - tabla[("F-A", "V-A")]) * h_anio / revision,
        (1 - tabla[("F-D", "V-C")]) * h_anio / revision,
    )


def poisson_cdf(x: int, lam: float) -> float:
    p = math.exp(-lam)
    total = p
    for i in range(1, x + 1):
        p *= lam / i
        total += p
    return total


def nivel_poisson(lam: float, csl: float) -> int:
    """Menor entero x ≥ 0 con P(X ≤ x) ≥ CSL, por recurrencia (RF-MOT-063.CA3)."""
    if lam <= 0:
        return 0
    p = math.exp(-lam)
    total, x = p, 0
    while total < csl:
        x += 1
        p *= lam / x
        total += p
    return x


def perdida_normal(k: float) -> float:
    """G(k) = φ(k) − k × (1 − Φ(k))."""
    return _N.pdf(k) - k * (1 - _N.cdf(k))


def esperanza_exceso_poisson(lam: float, s: float) -> float:
    """E[(X − s)⁺] con X ~ Poisson(λ) = λ − s + Σ_{x ≤ s} (s − x) p(x)."""
    if lam <= 0:
        return 0.0
    p = math.exp(-lam)
    acumulado = 0.0
    for x in range(int(math.floor(s)) + 1):
        if x:
            p *= lam / x
        acumulado += (s - x) * p
    return lam - s + acumulado


@dataclass(frozen=True)
class Nivel:
    distribucion: str
    """`normal` o `poisson`."""
    lam: float
    nivel: float
    stock_seguridad: float
    sigma_intervalo: float | None
    csl_logrado: float
    k: float


def nivel(
    dd: float,
    sigma_mensual: float,
    pi: float,
    h_medio: float,
    csl: float,
    *,
    fraccionable: bool = False,
    poisson_lambda_max: float = 10,
) -> Nivel:
    """nivel(PI) con la normal o con Poisson (RF-MOT-062, RF-MOT-063)."""
    lam = dd * pi
    k = factor_seguridad(csl)
    if lam < poisson_lambda_max and not fraccionable:
        x = nivel_poisson(lam, csl)
        return Nivel("poisson", lam, float(x), x - lam, None, poisson_cdf(x, lam) if lam > 0 else 1.0, k)
    sigma_pi = sigma_mensual * math.sqrt(pi / h_medio) if h_medio > 0 else 0.0
    ss = k * sigma_pi
    return Nivel("normal", lam, lam + ss, ss, sigma_pi, csl, k)


def quiebres_y_fill_rate(
    n: Nivel,
    *,
    dd: float,
    revision: float,
    h_anio: float,
    variante: str,
    lote: float | None = None,
    pi_menos_r: float | None = None,
) -> tuple[float | None, float | None]:
    """RF-MOT-064. `variante`: `rs` (periódico), `rss` o `minmax`. Sin demanda, sin quiebres ni fill rate."""
    if dd <= 0:
        return None, None
    if variante == "rs":
        quiebres = (1 - n.csl_logrado) * h_anio / revision
        if n.distribucion == "normal":
            fill = 1 - (n.sigma_intervalo or 0.0) * perdida_normal(n.k) / (dd * revision)
        else:
            lam_corto = dd * (pi_menos_r if pi_menos_r is not None else 0.0)
            faltante = esperanza_exceso_poisson(n.lam, n.nivel) - esperanza_exceso_poisson(lam_corto, n.nivel)
            fill = 1 - faltante / (dd * revision)
    else:
        q = lote or 1.0
        quiebres = (1 - n.csl_logrado) * dd * h_anio / q
        if n.distribucion == "normal":
            fill = 1 - (n.sigma_intervalo or 0.0) * perdida_normal(n.k) / q
        else:
            sigma = math.sqrt(n.lam)
            k = (n.nivel - n.lam) / sigma if sigma else 0.0
            fill = 1 - sigma * perdida_normal(k) / q
    return quiebres, min(max(fill, 0.0), 1.0)


def csl_economico(
    precio: float | None, costo: float | None, dd: float, revision: float, h_anio: float, h: float = 0.25
) -> float | None:
    """RF-MOT-065: CSL* = b / (b + h × v × T), T = máx(R; 1 / DD) / H_año, acotado a [0,80; 0,99]."""
    if precio is None or costo is None or costo <= 0 or dd <= 0 or precio <= costo:
        return None
    b = precio - costo
    t = max(revision, 1 / dd) / h_anio
    return min(max(b / (b + h * costo * t), 0.80), 0.99)
