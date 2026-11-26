"""Frecuencia óptima de pedido por proveedor con el costo de pedir (spec 2026-11-25, T3)."""

import math
from dataclasses import replace
from datetime import date, timedelta
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st

from abasto_motor.arbol import Configuracion
from abasto_motor.calendario import Calendario
from abasto_motor.frecuencia import (
    ESTADO_FALTA_COSTO,
    ESTADO_OK,
    ESTADO_SIN_ACTUAL,
    ESTADO_SIN_COMPRAS,
    EntradaFrecuencia,
    calcular_frecuencias,
    costo_anual,
    frecuencia_optima,
)
from abasto_motor.motor import Entrada, Proveedor

CFG = Configuracion()
LIBRO = EntradaFrecuencia(
    proveedor_id="v",
    sucursal_id="s",
    costo_pedir_clp=10_000.0,
    valor_anual_clp=12_000_000.0,
    costo_mantener_anual=0.25,
    dias_habiles_anio=250.0,
    revision_actual_dias_habiles=5.0,
    ciclo_minimo_dias_habiles=None,
    dias_pedido=(),
)


def test_caso_de_libro() -> None:
    f = frecuencia_optima(LIBRO, CFG)
    libro = math.sqrt(2 * 10_000 / (0.25 * 12_000_000)) * 250
    assert math.isclose(libro, 20.41, abs_tol=0.01)
    assert f.estado == ESTADO_OK
    assert math.isclose(f.revision_libro_dias_habiles or 0, libro, rel_tol=1e-9)
    assert f.revision_optima_dias_habiles == 20.0  # cualquier día hábil: redondeo al día
    assert math.isclose(f.pedidos_al_anio_optimo or 0, 250 / 20)
    assert math.isclose(f.costo_anual_optimo_clp or 0, costo_anual(10_000, 0.25, 12_000_000, 250, 20))
    assert math.isclose(f.costo_anual_actual_clp or 0, costo_anual(10_000, 0.25, 12_000_000, 250, 5))
    assert math.isclose(f.ahorro_anual_clp or 0, (f.costo_anual_actual_clp or 0) - (f.costo_anual_optimo_clp or 0))
    assert f.ahorro_anual_clp and f.ahorro_anual_clp > 0


def test_costo_anual_formula() -> None:
    # C(R) = K·H/R + h·V·R/(2H): 50 pedidos de $10.000 y medio ciclo de stock.
    assert math.isclose(costo_anual(10_000, 0.25, 12_000_000, 250, 5), 10_000 * 50 + 0.25 * 12_000_000 * 5 / 500)


def test_el_optimo_de_libro_minimiza_el_costo() -> None:
    f = frecuencia_optima(LIBRO, CFG)
    libro = f.revision_libro_dias_habiles or 0
    minimo = costo_anual(10_000, 0.25, 12_000_000, 250, libro)
    for r in [x / 2 for x in range(1, 160)]:
        assert minimo <= costo_anual(10_000, 0.25, 12_000_000, 250, r) + 1e-6


def test_respeta_el_ciclo_minimo_del_monto_minimo() -> None:
    f = frecuencia_optima(replace(LIBRO, ciclo_minimo_dias_habiles=30.0), CFG)
    assert f.revision_optima_dias_habiles == 30.0


def test_respeta_el_maximo_de_40_dias() -> None:
    f = frecuencia_optima(replace(LIBRO, costo_pedir_clp=2_000_000.0), CFG)
    assert f.revision_optima_dias_habiles == CFG.frecuencia_max_dias_habiles == 40.0


def test_respeta_el_minimo_de_un_dia() -> None:
    f = frecuencia_optima(replace(LIBRO, costo_pedir_clp=1.0, valor_anual_clp=1e10), CFG)
    assert f.revision_optima_dias_habiles == CFG.frecuencia_min_dias_habiles == 1.0


