"""Historia mínima por producto y topes de seguridad (spec 2026-11-25, T1)."""

import math
from dataclasses import replace
from datetime import date, timedelta
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st

from abasto_motor.arbol import (
    MINIMO_FIJO,
    TEXTO_MOTIVO,
    Configuracion,
    EntradaFila,
    Politica,
    banda_historia,
    calcular_fila,
    configuracion_desde,
)
from abasto_motor.calendario import Calendario
from abasto_motor.cantidades import LineaProveedor, datos_de_compra, relleno_monto_minimo
from abasto_motor.clasificacion import PATRON_REGULAR, Estados, Frecuencia, Patron
from abasto_motor.demanda import HistoriaDia
from abasto_motor.explicacion import TEXTO_BANDERA
from abasto_motor.motor import Entrada, Item, Proveedor, calcular
from abasto_motor.plazo import FUENTE_MEDIDO_SUCURSAL

D = date(2026, 11, 4)
CAL = Calendario()


def _ventas(por_dia: float, desde: date) -> dict[date, float]:
    return {desde + timedelta(days=i): por_dia for i in range((D - desde).days + 1) if CAL.es_habil(desde + timedelta(days=i))}


def _corrida(item: Item, inicio: date, **prov: Any) -> dict[str, Any]:
    proveedor = Proveedor("v", "Proveedor Uno", plazo_declarado_dias_corridos=7, **prov)
    (fila,) = calcular(Entrada(D, [item], {"v": proveedor}, {"s": CAL}, inicio))
    return fila


def _item(desde: date, por_dia: float = 3.0, stock: float = 0.0, **cambios: Any) -> Item:
    base = Item("AR-1", "s", "AR-1", HistoriaDia(ventas_base=_ventas(por_dia, desde)), stock, proveedor_id="v", multiplo=1,
                moq=1, costo=1000.0, comprometido_informado=True)  # fmt: skip
    return replace(base, **cambios)


def _cobertura_post(f: dict[str, Any]) -> float:
    return float((f["posicion"] + f["sugerido"] - f["dd"] * (f["espera_dias_habiles"] + f["plazo_dias_habiles"])) / f["dd"])


# ---------- bandas por historia ----------


def test_menos_de_un_mes_no_sugiere() -> None:
    desde = D - timedelta(days=20)
    f = _corrida(_item(desde), desde)
    assert f["banda_historia"] == "sin_datos" and f["historia_dias"] == 20
    assert (f["sugerido"], f["motivo"]) == (0.0, "SIN_DATOS")
    assert TEXTO_MOTIVO["SIN_DATOS"] == "Me faltan datos; súbeme más meses."
    assert f["es_referencial"]


def test_menos_de_un_mes_respeta_el_minimo_de_la_persona() -> None:
    desde = D - timedelta(days=20)
    politica = Politica(modo=MINIMO_FIJO, origen_modo="producto", minimo_fijo=5.0)
    f = _corrida(_item(desde, politica=politica), desde)
    assert f["banda_historia"] == "sin_datos"
    assert f["sugerido"] == 5.0 and "SIN_DATOS" in f["banderas"] and f["es_referencial"]
    assert TEXTO_BANDERA["SIN_DATOS"] == "Me faltan datos de este producto; respeto el mínimo que fijaste."


def test_producto_en_bodega_hace_dos_anios_no_queda_sin_datos() -> None:
    inicio = D - timedelta(days=730)
    historia = HistoriaDia(ventas_base={D - timedelta(days=40): 1.0, D - timedelta(days=5): 1.0}, fotos={inicio: 20.0})
    f = _corrida(_item(inicio, historia=historia, stock=20.0), inicio)
    assert f["historia_dias"] >= 700
    assert f["banda_historia"] == "verde"


def test_dos_meses_es_provisional_y_conservador() -> None:
    desde = date(2026, 9, 1)  # septiembre y octubre cerrados
    f = _corrida(_item(desde), desde)
    assert f["banda_historia"] == "rojo" and f["es_referencial"]
    assert f["sugerido"] > 0
    assert _cobertura_post(f) <= 20 + 1e-9
    assert f["sugerido"] <= f["mes_mayor_unidades"] + 1e-9
    assert "PROVISIONAL_ROJO" in f["motivos"]
    assert (
        TEXTO_MOTIVO["PROVISIONAL_ROJO"]
        == "Estimación provisional: con menos de 3 meses de ventas pido poco, solo para unos días."
    )


def test_producto_nuevo_con_dos_meses_tambien_es_provisional() -> None:
    desde = date(2026, 9, 1)  # septiembre y octubre cerrados
    f = _corrida(_item(desde), D - timedelta(days=400))  # la empresa tiene historia; el producto es nuevo
    assert f["paso_arbol"] == 2 and f["semaforo"] != "rojo"
    assert f["banda_historia"] == "rojo" and f["es_referencial"]


