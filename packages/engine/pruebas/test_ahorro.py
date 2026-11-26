"""Ahorro visible (spec 2026-11-25 de confianza, T6): cuatro partes por separado, todas del motor."""

import copy
from datetime import date

from hypothesis import given
from hypothesis import strategies as st

from abasto_motor.ahorro import (
    FALTA_COSTO_PEDIR,
    FALTA_FOTOS,
    FALTA_FRECUENCIA_ACTUAL,
    FALTA_HISTORIA,
    PARTE_COSTO,
    PARTE_HORAS,
    PARTE_INMOVILIZADO,
    PARTE_QUIEBRES,
    Ahorro,
    EntradaAhorro,
    calcular_ahorro,
    entrada_ahorro,
)
from abasto_motor.arbol import Configuracion
from abasto_motor.frecuencia import FORMULA, Frecuencia
from abasto_motor.simulacion import ResultadoSimulacion


def _sim(**c: object) -> ResultadoSimulacion:
    base: dict[str, object] = {
        "suficiente": True,
        "texto_insuficiente": None,
        "productos": [],
        "dias_quiebre_real": 40,
        "dias_quiebre_abasto": 12,
        "inmovilizado_real_clp": 900_000.0,
        "inmovilizado_abasto_clp": 650_000.0,
        "pedidos_reales": 9,
        "pedidos_abasto": 12,
        "n_evaluables": 5,
        "n_total": 6,
        "desde": date(2026, 7, 30),
        "hasta": date(2026, 10, 30),
        "n_comparables_quiebre": 5,
        "n_comparables_inmovilizado": 4,
    }
    base.update(c)
    return ResultadoSimulacion(**base)  # type: ignore[arg-type]


def _frec(prov: str, ahorro: float | None, costo: float | None = 10_000.0, provisional: bool = False) -> Frecuencia:
    return Frecuencia(
        prov, "s", "ok" if ahorro is not None else "sin_actual", 10.0, 25.0, None, None, ahorro, FORMULA, "",
        costo_pedir_clp=costo, provisional=provisional,
    )  # fmt: skip


def _entrada(**c: object) -> EntradaAhorro:
    base: dict[str, object] = {
        "simulacion": _sim(),
        "frecuencias": [_frec("a", 120_000.0), _frec("b", 30_000.0)],
        "productos_revisados_al_mes": 120,
        "pedidos_al_mes": 8,
        "minutos_por_producto_manual": 2.0,
        "minutos_por_pedido_manual": 15.0,
    }
    base.update(c)
    return EntradaAhorro(**base)  # type: ignore[arg-type]


def _detalle(a: Ahorro, parte: str) -> dict[str, object]:
    return next(d for d in a.detalle if d["parte"] == parte)


def test_valores_exactos() -> None:
    a = calcular_ahorro(_entrada())
    assert a.horas_mes == 6.0  # (120 × 2 + 8 × 15) / 60
    assert a.quiebres_evitados_dias == 28
    assert a.inmovilizado_liberado_clp == 250_000.0
    assert a.costo_pedidos_ahorro_anual_clp == 150_000.0
    assert a.partes_sin_dato == []
    assert [d["parte"] for d in a.detalle] == [PARTE_HORAS, PARTE_QUIEBRES, PARTE_INMOVILIZADO, PARTE_COSTO]


def test_cada_parte_trae_formula_con_numeros_y_origen() -> None:
    a = calcular_ahorro(_entrada())
    horas = _detalle(a, PARTE_HORAS)
    assert horas["formula"] == "(productos × min por producto + pedidos × min por pedido) / 60"
    assert horas["formula_con_numeros"] == "(120 × 2 + 8 × 15) / 60 = 6 horas al mes"
    quiebres = _detalle(a, PARTE_QUIEBRES)
    assert quiebres["formula_con_numeros"] == "40 − 12 = 28 días"
    assert "30-07-2026" in str(quiebres["origen"]) and "5 productos" in str(quiebres["origen"])
    inm = _detalle(a, PARTE_INMOVILIZADO)
    assert inm["formula_con_numeros"] == "$900.000 − $650.000 = $250.000"
    costo = _detalle(a, PARTE_COSTO)
    assert costo["formula_con_numeros"] == "$120.000 + $30.000 = $150.000 al año"
    assert "2 proveedores" in str(costo["origen"])
    for d in a.detalle:
        assert d["falta"] is None and d["sin_ganancia"] is False


def test_sin_simulacion_las_partes_del_pasado_quedan_sin_dato() -> None:
    a = calcular_ahorro(_entrada(simulacion=None))
    assert a.quiebres_evitados_dias is None and a.inmovilizado_liberado_clp is None
    assert a.partes_sin_dato == [FALTA_HISTORIA]
    assert _detalle(a, PARTE_QUIEBRES)["falta"] == FALTA_HISTORIA
    assert _detalle(a, PARTE_QUIEBRES)["formula_con_numeros"] == ""
    assert a.horas_mes == 6.0 and a.costo_pedidos_ahorro_anual_clp == 150_000.0


def test_simulacion_insuficiente_pide_historia() -> None:
    a = calcular_ahorro(_entrada(simulacion=_sim(suficiente=False, texto_insuficiente="Me faltan meses")))
    assert a.quiebres_evitados_dias is None and a.inmovilizado_liberado_clp is None
    assert a.partes_sin_dato == [FALTA_HISTORIA]


