"""Fecha esperada y gracia de RF-COM-020 en días hábiles (compras/plazo_oc.py)."""

from datetime import date

from abasto_api.compras.plazo_oc import Plazos, gracia
from abasto_motor.calendario import Calendario
from abasto_motor.motor import Proveedor

LUNES = date(2026, 11, 2)


def _plazos(declarado: float | None = 7, feriados: dict[date, str] | None = None) -> Plazos:
    cal = Calendario(feriados=feriados or {})
    prov = Proveedor(id="p", nombre="P", plazo_declarado_dias_corridos=declarado)
    return Plazos({"s": cal}, {"p": prov}, LUNES)


def test_gracia_es_el_maximo_entre_el_minimo_y_la_fraccion_del_plazo() -> None:
    assert gracia(5) == 3
    assert gracia(20) == 4
    assert gracia(16) == 4  # 3,2 sube a 4


def test_fecha_esperada_cuenta_dias_habiles_de_la_sucursal() -> None:
    # 7 corridos desde el lunes 2 son 5 hábiles: lunes 9.
    assert _plazos().fecha_esperada("p", "s", LUNES) == date(2026, 11, 9)
    # Con feriado el miércoles 4 son 4 hábiles (L = 4) y, saltando el feriado, la fecha sigue siendo el lunes 9.
    con_feriado = _plazos(feriados={date(2026, 11, 4): "nacional"})
    assert con_feriado.l_vigente("p", "s") == 4
    assert con_feriado.fecha_esperada("p", "s", LUNES) == date(2026, 11, 9)


def test_sin_proveedor_usa_el_plazo_por_defecto() -> None:
    assert _plazos().fecha_esperada("otro", "s", LUNES) == date(2026, 11, 16)  # 10 hábiles


def test_atrasada_solo_despues_de_la_gracia() -> None:
    p = _plazos()
    base = date(2026, 11, 9)  # lunes; gracia 3 hábiles → jueves 12
    assert not p.es_atrasada("p", "s", base, date(2026, 11, 12))
    assert p.es_atrasada("p", "s", base, date(2026, 11, 13))
