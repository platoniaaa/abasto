"""Corrida completa y explicación paso a paso (03 §3.1, RF-MOT-133, RNF-MOT-001 y RNF-MOT-004)."""

from dataclasses import replace
from datetime import date, timedelta

import pytest

from abasto_motor.arbol import calcular_fila
from abasto_motor.calendario import Calendario
from abasto_motor.demanda import HistoriaDia
from abasto_motor.explicacion import explicar, n
from abasto_motor.motor import Entrada, Item, Proveedor, calcular

D = date(2026, 11, 4)
CAL = Calendario(feriados={date(2026, 9, 18): "irrenunciable", date(2026, 9, 19): "irrenunciable"})
ORDEN = ["FORMULA", "DATOS_USADOS", "DATOS", "DEMANDA", "TEMPORADA_ALTA", "VARIABILIDAD", "CLASES", "PLAZO", "REVISION",
         "POLITICA", "SERVICIO", "NIVELES", "POSICION",
         "CANTIDAD", "REDONDEO", "TOPES", "MONTO_MINIMO", "BANDERAS"]  # fmt: skip


def _ventas(por_dia: float, desde: date = date(2026, 7, 8)) -> dict[date, float]:
    return {desde + timedelta(days=i): por_dia for i in range((D - desde).days + 1) if CAL.es_habil(desde + timedelta(days=i))}


def _entrada(*items: Item, **prov: object) -> Entrada:
    proveedor = Proveedor("v", "Pernos del Sur", plazo_declarado_dias_corridos=7, **prov)  # type: ignore[arg-type]
    return Entrada(D, items, {"v": proveedor}, {"s": CAL}, date(2026, 7, 8))


def _item(codigo: str = "AR-1", por_dia: float = 3.0, stock: float = 10.0, **c: object) -> Item:
    base = Item(codigo, "s", codigo, HistoriaDia(ventas_base=_ventas(por_dia)), stock, proveedor_id="v", multiplo=5, moq=5,
                costo=1000.0)  # fmt: skip
    return replace(base, **c)  # type: ignore[arg-type]


def test_corrida_con_cuatro_meses_cerrados() -> None:
    (f,) = calcular(_entrada(_item()))
    # Jul (desde el 8, 18 días hábiles), ago, sep y oct cerrados: 3 u por día hábil en cada uno.
    assert [x for _, x, _, _ in f["serie"]] == [54.0, 63.0, 63.0, 66.0]
    assert f["dd"] == pytest.approx(3.0)
    assert (f["clase_frecuencia"], f["clase_valor"], f["patron_demanda"], f["historia_meses"]) == ("F-A", "V-A", "regular", 4)
    assert (f["fuente_plazo"], f["plazo_dias_habiles"]) == ("declarado", 5)  # 7 días corridos desde el miércoles 04-11
    assert (f["revision_dias_habiles"], f["espera_dias_habiles"], f["paso_arbol"]) == (5, 0, 8)
    assert f["csl_objetivo"] == 0.95 and f["semaforo"] == "amarillo" and "HISTORIA_CORTA" in f["banderas"]
    assert f["sigma_mensual"] == 0.0 and "MUESTRA_INSUFICIENTE" not in f["banderas"]
    assert f["nivel_objetivo"] == pytest.approx(30.0)
    assert (f["q_bruta"], f["sugerido"], f["motivo"]) == (pytest.approx(20.0), 20.0, "FORMULA_PIDE")


@pytest.mark.criterio("RNF-MOT-001.CA3")
def test_gd46_mismo_resultado_en_otro_orden() -> None:
    a, b = _item("A"), _item("B", por_dia=1.0, stock=2.0)
    uno = {f["producto_id"]: f for f in calcular(_entrada(a, b))}
    dos = {f["producto_id"]: f for f in calcular(_entrada(b, a))}
    assert uno == dos


def _ventas_que_varian() -> dict[date, float]:
    """2 u por día hábil en los meses impares y 4 en los pares: DD 3 con σ > 0, así que S queda sobre DD × (E + R + L)."""
    return {d: 2.0 if d.month % 2 else 4.0 for d in _ventas(1.0)}


