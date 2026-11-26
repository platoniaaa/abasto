"""Árbol de decisión y modos con los casos dorados de 03 (GD-22 a GD-35, GD-39, GD-42, GD-62, GD-63)."""

from dataclasses import replace
from typing import Any

import pytest

from abasto_motor.arbol import (
    CONTRA_PEDIDO,
    MINIMO_FIJO,
    MINIMO_MAXIMO,
    MOTIVO_FUERA_DEL_PLAN,
    NO_COMPRAR,
    PERIODICO,
    TEXTO_MOTIVO,
    Configuracion,
    EntradaFila,
    Politica,
    calcular_fila,
)
from abasto_motor.cantidades import datos_de_compra
from abasto_motor.clasificacion import PATRON_GRUMOSO, PATRON_REGULAR, Estados, Frecuencia, Patron, Temporada
from abasto_motor.plazo import FUENTE_DEFECTO, FUENTE_MEDIDO_SUCURSAL

FA = Frecuencia("F-A", 3, 6, 12, False)
FB = Frecuencia("F-B", 2, 4, 9, False)
FD = Frecuencia("F-D", 1, 2, 5, False)
NORMAL = Estados(False, 14, 3, False, None, 0.0)
CSL95 = Politica(csl=0.95, origen_csl="producto")  # los casos de 03 fijan CSL 0,95


def _e(**cambios: Any) -> EntradaFila:
    """GD-22: DD 3; σ_m 20; L 10; R 5; E 0; IP 30; F-A, V-A; MOQ 12; múltiplo 12; factor 12."""
    base = EntradaFila(
        producto_id="p",
        sucursal_id="s",
        codigo="P",
        stock=30.0,
        transito=0.0,
        plazo=10,
        fuente_plazo=FUENTE_MEDIDO_SUCURSAL,
        n_recepciones=5,
        espera=0,
        revision=5,
        revision_por_defecto=False,
        compra=datos_de_compra(12, 12, 12),
        frecuencia=FA,
        clase_valor="V-A",
        patron=Patron(PATRON_REGULAR, 1.0, 0.01),
        estados=NORMAL,
        dd=3.0,
        sigma_mensual=20.0,
        muestra_insuficiente=False,
        h_medio=22,
        h_anio=264,
        comprometido_informado=True,
        historia_meses=14,
        costo=2000.0,
    )
    return replace(base, **cambios)


@pytest.mark.criterio("RF-MOT-089.CA3")
def test_gd22_paso8_periodico_normal() -> None:
    f = calcular_fila(_e())
    assert (f["paso_arbol"], f["modo"], f["variante"], f["distribucion"]) == (8, PERIODICO, "rs", "normal")
    assert f["stock_seguridad"] == pytest.approx(27.166, abs=5e-4)
    assert f["nivel_objetivo"] == pytest.approx(72.166, abs=5e-4)
    assert f["q_bruta"] == pytest.approx(42.166, abs=5e-4)
    assert (f["sugerido"], f["sugerido_unidades_compra"]) == (48.0, 4.0)
    assert f["quiebres_esperados_anio"] == pytest.approx(2.64)
    assert f["fill_rate_estimado"] == pytest.approx(0.977, abs=5e-4)
    assert f["punto_pedido"] is None  # en rs no hay punto de pedido (RF-MOT-070.CA4)
    assert f["motivos"] == ["FORMULA_PIDE"] and f["semaforo"] == "verde"


@pytest.mark.criterio("RF-MOT-088.CA2")
def test_gd23_paso7_poisson() -> None:
    lento = _e(dd=0.1, sigma_mensual=1.0, stock=1.0, frecuencia=FD, compra=datos_de_compra(1, 1, 1), politica=CSL95)
    f = calcular_fila(lento)
    assert (f["paso_arbol"], f["distribucion"], f["nivel_objetivo"], f["q_bruta"], f["sugerido"]) == (7, "poisson", 4.0, 3.0, 3.0)
    assert f["fill_rate_estimado"] == pytest.approx(0.960, abs=5e-4)
    c = calcular_fila(replace(lento, stock=3.0))
    assert c["sugerido"] == 1.0  # el prototipo apagaba «Pedir» aquí (CI-31)
    d = calcular_fila(replace(lento, es_fraccionable=True))
    assert d["distribucion"] == "normal" and "FRACCIONABLE_NORMAL" in d["banderas"]


