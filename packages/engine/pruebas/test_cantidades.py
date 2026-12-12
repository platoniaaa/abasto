"""Monto mínimo, ciclo mínimo y compra por escalón (03 §3.11 y §3.12; GD-36, GD-40, GD-41, GD-59, GD-60, GD-69)."""

from dataclasses import replace

import pytest

from abasto_motor.cantidades import (
    ESPERAR_MONTO_MINIMO,
    MONTO_MINIMO_NO_ALCANZADO,
    RELLENO_MONTO_MINIMO,
    LineaProveedor,
    SucursalRed,
    ciclo_minimo,
    compra_por_escalon,
    piso_a_multiplo,
    relleno_monto_minimo,
    techo_a_multiplo,
)


def _obligada(valor: float, **c: float) -> LineaProveedor:
    base = LineaProveedor("o", "O", 1, valor, 100, 0, 1, 5, 5, 0, 1, 1, False)
    return replace(base, **c)  # type: ignore[arg-type]


CANDIDATO = LineaProveedor("c", "C", 0, 2000, 20, 40, 4, 5, 5, 0, 5, 5, True)


@pytest.mark.criterio("RF-MOT-105.CA2")
def test_gd40_relleno_que_conviene() -> None:
    candidato = replace(CANDIDATO)
    r = relleno_monto_minimo([_obligada(170000), candidato], 200000, 15000)
    assert (r.resultado, r.rellenos) == (RELLENO_MONTO_MINIMO, (("c", 15.0),))
    assert r.costo_relleno == pytest.approx(142, abs=0.5) and candidato.relleno == 15


@pytest.mark.criterio("RF-MOT-105.CA2")
def test_gd60_conviene_pagar_el_flete() -> None:
    candidato = replace(CANDIDATO)
    r = relleno_monto_minimo([_obligada(170000), candidato], 200000, 100)
    assert (r.resultado, r.conviene_flete, candidato.relleno) == (None, True, 0.0)
    assert round(r.costo_relleno) == 142


@pytest.mark.criterio("RF-MOT-105.CA3")
def test_gd40_variante_y_gd59_esperar_o_no_alcanza() -> None:
    cubierta = _obligada(170000, ip=100, dd=1)
    assert relleno_monto_minimo([cubierta], 200000, 15000).resultado == ESPERAR_MONTO_MINIMO
    corta = LineaProveedor("o", "O", 10, 10000, 2, 0, 2, 5, 5, 0, 1, 1, False)
    r = relleno_monto_minimo([corta], 200000, 15000)
    assert (r.resultado, r.faltante) == (MONTO_MINIMO_NO_ALCANZADO, 100000)


@pytest.mark.criterio("RF-MOT-105.CA3")
def test_esperar_mira_solo_lo_que_ya_hay() -> None:
    # GD-59, variante: IP 0 + q 48 ≥ DD × (E + R + L) = 40, pero si se espera esa q no se pide: no alcanza.
    sin_stock = LineaProveedor("o", "O", 48, 2500, 0, 48, 4, 5, 5, 0, 1, 1, False)
    r = relleno_monto_minimo([sin_stock], 200000, 15000)
    assert (r.resultado, r.faltante) == (MONTO_MINIMO_NO_ALCANZADO, 80000)
    alcanza = replace(sin_stock, q=8, ip=40)  # lo que ya hay dura hasta que llega el pedido siguiente
    assert relleno_monto_minimo([alcanza], 200000, 15000).resultado == ESPERAR_MONTO_MINIMO
    assert relleno_monto_minimo([alcanza, sin_stock], 200000, 15000).resultado == MONTO_MINIMO_NO_ALCANZADO


@pytest.mark.criterio("RF-MOT-105.CA4")
def test_gd69_vida_util_corta() -> None:
    candidato = replace(CANDIDATO, n_vida=8)
    r = relleno_monto_minimo([_obligada(170000, ip=100, dd=1), candidato], 200000, 15000)
    assert (r.resultado, candidato.relleno) == (ESPERAR_MONTO_MINIMO, 0.0)  # Δ 10 deja G 10.000 > 0
    largo = replace(CANDIDATO, n_vida=13)
    assert relleno_monto_minimo([_obligada(170000), largo], 200000, 15000).rellenos == (("c", 15.0),)


def test_sin_minimo_o_ya_alcanzado() -> None:
    assert relleno_monto_minimo([_obligada(250000)], 200000, 0).resultado is None
    assert relleno_monto_minimo([_obligada(100)], 0, None).resultado is None


@pytest.mark.criterio("RF-MOT-106.CA3")
def test_gd41_ciclo_minimo() -> None:
    assert ciclo_minimo(36_000_000, 1_500_000, 264) == pytest.approx(11)
    assert ciclo_minimo(0, 1, 264) is None


def test_multiplos_exactos() -> None:
    assert techo_a_multiplo(48.0000000001, 12) == 48
    assert techo_a_multiplo(0.3, 0.1) == pytest.approx(0.3)
    assert piso_a_multiplo(4 * 15 - 20, 5) == 40


@pytest.mark.criterio("RF-MOT-113.CA2")
def test_gd36_compra_por_escalon_de_la_central() -> None:
    s1 = SucursalRed(dd=2, sigma=12, posicion=20 + 10, plazo_traslado=1, ciclo_traslado=5)
    s2 = SucursalRed(dd=1, sigma=8, posicion=8, plazo_traslado=1, ciclo_traslado=5)
    e = compra_por_escalon(
        [s1, s2], dd_central=0.5, sigma_central=4, posicion_central=100 + 150, plazo_proveedor=60, revision=20, espera=0,
        h_medio=22, csl=0.97, variante="rss", lote=50,
    )  # fmt: skip
    assert e.sigma_red == pytest.approx(14.967, abs=5e-4)
    assert (e.pi, e.ip) == (86, 288)
    assert e.stock_seguridad == pytest.approx(55.661, abs=5e-4)
    assert e.nivel == pytest.approx(356.661, abs=5e-4)
    assert e.S == pytest.approx(406.661, abs=5e-4)
    assert e.q_bruta == pytest.approx(118.661, abs=5e-4)
    assert techo_a_multiplo(e.q_bruta, 50) == 150
    assert (100 - e.stock_seguridad) / e.dd_red == pytest.approx(12.67, abs=5e-3)  # < 30: QUIEBRE_ANTES_DE_ETA
