"""Segmentación y estados con los casos dorados de 03 (GD-06 a GD-10, GD-31, GD-32, GD-68)."""

from datetime import date

import pytest

from abasto_motor.calendario import Calendario
from abasto_motor.clasificacion import (
    PATRON_ERRATICO,
    PATRON_ESPORADICO,
    PATRON_GRUMOSO,
    PATRON_INSUFICIENTE,
    PATRON_REGULAR,
    aplicar_histeresis,
    clase_por_m,
    clases_de_valor,
    estacionalidad,
    estados,
    frecuencia,
    patron,
    temporada_vigente,
)
from abasto_motor.demanda import MesDemanda


def _mes(x: float, censurado: bool = False, i: int = 1) -> MesDemanda:
    return MesDemanda(2026, i, 22, 22, x, 0, 0, 0, x, x, max(0.0, x), max(0.0, x) / 22, censurado, 18 if censurado else 0)


def _serie(valores: list[float]) -> list[MesDemanda]:
    return [_mes(v) for v in valores]


def _prototipo(m3: int, m6: int, m12: int) -> str:
    """La regla de B:motor/parametros.py:84-94, como la documenta 03 RF-MOT-040."""
    if m6 >= 5:
        return "F-A"
    if m6 == 4:
        return "F-B"
    if m6 == 3 and (m3 >= 2 or m12 > 6):
        return "F-C"
    return "F-D"


@pytest.mark.criterio("RF-MOT-040.CA3")
def test_gd06_meses_censurados_no_degradan_la_clase() -> None:
    meses = [_mes(5) for _ in range(10)] + [_mes(0, censurado=True), _mes(0, censurado=True)]
    f = frecuencia(meses)
    assert (f.m3, f.m6, f.m12, f.clase) == (3, 6, 12, "F-A")  # el prototipo: m6 = 4 → F-B


@pytest.mark.criterio("RF-MOT-040.CA2")
def test_gd07_igual_al_prototipo_en_todos_los_trios() -> None:
    casos = [(3, 6, 12), (2, 5, 5), (2, 4, 4), (2, 3, 3), (1, 3, 7), (1, 3, 6), (0, 2, 12), (0, 0, 0)]
    assert [clase_por_m(*c) for c in casos] == ["F-A", "F-A", "F-B", "F-C", "F-C", "F-D", "F-D", "F-D"]
    for m3 in range(4):
        for m6 in range(m3, 7):
            for m12 in range(m6, 13):
                assert clase_por_m(m3, m6, m12) == _prototipo(m3, m6, m12)


@pytest.mark.criterio("RF-MOT-040.CA6")
def test_gd07_variante_umbrales_por_intervalos() -> None:
    assert clase_por_m(2, 5, 10, (6, 4, 2, 2, 6)) == "F-B"
    assert clase_por_m(2, 3, 6, (6, 4, 2, 2, 6)) == "F-C"


@pytest.mark.criterio("RF-MOT-040.CA7")
def test_gd68_sin_meses_confiables() -> None:
    f = frecuencia([_mes(0, censurado=True) for _ in range(12)])
    assert (f.m3, f.m6, f.m12, f.clase, f.en_observacion) == (None, None, None, "F-D", True)


def test_meses_antes_de_existir_no_cuentan() -> None:
    f = frecuencia(_serie([4, 4, 4, 4]))  # 4 meses de historia, todos con venta
    assert (f.m3, f.m6, f.m12, f.clase) == (3, 6, 12, "F-A")


@pytest.mark.criterio("RF-MOT-041.CA2")
def test_gd08_pareto_exacto_y_empate_por_codigo() -> None:
    cinco = {"P1": 500, "P2": 300, "P3": 100, "P4": 60, "P5": 40}  # el ejemplo de RF-MOT-041, total 1.000
    clases = clases_de_valor(cinco, {k: k for k in cinco})
    assert [clases[k] for k in sorted(cinco)] == ["V-A", "V-A", "V-B", "V-B", "V-C"]
    # Con P6 (40) el total es 1.040: P3 parte en 800 < 832 y queda V-A (03 GD-08 dice V-B: no calza con su variante).
    pesos = {"P1": 500, "P2": 300, "P3": 100, "P4": 60, "P6": 40, "P5": 40}
    clases = clases_de_valor(pesos, {k: k for k in pesos})
    assert [clases[k] for k in ("P1", "P2", "P3", "P4", "P5", "P6")] == ["V-A", "V-A", "V-A", "V-B", "V-B", "V-C"]
    pesos["P3"] = 200  # variante: costo de la foto de stock
    clases = clases_de_valor(pesos, {k: k for k in pesos})
    assert [clases[k] for k in ("P1", "P2", "P3", "P4", "P5", "P6")] == ["V-A", "V-A", "V-A", "V-B", "V-B", "V-C"]
    assert set(clases_de_valor({"a": 0, "b": 0}, {}).values()) == {"V-C"}