def test_seis_meses_avisa_que_no_ve_la_temporada() -> None:
    desde = date(2026, 5, 1)
    f = _corrida(_item(desde), desde)
    assert f["banda_historia"] == "amarillo" and f["historia_meses"] == 6
    assert "HISTORIA_CORTA" in f["banderas"] and not f["es_referencial"]
    assert (
        TEXTO_BANDERA["HISTORIA_CORTA"] == "Solo hay {historia_meses} meses de ventas: sin un año completo no veo la temporada."
    )
    assert "Solo hay 6 meses de ventas: sin un año completo no veo la temporada." in " ".join(f["explicacion"])


def test_catorce_meses_es_completo() -> None:
    desde = date(2025, 9, 1)
    f = _corrida(_item(desde), desde)
    assert f["banda_historia"] == "verde" and f["historia_meses"] == 14
    assert "HISTORIA_CORTA" not in f["banderas"] and not f["es_referencial"]


# ---------- topes ----------

FA = Frecuencia("F-A", 3, 6, 12, False)
NORMAL = Estados(False, 14, 3, False, None, 0.0)


def _e(**cambios: Any) -> EntradaFila:
    """DD 3; σ_m 20; L 10; R 5; E 0; MOQ y múltiplo 12; 14 meses de historia; 90 corridos = 64 hábiles."""
    base = EntradaFila(
        producto_id="p", sucursal_id="s", codigo="P", stock=0.0, transito=0.0, plazo=10, fuente_plazo=FUENTE_MEDIDO_SUCURSAL,
        n_recepciones=5, espera=0, revision=5, revision_por_defecto=False, compra=datos_de_compra(12, 12, 12), frecuencia=FA,
        clase_valor="V-A", patron=Patron(PATRON_REGULAR, 1.0, 0.01), estados=NORMAL, dd=3.0, sigma_mensual=20.0,
        muestra_insuficiente=False, h_medio=22, h_anio=264, comprometido_informado=True, historia_meses=14, costo=2000.0,
        historia_dias=430, mes_mayor_unidades=66.0, dias_habiles_tope_cobertura=64.0,
    )  # fmt: skip
    return replace(base, **cambios)


def test_pico_de_demanda_se_recorta_al_triple_del_mejor_mes() -> None:
    f = calcular_fila(_e(dd=30.0, sigma_mensual=200.0, mes_mayor_unidades=20.0))
    assert f["sugerido_antes_de_tope"] > 200
    assert (f["sugerido"], f["tope_aplicado"]) == (60.0, "mes_mayor")
    assert f["tope_multiplo_mes_mayor"] == 3.0 and f["tope_unidades"] == 60.0
    assert "TOPE_MES_MAYOR" in f["banderas"]
    assert TEXTO_BANDERA["TOPE_MES_MAYOR"] == "Recorté la cantidad: nunca sugiero más de {n} veces tu mejor mes ({mes_mayor} u.)."


def test_plazo_largo_no_queda_en_cero_y_el_multiplo_cubre_el_plazo() -> None:
    f = calcular_fila(_e(plazo=80, compra=datos_de_compra(1, 1, 1)))
    assert f["sugerido"] > 0
    assert f["sugerido"] >= 3.0 * 80  # cubre al menos su propio plazo
    assert f["tope_multiplo_mes_mayor"] >= math.ceil(85 / 22) + 1
    assert _cobertura_post(f) <= 64 + 1e-9


def test_moq_que_deja_demasiada_cobertura_no_se_sugiere() -> None:
    f = calcular_fila(_e(dd=1.0, sigma_mensual=5.0, compra=datos_de_compra(1, 1, 160), mes_mayor_unidades=0.0))
    assert f["sugerido_antes_de_tope"] >= 160.0  # más de 150 días tras la llegada
    assert (f["sugerido"], f["motivo"], f["tope_aplicado"]) == (0.0, "COBERTURA_SOBRE_TOPE", "cobertura")
    assert f["cantidad_minima_posible"] == 160.0
    assert TEXTO_MOTIVO["COBERTURA_SOBRE_TOPE"] == "Con esto tendrías más días de stock que tu tope: no lo sugiero."


def test_tope_por_mes_mayor_bajo_el_minimo_del_proveedor() -> None:
    f = calcular_fila(_e(dd=1.0, sigma_mensual=5.0, compra=datos_de_compra(1, 1, 60), mes_mayor_unidades=10.0))
    assert (f["sugerido"], f["motivo"]) == (0.0, "TOPE_BAJO_MINIMO_PROVEEDOR")
    assert f["cantidad_minima_posible"] == 60.0


def test_sin_mes_mayor_ni_tope_de_cobertura_no_recorta() -> None:
    f = calcular_fila(_e(mes_mayor_unidades=0.0, dias_habiles_tope_cobertura=None))
    assert f["tope_aplicado"] is None and f["tope_unidades"] is None
    assert f["sugerido"] == f["sugerido_antes_de_tope"] == 84.0


