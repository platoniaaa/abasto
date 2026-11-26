"""Prueba con el pasado (spec 2026-11-25 de confianza, T5)."""

import copy
import math
import os
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta

import pytest

from abasto_motor.arbol import MOTIVO_FUERA_DEL_PLAN, NO_COMPRAR, Configuracion, Politica
from abasto_motor.calendario import Calendario, sumar_meses_fecha
from abasto_motor.demanda import HistoriaDia
from abasto_motor.motor import Entrada, Item, Proveedor
from abasto_motor.plazo import percentil
from abasto_motor.simulacion import (
    NO_EVALUABLE_FUERA_DEL_PLAN,
    NO_EVALUABLE_SIN_FOTO_INICIAL,
    TEXTO_INSUFICIENTE,
    EntradaSimulacion,
    entrada_simulacion,
    plazo_conservador,
    simular,
    stock_al_inicio,
)

CFG = Configuracion()
CAL = Calendario()
HASTA = date(2026, 10, 30)  # viernes
DESDE = sumar_meses_fecha(HASTA, -3)  # jueves 30-07
INICIO = date(2026, 1, 5)


def _dias(a: date, b: date) -> list[date]:
    return [a + timedelta(days=i) for i in range((b - a).days + 1)]


def _habiles(a: date, b: date) -> list[date]:
    return [d for d in _dias(a, b) if CAL.es_habil(d)]


def _proveedor(**c: object) -> Proveedor:
    base = Proveedor("v", "Proveedor Uno", plazo_declarado_dias_corridos=7.0, dias_pedido=frozenset({0}))
    return replace(base, **c)  # type: ignore[arg-type]


def _item(
    codigo: str = "P1",
    *,
    ventas: Callable[[date], float] = lambda d: 3.0,
    fotos: dict[date, float] | None = None,
    recepciones: dict[date, float] | None = None,
    **c: object,
) -> Item:
    historia = HistoriaDia(
        ventas_base={d: ventas(d) for d in _habiles(INICIO, HASTA) if ventas(d) > 0},
        fotos=fotos or {},
        recepciones=recepciones or {},
    )
    base = Item(codigo, "s", codigo, historia, None, proveedor_id="v", multiplo=1, moq=1, costo=1000.0)
    return replace(base, **c)  # type: ignore[arg-type]


def _entrada(*items: Item, proveedor: Proveedor | None = None, inicio: date = INICIO) -> Entrada:
    return Entrada(HASTA, items, {"v": proveedor or _proveedor()}, {"s": CAL}, inicio)


def _quiebre_real() -> Item:
    """Lo real: 30 u el 30-07 y 3 u diarias hasta agotarse; después 0 sin ventas el resto del período."""
    fotos: dict[date, float] = {DESDE: 30.0}
    stock = 30.0
    ventas: dict[date, float] = {}
    for d in _habiles(DESDE + timedelta(days=1), HASTA):
        v = min(3.0, stock)
        ventas[d] = v
        stock -= v
        fotos[d] = stock
    return _item(fotos=fotos, ventas=lambda d: ventas.get(d, 3.0 if d <= DESDE else 0.0))


def _sobrestock() -> Item:
    fotos = dict.fromkeys(_habiles(DESDE, HASTA), 500.0)
    return _item(fotos=fotos)


def test_menos_dias_sin_stock_que_lo_real() -> None:
    r = simular(entrada_simulacion(_entrada(_quiebre_real())), CFG)
    assert r.suficiente and r.texto_insuficiente is None
    (p,) = r.productos
    assert p.evaluable and p.dias_quiebre_real is not None and p.dias_quiebre_real > 40
    assert p.dias_quiebre_abasto < p.dias_quiebre_real
    assert p.pedidos_abasto > 0
    assert (r.dias_quiebre_real, r.dias_quiebre_abasto) == (p.dias_quiebre_real, p.dias_quiebre_abasto)


def test_menos_plata_inmovilizada_con_sobrestock_real() -> None:
    r = simular(entrada_simulacion(_entrada(_sobrestock())), CFG)
    (p,) = r.productos
    assert p.inmovilizado_promedio_real_clp == pytest.approx(500 * 1000.0)
    assert p.inmovilizado_promedio_abasto_clp < (p.inmovilizado_promedio_real_clp or 0)
    assert p.pedidos_abasto == 0  # con 500 u no pide nada en 3 meses
    assert r.inmovilizado_abasto_clp < r.inmovilizado_real_clp