def test_respeta_la_mitad_de_la_vida_util() -> None:
    f = frecuencia_optima(replace(LIBRO, vida_util_min_dias_habiles=24.0), CFG)
    assert f.revision_optima_dias_habiles == 12.0


def test_la_vida_util_manda_sobre_el_ciclo_minimo() -> None:
    f = frecuencia_optima(replace(LIBRO, vida_util_min_dias_habiles=24.0, ciclo_minimo_dias_habiles=30.0), CFG)
    assert f.revision_optima_dias_habiles == 12.0


def test_redondea_al_ritmo_de_los_dias_de_pedido() -> None:
    # Lunes y jueves: múltiplos de 2,5 días hábiles; 20,41 → 20.
    assert frecuencia_optima(replace(LIBRO, dias_pedido=(1, 4)), CFG).revision_optima_dias_habiles == 20.0
    # Solo los lunes: múltiplos de 5; 20,41 → 20; con K mayor (R libro ≈ 28,9) → 30.
    assert frecuencia_optima(replace(LIBRO, dias_pedido=(1,)), CFG).revision_optima_dias_habiles == 20.0
    mayor = replace(LIBRO, dias_pedido=(1,), costo_pedir_clp=20_000.0)
    assert frecuencia_optima(mayor, CFG).revision_optima_dias_habiles == 30.0
    # El redondeo no pasa el tope: con 40 de máximo y ritmo de 5 no da 45.
    tope = replace(LIBRO, dias_pedido=(1,), costo_pedir_clp=2_000_000.0)
    assert frecuencia_optima(tope, CFG).revision_optima_dias_habiles == 40.0


def test_sin_costo_de_pedir_no_da_numeros() -> None:
    f = frecuencia_optima(replace(LIBRO, costo_pedir_clp=None), CFG)
    assert f.estado == ESTADO_FALTA_COSTO
    assert f.revision_optima_dias_habiles is None and f.ahorro_anual_clp is None and f.costo_anual_optimo_clp is None
    assert f.formula_con_numeros == ""


def test_sin_compras() -> None:
    f = frecuencia_optima(replace(LIBRO, valor_anual_clp=0.0), CFG)
    assert f.estado == ESTADO_SIN_COMPRAS and f.revision_optima_dias_habiles is None and f.ahorro_anual_clp is None


def test_sin_frecuencia_actual_da_el_optimo_pero_no_el_ahorro() -> None:
    f = frecuencia_optima(replace(LIBRO, revision_actual_dias_habiles=None), CFG)
    assert f.estado == ESTADO_SIN_ACTUAL
    assert f.revision_optima_dias_habiles == 20.0 and f.costo_anual_optimo_clp is not None
    assert f.ahorro_anual_clp is None and f.costo_anual_actual_clp is None


def test_si_ya_pide_en_el_optimo_el_ahorro_es_cero() -> None:
    f = frecuencia_optima(replace(LIBRO, revision_actual_dias_habiles=20.0), CFG)
    assert f.ahorro_anual_clp == 0.0


@settings(max_examples=200, deadline=None)
@given(
    k=st.floats(0, 1e7),
    v=st.floats(1, 1e10),
    actual=st.one_of(st.none(), st.floats(0.5, 200)),
    ciclo=st.one_of(st.none(), st.floats(0.5, 200)),
    vida=st.one_of(st.none(), st.floats(0.5, 400)),
    dias=st.sampled_from([(), (1,), (1, 4), (1, 3, 5), (1, 2, 3, 4, 5)]),
)
def test_ahorro_nunca_negativo_y_dentro_de_los_topes(
    k: float, v: float, actual: float | None, ciclo: float | None, vida: float | None, dias: tuple[int, ...]
) -> None:
    e = replace(
        LIBRO,
        costo_pedir_clp=k,
        valor_anual_clp=v,
        revision_actual_dias_habiles=actual,
        ciclo_minimo_dias_habiles=ciclo,
        vida_util_min_dias_habiles=vida,
        dias_pedido=dias,
    )
    f = frecuencia_optima(e, CFG)
    assert f.ahorro_anual_clp is None or f.ahorro_anual_clp >= 0
    r = f.revision_optima_dias_habiles
    assert r is not None and r > 0
    assert r <= CFG.frecuencia_max_dias_habiles + 1e-9