def test_contra_pedido_piso_y_critico_no_se_recortan() -> None:
    contra = calcular_fila(
        _e(comprometido=500.0, mes_mayor_unidades=10.0, politica=Politica(modo="contra_pedido", origen_modo="producto"))
    )
    assert contra["sugerido"] >= 500 and contra["tope_aplicado"] is None
    piso = calcular_fila(_e(dd=1.0, sigma_mensual=2.0, piso=500.0, mes_mayor_unidades=10.0))
    assert piso["sugerido"] >= 500
    critico = calcular_fila(_e(dd=1.0, sigma_mensual=2.0, es_critico=True, piso=300.0, mes_mayor_unidades=10.0))
    assert critico["sugerido"] >= 300 and "CRITICO_PISO" in critico["motivos"]


def test_relleno_de_monto_minimo_respeta_el_tope() -> None:
    linea = LineaProveedor("a", "A", q=10.0, costo=1000.0, ip=0.0, s=100.0, dd=10.0, plazo=10, revision=5, espera=0,
                           multiplo=1.0, moq=1.0, es_candidato=True, tope=12.0)  # fmt: skip
    r = relleno_monto_minimo([linea], 12000.0, None)
    # Sin el tope cabrían 140 (DD × (L + 2R) − q) y bastarían 2 para el mínimo; con el tope de 12 solo caben 2.
    assert (r.resultado, linea.relleno) == ("RELLENO_MONTO_MINIMO", 2.0)
    otra = LineaProveedor("a", "A", q=10.0, costo=1000.0, ip=0.0, s=100.0, dd=10.0, plazo=10, revision=5, espera=0,
                          multiplo=1.0, moq=1.0, es_candidato=True, tope=12.0)  # fmt: skip
    r = relleno_monto_minimo([otra], 50000.0, None)
    assert otra.relleno == 0.0 and r.resultado != "RELLENO_MONTO_MINIMO"


def test_configuracion_conserva_decimales() -> None:
    cfg = configuracion_desde({"rojo_cobertura_max_dias_habiles": 12.5, "tope_multiplo_mes_mayor": 2})
    assert cfg.rojo_cobertura_max_dias_habiles == 12.5 and cfg.tope_multiplo_mes_mayor == 2.0
    assert isinstance(cfg.tope_multiplo_mes_mayor, float) and isinstance(cfg.sin_datos_min_dias_corridos, int)


def test_banda_de_historia() -> None:
    cfg = Configuracion()
    assert banda_historia(_e(historia_dias=10, historia_meses=0), cfg) == "sin_datos"
    assert banda_historia(_e(historia_dias=40, historia_meses=1), cfg) == "rojo"
    assert banda_historia(_e(historia_dias=200, historia_meses=6), cfg) == "amarillo"
    assert banda_historia(_e(historia_dias=400, historia_meses=13), cfg) == "verde"


@settings(max_examples=300, deadline=None)
@given(
    dd=st.floats(0.05, 50),
    sigma=st.floats(0, 300),
    stock=st.floats(-20, 500),
    transito=st.floats(0, 200),
    plazo=st.integers(1, 120),
    moq=st.sampled_from([1.0, 6.0, 12.0, 50.0, 200.0]),
    mes_mayor=st.floats(0, 1500),
    historia=st.sampled_from([(40, 1), (70, 2), (200, 6), (500, 16)]),
)
def test_propiedad_los_topes_siempre_se_cumplen(
    dd: float, sigma: float, stock: float, transito: float, plazo: int, moq: float, mes_mayor: float,
    historia: tuple[int, int],
) -> None:  # fmt: skip
    dias, meses = historia
    f = calcular_fila(
        _e(dd=dd, sigma_mensual=sigma, stock=stock, transito=transito, plazo=plazo, compra=datos_de_compra(1, moq, moq),
           mes_mayor_unidades=mes_mayor, historia_dias=dias, historia_meses=meses)
    )  # fmt: skip
    if f["sugerido"] == 0:
        return
    if mes_mayor > 0:
        assert f["sugerido"] <= f["tope_multiplo_mes_mayor"] * mes_mayor + 1e-6
    tope = 20.0 if meses < 3 else 64.0
    assert _cobertura_post(f) <= tope + 1e-6


def test_corrida_explica_el_tope_y_ofrece_el_minimo() -> None:
    desde = date(2025, 9, 1)
    f = _corrida(_item(desde, moq=1000.0, multiplo=100.0), desde)
    assert (f["sugerido"], f["motivo"], f["cantidad_minima_posible"]) == (0.0, "TOPE_BAJO_MINIMO_PROVEEDOR", 1000.0)
    assert f["tope_aplicado"] == "mes_mayor"  # 3 × 66 = 198 u. pesa más que los 64 días hábiles (207 u.)
    pasos = {p["codigo_paso"]: p for p in f["explicacion_pasos"]}
    assert "TOPES" in pasos and "REDONDEO" in pasos
    assert "El mínimo del proveedor (1.000 u.) pasa ese tope" in pasos["TOPES"]["texto"]
    for campo, valor in pasos["TOPES"]["valores"].items():
        assert f[campo] == valor