def test_no_mira_el_futuro() -> None:
    corte = date(2026, 9, 14)  # lunes, día de pedido
    base = _item(fotos={DESDE: 20.0})
    otra = _item(fotos={DESDE: 20.0}, ventas=lambda d: 3.0 if d <= corte else 40.0)
    uno = simular(entrada_simulacion(_entrada(base)), CFG).productos[0]
    dos = simular(entrada_simulacion(_entrada(otra)), CFG).productos[0]
    antes_uno = [p for p in uno.pedidos if p.fecha <= corte]
    antes_dos = [p for p in dos.pedidos if p.fecha <= corte]
    assert antes_uno and antes_uno == antes_dos
    assert uno.pedidos != dos.pedidos  # después del corte sí cambia: ve las ventas nuevas


def test_decide_en_los_dias_de_pedido_del_proveedor() -> None:
    (p,) = simular(entrada_simulacion(_entrada(_item(fotos={DESDE: 20.0}))), CFG).productos
    assert p.pedidos and all(x.fecha.weekday() == 0 for x in p.pedidos)


def test_el_stock_inicial_nunca_sale_de_una_foto_posterior() -> None:
    item = _item(fotos={DESDE - timedelta(days=3): 12.0, DESDE + timedelta(days=1): 99.0})
    assert stock_al_inicio([item], DESDE) == {("P1", "s"): 12.0}
    lejos = _item(fotos={DESDE - timedelta(days=8): 12.0, DESDE + timedelta(days=1): 99.0})
    assert stock_al_inicio([lejos], DESDE) == {}
    exacta = _item(fotos={DESDE - timedelta(days=3): 12.0, DESDE: 15.0})
    assert stock_al_inicio([exacta], DESDE) == {("P1", "s"): 15.0}


def test_la_llegada_usa_el_p80_de_los_plazos_medidos_hasta_ese_dia() -> None:
    antes = [(date(2026, 3, 2), x) for x in (2.0, 4.0, 6.0, 8.0, 10.0)]
    despues = [(date(2026, 9, 1), 30.0)]
    prov = _proveedor(plazos_fechados={"s": [*antes, *despues]})
    primero = date(2026, 8, 3)
    assert plazo_conservador(prov, "s", CAL, primero) == math.ceil(percentil([2, 4, 6, 8, 10], 0.8)) == 9
    assert plazo_conservador(prov, "s", CAL, date(2026, 9, 7)) == math.ceil(percentil([2, 4, 6, 8, 10, 30], 0.8))
    (p,) = simular(entrada_simulacion(_entrada(_item(fotos={DESDE: 5.0}), proveedor=prov)), CFG).productos
    pedido = p.pedidos[0]
    assert pedido.fecha == primero and pedido.plazo_dias_habiles == 9
    assert pedido.llegada == CAL.sumar_habiles(primero, 9)


def test_sin_plazos_medidos_usa_el_declarado_y_si_no_el_por_defecto() -> None:
    assert plazo_conservador(_proveedor(), "s", CAL, date(2026, 8, 3)) == 5  # 7 días corridos desde un lunes
    assert plazo_conservador(_proveedor(plazo_declarado_dias_corridos=None), "s", CAL, date(2026, 8, 3)) == 10
    assert plazo_conservador(None, "s", CAL, date(2026, 8, 3)) == 10


def test_sin_oc_registradas_no_sabe_los_pedidos_reales() -> None:
    r = simular(entrada_simulacion(_entrada(_quiebre_real())), CFG)
    assert r.pedidos_reales is None and r.productos[0].pedidos_reales is None


def test_con_oc_registradas_cuenta_las_del_periodo() -> None:
    envios = [date(2026, 6, 1), date(2026, 8, 10), date(2026, 9, 14)]
    prov = _proveedor(envios_oc={"s": envios})
    r = simular(entrada_simulacion(_entrada(_quiebre_real(), proveedor=prov)), CFG)
    assert r.pedidos_reales == 2  # la de junio es de antes del período
    assert r.productos[0].pedidos_reales == 0


