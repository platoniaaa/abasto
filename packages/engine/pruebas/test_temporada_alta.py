"""Meses fuertes de productos de todo el año (decisión del fundador del 26-11-2026; spec 2026-11-27-temporadas).

Comprar antes de la fecha especial y no sobrecomprar después; medido con 12 meses o más, declarado con menos; candidato
para que Abastín pregunte. Calendario sin feriados (lunes a viernes) para que cada día hábil venda lo mismo.
"""

import math
import random
from dataclasses import replace
from datetime import date, timedelta
from typing import Any

import pytest

from abasto_motor.calendario import Calendario
from abasto_motor.demanda import HistoriaDia
from abasto_motor.motor import Entrada, Item, Proveedor, calcular
from abasto_motor.temporada_alta import (
    FECHAS_ESPECIALES_CHILE,
    SEMANA_SANTA,
    FechaEspecial,
    Marca,
    cola_binomial_negativa,
    cola_inferior_binomial_negativa,
    cola_poisson,
    fechas_por_mes,
    leer_meses,
    pascua,
)

CAL = Calendario()
INICIO = date(2024, 11, 1)


def _ventas(hasta: date, base: float, fuertes: dict[int, float], desde: date = INICIO) -> dict[date, float]:
    """`base` por día hábil; en los meses de `fuertes`, esa venta por día hábil."""
    salida = {}
    d = desde
    while d <= hasta:
        if CAL.es_habil(d):
            salida[d] = fuertes.get(d.month, base)
        d += timedelta(days=1)
    return salida


def _fila(
    d: date,
    *,
    fuertes: dict[int, float] | None = None,
    desde: date = INICIO,
    base: float = 2.0,
    fechas: tuple[FechaEspecial, ...] = FECHAS_ESPECIALES_CHILE,
    **campos: object,
) -> dict[str, Any]:
    historia = HistoriaDia(ventas_base=_ventas(d, base, fuertes if fuertes is not None else {9: 6.0}, desde))
    item = Item("p", "s", "PIP-1", historia, 0.0, proveedor_id="v", multiplo=1, moq=1, costo=1000.0)
    item = replace(item, **campos)  # type: ignore[arg-type]
    prov = Proveedor("v", "Viña del Valle", plazo_declarado_dias_corridos=14)
    (f,) = calcular(Entrada(d, [item], {"v": prov}, {"s": CAL}, desde, fechas_especiales=fechas))
    return f


def test_sin_marca_el_calculo_no_cambia() -> None:
    f = _fila(date(2026, 8, 20), meses_alta=())
    assert f["temporada_alta"] is None or not f["temporada_alta"]["aplicados"]
    assert f["dd"] == pytest.approx(f["dd_historica"])


def test_medido_compra_antes_del_mes_fuerte() -> None:
    sin = _fila(date(2026, 8, 20))
    con = _fila(date(2026, 8, 20), meses_alta=(9,))
    alta = con["temporada_alta"]
    (mes,) = alta["aplicados"]
    assert (mes["mes"], mes["fuente"], mes["factor"]) == (9, "medido", pytest.approx(3.0))
    assert mes["fechas"] == ["Fiestas Patrias"]
    assert alta["dd_base"] == pytest.approx(2.0)
    # El intervalo de protección (espera + revisión + plazo) entra en septiembre: la DD del pedido sube.
    assert con["dd"] > alta["dd_base"]
    assert con["sugerido"] > sin["sugerido"]
    assert any(p["codigo_paso"] == "TEMPORADA_ALTA" for p in con["explicacion_pasos"])


def test_medido_no_sobrecompra_despues_del_mes_fuerte() -> None:
    # 20-10: septiembre está en la media de 6 meses; sin la marca la DD queda inflada por el mes fuerte.
    sin = _fila(date(2026, 10, 20))
    con = _fila(date(2026, 10, 20), meses_alta=(9,))
    assert sin["dd"] > 2.0
    assert con["dd"] == pytest.approx(2.0)
    assert con["sugerido"] < sin["sugerido"]
    texto = next(p["texto"] for p in con["explicacion_pasos"] if p["codigo_paso"] == "TEMPORADA_ALTA")
    assert "para no comprar de más" in texto


