"""Depuración de la demanda con números calculados a mano (03 §3.4; GD-04, GD-05, GD-11 a GD-15)."""

from datetime import date, timedelta

import pytest

from abasto_motor.calendario import Calendario
from abasto_motor.demanda import (
    CENSURADO,
    CON_STOCK,
    DESCONOCIDO,
    HistoriaDia,
    ParametrosDemanda,
    depurar,
    estados_de_los_dias,
    media_y_sigma,
    primera_disponibilidad,
    reconstruir,
    winsorizar,
)

LV = Calendario()
D = date(2026, 8, 31)  # lunes: agosto queda cerrado


def _habiles_hacia_atras(desde: date, n: int) -> list[date]:
    dias: list[date] = []
    d = desde
    while len(dias) < n:
        if LV.es_habil(d):
            dias.append(d)
        d -= timedelta(days=1)
    return sorted(dias)


def _historia_gd04() -> tuple[HistoriaDia, list[date]]:
    """W = 120 días hábiles: 20 seguidos sin stock (venta 0) y 100 con stock y 3 u por día."""
    dias = _habiles_hacia_atras(D, 121)  # el primero es el día anterior a W, solo por su foto
    w = dias[1:]
    censurados = w[40:60]
    fotos = {d: (0.0 if d in censurados else 10.0) for d in dias}
    ventas = {d: 3.0 for d in w if d not in censurados}
    recepciones = {w[60]: 10.0}  # el día después del quiebre llega mercadería: vuelve a haber stock al abrir
    return HistoriaDia(ventas_base=ventas, fotos=fotos, recepciones=recepciones), censurados


@pytest.mark.criterio("RF-MOT-033.CA3")
@pytest.mark.parametrize(("c", "promedio"), [(0.5, 2.75), (0.0, 2.5), (1.0, 3.0)])
def test_gd04_reconstruccion_de_los_dias_censurados(c: float, promedio: float) -> None:
    historia, censurados = _historia_gd04()
    estados = estados_de_los_dias(LV, historia, D - timedelta(days=400), D)
    assert [estados[d] for d in censurados] == [CENSURADO] * 20
    p = ParametrosDemanda(censura_factor_c=c)
    rec, sumas = reconstruir(LV, historia, D, estados, p)
    assert (rec.ventana, rec.n_con_stock, rec.n_censurados, rec.tasa) == (120, 100, 20, 3.0)
    assert sorted(set(sumas.values())) == ([] if c == 0 else [3.0 * c])
    assert (300 + rec.unidades) / 120 == pytest.approx(promedio)
    assert not rec.censura_alta


@pytest.mark.criterio("RF-MOT-033.CA5")
def test_gd05_censura_alta_sin_reconstruccion() -> None:
    dias = _habiles_hacia_atras(D, 240)
    con_stock = set(dias[-15:]) | set(dias[:15])  # 15 en los últimos 120 y 30 en los 240
    estados = {d: (CON_STOCK if d in con_stock else CENSURADO) for d in dias}
    rec, sumas = reconstruir(LV, HistoriaDia(), D, estados, ParametrosDemanda())
    assert (rec.ventana, rec.n_con_stock, rec.n_censurados, rec.censura_alta, sumas) == (240, 30, 210, True, {})


def test_stock_negativo_deja_el_dia_desconocido() -> None:
    historia = HistoriaDia(fotos={date(2026, 8, 27): 4.0, date(2026, 8, 28): -3.0, date(2026, 8, 31): 2.0})
    estados = estados_de_los_dias(LV, historia, date(2026, 8, 27), D)
    assert estados == {date(2026, 8, 27): DESCONOCIDO, date(2026, 8, 28): DESCONOCIDO, date(2026, 8, 31): DESCONOCIDO}


def test_mes_resumido_no_busca_quiebres_diarios() -> None:
    """02 §3.4.1: una venta mensual repartida no dice qué día faltó stock; sus días quedan DESCONOCIDO, los demás no."""
    fotos = {date(2026, 7, 30): 5.0, date(2026, 7, 31): 0.0, date(2026, 8, 3): 0.0, date(2026, 8, 4): 0.0}
    historia = HistoriaDia(fotos=fotos, meses_resumidos=frozenset({(2026, 8)}))
    estados = estados_de_los_dias(LV, historia, date(2026, 7, 31), date(2026, 8, 4))
    assert estados == {date(2026, 7, 31): CENSURADO, date(2026, 8, 3): DESCONOCIDO, date(2026, 8, 4): DESCONOCIDO}


def test_cero_verdadero_y_quiebre_con_venta() -> None:
    historia = HistoriaDia(
        ventas_base={date(2026, 8, 28): 4.0},
        fotos={date(2026, 8, 26): 5.0, date(2026, 8, 27): 5.0, date(2026, 8, 28): 0.0},
    )
    estados = estados_de_los_dias(LV, historia, date(2026, 8, 26), date(2026, 8, 28))
    assert estados[date(2026, 8, 27)] == CON_STOCK  # había stock y no se vendió: cero verdadero
    assert estados[date(2026, 8, 28)] == CENSURADO  # se agotó con venta: censurado, y su venta sigue en la demanda