def test_historia_insuficiente() -> None:
    r = simular(entrada_simulacion(_entrada(_sobrestock(), inicio=date(2026, 6, 1))), CFG)
    assert not r.suficiente and r.productos == []
    assert r.texto_insuficiente == (
        "Todavía no tengo historia suficiente para probar con el pasado: necesito al menos 6 meses de ventas y una foto de "
        "stock de hace 3 meses. Súbelos y lo hago."
    )
    assert r.texto_insuficiente == TEXTO_INSUFICIENTE.format(meses=6)


def test_sin_fotos_al_inicio_en_la_mitad_no_alcanza() -> None:
    a = _item("A", fotos={DESDE: 30.0})
    b = _item("B", fotos={})
    c = _item("C", fotos={})
    r = simular(entrada_simulacion(_entrada(a, b, c)), CFG)
    assert not r.suficiente and r.texto_insuficiente is not None
    assert {p.codigo: p.motivo_no_evaluable for p in r.productos} == {
        "B": NO_EVALUABLE_SIN_FOTO_INICIAL,
        "C": NO_EVALUABLE_SIN_FOTO_INICIAL,
    }


def test_fuera_del_plan_no_se_simula() -> None:
    fuera = Politica(modo=NO_COMPRAR, origen_modo="producto", motivo=MOTIVO_FUERA_DEL_PLAN)
    a = _sobrestock()
    b = replace(_item("B", fotos={DESDE: 10.0}, ventas=lambda d: 2.0), politica=fuera)
    r = simular(entrada_simulacion(_entrada(a, b)), CFG)
    assert r.suficiente and r.n_evaluables == 1 and r.n_total == 2
    nb = next(p for p in r.productos if p.codigo == "B")
    assert not nb.evaluable and nb.motivo_no_evaluable == NO_EVALUABLE_FUERA_DEL_PLAN and nb.pedidos == ()


def test_pocas_fotos_no_cuenta_los_dias_sin_stock_reales() -> None:
    item = _item(fotos={DESDE: 300.0, HASTA: 30.0})
    (p,) = simular(entrada_simulacion(_entrada(item)), CFG).productos
    assert p.dias_quiebre_real is None
    assert p.inmovilizado_promedio_real_clp is not None  # interpolado entre las dos fotos
    assert 30 * 1000 < p.inmovilizado_promedio_real_clp < 300 * 1000


def test_respeta_el_maximo_de_productos_y_solo_simula_a_y_b() -> None:
    caros = [_item(f"A{i}", fotos={DESDE: 30.0}, costo=10_000.0) for i in range(4)]
    barato = _item("Z", fotos={DESDE: 30.0}, costo=1.0)
    r = simular(entrada_simulacion(_entrada(*caros, barato)), replace(CFG, simulacion_max_productos=3))
    assert r.n_total == 3 and {p.codigo for p in r.productos} <= {"A0", "A1", "A2", "A3"}


def test_determinista_y_no_cambia_la_entrada() -> None:
    e = entrada_simulacion(_entrada(_quiebre_real(), _sobrestock()))
    copia = copy.deepcopy(e)
    assert simular(e, CFG) == simular(e, CFG)
    assert e == copia


def test_entrada_simulacion_tres_meses() -> None:
    e = entrada_simulacion(_entrada(_sobrestock()))
    assert isinstance(e, EntradaSimulacion) and (e.desde, e.hasta) == (DESDE, HASTA)


@pytest.mark.skipif(os.environ.get("ABASTO_PRUEBAS_LENTAS") != "1", reason="lenta: ABASTO_PRUEBAS_LENTAS=1 y correrla sola")
def test_rendimiento_300_productos_en_menos_de_30_segundos() -> None:
    def ventas(i: int) -> Callable[[date], float]:
        return lambda _d: 1.0 + i % 5

    items = [_item(f"P{i:03d}", fotos={DESDE: 20.0 + i % 7}, ventas=ventas(i)) for i in range(300)]
    inicio = time.perf_counter()
    r = simular(entrada_simulacion(_entrada(*items)), CFG)
    assert r.suficiente and r.n_total <= 300
    assert time.perf_counter() - inicio < 30