def test_declarado_con_menos_de_12_meses_usa_el_factor_declarado() -> None:
    desde = date(2026, 3, 2)
    f = _fila(date(2026, 8, 20), desde=desde, fuertes={}, meses_alta=(9,), factor_alta_declarado=2.5)
    (mes,) = f["temporada_alta"]["aplicados"]
    assert (mes["fuente"], mes["factor"]) == ("declarado", pytest.approx(2.5))
    assert "TEMPORADA_ALTA_DECLARADA" in f["banderas"]
    assert f["dd"] > f["temporada_alta"]["dd_base"]


def test_declarado_sin_factor_y_sin_historia_pregunta_y_no_cambia() -> None:
    f = _fila(date(2026, 8, 20), desde=date(2026, 3, 2), fuertes={}, meses_alta=(9,))
    assert "TEMPORADA_ALTA_SIN_FACTOR" in f["banderas"]
    assert not f["temporada_alta"]["aplicados"]
    assert f["dd"] == pytest.approx(f["dd_historica"])
    assert f["temporada_alta"]["preguntas"]


def test_declarado_que_los_datos_no_muestran_no_se_usa() -> None:
    f = _fila(date(2026, 8, 20), fuertes={}, meses_alta=(9,), factor_alta_declarado=3.0)
    assert "TEMPORADA_ALTA_NO_VALIDADA" in f["banderas"]
    assert not f["temporada_alta"]["aplicados"]
    assert f["dd"] == pytest.approx(2.0)


def test_candidato_sin_marca_no_cambia_la_cantidad_y_pregunta() -> None:
    f = _fila(date(2026, 8, 20))
    assert "TEMPORADA_ALTA_CANDIDATA" in f["banderas"]
    (cand,) = f["temporada_alta"]["candidatos"]
    assert (cand["mes"], cand["factor"]) == (9, pytest.approx(3.0))
    assert not f["temporada_alta"]["aplicados"]
    assert "septiembre" in f["temporada_alta"]["preguntas"][0]


def test_estacional_puro_no_usa_meses_fuertes() -> None:
    f = _fila(date(2026, 8, 20), fuertes={9: 4.0, 10: 4.0, 11: 4.0, 12: 4.0}, base=0.0, meses_alta=(9,),
              es_estacional_declarado=True)  # fmt: skip
    assert f["dd_temporada"] is not None  # en la ventana de compra de su temporada (Paso 3)
    assert f["temporada_alta"] is None and not f["usa_temporada_alta"]


def test_calendario_de_chile_y_lectura_de_meses() -> None:
    por_mes = fechas_por_mes(FECHAS_ESPECIALES_CHILE)
    assert por_mes[9] == ("Fiestas Patrias",)
    propias = (*FECHAS_ESPECIALES_CHILE, FechaEspecial("Aniversario de la comuna", 11))
    assert leer_meses("sep, Diciembre", propias) == Marca((9, 12), (), None)
    # Una fecha queda como fecha (con el nombre del calendario), para que siga al calendario si la empresa la mueve.
    assert leer_meses("fiestas patrias x2", propias) == Marca((), ("Fiestas Patrias",), 2.0)
    assert leer_meses("Aniversario de la comuna (x 1,5)", propias) == Marca((), ("Aniversario de la comuna",), 1.5)
    assert leer_meses("9 y 12, navidad y año nuevo", propias) == Marca((9, 12), ("Navidad y Año Nuevo",), None)
    with pytest.raises(ValueError, match="carnaval"):
        leer_meses("carnaval", propias)