@pytest.mark.criterio("RF-MOT-094.CA1")
def test_paso13_espera_el_monto_minimo() -> None:
    item = _item(stock=40.0, historia=HistoriaDia(ventas_base=_ventas_que_varian()))
    (f,) = calcular(_entrada(item, monto_minimo_clp=500000.0, costo_flete_clp=10000.0))
    # 20 u × $1.000 no llegan a $500.000 y las 40 que ya hay cubren DD × (E + R + L) = 30: se espera al pedido siguiente.
    assert (f["motivo"], f["sugerido"], f["q_antes_monto_minimo"]) == ("ESPERAR_MONTO_MINIMO", 0.0, 20.0)
    assert 13 in f["pasos_modificadores"] and f["monto_minimo"]["faltante"] == 480000
    assert any("nada se te acaba antes del" in t for t in f["explicacion"])
    (g,) = calcular(_entrada(item, monto_minimo_clp=10000.0))
    assert (g["motivo"], g["sugerido"]) == ("FORMULA_PIDE", 20.0)


@pytest.mark.criterio("RF-MOT-105.CA3")
@pytest.mark.parametrize(("stock", "sugerido"), [(0.0, 30.0), (14.0, 20.0)])
def test_paso13_no_espera_si_lo_que_hay_no_alcanza(stock: float, sugerido: float) -> None:
    # Con lo que hay no se llega a DD × (E + R + L) = 30, aunque con lo sugerido sí: esperar deja al producto sin stock.
    (f,) = calcular(_entrada(_item(stock=stock, es_critico=True), monto_minimo_clp=500000.0, costo_flete_clp=10000.0))
    assert (f["motivo"], f["sugerido"]) == ("MONTO_MINIMO_NO_ALCANZADO", sugerido)
    assert "q_antes_monto_minimo" not in f
    texto = next(p["texto"] for p in f["explicacion_pasos"] if p["codigo_paso"] == "MONTO_MINIMO")
    assert "nada se te acaba" not in texto and "puedes pagar el flete de $10.000" in texto


@pytest.mark.criterio("RF-MOT-133.CA1")
def test_explicacion_en_orden_y_con_los_valores_de_la_fila() -> None:
    (f,) = calcular(_entrada(_item(), monto_minimo_clp=10000.0))
    codigos = [p["codigo_paso"] for p in f["explicacion_pasos"]]
    assert codigos == [c for c in ORDEN if c in codigos]
    assert codigos[:4] == ["FORMULA", "DATOS_USADOS", "DATOS", "DEMANDA"] and "REDONDEO" in codigos and "MONTO_MINIMO" in codigos
    for paso in f["explicacion_pasos"]:  # RNF-MOT-004.CA2: cada valor citado es un campo de la fila
        for campo, valor in paso["valores"].items():
            clave = {"intervalo": "intervalo_proteccion_dias_habiles", "dd": "dd_historica"}.get(campo, campo)
            assert f[clave] == valor
    texto = " ".join(f["explicacion"])
    assert n(f["nivel_objetivo"]) in texto and n(f["sugerido"]) in texto
    assert "%" in texto and "ahorr" not in texto.replace("te ahorras", "")


@pytest.mark.criterio("RF-MOT-133.CA1")
def test_gd22_explicacion_de_datos_a_redondeo() -> None:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent))
    from test_arbol import _e  # type: ignore[import-not-found]

    fila = calcular_fila(_e())
    fila |= {
        "serie": [("10-2026", 66.0, 66.0, False)], "unidades_reconstruidas": 0.0, "unidades_especiales": 0.0, "recortados": [],
        "tope_winsor": None, "h_medio": 22, "meses_sigma": 12, "dias_censurados_ventana": 0, "ventana_censura": 120,
        "tasa_censura": 0.0, "proveedor": "Pernos del Sur", "proximo_dia_pedido": None, "siguiente_dia_pedido": None,
    }  # fmt: skip
    pasos = explicar(fila)
    assert [p["codigo_paso"] for p in pasos][2:14] == [
        "DATOS", "DEMANDA", "VARIABILIDAD", "CLASES", "PLAZO", "REVISION", "POLITICA", "SERVICIO", "NIVELES", "POSICION",
        "CANTIDAD", "REDONDEO",
    ]  # fmt: skip
    texto = " ".join(p["texto"] for p in pasos)
    assert "72,17" in texto and "42,17 unidades" in texto and "48 unidades = 4" in texto and "2,64 veces al año" in texto
