"""Lo que la empresa habría ahorrado con Abasto (confianza T6), en cuatro partes que nunca se suman en un solo número.

1. Horas al mes en revisar y pedir: `(productos × min por producto + pedidos × min por pedido) / 60`. No se pasan a pesos.
2. Días sin stock evitados: `max(0, días sin stock reales − con Abasto)` de la prueba con el pasado (T5).
3. Plata parada liberada: `max(0, inmovilizado promedio real − con Abasto)` de la misma prueba.
4. Lo que se podría ahorrar al año pidiendo cada cuánto conviene: `Σ ahorro anual` de la frecuencia óptima (T3). Es a futuro.

Si la prueba con el pasado dice que Abasto lo habría hecho peor en algo, esa parte queda en 0 y `sin_ganancia` lo avisa: no se
esconde. Una parte sin dato queda en `None` y `partes_sin_dato` dice qué dato falta, para que la pantalla lo pida.
Funciones puras (RNF-MOT-005): no leen la base ni cambian nada.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final

from abasto_motor.arbol import Configuracion
from abasto_motor.explicacion import fecha, n, pesos
from abasto_motor.frecuencia import Frecuencia
from abasto_motor.simulacion import ResultadoSimulacion

PARTE_HORAS: Final = "horas"
PARTE_QUIEBRES: Final = "quiebres"
PARTE_INMOVILIZADO: Final = "inmovilizado"
PARTE_COSTO: Final = "costo_pedidos"

FALTA_HISTORIA: Final = "historia"
"""La prueba con el pasado no tiene historia suficiente (o no se ha corrido)."""
FALTA_FOTOS: Final = "fotos_stock"
"""Hay historia, pero no fotos de stock con que comparar lo que pasó de verdad."""
FALTA_COSTO_PEDIR: Final = "costo_pedir"
"""Ningún proveedor tiene costo de pedir."""
FALTA_FRECUENCIA_ACTUAL: Final = "frecuencia_actual"
"""Hay costo de pedir, pero no se sabe cada cuánto se le pide hoy a ningún proveedor."""

FORMULA_HORAS: Final = "(productos × min por producto + pedidos × min por pedido) / 60"
FORMULA_QUIEBRES: Final = "días sin stock reales − días sin stock con Abasto"
FORMULA_INMOVILIZADO: Final = "plata parada promedio real − plata parada promedio con Abasto"
FORMULA_COSTO: Final = "Σ (costo anual de pedir como hoy − costo anual pidiendo cada cuánto conviene)"
SIN_GANANCIA: Final = "en esto no habrías ganado"


@dataclass(frozen=True)
class EntradaAhorro:
    simulacion: ResultadoSimulacion | None
    """La prueba con el pasado (T5); `None` si no se ha corrido."""
    frecuencias: Sequence[Frecuencia]
    """La frecuencia óptima de cada proveedor (T3)."""
    productos_revisados_al_mes: int
    """Productos con sugerencia en el mes."""
    pedidos_al_mes: int
    """OC armadas en el mes."""
    minutos_por_producto_manual: float
    minutos_por_pedido_manual: float


@dataclass(frozen=True)
class Ahorro:
    horas_mes: float
    quiebres_evitados_dias: int | None
    inmovilizado_liberado_clp: float | None
    costo_pedidos_ahorro_anual_clp: float | None
    partes_sin_dato: list[str]
    """Los datos que faltan (`FALTA_*`), sin repetir: la pantalla los pide."""
    detalle: list[dict[str, Any]]
    """Por parte: valor, fórmula simbólica y con números, de dónde sale, qué falta y si Abasto no habría ganado."""


def entrada_ahorro(
    simulacion: ResultadoSimulacion | None,
    frecuencias: Sequence[Frecuencia],
    productos_revisados_al_mes: int,
    pedidos_al_mes: int,
    cfg: Configuracion,
) -> EntradaAhorro:
    """La entrada con los minutos de la configuración del motor."""
    return EntradaAhorro(
        simulacion,
        frecuencias,
        productos_revisados_al_mes,
        pedidos_al_mes,
        cfg.ahorro_minutos_por_producto,
        cfg.ahorro_minutos_por_pedido,
    )


def _parte(parte: str, valor: float | None, formula: str, con_numeros: str, origen: str, **extra: Any) -> dict[str, Any]:
    return {
        "parte": parte,
        "valor": valor,
        "formula": formula,
        "formula_con_numeros": con_numeros,
        "origen": origen,
        "falta": extra.pop("falta", None),
        "sin_ganancia": extra.pop("sin_ganancia", False),
        **extra,
    }


def _horas(e: EntradaAhorro) -> tuple[float, dict[str, Any]]:
    productos, pedidos = max(0, e.productos_revisados_al_mes), max(0, e.pedidos_al_mes)
    horas = (productos * e.minutos_por_producto_manual + pedidos * e.minutos_por_pedido_manual) / 60
    texto = (
        f"({n(productos, 0)} × {n(e.minutos_por_producto_manual, 1)} + {n(pedidos, 0)} × "
        f"{n(e.minutos_por_pedido_manual, 1)}) / 60 = {n(horas, 1)} horas al mes"
    )
    origen = (
        f"{n(productos, 0)} productos con sugerencia y {n(pedidos, 0)} órdenes armadas en los últimos 30 días; "
        f"calculo {n(e.minutos_por_producto_manual, 1)} min por producto y {n(e.minutos_por_pedido_manual, 1)} min por pedido"
    )
    return horas, _parte(
        PARTE_HORAS,
        horas,
        FORMULA_HORAS,
        texto,
        origen,
        productos=productos,
        pedidos=pedidos,
        minutos_por_producto=e.minutos_por_producto_manual,
        minutos_por_pedido=e.minutos_por_pedido_manual,
    )


def _falta_simulacion(s: ResultadoSimulacion | None, comparables: int) -> str | None:
    if s is None or not s.suficiente:
        return FALTA_HISTORIA
    return FALTA_FOTOS if comparables <= 0 else None


def _origen_simulacion(s: ResultadoSimulacion, comparables: int) -> str:
    cuantos = "1 producto" if comparables == 1 else f"{n(comparables, 0)} productos"
    return f"Prueba con el pasado del {fecha(s.desde)} al {fecha(s.hasta)}, con {cuantos} que se pueden comparar"


def _quiebres(s: ResultadoSimulacion | None) -> tuple[int | None, dict[str, Any]]:
    falta = _falta_simulacion(s, 0 if s is None else s.n_comparables_quiebre)
    if falta is not None or s is None:
        return None, _parte(PARTE_QUIEBRES, None, FORMULA_QUIEBRES, "", "Prueba con el pasado", falta=falta)
    dif = s.dias_quiebre_real - s.dias_quiebre_abasto
    texto = f"{n(s.dias_quiebre_real, 0)} − {n(s.dias_quiebre_abasto, 0)} = {'−' if dif < 0 else ''}{n(abs(dif), 0)} días"
    if dif < 0:
        texto += f": {SIN_GANANCIA}"
    valor = max(0, dif)
    return valor, _parte(
        PARTE_QUIEBRES, valor, FORMULA_QUIEBRES, texto, _origen_simulacion(s, s.n_comparables_quiebre), sin_ganancia=dif < 0
    )


def _inmovilizado(s: ResultadoSimulacion | None) -> tuple[float | None, dict[str, Any]]:
    falta = _falta_simulacion(s, 0 if s is None else s.n_comparables_inmovilizado)
    if falta is not None or s is None:
        return None, _parte(PARTE_INMOVILIZADO, None, FORMULA_INMOVILIZADO, "", "Prueba con el pasado", falta=falta)
    # En pesos enteros, como los muestra la prueba con el pasado: la resta cuadra con lo que la persona ve allá.
    dif = float(round(s.inmovilizado_real_clp) - round(s.inmovilizado_abasto_clp))
    texto = f"{pesos(s.inmovilizado_real_clp)} − {pesos(s.inmovilizado_abasto_clp)} = {'−' if dif < 0 else ''}{pesos(abs(dif))}"
    if dif < 0:
        texto += f": {SIN_GANANCIA}"
    valor = max(0.0, dif)
    return valor, _parte(
        PARTE_INMOVILIZADO,
        valor,
        FORMULA_INMOVILIZADO,
        texto,
        _origen_simulacion(s, s.n_comparables_inmovilizado),
        sin_ganancia=dif < 0,
    )


def _costo(frecuencias: Sequence[Frecuencia]) -> tuple[float | None, dict[str, Any]]:
    con_ahorro = [f for f in frecuencias if f.ahorro_anual_clp is not None]
    sin_costo = sum(1 for f in frecuencias if f.costo_pedir_clp is None)
    if not con_ahorro:
        falta = FALTA_FRECUENCIA_ACTUAL if any(f.costo_pedir_clp is not None for f in frecuencias) else FALTA_COSTO_PEDIR
        return None, _parte(
            PARTE_COSTO, None, FORMULA_COSTO, "", "Frecuencia óptima de tus proveedores", falta=falta, n_sin_costo=sin_costo
        )
    total = sum(max(0.0, f.ahorro_anual_clp or 0.0) for f in con_ahorro)
    sumandos = " + ".join(pesos(max(0.0, f.ahorro_anual_clp or 0.0)) for f in con_ahorro)
    texto = f"{sumandos} = {pesos(total)} al año" if len(con_ahorro) > 1 else f"{pesos(total)} al año"
    cuantos = "1 proveedor" if len(con_ahorro) == 1 else f"{n(len(con_ahorro), 0)} proveedores"
    origen = f"Cada cuánto conviene pedir, con el costo de pedir que pusiste, de {cuantos}"
    return total, _parte(
        PARTE_COSTO,
        total,
        FORMULA_COSTO,
        texto,
        origen,
        provisional=any(f.provisional for f in con_ahorro),
        n_proveedores=len(con_ahorro),
        n_sin_costo=sin_costo,
    )


def calcular_ahorro(e: EntradaAhorro) -> Ahorro:
    """Las cuatro partes del ahorro, cada una con su fórmula y su origen. Ninguna es negativa."""
    horas, d_horas = _horas(e)
    quiebres, d_quiebres = _quiebres(e.simulacion)
    inmovilizado, d_inm = _inmovilizado(e.simulacion)
    costo, d_costo = _costo(e.frecuencias)
    detalle = [d_horas, d_quiebres, d_inm, d_costo]
    faltas = list(dict.fromkeys(d["falta"] for d in detalle if d["falta"] is not None))
    return Ahorro(horas, quiebres, inmovilizado, costo, faltas, detalle)