@pytest.mark.criterio("RF-MOT-071.CA2")
def test_gd24_minimo_maximo_asignado() -> None:
    politica = Politica(modo=MINIMO_MAXIMO, origen_modo="proveedor")
    a = calcular_fila(_e(stock=50.0, politica=politica))
    assert (a["modo"], a["origen_politica"]) == (MINIMO_MAXIMO, "proveedor")
    assert a["punto_pedido"] == pytest.approx(56.264, abs=5e-4)
    assert (a["lote_minimo"], a["sugerido"]) == (24.0, 36.0)
    assert a["nivel_objetivo"] == pytest.approx(80.264, abs=5e-4)
    assert a["quiebres_esperados_anio"] == pytest.approx(1.65)
    b = calcular_fila(_e(stock=60.0, politica=politica))
    assert (b["sugerido"], b["motivo"]) == (0.0, "FORMULA_CUBIERTO")


@pytest.mark.criterio("RF-MOT-090.CA3")
def test_gd25_paso9_lote_minimo() -> None:
    e = _e(dd=0.5, sigma_mensual=1.0, frecuencia=FB, compra=datos_de_compra(1, 10, 50), costo=10000.0, politica=CSL95)
    a = calcular_fila(replace(e, stock=8.0))
    assert (a["variante"], a["punto_pedido"], a["lote_minimo"], a["nivel_objetivo"]) == ("rss", 12.0, 50.0, 62.0)
    assert "LOTE_MINIMO" in a["motivos"] and "MOQ_EXCESIVO" in a["banderas"]
    assert a["costo_mantener_moq_clp"] == pytest.approx(23674, abs=1)
    assert (a["q_bruta"], a["sugerido"]) == (54.0, 50.0)
    assert calcular_fila(replace(e, stock=13.0))["sugerido"] == 0.0


@pytest.mark.criterio("RF-MOT-072.CA2")
def test_gd26_contra_pedido() -> None:
    politica = Politica(modo=CONTRA_PEDIDO, origen_modo="producto")
    assert calcular_fila(_e(stock=0.0, comprometido=3.0, politica=politica, compra=datos_de_compra(1, 1, 1)))["sugerido"] == 3
    assert calcular_fila(_e(stock=5.0, comprometido=3.0, politica=politica))["sugerido"] == 0


@pytest.mark.criterio("RF-MOT-073.CA2")
@pytest.mark.parametrize(
    ("ip", "q", "motivo"), [(2, 2, "MINIMO_FIJO_PIDE"), (4, 0, "MINIMO_FIJO_CUBIERTO"), (-2, 6, "MINIMO_FIJO_PIDE")]
)
def test_gd27_minimo_fijo(ip: float, q: float, motivo: str) -> None:
    politica = Politica(modo=MINIMO_FIJO, origen_modo="producto", minimo_fijo=4)
    stock, comprometido = (ip, 0.0) if ip >= 0 else (0.0, -ip)
    f = calcular_fila(_e(stock=stock, comprometido=comprometido, politica=politica, compra=datos_de_compra(1, 1, 1)))
    assert (f["sugerido"], f["motivo"]) == (q, motivo)