@pytest.mark.criterio("RF-MOT-036.CA2")
def test_gd11_y_gd12_winsorizacion_corregida() -> None:
    p = ParametrosDemanda()
    serie = [0.0] * 6 + [1, 1, 2, 2, 3, 10]
    recortada, tope, n = winsorizar(serie, [False] * 12, p)
    assert tope == pytest.approx(6.4478, abs=5e-5) and n == 6
    assert sum(recortada) / 12 == pytest.approx(1.2873, abs=5e-5)  # el prototipo: tope 2,7239 y media 0,9540
    recortada, tope, _ = winsorizar([1, 1, 1, 1, 1, 12], [False] * 6, p)
    assert tope == pytest.approx(4.0) and sum(recortada) / 6 == pytest.approx(1.5)  # el prototipo no recortaba


@pytest.mark.criterio("RF-MOT-036.CA2")
def test_gd13_igual_al_prototipo_sin_meses_en_cero() -> None:
    recortada, tope, _ = winsorizar([2, 9, 4, 12, 6, 40], [False] * 6, ParametrosDemanda())
    assert tope == pytest.approx(25.2912, abs=5e-5)
    assert sum(recortada) / 6 == pytest.approx(9.7152, abs=5e-5)


@pytest.mark.criterio("RF-MOT-036.CA3")
def test_winsor_sin_base_y_meses_censurados_fuera() -> None:
    recortada, tope, n = winsorizar([5, 5, 5, 50], [False, False, True, False], ParametrosDemanda())
    assert (tope, n, recortada) == (None, 3, [5, 5, 5, 50])


@pytest.mark.criterio("RF-MOT-037.CA4")
def test_gd14_dias_habiles_reales_de_cada_mes() -> None:
    cal = Calendario(feriados={date(2026, 9, 1): "nacional", date(2026, 9, 18): "irrenunciable"})
    assert [cal.dias_habiles_mes(2026, m) for m in (8, 9, 10)] == [21, 20, 22]
    historia = HistoriaDia(ventas_base={date(2026, 8, 3): 42.0, date(2026, 9, 2): 40.0, date(2026, 10, 1): 44.0})
    demanda = depurar(cal, historia, date(2026, 10, 31), primera_disponibilidad(historia))
    assert [m.dd for m in demanda.meses] == [2.0, 2.0, 2.0]
    ms = media_y_sigma(demanda, "F-A", 21.0)
    assert (ms.dd, ms.sigma_mensual) == (2.0, 0.0)  # el prototipo, con 22 fijos: DD 1,909 y σ 2,000


@pytest.mark.criterio("RF-MOT-037.CA2")
def test_gd14_variante_ventanas_de_media_y_sigma() -> None:
    historia = HistoriaDia(
        ventas_base={date(2025, m, 15): 22.0 for m in range(11, 13)} | {date(2026, m, 15): 44.0 for m in range(1, 11)}
    )
    demanda = depurar(LV, historia, date(2026, 10, 31), date(2025, 11, 1))
    a = media_y_sigma(demanda, "F-A", 22.0)
    c = media_y_sigma(demanda, "F-C", 22.0)
    assert (a.meses_media, a.meses_sigma, c.meses_media) == (6, 12, 12)
    assert c.dd < a.dd  # la de C y D incluye los dos meses de 22 u


@pytest.mark.criterio("RF-MOT-035.CA3")
def test_gd15_venta_especial_confirmada_sale_de_la_demanda() -> None:
    historia = HistoriaDia(ventas_base={date(2026, 8, 10): 8.0}, especiales={date(2026, 8, 12): 40.0})
    demanda = depurar(LV, historia, D, date(2026, 8, 3))
    assert (demanda.meses[-1].x, demanda.meses[-1].especiales) == (8.0, 40.0)


def test_devoluciones_restan_y_piso_cero() -> None:
    historia = HistoriaDia(ventas_base={date(2026, 8, 10): 3.0}, devoluciones={date(2026, 8, 20): 5.0})
    mes = depurar(LV, historia, D, date(2026, 8, 3)).meses[-1]
    assert (mes.x, mes.d) == (-2.0, 0.0)


def test_mes_censurado_con_el_setenta_por_ciento() -> None:
    dias_agosto = [d for d in _habiles_hacia_atras(D, 40) if d.month == 8]
    assert len(dias_agosto) == 21
    quiebre = dias_agosto[-15:]  # 15 de 21 = 71% ≥ 70%
    fotos = {d: (0.0 if d in quiebre else 9.0) for d in _habiles_hacia_atras(D, 40)}
    historia = HistoriaDia(ventas_base={date(2026, 7, 15): 9.0, date(2026, 8, 4): 9.0}, fotos=fotos)
    demanda = depurar(LV, historia, D, date(2026, 7, 1))
    assert [m.censurado for m in demanda.meses] == [False, True]
    assert demanda.meses[-1].dias_censurados == 15