@pytest.mark.criterio("RF-MOT-047.CA4")
def test_gd51_corte_a_040() -> None:
    pesos = {"P1": 500, "P2": 300, "P3": 100, "P4": 60, "P5": 40, "P6": 40}
    assert clases_de_valor(pesos, {k: k for k in pesos}, corte_a=0.40)["P2"] == "V-B"


@pytest.mark.criterio("RF-MOT-042.CA2")
def test_gd09_patrones() -> None:
    a = patron(_serie([2, 0, 10, 0, 0, 1, 0, 8, 0, 0, 4, 0]))
    assert (a.patron, a.adi) == (PATRON_GRUMOSO, 2.4) and a.cv2 == pytest.approx(0.6)
    b = patron(_serie([3, 4] * 6))
    assert (b.patron, b.adi) == (PATRON_REGULAR, 1.0) and b.cv2 == pytest.approx(0.022, abs=5e-4)
    c = patron(_serie([1, 10] * 6))
    assert c.patron == PATRON_ERRATICO and c.cv2 == pytest.approx(0.730, abs=5e-4)
    d = patron(_serie([5, 0] * 6))
    assert (d.patron, d.adi, d.cv2) == (PATRON_ESPORADICO, 2.0, 0.0)
    assert patron(_serie([5, 0, 0, 0] * 3)).patron == PATRON_INSUFICIENTE


@pytest.mark.criterio("RF-MOT-046.CA2")
def test_gd10_histeresis() -> None:
    mes1 = aplicar_histeresis("F-B", "F-A", None, 0)
    assert (mes1.aplicada, mes1.meses_repetida, mes1.en_observacion) == ("F-B", 1, True)
    assert aplicar_histeresis("F-B", "F-A", "F-A", 1).aplicada == "F-A"
    b = aplicar_histeresis("F-B", "F-C", "F-A", 1)
    assert (b.aplicada, b.candidata, b.meses_repetida) == ("F-B", "F-C", 1)
    assert aplicar_histeresis(None, "F-C", None, 0).aplicada == "F-C"


@pytest.mark.criterio("RF-MOT-044.CA3")
def test_gd32_sin_movimiento_y_stock_muerto() -> None:
    d = date(2026, 11, 4)
    base = {
        "fecha_datos": d,
        "primera_disp": date(2025, 1, 5),
        "inicio_historia": date(2025, 1, 1),
        "ultima_venta": date.fromordinal(d.toordinal() - 200),
        "stock": 12.0,
        "costo": 5000.0,
        "dias_censurados": frozenset(),
    }
    e = estados(**base)  # type: ignore[arg-type]
    assert (e.es_sin_movimiento, e.tramo, e.stock_muerto_clp, e.duv) == (True, 180, 60000.0, 200)
    quiebre = estados(**base | {"dias_censurados": frozenset({date(2026, 8, 3)})})  # type: ignore[arg-type]
    assert not quiebre.es_sin_movimiento  # (b) no se vendió porque no había
    viejo = estados(**base | {"ultima_venta": date.fromordinal(d.toordinal() - 400)})  # type: ignore[arg-type]
    assert viejo.tramo == 360


@pytest.mark.criterio("RF-MOT-044.CA2")
def test_nuevo_desde_la_primera_disponibilidad() -> None:
    comun: dict[str, object] = {
        "inicio_historia": date(2026, 1, 1),
        "ultima_venta": None,
        "stock": 3.0,
        "costo": 1.0,
        "dias_censurados": frozenset(),
    }
    nuevo = estados(fecha_datos=date(2026, 10, 20), primera_disp=date(2026, 9, 5), **comun)  # type: ignore[arg-type]
    assert nuevo.es_nuevo
    viejo = estados(fecha_datos=date(2026, 12, 20), primera_disp=date(2026, 9, 5), **comun)  # type: ignore[arg-type]
    assert not viejo.es_nuevo
    desde_inicio = estados(fecha_datos=date(2026, 3, 20), primera_disp=date(2026, 1, 10), **comun)  # type: ignore[arg-type]
    assert not desde_inicio.es_nuevo and desde_inicio.historia_meses == 2