def test_la_formula_con_numeros_usa_los_valores() -> None:
    f = frecuencia_optima(LIBRO, CFG)
    assert f.formula == "R* = √(2·K / (h·V)) × H;  C(R) = K·H/R + h·V·R/(2·H)"
    assert "$10.000" in f.formula_con_numeros and "$12.000.000" in f.formula_con_numeros
    assert "0,25" in f.formula_con_numeros and "250" in f.formula_con_numeros
    assert "20,4" in f.formula_con_numeros and "20 días hábiles" in f.formula_con_numeros


# ------------------------------------------------------------------------------------------------- desde las filas del motor
D = date(2026, 11, 4)
CAL = Calendario()


def _fila(producto: str, dd: float, costo: float, **cambios: Any) -> dict[str, Any]:
    base = {
        "producto_id": producto,
        "sucursal_id": "s",
        "proveedor_id": "v",
        "dd": dd,
        "costo_unitario_clp": costo,
        "costo_compra": None,
        "h_anio": 250.0,
        "revision_dias_habiles": 5.0,
        "revision_por_defecto": True,
        "vida_util_dias_corridos": None,
    }
    return {**base, **cambios}


def _entrada(**prov: Any) -> Entrada:
    return Entrada(D, [], {"v": Proveedor("v", "Proveedor Uno", **prov)}, {"s": CAL}, None)


def test_calcular_frecuencias_suma_el_valor_anual_del_proveedor() -> None:
    filas = [_fila("a", 40.0, 600.0), _fila("b", 8.0, 1500.0), _fila("x", 3.0, 100.0, proveedor_id=None)]
    (f,) = calcular_frecuencias(_entrada(costo_flete_clp=10_000.0, cada_dias_habiles=5), filas)
    # V = Σ dd × H × costo = (40·600 + 8·1500) × 250 = 9.000.000
    assert f.proveedor_id == "v" and f.sucursal_id == "s"
    assert f.estado == ESTADO_OK
    assert math.isclose(f.valor_anual_clp, 9_000_000.0)
    assert math.isclose(f.revision_libro_dias_habiles or 0, math.sqrt(2 * 10_000 / (0.25 * 9_000_000)) * 250)


def test_calcular_frecuencias_usa_la_frecuencia_observada_de_las_oc() -> None:
    envios = [D - timedelta(days=7 * i) for i in range(6)]  # una OC por semana: 5 días hábiles entre cada una
    (f,) = calcular_frecuencias(_entrada(costo_flete_clp=10_000.0, envios_oc={"s": envios}), [_fila("a", 40.0, 600.0)])
    assert f.revision_actual_dias_habiles == 5.0


def test_calcular_frecuencias_sin_actual_si_solo_hay_el_valor_por_defecto() -> None:
    (f,) = calcular_frecuencias(_entrada(costo_flete_clp=10_000.0), [_fila("a", 40.0, 600.0)])
    assert f.estado == ESTADO_SIN_ACTUAL and f.revision_actual_dias_habiles is None


def test_calcular_frecuencias_con_dias_de_pedido_usa_la_revision_del_motor() -> None:
    fila = _fila("a", 40.0, 600.0, revision_dias_habiles=2.5, revision_por_defecto=False)
    (f,) = calcular_frecuencias(_entrada(costo_flete_clp=10_000.0, dias_pedido=frozenset({0, 3})), [fila])
    assert f.revision_actual_dias_habiles == 2.5


