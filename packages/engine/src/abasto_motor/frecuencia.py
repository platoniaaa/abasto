"""Cada cuánto conviene pedirle a un proveedor, con el costo de pedir que pone la persona (confianza T3).

EOQ en tiempo: con `K` el costo de cada pedido (flete o ir a buscarlo), `h` el costo de mantener anual (fracción) y `V` lo que se
le compra al año, la revisión que minimiza `C(R) = K·H/R + h·V·R/(2H)` es `R* = √(2·K / (h·V))` años, `R* × H` días hábiles.
Funciones puras (RNF-MOT-005): no leen la base ni cambian nada. El motor **sugiere** la frecuencia; la persona la acepta en la
ficha del proveedor (`cada_dias_habiles`).

Consolidar pedidos **entre** proveedores distintos queda fuera (necesita direcciones y rutas): aquí "consolidar" es juntar los
pedidos de un mismo proveedor en la frecuencia óptima.
"""

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Final

from abasto_motor.arbol import Configuracion
from abasto_motor.calendario import Calendario
from abasto_motor.cantidades import ciclo_minimo
from abasto_motor.explicacion import n, pesos
from abasto_motor.motor import Entrada

ESTADO_OK: Final = "ok"
ESTADO_FALTA_COSTO: Final = "falta_costo_pedir"
ESTADO_SIN_COMPRAS: Final = "sin_compras"
ESTADO_SIN_ACTUAL: Final = "sin_actual"
"""Hay óptimo, pero no se sabe cada cuánto se pide hoy: sin ahorro que mostrar."""

FORMULA: Final = "R* = √(2·K / (h·V)) × H;  C(R) = K·H/R + h·V·R/(2·H)"
DIAS_HABILES_SEMANA: Final = 5
ENVIOS_OC_DIAS: Final = 182
"""Ventana de las OC enviadas con que se mide cada cuánto se pide hoy (6 meses)."""
BANDAS_DEBILES: Final = frozenset({"sin_datos", "rojo"})
"""Historia de ventas de T1 que no alcanza para un valor anual firme: menos de 1 mes, o en rojo."""


@dataclass(frozen=True)
class EntradaFrecuencia:
    proveedor_id: str
    sucursal_id: str
    costo_pedir_clp: float | None
    """`costo_flete_clp` del proveedor: lo pone la persona; Abasto no puede calcularlo."""
    valor_anual_clp: float
    """Σ dd_anual × costo de sus productos con compra."""
    costo_mantener_anual: float
    dias_habiles_anio: float
    revision_actual_dias_habiles: float | None
    ciclo_minimo_dias_habiles: float | None
    dias_pedido: tuple[int, ...]
    vida_util_min_dias_habiles: float | None = None
    """La menor vida útil (en días hábiles) de sus productos perecibles: R no pasa de la mitad."""
    provisional: bool = False
    """El valor anual sale sobre todo de productos con poca historia de ventas (banda `sin_datos` o `rojo` de T1)."""


@dataclass(frozen=True)
class Frecuencia:
    proveedor_id: str
    sucursal_id: str
    estado: str
    revision_optima_dias_habiles: float | None
    pedidos_al_anio_optimo: float | None
    costo_anual_actual_clp: float | None
    costo_anual_optimo_clp: float | None
    ahorro_anual_clp: float | None
    formula: str
    formula_con_numeros: str
    revision_libro_dias_habiles: float | None = None
    """R* antes de los ajustes (ciclo mínimo, rango, vida útil y ritmo de los días de pedido)."""
    revision_actual_dias_habiles: float | None = None
    valor_anual_clp: float = 0.0
    costo_pedir_clp: float | None = None
    ciclo_minimo_dias_habiles: float | None = None
    vida_util_limita: bool = False
    """Con el ritmo de los días de pedido no se alcanza a pedir dentro de la mitad de la vida útil de sus perecibles: la
    frecuencia que da es la más seguida que se puede, y la pantalla lo avisa."""
    provisional: bool = False
    """El valor anual (y con él el óptimo y el ahorro) sale sobre todo de productos con poca historia: es provisional."""


def costo_anual(k: float, h: float, v: float, dias_anio: float, revision: float) -> float:
    """C(R) = K·H/R + h·V·R/(2H): lo que cuestan los pedidos más lo que cuesta tener el stock del ciclo, al año."""
    return k * dias_anio / revision + h * v * revision / (2 * dias_anio)