def test_sin_comparables_pide_fotos_de_stock() -> None:
    a = calcular_ahorro(_entrada(simulacion=_sim(n_comparables_quiebre=0, n_comparables_inmovilizado=0)))
    assert a.quiebres_evitados_dias is None and a.inmovilizado_liberado_clp is None
    assert a.partes_sin_dato == [FALTA_FOTOS]


def test_sin_costo_de_pedir() -> None:
    a = calcular_ahorro(_entrada(frecuencias=[_frec("a", None, costo=None)]))
    assert a.costo_pedidos_ahorro_anual_clp is None
    assert a.partes_sin_dato == [FALTA_COSTO_PEDIR]
    a = calcular_ahorro(_entrada(frecuencias=[]))
    assert a.costo_pedidos_ahorro_anual_clp is None and a.partes_sin_dato == [FALTA_COSTO_PEDIR]


def test_con_costo_pero_sin_frecuencia_de_hoy() -> None:
    a = calcular_ahorro(_entrada(frecuencias=[_frec("a", None, costo=8_000.0)]))
    assert a.costo_pedidos_ahorro_anual_clp is None
    assert a.partes_sin_dato == [FALTA_FRECUENCIA_ACTUAL]


def test_suma_solo_los_que_tienen_ahorro_y_marca_provisional() -> None:
    a = calcular_ahorro(
        _entrada(frecuencias=[_frec("a", 50_000.0, provisional=True), _frec("b", None, costo=None), _frec("c", 0.0)])
    )
    assert a.costo_pedidos_ahorro_anual_clp == 50_000.0
    assert a.partes_sin_dato == []
    costo = _detalle(a, PARTE_COSTO)
    assert costo["provisional"] is True
    assert costo["n_sin_costo"] == 1


def test_falta_todo_a_la_vez() -> None:
    a = calcular_ahorro(_entrada(simulacion=None, frecuencias=[]))
    assert a.partes_sin_dato == [FALTA_HISTORIA, FALTA_COSTO_PEDIR]


def test_si_abasto_lo_hace_peor_la_parte_queda_en_cero_y_se_dice() -> None:
    a = calcular_ahorro(_entrada(simulacion=_sim(dias_quiebre_abasto=50, inmovilizado_abasto_clp=1_000_000.0)))
    assert a.quiebres_evitados_dias == 0
    assert a.inmovilizado_liberado_clp == 0.0
    assert _detalle(a, PARTE_QUIEBRES)["sin_ganancia"] is True
    assert _detalle(a, PARTE_INMOVILIZADO)["sin_ganancia"] is True
    assert _detalle(a, PARTE_QUIEBRES)["formula_con_numeros"] == "40 − 50 = −10 días: en esto no habrías ganado"


def test_la_plata_parada_resta_los_pesos_enteros_que_muestra_la_prueba() -> None:
    a = calcular_ahorro(_entrada(simulacion=_sim(inmovilizado_real_clp=820_869.6, inmovilizado_abasto_clp=734_065.4)))
    assert a.inmovilizado_liberado_clp == 86_805.0
    assert _detalle(a, PARTE_INMOVILIZADO)["formula_con_numeros"] == "$820.870 − $734.065 = $86.805"


def test_sin_uso_en_el_mes_las_horas_son_cero() -> None:
    a = calcular_ahorro(_entrada(productos_revisados_al_mes=0, pedidos_al_mes=0))
    assert a.horas_mes == 0.0


def test_entrada_ahorro_usa_los_minutos_de_la_configuracion() -> None:
    cfg = Configuracion(ahorro_minutos_por_producto=3.0, ahorro_minutos_por_pedido=20.0)
    e = entrada_ahorro(None, [], 10, 2, cfg)
    assert (e.minutos_por_producto_manual, e.minutos_por_pedido_manual) == (3.0, 20.0)
    assert Configuracion().ahorro_minutos_por_producto == 2.0
    assert Configuracion().ahorro_minutos_por_pedido == 15.0


def test_pura_no_cambia_la_entrada() -> None:
    e = _entrada()
    antes = copy.deepcopy(e)
    assert calcular_ahorro(e) == calcular_ahorro(e)
    assert e == antes


@given(
    real=st.integers(0, 500),
    abasto=st.integers(0, 500),
    inm_real=st.floats(0, 1e9),
    inm_abasto=st.floats(0, 1e9),
    ahorros=st.lists(st.one_of(st.none(), st.floats(0, 1e8)), max_size=5),
    productos=st.integers(0, 5000),
    pedidos=st.integers(0, 500),
)
def test_nunca_negativo(
    real: int, abasto: int, inm_real: float, inm_abasto: float, ahorros: list[float | None], productos: int, pedidos: int
) -> None:
    a = calcular_ahorro(
        _entrada(
            simulacion=_sim(
                dias_quiebre_real=real,
                dias_quiebre_abasto=abasto,
                inmovilizado_real_clp=inm_real,
                inmovilizado_abasto_clp=inm_abasto,
            ),
            frecuencias=[_frec(str(i), x) for i, x in enumerate(ahorros)],
            productos_revisados_al_mes=productos,
            pedidos_al_mes=pedidos,
        )
    )
    assert a.horas_mes >= 0
    assert (a.quiebres_evitados_dias or 0) >= 0
    assert (a.inmovilizado_liberado_clp or 0) >= 0
    assert (a.costo_pedidos_ahorro_anual_clp or 0) >= 0