@pytest.mark.criterio("RF-MOT-045.CA3")
def test_gd31_deteccion_y_validacion() -> None:
    d = date(2026, 10, 31)
    anio_viejo = [37.5] * 4 + [175.0] * 4 + [37.5] * 4  # nov-2024 a oct-2025: IC 0,70
    anio_nuevo = [43.75] * 4 + [162.5] * 4 + [43.75] * 4  # nov-2025 a oct-2026: IC 0,65
    meses = [(2024, 11), (2024, 12)] + [(2025, m) for m in range(1, 13)] + [(2026, m) for m in range(1, 11)]
    serie = dict(zip(meses, anio_viejo + anio_nuevo, strict=True))
    e = estacionalidad(serie, d, declarado=False)
    assert e.ic == pytest.approx((0.65, 0.70)) and e.candidato and not e.es_estacional
    assert e.temporada == (3, 4, 5, 6)
    plano = estacionalidad(dict.fromkeys(meses, 10.0), d, declarado=True)
    assert plano.no_validado and not plano.es_estacional  # (e) ESTACIONAL_NO_VALIDADO


@pytest.mark.criterio("RF-MOT-084.CA3")
def test_gd31_paso3_dd_de_temporada_y_fuera_de_ventana() -> None:
    cal = Calendario(feriados={date(2026, 9, 18): "irrenunciable", date(2026, 9, 19): "irrenunciable"})
    junio_2025 = cal.dias_habiles_mes(2025, 6)
    assert junio_2025 == 21  # lunes a viernes; 03 supone 20 (con un feriado)
    serie = {(2025, 6): 220.0 * junio_2025 / 20, (2026, 3): 22.0, (2026, 4): 22.0, (2026, 5): 22.0}
    serie |= {(2025, 3): 20.0, (2025, 4): 20.0, (2025, 5): 20.0}  # 66 / 60 = 1,1
    t = temporada_vigente(cal, (6, 7, 8, 9), serie, date(2026, 5, 29), 15, 10)
    assert t.en_ventana and t.factor == pytest.approx(1.1)
    assert t.dd_temporada == pytest.approx(12.1)
    fuera = temporada_vigente(cal, (6, 7, 8, 9), serie, date(2026, 11, 10), 15, 10)
    assert not fuera.en_ventana
    alto = temporada_vigente(
        cal,
        (6, 7, 8, 9),
        serie | {(2025, 3): 10.0, (2025, 4): 10.0, (2025, 5): 40.0, (2026, 3): 30.0, (2026, 4): 30.0, (2026, 5): 30.0},
        date(2026, 5, 29),
        15,
        10,
    )
    assert alto.factor == 1.3  # 90 / 60 = 1,5 se acota


@pytest.mark.criterio("RF-MOT-084.CA1", "RF-MOT-084.CA2")
def test_paso3_temporada_que_cruza_el_anio() -> None:
    """De diciembre a marzo: entre enero y marzo la temporada en curso empezó en diciembre del año anterior."""
    cal = Calendario()
    verano = (12, 1, 2, 3)
    enero = temporada_vigente(cal, verano, {}, date(2027, 1, 15), 15, 10)
    assert enero.en_ventana
    assert (enero.inicio, enero.fin) == (date(2026, 12, 1), date(2027, 3, 31))
    junio = temporada_vigente(cal, verano, {}, date(2027, 6, 15), 15, 10)
    assert not junio.en_ventana
    assert (junio.inicio, junio.fin) == (date(2027, 12, 1), date(2028, 3, 31))
    diciembre = temporada_vigente(cal, verano, {}, date(2027, 12, 15), 15, 10)
    assert diciembre.en_ventana
    assert (diciembre.inicio, diciembre.fin) == (date(2027, 12, 1), date(2028, 3, 31))
    # Una temporada dentro del año sigue igual: en abril la de este año; en agosto, la del año siguiente.
    abril = temporada_vigente(cal, (3, 4, 5), {}, date(2027, 4, 15), 15, 10)
    assert abril.en_ventana
    assert (abril.inicio, abril.fin) == (date(2027, 3, 1), date(2027, 5, 31))
    agosto = temporada_vigente(cal, (3, 4, 5), {}, date(2027, 8, 16), 15, 10)
    assert not agosto.en_ventana
    assert (agosto.inicio, agosto.fin) == (date(2028, 3, 1), date(2028, 5, 31))