def _paso(dias_pedido: Sequence[int]) -> float:
    """El ritmo de los días de pedido: con lunes y jueves, múltiplos de 2,5 días hábiles; sin días, cualquier día."""
    return DIAS_HABILES_SEMANA / len(dias_pedido) if dias_pedido else 1.0


def _ajustar(libro: float, e: EntradaFrecuencia, cfg: Configuracion) -> float:
    inferior = e.ciclo_minimo_dias_habiles or 0.0
    superior = cfg.frecuencia_max_dias_habiles
    if e.vida_util_min_dias_habiles:
        superior = min(superior, e.vida_util_min_dias_habiles / 2)
    superior = max(superior, cfg.frecuencia_min_dias_habiles)
    r = min(max(libro, inferior, cfg.frecuencia_min_dias_habiles), superior)
    paso = _paso(e.dias_pedido)
    redondeado = round(r / paso) * paso
    if redondeado > superior + 1e-9:
        redondeado = math.floor(superior / paso + 1e-9) * paso
    elif redondeado < inferior - 1e-9 and math.ceil(r / paso - 1e-9) * paso <= superior + 1e-9:
        redondeado = math.ceil(r / paso - 1e-9) * paso
    # No se puede pedir más seguido que el ritmo del proveedor (si solo toma pedidos los lunes, una vez por semana).
    return max(redondeado, paso)


def _vacia(e: EntradaFrecuencia, estado: str) -> Frecuencia:
    return Frecuencia(
        e.proveedor_id, e.sucursal_id, estado, None, None, None, None, None, FORMULA, "",
        revision_actual_dias_habiles=e.revision_actual_dias_habiles, valor_anual_clp=e.valor_anual_clp,
        costo_pedir_clp=e.costo_pedir_clp, ciclo_minimo_dias_habiles=e.ciclo_minimo_dias_habiles, provisional=e.provisional,
    )  # fmt: skip


def frecuencia_optima(e: EntradaFrecuencia, cfg: Configuracion) -> Frecuencia:
    """La revisión óptima del proveedor × sucursal, su costo anual, el de hoy y el ahorro (nunca negativo)."""
    if e.valor_anual_clp <= 0 or e.dias_habiles_anio <= 0:
        return _vacia(e, ESTADO_SIN_COMPRAS)
    if e.costo_pedir_clp is None:
        return _vacia(e, ESTADO_FALTA_COSTO)
    k, h, v, dias = e.costo_pedir_clp, e.costo_mantener_anual, e.valor_anual_clp, e.dias_habiles_anio
    libro = math.sqrt(2 * k / (h * v)) * dias
    optima = _ajustar(libro, e, cfg)
    # El piso del ritmo (solo los lunes = cada 5) puede pasar la mitad de la vida útil: se avisa en vez de esconderlo.
    vida_util_limita = bool(e.vida_util_min_dias_habiles) and optima > (e.vida_util_min_dias_habiles or 0.0) / 2 + 1e-9
    costo_optimo = costo_anual(k, h, v, dias, optima)
    actual = e.revision_actual_dias_habiles if e.revision_actual_dias_habiles and e.revision_actual_dias_habiles > 0 else None
    costo_actual = None if actual is None else costo_anual(k, h, v, dias, actual)
    ahorro = None if costo_actual is None else max(0.0, costo_actual - costo_optimo)
    texto = (
        f"R* = √(2·{pesos(k)} / ({n(h)}·{pesos(v)})) × {n(dias, 0)} = {n(libro, 1)} días hábiles; "
        f"ajustado: cada {n(optima, 1)} días hábiles ({n(dias / optima, 1)} pedidos al año). "
        f"C({n(optima, 1)}) = {pesos(k)}·{n(dias, 0)}/{n(optima, 1)} + {n(h)}·{pesos(v)}·{n(optima, 1)}/(2·{n(dias, 0)}) "
        f"= {pesos(costo_optimo)} al año"
    )
    if costo_actual is not None and actual is not None:
        texto += f"; hoy, cada {n(actual, 1)} días hábiles: {pesos(costo_actual)} al año"
    return Frecuencia(
        e.proveedor_id,
        e.sucursal_id,
        ESTADO_OK if actual is not None else ESTADO_SIN_ACTUAL,
        optima,
        dias / optima,
        costo_actual,
        costo_optimo,
        ahorro,
        FORMULA,
        texto,
        revision_libro_dias_habiles=libro,
        revision_actual_dias_habiles=actual,
        valor_anual_clp=v,
        costo_pedir_clp=k,
        ciclo_minimo_dias_habiles=e.ciclo_minimo_dias_habiles,
        vida_util_limita=vida_util_limita,
        provisional=e.provisional,
    )


