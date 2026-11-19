"""Calendario hábil y plazos, con los casos dorados de 03 §3.20 (GD-01, GD-02, GD-17 a GD-19, GD-53, GD-64)."""

from datetime import date

import pytest

from abasto_motor.calendario import (
    Calendario,
    Feriado,
    feriados_de_sucursal,
    meses_cerrados,
    oportunidades,
    plazo_habil_desde_corridos,
)
from abasto_motor.plazo import (
    FUENTE_DECLARADO,
    FUENTE_DEFECTO,
    FUENTE_MEDIDO_PROVEEDOR,
    FUENTE_MEDIDO_SUCURSAL,
    PlazoMedido,
    lt_oc,
    plazo_medido,
    plazo_vigente,
)

# Calendario de prueba de 03 RF-MOT-160.CA3: lunes a viernes, feriados irrenunciables el 18 y el 19-09-2026.
PRUEBA = Calendario(feriados={date(2026, 9, 18): "irrenunciable", date(2026, 9, 19): "irrenunciable"})
LUNES, JUEVES = 0, 3


@pytest.mark.criterio("RF-MOT-010.CA7")
def test_gd01_dia_habil_y_plazo() -> None:
    assert not PRUEBA.es_habil(date(2026, 9, 18))
    assert PRUEBA.dias_habiles_mes(2026, 9) == 21
    assert PRUEBA.duracion(date(2026, 9, 14), date(2026, 9, 22)) == 5  # el prototipo daba 8 días corridos


@pytest.mark.criterio("RF-MOT-010.CA7")
def test_gd01_variantes() -> None:
    abre = Calendario(feriados=PRUEBA.feriados, abre_feriados=True)
    assert not abre.es_habil(date(2026, 9, 18))  # (a) irrenunciable sigue cerrado
    assert abre.dias_habiles_mes(2026, 9) == 21
    nacional = Calendario(feriados={date(2026, 9, 18): "nacional", date(2026, 9, 19): "irrenunciable"}, abre_feriados=True)
    assert nacional.es_habil(date(2026, 9, 18))  # (b)
    assert nacional.dias_habiles_mes(2026, 9) == 22
    assert nacional.duracion(date(2026, 9, 14), date(2026, 9, 22)) == 6
    cerrado = Calendario(feriados=PRUEBA.feriados, dias_especiales_empresa={date(2026, 9, 16): True})
    assert not cerrado.es_habil(date(2026, 9, 16))  # (c)
    assert cerrado.dias_habiles_mes(2026, 9) == 20
    assert cerrado.duracion(date(2026, 9, 14), date(2026, 9, 22)) == 4
    abierta = Calendario(
        feriados=PRUEBA.feriados,
        dias_especiales_empresa={date(2026, 9, 16): True},
        dias_especiales_sucursal={date(2026, 9, 16): False},
    )
    assert abierta.es_habil(date(2026, 9, 16))  # (d) gana el día especial de la sucursal
    assert abierta.dias_habiles_mes(2026, 9) == 21


@pytest.mark.criterio("RF-MOT-012.CA3")
def test_gd53_envio_en_dia_no_habil() -> None:
    assert PRUEBA.duracion(date(2026, 9, 12), date(2026, 9, 15)) == 1
    rev = oportunidades(PRUEBA, date(2026, 9, 15))
    assert (rev.revision, rev.espera, rev.por_defecto) == (5, 0, True)


@pytest.mark.criterio("RF-MOT-013.CA4")
def test_gd02_dias_de_pedido_lunes_y_jueves() -> None:
    a = oportunidades(PRUEBA, date(2026, 9, 15), dias_semana=frozenset({LUNES, JUEVES}))
    assert (a.o1, a.espera, a.o2, a.revision) == (date(2026, 9, 17), 1, date(2026, 9, 21), 1)
    assert a.espera + a.revision + 5 == 7
    b = oportunidades(PRUEBA, date(2026, 9, 11), dias_semana=frozenset({LUNES, JUEVES}))
    assert (b.o1, b.espera, b.o2, b.revision) == (date(2026, 9, 14), 0, date(2026, 9, 17), 3)
    assert b.espera + b.revision + 5 == 8


@pytest.mark.criterio("RF-MOT-013.CA8")
def test_gd64_cada_diez_dias_habiles() -> None:
    a = oportunidades(PRUEBA, date(2026, 9, 15), cada_dias_habiles=10, ancla=date(2026, 9, 7))
    assert (a.o1, a.espera, a.o2, a.revision) == (date(2026, 9, 22), 3, date(2026, 10, 6), 10)
    b = oportunidades(PRUEBA, date(2026, 9, 15), cada_dias_habiles=10)
    assert (b.o1, b.espera, b.o2, b.revision) == (date(2026, 9, 16), 0, date(2026, 10, 1), 10)


def test_minimo_maximo_revisa_a_diario() -> None:
    rev = oportunidades(PRUEBA, date(2026, 9, 17), minimo_maximo=True)
    assert (rev.o1, rev.espera, rev.revision) == (date(2026, 9, 21), 0, 1)