def test_declarado_menor_que_el_alza_real_no_compra_mas_que_sin_marcar() -> None:
    # Hallazgo 27-11: parte en marzo de 2026, D = 20-10-2026, septiembre vende 4 veces la base y declaró x1,5.
    d, desde = date(2026, 10, 20), date(2026, 3, 2)
    sin = _fila(d, desde=desde, fuertes={9: 8.0})
    con = _fila(d, desde=desde, fuertes={9: 8.0}, meses_alta=(9,), factor_alta_declarado=1.5)
    assert con["dd"] <= sin["dd"]
    assert con["sugerido"] <= sin["sugerido"]
    # Septiembre ya se vio: se saca el alza que se vio (4 veces), no la declarada.
    (mes,) = con["temporada_alta"]["aplicados"]
    assert mes["descuento"] == pytest.approx(4.0)
    assert con["dd"] == pytest.approx(2.0)


@pytest.mark.parametrize("veces", [6, 10])
def test_el_tope_no_limita_lo_que_se_descuenta_despues(veces: int) -> None:
    # Hallazgo 27-11: con septiembre x6 o x10 marcado, después del peak la DD base vuelve a la normal (2), no queda inflada.
    d = date(2026, 10, 20)
    sin = _fila(d, fuertes={9: 2.0 * veces})
    con = _fila(d, fuertes={9: 2.0 * veces}, meses_alta=(9,))
    (mes,) = con["temporada_alta"]["aplicados"]
    assert mes["factor"] == pytest.approx(4.0)  # para comprar antes, con tope
    assert mes["descuento"] == pytest.approx(veces)  # para no sobrecomprar después, sin tope
    assert con["temporada_alta"]["dd_base"] == pytest.approx(2.0)
    assert con["sugerido"] < sin["sugerido"]


def _poisson(r: random.Random, lam: float) -> int:
    limite, k, prod = math.exp(-lam), 0, 1.0
    while True:
        prod *= r.random()
        if prod <= limite:
            return k
        k += 1


def _items_poisson(r: random.Random, n: int, tasa: float, hasta: date, desde: date, alza: dict[int, float]) -> list[Item]:
    salida = []
    for i in range(n):
        ventas: dict[date, float] = {}
        d = desde
        while d <= hasta:
            if CAL.es_habil(d) and (q := _poisson(r, tasa * alza.get(d.month, 1.0))):
                ventas[d] = float(q)
            d += timedelta(days=1)
        salida.append(Item(f"p{i}", "s", f"C{i}", HistoriaDia(ventas_base=ventas), 0.0, proveedor_id="v", costo=1000.0))
    return salida


def _candidatos(items: list[Item], d: date, desde: date) -> int:
    prov = Proveedor("v", "Viña del Valle", plazo_declarado_dias_corridos=14)
    filas = calcular(Entrada(d, items, {"v": prov}, {"s": CAL}, desde))
    return sum("TEMPORADA_ALTA_CANDIDATA" in f["banderas"] for f in filas)


def test_venta_plana_de_poco_movimiento_no_queda_como_candidata() -> None:
    # Hallazgo 27-11: con venta Poisson plana (sin temporada) salían candidatos 17 a 55 de 60 productos por nivel.
    r = random.Random(20261127)
    d, desde = date(2026, 8, 20), date(2024, 10, 1)
    falsos = sum(_candidatos(_items_poisson(r, 40, tasa, d, desde, {}), d, desde) for tasa in (0.05, 0.2, 0.5, 1.0, 3.0))
    assert falsos <= 2  # de 200
    # Un alza de verdad (septiembre x2 con una venta al día) sí se pregunta en la mayoría.
    assert _candidatos(_items_poisson(r, 40, 1.0, d, desde, {9: 2.0}), d, desde) >= 20


def test_mes_marcado_con_alza_de_puro_ruido_no_se_aplica() -> None:
    # Poca venta: unas 3 unidades en septiembre contra unas 2 de un mes normal no bastan para comprar de más antes.
    f = _fila(date(2026, 8, 20), base=0.1, fuertes={9: 0.15}, meses_alta=(9,))
    assert not f["temporada_alta"]["aplicados"]
    assert "TEMPORADA_ALTA_NO_VALIDADA" in f["banderas"]


