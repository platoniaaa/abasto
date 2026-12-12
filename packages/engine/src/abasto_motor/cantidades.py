"""Unidades de compra, redondeo por clase, monto mínimo y compra por escalón (03 §3.10 a §3.12; 04 RF-COM-003).

Datos de compra, en unidades base (RF-MOT-100):
    f = factor (nulo → 1, FACTOR_POR_DEFECTO);  m = múltiplo (nulo → f, MULTIPLO_POR_DEFECTO);  MOQ (nulo → m)
    si m no es múltiplo de f: m = f × techo(m / f) y MULTIPLO_AJUSTADO

Redondeo (RF-MOT-101), con u = 0 (crítico, F-A o cantidad de una persona), 0,25 (F-B) o 0,5 (lento o F-C/F-D):
    Q ≤ 0 → 0;  0 < Q < MOQ → techo_a_multiplo(MOQ, m) si IP ≤ s_ref, si no 0 con ESPERAR_MOQ
    Q ≥ MOQ, u = 0 → techo_a_multiplo(Q, m);  u > 0 → n = piso(Q / m), sube si el resto ≥ u × m;
                      si IP + q < s_ref o q < MOQ → techo_a_multiplo(máx(Q; MOQ), m)
    q_compra = q / f

Monto mínimo (RF-MOT-105): completa con candidatos A o B regulares por cobertura, con tope DD × (L + 2R) − IP − q,
solo si adelantar cuesta menos que el flete. Si no se alcanza, ESPERAR_MONTO_MINIMO solo si toda obligada cumple
IP ≥ DD × (E + R + L), sin contar su q. Ciclo mínimo (RF-MOT-106): R_mín = H_año × M / C_anual.

Compra por escalón de la central (RF-MOT-113): IP_esc = la red entera; S*_esc = nivel(PI_esc) con DD_red y σ_red.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Final

from abasto_motor.servicio import nivel

_TOL: Final = Fraction(1, 10**9)

ESPERAR_MOQ: Final = "ESPERAR_MOQ"
RELLENO_MONTO_MINIMO: Final = "RELLENO_MONTO_MINIMO"
ESPERAR_MONTO_MINIMO: Final = "ESPERAR_MONTO_MINIMO"
MONTO_MINIMO_NO_ALCANZADO: Final = "MONTO_MINIMO_NO_ALCANZADO"


def _f(x: float) -> Fraction:
    return Fraction(str(round(x, 9)))


def _entero_cercano(r: Fraction) -> Fraction | None:
    e = round(r)
    return Fraction(e) if abs(r - e) <= _TOL * max(Fraction(1), abs(r)) else None


def techo_a_multiplo(x: float, m: float) -> float:
    """N1 con tolerancia y aritmética exacta."""
    r = _f(x) / _f(m)
    e = _entero_cercano(r)
    return float((e if e is not None else math.ceil(r)) * _f(m))


def piso_a_multiplo(x: float, m: float) -> float:
    r = _f(x) / _f(m)
    e = _entero_cercano(r)
    return float((e if e is not None else math.floor(r)) * _f(m))


@dataclass(frozen=True)
class DatosCompra:
    factor: float
    multiplo: float
    moq: float
    unidad_compra: str | None
    banderas: tuple[str, ...] = ()


def datos_de_compra(
    factor: float | None, multiplo: float | None, moq: float | None, unidad_compra: str | None = None
) -> DatosCompra:
    banderas: list[str] = []
    if factor is None or factor <= 0:
        factor = 1.0
        banderas.append("FACTOR_POR_DEFECTO")
    if multiplo is None or multiplo <= 0:
        multiplo = factor
        banderas.append("MULTIPLO_POR_DEFECTO")
    elif _entero_cercano(_f(multiplo) / _f(factor)) is None:
        multiplo = factor * math.ceil(multiplo / factor)
        banderas.append("MULTIPLO_AJUSTADO")
    if moq is None:
        moq = multiplo
        banderas.append("MINIMO_POR_DEFECTO")
    return DatosCompra(float(factor), float(multiplo), float(moq), unidad_compra, tuple(banderas))


@dataclass(frozen=True)
class Redondeo:
    q: float
    aplicado: str
    """`arriba`, `abajo`, `moq` o `sin_cambio`."""
    motivo: str | None = None


def umbral(
    *, critico: bool, clase_frecuencia: str, lento: bool, fijado_por_persona: bool = False, umbral_b: float = 0.25
) -> float:
    if critico or fijado_por_persona or clase_frecuencia == "F-A":
        return 0.0
    if lento or clase_frecuencia in ("F-C", "F-D"):
        return 0.5
    return umbral_b


def redondear(q_bruta: float, moq: float, m: float, u: float, ip: float, s_ref: float) -> Redondeo:
    if q_bruta <= 0:
        return Redondeo(0.0, "sin_cambio")
    if q_bruta < moq - 1e-9:
        if ip <= s_ref + 1e-9:
            return Redondeo(techo_a_multiplo(moq, m), "moq")
        return Redondeo(0.0, "sin_cambio", ESPERAR_MOQ)
    if u == 0:
        q = techo_a_multiplo(q_bruta, m)
    else:
        n = piso_a_multiplo(q_bruta, m) / m
        resto = _f(q_bruta) - _f(n * m)
        q = (n + 1) * m if resto >= _f(u) * _f(m) else n * m
        if ip + q < s_ref - 1e-9 or q < moq - 1e-9:
            q = techo_a_multiplo(max(q_bruta, moq), m)
    if abs(q - q_bruta) < 1e-9:
        return Redondeo(q, "sin_cambio")
    return Redondeo(q, "arriba" if q > q_bruta else "abajo")


def redondear_fraccionable(q_bruta: float) -> float:
    """RF-MOT-102: sin múltiplo, hacia arriba a 0,01 de la unidad base."""
    return 0.0 if q_bruta <= 0 else techo_a_multiplo(q_bruta, 0.01)


@dataclass
class LineaProveedor:
    """Una fila de un proveedor × sucursal para el Paso 13."""

    clave: str
    codigo: str
    q: float
    costo: float
    """Costo de compra por unidad base."""
    ip: float
    s: float
    dd: float
    plazo: float
    revision: float
    espera: float
    multiplo: float
    moq: float
    es_candidato: bool
    """A o B, regular, IP < S, fuera de los Pasos 1 a 6, no estacional fuera de ventana, sin MOQ_EXCESIVO."""
    n_vida: int | None = None
    """Días hábiles de la mitad de la vida útil, si tiene."""
    tope: float | None = None
    """El tope de seguridad de la línea (`tope_unidades` de T1): el relleno no lleva la línea sobre él."""
    relleno: float = field(default=0.0)


@dataclass(frozen=True)
class MontoMinimo:
    resultado: str | None
    """RELLENO_MONTO_MINIMO, ESPERAR_MONTO_MINIMO, MONTO_MINIMO_NO_ALCANZADO o nulo (sin mínimo o ya se alcanza)."""
    valor: float
    """V: lo que ya se pide."""
    minimo: float
    faltante: float
    """G después del relleno."""
    costo_relleno: float
    flete: float | None
    rellenos: tuple[tuple[str, float], ...]
    conviene_flete: bool = False


def relleno_monto_minimo(
    lineas: Sequence[LineaProveedor],
    minimo: float,
    flete: float | None,
    *,
    h: float = 0.25,
    h_anio: float = 264,
    tope_cobertura: float = 2,
) -> MontoMinimo:
    """RF-MOT-105. Modifica `relleno` de los candidatos solo si se propone el relleno."""
    flete_efectivo = math.inf if flete is None else flete
    obligadas = [x for x in lineas if x.q > 0]
    v = sum(x.q * x.costo for x in obligadas)
    if minimo <= 0 or not obligadas or v >= minimo:
        return MontoMinimo(None, v, minimo, 0.0, 0.0, flete, ())
    g = minimo - v
    candidatos = sorted(
        (x for x in lineas if x.es_candidato and x.dd > 0 and x.ip < x.s and x.costo > 0),
        key=lambda x: (x.ip / x.dd, x.codigo),
    )
    propuestos: list[tuple[LineaProveedor, float]] = []
    for x in candidatos:
        if g <= 0:
            break
        delta_max = piso_a_multiplo(x.dd * (x.plazo + tope_cobertura * x.revision) - x.ip - x.q, x.multiplo)
        if x.n_vida is not None:
            delta_max = min(delta_max, piso_a_multiplo(x.dd * x.n_vida - x.ip - x.q, x.multiplo))
        if x.tope is not None:
            delta_max = min(delta_max, piso_a_multiplo(x.tope - x.q, x.multiplo))
        delta = min(delta_max, techo_a_multiplo(g / x.costo, x.multiplo))
        if x.q == 0 and delta > 0:
            subido = techo_a_multiplo(max(delta, x.moq), x.multiplo)
            delta = subido if subido <= delta_max else 0.0
        if delta > 0:
            propuestos.append((x, delta))
            g -= delta * x.costo
    costo = sum(x.costo * d * (h / h_anio) * max(x.revision, d / x.dd) for x, d in propuestos)
    if g <= 1e-9:
        if costo < flete_efectivo:
            for x, d in propuestos:
                x.relleno = d
            rellenos = tuple((x.clave, d) for x, d in propuestos)
            return MontoMinimo(RELLENO_MONTO_MINIMO, v, minimo, 0.0, costo, flete, rellenos)
        return MontoMinimo(None, v, minimo, 0.0, costo, flete, (), conviene_flete=True)
    # Esperar es no pedir q: lo que ya hay (IP) debe durar hasta que llegue el pedido siguiente (o2 + L).
    cubiertas = all(x.ip >= x.dd * (x.espera + x.revision + x.plazo) - 1e-9 for x in obligadas)
    resultado = ESPERAR_MONTO_MINIMO if cubiertas else MONTO_MINIMO_NO_ALCANZADO
    return MontoMinimo(resultado, v, minimo, minimo - v, 0.0, flete, ())


def ciclo_minimo(c_anual: float, minimo: float, h_anio: float) -> float | None:
    """RF-MOT-106: R_mín = H_año × M / C_anual [días hábiles]."""
    if c_anual <= 0 or minimo <= 0:
        return None
    return h_anio * minimo / c_anual


@dataclass(frozen=True)
class SucursalRed:
    dd: float
    sigma: float
    posicion: float
    """máx(0, F) − C + T, con lo que viene desde la central."""
    plazo_traslado: float
    ciclo_traslado: float


@dataclass(frozen=True)
class Escalon:
    dd_red: float
    sigma_red: float
    pi: float
    ip: float
    nivel: float
    stock_seguridad: float
    distribucion: str
    q_bruta: float
    s: float | None
    S: float


def compra_por_escalon(
    sucursales: Sequence[SucursalRed],
    *,
    dd_central: float,
    sigma_central: float,
    posicion_central: float,
    plazo_proveedor: float,
    revision: float,
    espera: float,
    h_medio: float,
    csl: float,
    variante: str = "rs",
    lote: float = 0.0,
) -> Escalon:
    """RF-MOT-113. En `rss`, s = S*_esc y S = s + Q_lote."""
    dd_red = sum(s.dd for s in sucursales) + dd_central
    sigma_red = math.sqrt(sum(s.sigma**2 for s in sucursales) + sigma_central**2)
    peso = sum(s.dd for s in sucursales)
    if sucursales and peso > 0:
        lt = sum(s.plazo_traslado * s.dd for s in sucursales) / peso
        rt = sum(s.ciclo_traslado * s.dd for s in sucursales) / peso
    elif sucursales:
        lt = sum(s.plazo_traslado for s in sucursales) / len(sucursales)
        rt = sum(s.ciclo_traslado for s in sucursales) / len(sucursales)
    else:
        lt = rt = 0.0
    pi = espera + revision + plazo_proveedor + lt + rt
    ip = posicion_central + sum(s.posicion for s in sucursales)
    n = nivel(dd_red, sigma_red, pi, h_medio, csl)
    if variante == "rss":
        s_alto = n.nivel + lote
        q = s_alto - ip if ip <= n.nivel + 1e-9 else 0.0
        return Escalon(dd_red, sigma_red, pi, ip, n.nivel, n.stock_seguridad, n.distribucion, q, n.nivel, s_alto)
    return Escalon(dd_red, sigma_red, pi, ip, n.nivel, n.stock_seguridad, n.distribucion, max(0.0, n.nivel - ip), None, n.nivel)