def test_sumar_habiles_en_ambos_sentidos() -> None:
    assert PRUEBA.sumar_habiles(date(2026, 9, 17), 1) == date(2026, 9, 21)
    assert PRUEBA.dh(date(2026, 9, 10), date(2026, 9, 17)) == 5
    assert PRUEBA.sumar_habiles(date(2026, 9, 17), -5) == date(2026, 9, 10)
    assert PRUEBA.sumar_habiles(date(2026, 9, 21), -1) == date(2026, 9, 17)
    for n in (-12, -3, 3, 12):
        d = PRUEBA.sumar_habiles(date(2026, 9, 21), n)
        assert (PRUEBA.dh(date(2026, 9, 21), d) if n > 0 else PRUEBA.dh(d, date(2026, 9, 21))) == abs(n)


def test_h_anio_con_los_meses_cerrados() -> None:
    assert meses_cerrados(date(2026, 11, 4), 2) == [(2026, 9), (2026, 10)]
    assert meses_cerrados(date(2026, 10, 31), 1) == [(2026, 10)]
    lunes_a_viernes = Calendario()
    esperado = sum(lunes_a_viernes.dias_habiles_mes(a, m) for a, m in meses_cerrados(date(2026, 11, 4), 12))
    assert lunes_a_viernes.h_anio(date(2026, 11, 4)) == esperado == 260
    assert PRUEBA.dias_habiles_mes(2026, 9, desde=date(2026, 9, 21)) == 8


@pytest.mark.criterio("RNF-MOT-003.CA2")
def test_lunes_a_jueves_no_coincide_con_dias_corridos() -> None:
    cuatro = Calendario(dias_semana=frozenset({0, 1, 2, 3}))
    assert cuatro.duracion(date(2026, 9, 14), date(2026, 9, 22)) == 5  # 8 en días corridos
    assert cuatro.dias_habiles_mes(2026, 9) == 18  # 30 días corridos
    assert plazo_habil_desde_corridos(cuatro, date(2026, 9, 14), 7) == 4


def test_feriados_por_sucursal() -> None:
    feriados = [
        Feriado(date(2026, 9, 18), "irrenunciable"),
        Feriado(date(2026, 6, 7), "regional", "CL-AP"),
        Feriado(date(2026, 8, 20), "regional", "CL-BI", "Chillán"),
    ]
    assert feriados_de_sucursal(feriados, "CL-RM") == {date(2026, 9, 18): "irrenunciable"}
    assert date(2026, 6, 7) in feriados_de_sucursal(feriados, "CL-AP")
    assert date(2026, 8, 20) not in feriados_de_sucursal(feriados, "CL-BI", "Bulnes")
    assert date(2026, 8, 20) in feriados_de_sucursal(feriados, "CL-BI", "Chillán")


@pytest.mark.criterio("RF-MOT-010.CA4")
def test_calendario_incompleto() -> None:
    cal = Calendario(anios_con_feriados=frozenset({2026}))
    assert not cal.calendario_incompleto(date(2026, 1, 1), date(2026, 12, 31))
    assert cal.calendario_incompleto(date(2026, 1, 1), date(2027, 1, 5))


@pytest.mark.criterio("RF-MOT-051.CA2")
def test_gd17_mediana_y_variabilidad() -> None:
    m = plazo_medido([8, 9, 9, 10, 10, 11, 12, 15, 20, 25])
    assert m is not None
    assert (m.mediana, m.n, m.excluidas) == (10.5, 10, 0)
    assert m.p90 == pytest.approx(20.5)
    assert m.sigma == pytest.approx(5.547, abs=5e-4)
    assert m.cv == pytest.approx(0.430, abs=5e-4)


@pytest.mark.criterio("RF-MOT-050.CA4")
def test_gd18_errores_y_atipicos() -> None:
    m = plazo_medido([0, 2, 3, 3, 4, 5, 12])
    assert m is not None
    assert (m.mediana, m.n, m.excluidas) == (3.0, 5, 1)
    assert lt_oc([(60, 4), (40, 9)]) == pytest.approx(6.0)
    assert lt_oc([(10, 0)]) is None


@pytest.mark.criterio("RF-MOT-051.CA3")
def test_gd19_abiertas_y_jerarquia() -> None:
    a = plazo_medido([4, 5, 6], [10])
    assert a is not None and (a.mediana, a.n, a.n_abiertas) == (5.5, 3, 1)
    assert plazo_medido([4, 5, 6], [5]) == PlazoMedido(5, 3, 1.0, 5.8, 0.2, 0, 0)  # edad ≤ M: no entra
    assert plazo_vigente(a, None, 15).fuente == FUENTE_MEDIDO_SUCURSAL
    dos = plazo_medido([4, 6])
    siete = plazo_medido([4, 5, 5, 6, 6, 7, 8])
    assert plazo_vigente(dos, siete, 15).fuente == FUENTE_MEDIDO_PROVEEDOR
    assert plazo_vigente(None, None, 15).fuente == FUENTE_DECLARADO
    assert plazo_vigente(None, None, None) == plazo_vigente(None, None, 0)
    assert (plazo_vigente(None, None, None).dias_habiles, plazo_vigente(None, None, None).fuente) == (10, FUENTE_DEFECTO)