def _items_dispersos(
    r: random.Random,
    n: int,
    tasa: float,
    hasta: date,
    desde: date,
    alza: dict[int, float],
    *,
    sd_mes: float = 0.0,
    forma_dia: float | None = None,
) -> list[Item]:
    """Venta con más variación que Poisson: cada mes multiplica la tasa por un lognormal de media 1 (`sd_mes`) y cada día por
    un gamma de media 1 (`forma_dia`)."""
    salida = []
    for i in range(n):
        ventas: dict[date, float] = {}
        mult: dict[tuple[int, int], float] = {}
        d = desde
        while d <= hasta:
            clave = (d.year, d.month)
            if clave not in mult:
                mult[clave] = math.exp(r.gauss(0.0, sd_mes) - sd_mes**2 / 2)
            if CAL.es_habil(d):
                lam = tasa * alza.get(d.month, 1.0) * mult[clave]
                if forma_dia is not None:
                    lam *= r.gammavariate(forma_dia, 1 / forma_dia)
                if q := _poisson(r, lam):
                    ventas[d] = float(q)
            d += timedelta(days=1)
        salida.append(Item(f"p{i}", "s", f"C{i}", HistoriaDia(ventas_base=ventas), 0.0, proveedor_id="v", costo=1000.0))
    return salida


def test_cola_binomial_negativa() -> None:
    # Sin dispersión es la de Poisson; con dispersión, la misma venta es más probable.
    assert cola_binomial_negativa(20, 10.0, 0.0) == pytest.approx(cola_poisson(20, 10.0))
    assert cola_binomial_negativa(20, 10.0, 0.1) > cola_poisson(20, 10.0)
    assert cola_binomial_negativa(8, 10.0, 0.5) == 1.0
    # Contra la suma directa de la función de probabilidad (r = 2, q = 10 / 12).
    r_, q = 2.0, 10 / 12
    pmf = [(1 - q) ** r_]
    for k in range(29):
        pmf.append(pmf[-1] * (k + r_) / (k + 1) * q)
    assert cola_binomial_negativa(30, 10.0, 0.5) == pytest.approx(1 - sum(pmf), rel=1e-9)


def _aplicados(items: list[Item], d: date, desde: date, mes: int) -> int:
    prov = Proveedor("v", "Viña del Valle", plazo_declarado_dias_corridos=14)
    marcados = [replace(i, meses_alta=(mes,)) for i in items]
    filas = calcular(Entrada(d, marcados, {"v": prov}, {"s": CAL}, desde))
    return sum(bool(f["temporada_alta"] and f["temporada_alta"]["aplicados"]) for f in filas)


def test_venta_plana_que_varia_entre_meses_no_queda_como_candidata() -> None:
    # Revisión del 28-11: con la cola de Poisson, venta plana con variación normal entre meses (lognormal sd 0,3) o entre
    # días (gamma de forma 0,5 o 1) dejaba como candidatos 11 a 23 de 60 productos a 3 o 10 por día.
    r = random.Random(20261128)
    d, desde = date(2026, 8, 20), date(2024, 10, 1)
    casos = [({"sd_mes": 0.3}, 3.0), ({"sd_mes": 0.3}, 10.0), ({"forma_dia": 1.0}, 3.0), ({"forma_dia": 0.5}, 3.0)]
    falsos = [_candidatos(_items_dispersos(r, 60, tasa, d, desde, {}, **kw), d, desde) for kw, tasa in casos]
    assert max(falsos) <= 3  # de 60 en cada caso
    # Un mes marcado de un producto plano tampoco se usa medido por la sola variación entre meses.
    assert _aplicados(_items_dispersos(r, 60, 3.0, d, desde, {}, sd_mes=0.3), d, desde, 9) <= 6
    # Un alza de verdad todavía se ve: septiembre x3 con variación entre meses se pregunta en buena parte y, marcado, se usa.
    assert _candidatos(_items_dispersos(r, 40, 3.0, d, desde, {9: 3.0}, sd_mes=0.3), d, desde) >= 10
    assert _aplicados(_items_dispersos(r, 40, 3.0, d, desde, {9: 3.0}, sd_mes=0.3), d, desde, 9) >= 34


