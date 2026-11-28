"""Meses fuertes de productos de todo el año (decisión del fundador del 26-11-2026; spec 2026-11-27-temporadas).

Comprar antes de la fecha especial y no sobrecomprar después; medido con 12 meses o más, declarado con menos; candidato
para que Abastín pregunte. Calendario sin feriados (lunes a viernes) para que cada día hábil venda lo mismo.
"""

from dataclasses import replace
from datetime import date, timedelta
from typing import Any

import pytest

from abasto_motor.calendario import Calendario
from abasto_motor.demanda import HistoriaDia
from abasto_motor.motor import Entrada, Item, Proveedor, calcular
from abasto_motor.temporada_alta import FECHAS_ESPECIALES_CHILE, FechaEspecial, fechas_por_mes, leer_meses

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
    d: date, *, fuertes: dict[int, float] | None = None, desde: date = INICIO, base: float = 2.0, **campos: object
) -> dict[str, Any]:
    historia = HistoriaDia(ventas_base=_ventas(d, base, fuertes if fuertes is not None else {9: 6.0}, desde))
    item = Item("p", "s", "PIP-1", historia, 0.0, proveedor_id="v", multiplo=1, moq=1, costo=1000.0)
    item = replace(item, **campos)  # type: ignore[arg-type]
    prov = Proveedor("v", "Viña del Valle", plazo_declarado_dias_corridos=14)
    (f,) = calcular(Entrada(d, [item], {"v": prov}, {"s": CAL}, desde))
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
    assert leer_meses("sep, Diciembre", propias) == ((9, 12), None)
    assert leer_meses("fiestas patrias x2", propias) == ((9,), 2.0)
    assert leer_meses("Aniversario de la comuna (x 1,5)", propias) == ((11,), 1.5)
    assert leer_meses("9 y 12", propias) == ((9, 12), None)
    with pytest.raises(ValueError, match="carnaval"):
        leer_meses("carnaval", propias)