def test_calcular_frecuencias_respeta_el_monto_minimo_y_la_vida_util() -> None:
    filas = [_fila("a", 40.0, 600.0, vida_util_dias_corridos=14)]
    (f,) = calcular_frecuencias(_entrada(costo_flete_clp=10_000.0, cada_dias_habiles=5), filas)
    assert f.revision_optima_dias_habiles is not None and f.revision_optima_dias_habiles <= CAL.dh(D, D + timedelta(days=14)) / 2
    (g,) = calcular_frecuencias(
        _entrada(costo_flete_clp=10_000.0, cada_dias_habiles=5, monto_minimo_clp=2_400_000.0), [_fila("a", 40.0, 600.0)]
    )
    # Ciclo mínimo = H × M / C_anual = 250 × 2.400.000 / 6.000.000 = 100 → topado en 40.
    assert g.ciclo_minimo_dias_habiles == 100.0 and g.revision_optima_dias_habiles == 40.0


def test_calcular_frecuencias_sin_costo_de_pedir() -> None:
    (f,) = calcular_frecuencias(_entrada(cada_dias_habiles=5), [_fila("a", 40.0, 600.0)])
    assert f.estado == ESTADO_FALTA_COSTO and f.ahorro_anual_clp is None


def test_calcular_frecuencias_ordena_por_proveedor_y_sucursal() -> None:
    entrada = Entrada(
        D,
        [],
        {"v": Proveedor("v", "Uno", costo_flete_clp=1.0), "w": Proveedor("w", "Dos", costo_flete_clp=1.0)},
        {"s": CAL, "t": CAL},
        None,
    )
    filas = [_fila("a", 1, 1, proveedor_id="w"), _fila("b", 1, 1, sucursal_id="t"), _fila("c", 1, 1)]
    assert [(f.proveedor_id, f.sucursal_id) for f in calcular_frecuencias(entrada, filas)] == [("v", "s"), ("v", "t"), ("w", "s")]


def test_el_ritmo_de_pedido_que_pasa_la_mitad_de_la_vida_util_se_avisa() -> None:
    # Solo los lunes (cada 5) y vida útil de 6 días hábiles (tope 3): no se puede pedir más seguido que cada 5.
    f = frecuencia_optima(replace(LIBRO, dias_pedido=(1,), vida_util_min_dias_habiles=6.0), CFG)
    assert f.revision_optima_dias_habiles == 5.0 and f.vida_util_limita is True
    # Si el ritmo cabe en la mitad de la vida útil, no hay aviso.
    assert frecuencia_optima(replace(LIBRO, vida_util_min_dias_habiles=24.0), CFG).vida_util_limita is False
    assert frecuencia_optima(LIBRO, CFG).vida_util_limita is False


def test_el_valor_anual_deja_fuera_la_historia_debil() -> None:
    entrada = _entrada(costo_flete_clp=10_000.0, cada_dias_habiles=5)
    firme = [_fila("a", 40.0, 600.0, banda_historia="verde"), _fila("b", 8.0, 1500.0, banda_historia="amarillo")]
    debil = [_fila("c", 100.0, 1000.0, banda_historia="rojo"), _fila("d", 50.0, 1000.0, banda_historia="sin_datos")]
    # Firmes = 9.000.000 al año; los de poca historia (37.500.000) no entran y, como pesan más, queda provisional.
    (f,) = calcular_frecuencias(entrada, firme + debil)
    assert math.isclose(f.valor_anual_clp, 9_000_000.0) and f.provisional is True
    # Solo con historia firme no es provisional.
    (f,) = calcular_frecuencias(entrada, firme)
    assert math.isclose(f.valor_anual_clp, 9_000_000.0) and f.provisional is False
    # Sin ningún producto firme se usa todo, marcado provisional.
    (f,) = calcular_frecuencias(entrada, debil)
    assert math.isclose(f.valor_anual_clp, 37_500_000.0) and f.provisional is True
    assert f.revision_optima_dias_habiles is not None