def _candidatos_mes(items: list[Item], d: date, desde: date, mes: int) -> int:
    prov = Proveedor("v", "Viña del Valle", plazo_declarado_dias_corridos=14)
    filas = calcular(Entrada(d, items, {"v": prov}, {"s": CAL}, desde))
    return sum(bool(f["temporada_alta"]) and any(c["mes"] == mes for c in f["temporada_alta"]["candidatos"]) for f in filas)


def test_dos_o_tres_alzas_sin_marcar_no_se_tapan_entre_si() -> None:
    # Revisión del 28-11 (ronda 2): φ se medía con los otros meses normales, donde entraba la otra alza sin marcar; con
    # septiembre x3 y diciembre x3 (Fiestas Patrias y Navidad) ninguno se preguntaba (0 de 40; con Poisson, 40 de 40).
    r = random.Random(20261128)
    d, desde = date(2026, 8, 20), date(2024, 10, 1)
    dos = _items_poisson(r, 40, 3.0, d, desde, {9: 3.0, 12: 3.0})
    assert _candidatos_mes(dos, d, desde, 9) >= 36
    assert _candidatos_mes(dos, d, desde, 12) >= 36
    tres = _items_poisson(r, 40, 3.0, d, desde, {9: 3.0, 12: 3.0, 1: 3.0})
    assert min(_candidatos_mes(tres, d, desde, mes) for mes in (9, 12, 1)) >= 36
    # Con variación entre meses también se ven (antes 0 a 1 de 40 con sd 0,15).
    ruido = _items_dispersos(r, 40, 3.0, d, desde, {9: 3.0, 12: 3.0}, sd_mes=0.15)
    assert _candidatos_mes(ruido, d, desde, 9) >= 20
    assert _candidatos_mes(ruido, d, desde, 12) >= 20
    # Marcado septiembre, se usa aunque diciembre también tenga su alza sin marcar.
    assert _aplicados(dos, d, desde, 9) >= 38


def test_la_temporada_baja_no_tapa_las_alzas() -> None:
    # Revisión del 28-11 (ronda 3): φ dejaba fuera solo los meses altos; la temporada baja real (enero y febrero x0,3,
    # vacaciones de verano) la inflaba igual. Con Fiestas Patrias y Navidad x3 además, septiembre salía en 0 a 3 de 40
    # (con Poisson, 40) y, con variación entre meses sd 0,15, septiembre solo en 6 a 9 de 40.
    r = random.Random(20261129)
    d, desde = date(2026, 8, 20), date(2024, 10, 1)
    chile = _items_poisson(r, 40, 3.0, d, desde, {1: 0.3, 2: 0.3, 9: 3.0, 12: 3.0})
    assert _candidatos_mes(chile, d, desde, 9) >= 30
    assert _candidatos_mes(chile, d, desde, 12) >= 30
    ruido = _items_dispersos(r, 40, 3.0, d, desde, {1: 0.3, 2: 0.3, 9: 3.0}, sd_mes=0.15)
    assert _candidatos_mes(ruido, d, desde, 9) >= 18
    # Los meses bajos no se preguntan ni hacen preguntar por otros meses.
    assert sum(_candidatos_mes(chile, d, desde, mes) for mes in range(1, 13) if mes not in (9, 12)) <= 2