@pytest.mark.criterio("RF-MOT-082.CA4")
def test_gd29_ciclo_de_vida() -> None:
    a = calcular_fila(
        _e(estado_ciclo_vida="descontinuado", es_critico=True, dd=0.5, politica=Politica(modo=PERIODICO, origen_modo="producto"))
    )
    assert (a["sugerido"], a["motivo"], a["dias_para_agotar"], a["paso_arbol"]) == (0.0, "NO_COMPRAR_CICLO_VIDA", 60.0, 1)
    b = calcular_fila(_e(estado_ciclo_vida="solo_a_pedido", stock=0.0, comprometido=2.0, compra=datos_de_compra(1, 1, 1)))
    assert (b["modo"], b["sugerido"]) == (CONTRA_PEDIDO, 2.0)
    kit = calcular_fila(_e(es_kit_virtual=True, es_critico=True, politica=Politica(modo=PERIODICO, origen_modo="producto")))
    assert (kit["modo"], kit["motivo"], kit["sugerido"]) == (NO_COMPRAR, "NO_COMPRAR_KIT", 0.0)


@pytest.mark.criterio("RF-MOT-083.CA2")
def test_gd30_paso2_producto_nuevo() -> None:
    nuevo = Estados(True, 1, 10, False, None, 0.0)
    f = calcular_fila(
        _e(estados=nuevo, venta_mensual_esperada=20.0, demanda_mensual_propia=[14.0], stock=3.0, compra=datos_de_compra(1, 1, 1))
    )
    assert (f["paso_arbol"], f["modo"], f["minimo_fijo"], f["sugerido"]) == (2, MINIMO_FIJO, 13.0, 10.0)
    assert f["decision"]["v_esp"] == pytest.approx(18.5) and f["motivo"] == "NUEVO_MINIMO_PROVISIONAL"
    sin_ref = calcular_fila(_e(estados=nuevo, demanda_mensual_propia=[], stock=0.0))
    assert "NUEVO_SIN_REFERENCIA" in sin_ref["banderas"] and sin_ref["minimo_fijo"] == 1


@pytest.mark.criterio("RF-MOT-084.CA2")
def test_gd31_paso3_en_y_fuera_de_temporada() -> None:
    from datetime import date

    en = Temporada(True, date(2026, 6, 1), date(2026, 9, 30), date(2026, 9, 2), 1.1, 12.1)
    f = calcular_fila(_e(es_estacional=True, temporada=en, stock=0.0))
    assert (f["paso_arbol"], f["dd"]) == (8, 12.1)
    fuera = calcular_fila(_e(es_estacional=True, temporada=replace(en, en_ventana=False), stock=0.0))
    assert (fuera["sugerido"], fuera["motivo"], fuera["paso_arbol"]) == (0.0, "ESTACIONAL_FUERA_DE_TEMPORADA", 3)


@pytest.mark.criterio("RF-MOT-085.CA4")
def test_gd32_paso4_sin_movimiento() -> None:
    sin_mov = Estados(False, 14, 200, True, 180, 60000.0)
    f = calcular_fila(_e(estados=sin_mov, stock=12.0, dd=0.0))
    assert (f["motivo"], f["stock_muerto_clp"], f["sugerido"]) == ("NO_COMPRAR_SIN_MOVIMIENTO", 60000.0, 0.0)
    critico = calcular_fila(_e(estados=sin_mov, stock=0.0, dd=0.0, es_critico=True, compra=datos_de_compra(1, 1, 1)))
    assert (critico["modo"], critico["minimo_fijo"], critico["sugerido"]) == (MINIMO_FIJO, 1.0, 1.0)


@pytest.mark.criterio("RF-MOT-086.CA2")
def test_gd33_paso5_venta_escasa() -> None:
    escasa = Frecuencia("F-D", 1, 2, 3, False)
    base = _e(frecuencia=escasa, clase_valor="V-B", dd=0.05, costo=8000.0, precio_venta=14000.0, cantidades_lineas=[1, 1, 1])
    espera = calcular_fila(base, Configuracion(cliente_ante_quiebre="espera"))
    assert (espera["paso_arbol"], espera["modo"]) == (5, CONTRA_PEDIDO)
    se_va = calcular_fila(base, Configuracion(cliente_ante_quiebre="se_va"))
    assert (se_va["modo"], se_va["minimo_fijo"]) == (MINIMO_FIJO, 1.0)
    assert se_va["decision"] == {"costo_tener": 2000.0, "perdida": 18000.0}
    assert calcular_fila(replace(base, clase_valor="V-A"))["modo"] == CONTRA_PEDIDO
    assert calcular_fila(replace(base, es_critico=True))["paso_arbol"] != 5
    sin_precio = calcular_fila(replace(base, precio_venta=None), Configuracion(cliente_ante_quiebre="se_va"))
    assert "MARGEN_SIN_DATO" in sin_precio["banderas"]


