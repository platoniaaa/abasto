"""Nivel de servicio por segmento y stock de seguridad (03 §3.7; GD-21 a GD-25, GD-48, GD-58)."""

import pytest

from abasto_motor.servicio import (
    TABLA_CSL,
    csl_economico,
    csl_objetivo,
    factor_seguridad,
    nivel,
    poisson_cdf,
    quiebres_ob15,
    quiebres_y_fill_rate,
    tabla_desde_nivel,
    tabla_desde_ob15,
)


@pytest.mark.criterio("RF-MOT-060.CA3")
def test_gd21_csl_por_segmento_y_k() -> None:
    assert csl_objetivo("F-A", "V-A").valor == 0.95
    assert csl_objetivo("F-A", "V-C").valor == 0.98
    assert csl_objetivo("F-B", "V-A").valor == 0.90
    assert csl_objetivo("F-D", "V-A").valor == 0.85
    assert csl_objetivo("F-D", "V-A", es_critico=True).valor == 0.98
    assert csl_objetivo("F-D", "V-C", es_central=True, frecuencia_red="F-A").valor == 0.97
    assert csl_objetivo("F-A", "V-A", es_critico=True, politica=0.99).origen == "politica"
    ks = [factor_seguridad(c) for c in (0.80, 0.85, 0.90, 0.95, 0.97, 0.98, 0.99)]
    assert ks == [0.842, 1.036, 1.282, 1.645, 1.881, 2.054, 2.326]


@pytest.mark.criterio("RF-MOT-062.CA2")
def test_gd22_normal() -> None:
    n = nivel(3, 20, 15, 22, 0.95)
    assert n.distribucion == "normal" and n.lam == 45
    assert n.stock_seguridad == pytest.approx(27.166, abs=5e-4)
    assert n.nivel == pytest.approx(72.166, abs=5e-4)
    q, fill = quiebres_y_fill_rate(n, dd=3, revision=5, h_anio=264, variante="rs")
    assert q == pytest.approx(2.64) and fill == pytest.approx(0.977, abs=5e-4)
    corridos = nivel(3, 20, 19, 22, 0.95)  # L en días corridos (14) en vez de 10
    assert corridos.stock_seguridad == pytest.approx(30.575, abs=5e-4)


@pytest.mark.criterio("RF-MOT-062.CA4")
def test_p03_y_p04_igual_al_prototipo() -> None:
    n = nivel(0.13598, 2.35, 9, 22, 0.90, poisson_lambda_max=0)
    assert n.stock_seguridad == pytest.approx(1.927, abs=5e-4)
    assert n.nivel == pytest.approx(3.151, abs=5e-4)


@pytest.mark.criterio("RF-MOT-063.CA2")
def test_gd23_poisson() -> None:
    n = nivel(0.1, 1, 15, 22, 0.95)
    assert (n.distribucion, n.nivel) == ("poisson", 4.0)
    assert n.csl_logrado == pytest.approx(0.9814, abs=5e-5)
    assert poisson_cdf(3, 1.5) == pytest.approx(0.9344, abs=5e-5)
    q, fill = quiebres_y_fill_rate(n, dd=0.1, revision=5, h_anio=264, variante="rs", pi_menos_r=10)
    assert q == pytest.approx(0.98, abs=5e-3) and fill == pytest.approx(0.960, abs=5e-4)
    assert nivel(0.02, 1, 15, 22, 0.95).nivel == 1
    assert nivel(0, 0, 15, 22, 0.95).nivel == 0
    assert nivel(0.1, 1, 15, 22, 0.95, fraccionable=True).distribucion == "normal"


@pytest.mark.criterio("RF-MOT-064.CA2")
def test_gd24_y_gd25_minimo_maximo_y_rss() -> None:
    s = nivel(3, 20, 11, 22, 0.95)
    assert s.nivel == pytest.approx(56.264, abs=5e-4)
    q, fill = quiebres_y_fill_rate(s, dd=3, revision=1, h_anio=264, variante="minmax", lote=24)
    assert q == pytest.approx(1.65) and fill == pytest.approx(0.988, abs=5e-4)
    rss = nivel(0.5, 1, 15, 22, 0.95)
    assert (rss.distribucion, rss.nivel) == ("poisson", 12.0)
    assert rss.csl_logrado == pytest.approx(0.9573, abs=5e-5)
    q, fill = quiebres_y_fill_rate(rss, dd=0.5, revision=5, h_anio=264, variante="rss", lote=50)
    assert q == pytest.approx(0.11, abs=5e-3) and fill == pytest.approx(0.999, abs=5e-4)


@pytest.mark.criterio("RF-MOT-065.CA2")
def test_gd48_csl_economico() -> None:
    assert csl_economico(15400, 10000, 2, 5, 264) == 0.99


@pytest.mark.criterio("RF-MOT-143.CA3")
def test_gd58_ob15_mueve_cada_grupo() -> None:
    assert quiebres_ob15(TABLA_CSL) == pytest.approx((2.64, 5.28))
    b = tabla_desde_ob15(TABLA_CSL, importante=2)
    assert [b[c] for c in (("F-A", "V-A"), ("F-A", "V-B"), ("F-B", "V-A"), ("F-B", "V-B"))] == [0.9621, 0.9821, 0.9121, 0.9621]
    assert b[("F-A", "V-C")] == 0.98 and b[("F-D", "V-C")] == 0.90
    c = tabla_desde_ob15(TABLA_CSL, secundario=4)
    assert (c[("F-A", "V-C")], c[("F-B", "V-C")], c[("F-C", "V-A")], c[("F-D", "V-B")]) == (0.99, 0.9742, 0.8742, 0.9242)
    with pytest.raises(ValueError, match="negativo"):
        tabla_desde_ob15(TABLA_CSL, importante=-1)


def test_ob15_del_prototipo_como_base() -> None:
    assert tabla_desde_nivel(TABLA_CSL, 0.95) == dict(TABLA_CSL)
    mas = tabla_desde_nivel(TABLA_CSL, 0.97)
    assert (mas[("F-A", "V-A")], mas[("F-A", "V-C")], mas[("F-C", "V-A")]) == (0.97, 0.99, 0.87)