def test_cola_inferior_binomial_negativa() -> None:
    assert cola_inferior_binomial_negativa(25, 20.0, 0.3) == 1.0
    assert cola_inferior_binomial_negativa(5, 20.0, 0.0) == pytest.approx(
        sum(math.exp(-20.0) * 20.0**k / math.factorial(k) for k in range(6)), rel=1e-9
    )
    # Contra la suma directa de la función de probabilidad (r = 2, q = 10 / 12); 2,4 unidades cuentan como 3.
    r_, q = 2.0, 10 / 12
    pmf = [(1 - q) ** r_]
    for k in range(3):
        pmf.append(pmf[-1] * (k + r_) / (k + 1) * q)
    assert cola_inferior_binomial_negativa(2.4, 10.0, 0.5) == pytest.approx(sum(pmf), rel=1e-9)
    # Con dispersión, la misma venta baja es más probable.
    assert cola_inferior_binomial_negativa(5, 20.0, 0.1) > cola_inferior_binomial_negativa(5, 20.0, 0.0)


def test_phi_casi_cero_es_poisson() -> None:
    # Con r = 1/φ enorme, lgamma(n + r) − lgamma(r) pierde la precisión: con φ = 1e-16 la cola daba 2e-17 en vez de 0,0035.
    assert cola_binomial_negativa(20, 10.0, 1e-16) == pytest.approx(cola_poisson(20, 10.0))
    assert cola_binomial_negativa(20, 10.0, 1e-300) == pytest.approx(cola_poisson(20, 10.0))
    assert cola_inferior_binomial_negativa(3, 10.0, 1e-16) == pytest.approx(cola_inferior_binomial_negativa(3, 10.0, 0.0))


def test_semana_santa_cae_en_el_mes_de_su_viernes_santo() -> None:
    assert pascua(2026) == date(2026, 4, 5)
    assert pascua(2027) == date(2027, 3, 28)
    semana_santa = next(f for f in FECHAS_ESPECIALES_CHILE if f.nombre == "Semana Santa")
    assert semana_santa.movil == SEMANA_SANTA
    assert (semana_santa.mes_en(2026), semana_santa.mes_en(2027)) == (4, 3)
    assert fechas_por_mes(FECHAS_ESPECIALES_CHILE, date(2027, 1, 15))[3] == ("Vuelta a clases", "Semana Santa")


def test_producto_marcado_semana_santa_se_compra_antes_de_marzo_de_2027() -> None:
    # Medido con abril de 2026 (la Semana Santa de ese año) y aplicado a marzo de 2027 (la de 2027).
    f = _fila(date(2027, 2, 22), fuertes={4: 6.0}, desde=date(2025, 1, 1), fechas_alta=("Semana Santa",))
    alta = f["temporada_alta"]
    (mes,) = alta["aplicados"]
    assert (mes["mes"], mes["fechas"], mes["fuente"]) == (3, ["Semana Santa"], "medido")
    assert alta["meses_en_pedido"] == [3]
    assert alta["dd_base"] == pytest.approx(2.0)  # abril de 2026 no infla la base
    assert f["dd"] > alta["dd_base"]


def test_una_fecha_marcada_sigue_al_calendario_de_la_empresa() -> None:
    # Declarado (menos de 12 meses): «Aniversario» en noviembre; si la empresa lo mueve a septiembre, se compra antes de
    # septiembre. Si la fecha ya no está en el calendario, no cuenta.
    d, desde = date(2026, 8, 20), date(2026, 3, 2)
    noviembre = (*FECHAS_ESPECIALES_CHILE, FechaEspecial("Aniversario", 11))
    septiembre = (*FECHAS_ESPECIALES_CHILE, FechaEspecial("Aniversario", 9))
    campos: dict[str, Any] = {"fechas_alta": ("aniversario",), "factor_alta_declarado": 2.0}
    antes = _fila(d, desde=desde, fuertes={}, fechas=noviembre, **campos)
    despues = _fila(d, desde=desde, fuertes={}, fechas=septiembre, **campos)
    assert [m["mes"] for m in antes["temporada_alta"]["aplicados"]] == [11]
    assert [m["mes"] for m in despues["temporada_alta"]["aplicados"]] == [9]
    assert despues["temporada_alta"]["meses_en_pedido"] == [9]
    assert despues["dd"] > antes["dd"]
    assert _fila(d, desde=desde, fuertes={}, **campos)["temporada_alta"] is None