@pytest.mark.criterio("RF-MOT-087.CA2")
def test_gd34_paso6_grumoso() -> None:
    grumoso = _e(
        frecuencia=Frecuencia("F-C", 1, 3, 5, False), patron=Patron(PATRON_GRUMOSO, 2.4, 0.6), clase_valor="V-B",
        cantidades_lineas=[2, 10, 1, 8, 4], dd=0.3, stock=0.0, compra=datos_de_compra(1, 1, 1),
    )  # fmt: skip
    f = calcular_fila(grumoso)
    assert (f["paso_arbol"], f["modo"], f["minimo_fijo"]) == (6, MINIMO_FIJO, 9.0)
    assert calcular_fila(replace(grumoso, clase_valor="V-A"))["modo"] == CONTRA_PEDIDO


@pytest.mark.criterio("RF-MOT-092.CA3")
def test_gd35_piso_y_cobertura_excesiva() -> None:
    f = calcular_fila(
        _e(dd=0.05, sigma_mensual=0.5, piso=6.0, stock=0.0, frecuencia=FD, compra=datos_de_compra(1, 1, 1), politica=CSL95)
    )
    assert (f["nivel_calculado"], f["nivel_objetivo"]) == (2.0, 6.0)
    assert "PISO_APLICADO" in f["motivos"] and "COBERTURA_EXCESIVA" in f["banderas"]


@pytest.mark.criterio("RF-MOT-101.CA2")
def test_gd39_redondeo_por_clase() -> None:
    from abasto_motor.cantidades import redondear

    assert redondear(13, 12, 12, 0, 5, 15).q == 24  # (a) F-A
    assert redondear(13, 12, 12, 0.5, 5, 15).q == 12  # (b) F-C, s_ref 15
    assert redondear(13, 12, 12, 0.5, 5, 20).q == 24  # (c) F-C, s_ref 20
    assert redondear(13, 12, 12, 0.25, 5, 15).q == 12  # (d) F-B
    assert redondear(4, 12, 12, 0, 5, 5).q == 12  # (e)
    f = redondear(4, 12, 12, 0, 6, 5)
    assert (f.q, f.motivo) == (0, "ESPERAR_MOQ")  # (f)
    assert redondear(3.85, 10, 6, 0, 0, 1).q == 12  # (g)
    compra = datos_de_compra(12, 24, 24)
    assert 24 / compra.factor == 2  # (h)


def test_datos_de_compra_por_defecto_y_ajustados() -> None:
    d = datos_de_compra(None, None, None)
    assert (d.factor, d.multiplo, d.moq) == (1, 1, 1)
    assert d.banderas == ("FACTOR_POR_DEFECTO", "MULTIPLO_POR_DEFECTO", "MINIMO_POR_DEFECTO")
    a = datos_de_compra(12, 18, 0)
    assert (a.multiplo, a.banderas) == (24, ("MULTIPLO_AJUSTADO",))


@pytest.mark.criterio("RF-MOT-075.CA2")
def test_gd42_politica_efectiva() -> None:
    a = calcular_fila(
        _e(politica=Politica(modo=MINIMO_MAXIMO, origen_modo="proveedor", csl=0.99, origen_csl="producto_sucursal"))
    )
    assert (a["modo"], a["origen_politica"], a["csl_objetivo"], a["factor_seguridad"]) == (
        MINIMO_MAXIMO,
        "proveedor",
        0.99,
        2.326,
    )
    b = calcular_fila(_e(es_critico=True, stock=0.0, politica=Politica(modo=CONTRA_PEDIDO, origen_modo="segmento")))
    assert (b["modo"], b["minimo_fijo"]) == (MINIMO_FIJO, 1.0)
    c = calcular_fila(_e(estado_ciclo_vida="descontinuado", politica=Politica(modo=PERIODICO, origen_modo="producto")))
    assert (c["modo"], c["motivo"]) == (NO_COMPRAR, "NO_COMPRAR_CICLO_VIDA")
    d = calcular_fila(_e(stock=0.0, politica=Politica(modo=MINIMO_FIJO, origen_modo="proveedor_sucursal", minimo_fijo=2)))
    assert (d["minimo_fijo"], d["origen_politica"]) == (2, "proveedor_sucursal")