def _revision_observada(cal: Calendario, envios: Sequence[Any]) -> float | None:
    """La mediana de días hábiles entre OC enviadas seguidas (al menos dos envíos en días distintos)."""
    fechas = sorted(set(envios))
    if len(fechas) < 2:
        return None
    return float(statistics.median(cal.dh(a, b) for a, b in zip(fechas, fechas[1:], strict=False)))


def _valor(f: Mapping[str, Any], dias: float) -> float:
    """dd × días hábiles del año × costo: lo que se le compra al año por ese producto."""
    return float(f.get("dd") or 0.0) * dias * float(f.get("costo_compra") or f.get("costo_unitario_clp") or 0.0)


def calcular_frecuencias(entrada: Entrada, filas: Sequence[Mapping[str, Any]]) -> list[Frecuencia]:
    """Una `Frecuencia` por proveedor × sucursal de las filas del motor, ordenadas por proveedor y sucursal.

    Se llama después de `calcular` (no cambia su firma). Usa de cada fila `dd`, el costo, `h_anio`, la revisión del motor, la
    vida útil y la banda de historia; del proveedor, el costo de pedir, `cada_dias_habiles`, los días de pedido, el monto
    mínimo y las OC enviadas.

    El valor anual suma solo los productos con historia firme (no `sin_datos` ni `rojo`). Si no hay ninguno, suma todos; si
    los de poca historia pesan más que los firmes, o no hay firmes, la frecuencia queda marcada `provisional`.
    """
    grupos: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
    for f in filas:
        if f.get("proveedor_id") and f["proveedor_id"] in entrada.proveedores:
            grupos.setdefault((str(f["proveedor_id"]), str(f["sucursal_id"])), []).append(f)
    salida = []
    d = entrada.fecha_datos
    cfg = entrada.configuracion
    for (prov_id, suc_id), grupo in sorted(grupos.items()):
        prov = entrada.proveedores[prov_id]
        cal = entrada.calendarios.get(suc_id, Calendario())
        dias = float(grupo[0].get("h_anio") or cal.h_anio(d))
        firme = sum(_valor(f, dias) for f in grupo if f.get("banda_historia") not in BANDAS_DEBILES)
        debil = sum(_valor(f, dias) for f in grupo if f.get("banda_historia") in BANDAS_DEBILES)
        valor = firme if firme > 0 else debil
        provisional = debil > firme
        actual: float | None = float(prov.cada_dias_habiles) if prov.cada_dias_habiles else None
        if actual is None:
            desde = d - timedelta(days=ENVIOS_OC_DIAS)
            actual = _revision_observada(cal, [x for x in prov.envios_oc.get(suc_id, ()) if x > desde])
        if actual is None:
            con_dias = [f for f in grupo if not f.get("revision_por_defecto") and f.get("revision_dias_habiles")]
            actual = float(con_dias[0]["revision_dias_habiles"]) if con_dias else None
        vidas = [int(f["vida_util_dias_corridos"]) for f in grupo if f.get("vida_util_dias_corridos")]
        vida = float(cal.dh(d, d + timedelta(days=min(vidas)))) if vidas else None
        e = EntradaFrecuencia(
            proveedor_id=prov_id,
            sucursal_id=suc_id,
            costo_pedir_clp=prov.costo_flete_clp,
            valor_anual_clp=valor,
            costo_mantener_anual=cfg.costo_mantener_anual,
            dias_habiles_anio=dias,
            revision_actual_dias_habiles=actual,
            ciclo_minimo_dias_habiles=ciclo_minimo(valor, prov.monto_minimo_clp, dias),
            dias_pedido=tuple(sorted(prov.dias_pedido or ())),
            vida_util_min_dias_habiles=vida,
            provisional=provisional,
        )
        salida.append(frecuencia_optima(e, cfg))
    return salida
