"""Plazo de entrega medido con las OC pasadas, en días hábiles (03 §3.6, RF-MOT-050 a RF-MOT-052).

    LT_oc    = Σ q_r × LT_r / Σ q_r                    (ponderado por unidades; LT_r = duración envío → recepción)
    válidas  = LT_oc ≥ 1;  M = mediana de las válidas
    atípicos (solo con 4 o más válidas): tope = M + k × máx(1,4826 × MAD; 0,5 × M; 1);  se excluyen las LT_oc > tope
    abiertas censuradas: OC sin recepciones con edad a > M entran como "al menos a" (sobre todas las válidas)
    L_medido = mediana(válidas no atípicas ∪ abiertas censuradas);  n = válidas no atípicas
    σ_L (n ≥ 2), P90 (PERCENTIL.INC), CV_L = σ_L / promedio

Jerarquía (RF-MOT-052): medido en la sucursal (n ≥ 3) → medido del proveedor (n ≥ 3) → declarado → defecto (10).
"""

import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

FUENTE_MEDIDO_SUCURSAL: Final = "medido_sucursal"
FUENTE_MEDIDO_PROVEEDOR: Final = "medido_proveedor"
FUENTE_DECLARADO: Final = "declarado"
FUENTE_DEFECTO: Final = "defecto"


@dataclass(frozen=True)
class PlazoMedido:
    mediana: float
    n: int
    sigma: float | None
    p90: float | None
    cv: float | None
    n_abiertas: int
    excluidas: int


def mediana(valores: Sequence[float]) -> float:
    """N2: con n par, el promedio de los dos centrales."""
    orden = sorted(valores)
    n = len(orden)
    if n == 0:
        raise ValueError("mediana de una lista vacía")
    mitad = n // 2
    return orden[mitad] if n % 2 else (orden[mitad - 1] + orden[mitad]) / 2


def percentil(valores: Sequence[float], p: float) -> float:
    """N2: interpolación lineal en la posición p × (n − 1), como PERCENTIL.INC."""
    orden = sorted(valores)
    pos = p * (len(orden) - 1)
    bajo = math.floor(pos)
    alto = min(bajo + 1, len(orden) - 1)
    return orden[bajo] + (pos - bajo) * (orden[alto] - orden[bajo])


def lt_oc(recepciones: Sequence[tuple[float, int]]) -> float | None:
    """LT de una OC ponderado por unidades; `recepciones` = (cantidad, LT_r). Solo recepciones válidas (q > 0, LT_r ≥ 1)."""
    validas = [(q, lt) for q, lt in recepciones if q > 0 and lt >= 1]
    total = sum(q for q, _ in validas)
    if total <= 0:
        return None
    return sum(q * lt for q, lt in validas) / total


def plazo_medido(observaciones: Sequence[float], edades_abiertas: Sequence[int] = (), k: float = 3.0) -> PlazoMedido | None:
    validas = [x for x in observaciones if x >= 1]
    if not validas:
        return None
    m = mediana(validas)
    conservadas = validas
    if len(validas) >= 4:
        mad = mediana([abs(x - m) for x in validas])
        tope = m + k * max(1.4826 * mad, 0.5 * m, 1.0)
        conservadas = [x for x in validas if x <= tope]
    censuradas = [a for a in edades_abiertas if a > m]
    tope_superior = max(conservadas) + 1 + max(censuradas, default=0)
    l_medido = mediana([*conservadas, *[tope_superior + a for a in censuradas]])
    n = len(conservadas)
    sigma = statistics.stdev(conservadas) if n >= 2 else None
    promedio = statistics.fmean(conservadas)
    return PlazoMedido(
        mediana=l_medido,
        n=n,
        sigma=sigma,
        p90=percentil(conservadas, 0.9),
        cv=None if sigma is None or promedio == 0 else sigma / promedio,
        n_abiertas=len(censuradas),
        excluidas=len(validas) - n,
    )


@dataclass(frozen=True)
class PlazoVigente:
    dias_habiles: float
    fuente: str
    n_recepciones: int


def plazo_vigente(
    sucursal: PlazoMedido | None,
    proveedor: PlazoMedido | None,
    declarado: float | None,
    *,
    min_recepciones: int = 3,
    defecto: float = 10,
) -> PlazoVigente:
    """El plazo más específico con al menos `min_recepciones` (RF-MOT-052)."""
    if sucursal is not None and sucursal.n >= min_recepciones:
        return PlazoVigente(sucursal.mediana, FUENTE_MEDIDO_SUCURSAL, sucursal.n)
    if proveedor is not None and proveedor.n >= min_recepciones:
        return PlazoVigente(proveedor.mediana, FUENTE_MEDIDO_PROVEEDOR, proveedor.n)
    if declarado is not None and declarado > 0:
        return PlazoVigente(declarado, FUENTE_DECLARADO, 0 if sucursal is None else sucursal.n)
    return PlazoVigente(defecto, FUENTE_DEFECTO, 0)