@pytest.mark.criterio("RF-MOT-074.CA4")
def test_gd62_no_comprar_por_politica() -> None:
    f = calcular_fila(_e(stock=10.0, dd=0.5, politica=Politica(modo=NO_COMPRAR, origen_modo="producto", motivo="liquidar")))
    assert (f["sugerido"], f["motivo"], f["dias_para_agotar"], f["origen_politica"]) == (
        0.0,
        "NO_COMPRAR_POLITICA",
        20.0,
        "producto",
    )


def test_fuera_del_plan_sugiere_cero_aunque_sea_critico() -> None:
    """Gratis para siempre (25-11-2026): la API marca los productos que pasan del plan con `NO_COMPRAR` y `FUERA_DEL_PLAN`."""
    fuera = Politica(modo=NO_COMPRAR, origen_modo="producto", motivo=MOTIVO_FUERA_DEL_PLAN)
    for critico in (False, True):
        f = calcular_fila(_e(stock=0.0, es_critico=critico, politica=fuera))
        assert (f["sugerido"], f["modo"], f["motivo"]) == (0.0, NO_COMPRAR, MOTIVO_FUERA_DEL_PLAN)
    assert TEXTO_MOTIVO[MOTIVO_FUERA_DEL_PLAN].startswith("Tu plan gratis calcula solo una parte de tus productos")
    assert not any(c.isdigit() for c in TEXTO_MOTIVO[MOTIVO_FUERA_DEL_PLAN])  # vale con cualquier límite o versión del plan


@pytest.mark.criterio("RF-MOT-095.CA7")
def test_gd63_paso14_plazo_largo() -> None:
    f = calcular_fila(
        _e(plazo=65, dd=1.0, sigma_mensual=10.0, stock=90.0, compra=datos_de_compra(1, 1, 1), revision_por_defecto=True)
    )
    assert (f["variante"], f["revision_dias_habiles"], f["intervalo_proteccion_dias_habiles"]) == ("rss", 5, 70)
    assert "PLAZO_LARGO" in f["motivos"] and "CICLO_EMBARQUE_SIN_DATO" in f["banderas"]
    assert f["stock_seguridad"] == pytest.approx(29.343, abs=5e-4)
    assert f["punto_pedido"] == pytest.approx(99.343, abs=5e-4)
    assert f["nivel_objetivo"] == pytest.approx(104.343, abs=5e-4)
    assert (f["sugerido"], "QUIEBRE_ANTES_DE_ETA" in f["banderas"]) == (15.0, True)


@pytest.mark.criterio("RF-MOT-125.CA2")
def test_gd28_semaforo() -> None:
    assert calcular_fila(_e(fraccion_quiebre=0.1))["semaforo"] == "verde"
    assert calcular_fila(_e(fuente_plazo=FUENTE_DEFECTO))["semaforo"] == "amarillo"
    rojo = calcular_fila(_e(dias_negativo=8, stock=-2.0))
    assert rojo["semaforo"] == "rojo" and rojo["es_referencial"]
    assert rojo["banderas"][:2] == ["REFERENCIAL", "STOCK_NEGATIVO"]
    assert calcular_fila(_e(historia_meses=2))["semaforo"] == "rojo"
    assert calcular_fila(_e(banderas_entrada=("UNIDAD_DUDOSA",)))["semaforo"] == "rojo"
