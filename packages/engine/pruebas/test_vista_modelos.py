"""Selector de modelo con vista previa (spec 2026-11-25, T4)."""

import sys
from dataclasses import replace
from pathlib import Path

import pytest

from abasto_motor.arbol import (
    CONTRA_PEDIDO,
    MINIMO_FIJO,
    MOTIVO_FUERA_DEL_PLAN,
    NO_COMPRAR,
    PERIODICO,
    TEXTO_MODO,
    Configuracion,
    Politica,
    calcular_fila,
)
from abasto_motor.cantidades import datos_de_compra
from abasto_motor.clasificacion import Estados
from abasto_motor.motor import calcular, preparar
from abasto_motor.vista_modelos import (
    MODOS,
    TEXTO_CICLO_VIDA,
    TEXTO_CRITICO,
    TEXTO_FUERA_DEL_PLAN,
    TEXTO_MINIMO_GRUPO,
    TEXTO_MINIMO_SIN_DATOS,
    TEXTO_REGLA_PROPIA,
    TEXTO_REGLA_PROPIA_SUCURSAL,
    TEXTO_SIN_DATOS,
    opciones_de_modelo,
    vista_previa,
)

sys.path.insert(0, str(Path(__file__).parent))
from test_arbol import _e  # type: ignore[import-not-found]  # noqa: E402
from test_motor import _entrada, _item  # type: ignore[import-not-found]  # noqa: E402

CFG = Configuracion()


def test_cinco_opciones_y_la_del_motor_coincide_con_la_fila() -> None:
    e = _e()
    fila = calcular_fila(e, CFG)
    opciones = opciones_de_modelo(e, CFG, None)
    assert [o.modo for o in opciones] == list(MODOS)
    del_motor = [o for o in opciones if o.es_del_motor]
    assert len(del_motor) == 1 and del_motor[0].modo == fila["modo"] == PERIODICO
    assert del_motor[0].es_actual and del_motor[0].sugerido == fila["sugerido"] == 48.0
    assert del_motor[0].monto_clp == fila["monto_sugerido_clp"]
    assert del_motor[0].cobertura_dias_habiles == pytest.approx((30 + 48) / 3)
    assert del_motor[0].cobertura_dias_corridos == pytest.approx((30 + 48) / 3 * 365 / 264)
    no = next(o for o in opciones if o.modo == NO_COMPRAR)
    assert (no.sugerido, no.monto_clp, no.bloqueado) == (0.0, 0.0, None)


def test_cada_opcion_es_lo_que_calcularia_el_motor_con_ese_modo() -> None:
    e = _e(politica=Politica(csl=0.9, origen_csl="producto"))
    for o in opciones_de_modelo(e, CFG, e.politica):
        if o.modo == MINIMO_FIJO:
            continue
        pol = Politica(modo=o.modo, origen_modo="producto", csl=0.9, origen_csl="producto")
        assert o.sugerido == calcular_fila(_e(politica=pol), CFG)["sugerido"], o.modo


def test_politica_del_usuario_marca_actual_distinta_de_la_del_motor() -> None:
    pol = Politica(modo=CONTRA_PEDIDO, origen_modo="producto", piso=4.0)
    opciones = opciones_de_modelo(_e(politica=pol), CFG, pol)
    assert next(o for o in opciones if o.es_actual).modo == CONTRA_PEDIDO
    assert next(o for o in opciones if o.es_del_motor).modo == PERIODICO


def test_minimo_fijo_sin_valor_usa_el_piso_o_uno_provisional_y_lo_dice() -> None:
    sin = next(o for o in opciones_de_modelo(_e(), CFG, None) if o.modo == MINIMO_FIJO)
    assert sin.minimo_fijo == 45.0 and sin.nota is not None and "provisional de 45 u." in sin.nota  # 3 × (0 + 5 + 10)
    pol = Politica(piso=20.0)
    con_piso = next(o for o in opciones_de_modelo(_e(politica=pol), CFG, pol) if o.modo == MINIMO_FIJO)
    assert con_piso.minimo_fijo == 20.0 and con_piso.nota is not None and "piso de 20 u." in con_piso.nota


def test_critico_en_grupo_no_puede_quedar_en_no_comprar() -> None:
    e = _e(es_critico=True)
    grupo = {o.modo: o for o in opciones_de_modelo(e, CFG, None, alcance="proveedor")}
    assert grupo[NO_COMPRAR].bloqueado == TEXTO_CRITICO and grupo[CONTRA_PEDIDO].bloqueado == TEXTO_CRITICO
    assert grupo[NO_COMPRAR].minimo_fijo == 1.0  # lo que de verdad pasaría: el mínimo fijo de crítico
    assert grupo[MINIMO_FIJO].bloqueado == TEXTO_MINIMO_GRUPO
    producto = {o.modo: o for o in opciones_de_modelo(e, CFG, None)}
    assert producto[NO_COMPRAR].bloqueado is None and producto[NO_COMPRAR].sugerido == 0


def test_ciclo_de_vida_bloquea_el_cambio() -> None:
    opciones = opciones_de_modelo(_e(estado_ciclo_vida="descontinuado"), CFG, None)
    assert {o.modo for o in opciones if o.bloqueado is None} == {NO_COMPRAR}
    assert all(o.bloqueado == TEXTO_CICLO_VIDA for o in opciones if o.modo != NO_COMPRAR)


def test_fuera_del_plan_bloquea_todo() -> None:
    fuera = Politica(modo=NO_COMPRAR, origen_modo="producto", motivo=MOTIVO_FUERA_DEL_PLAN)
    assert all(o.bloqueado == TEXTO_FUERA_DEL_PLAN for o in opciones_de_modelo(_e(politica=fuera), CFG, fuera))


def test_topes_de_t1_aplicados_en_cada_opcion() -> None:
    e = _e(stock=0.0, mes_mayor_unidades=10.0)  # tope 3 × 10 (o lo que cubre E + L + R) recorta el periódico
    fila = calcular_fila(e, CFG)
    assert fila["tope_aplicado"] == "mes_mayor"
    periodico = next(o for o in opciones_de_modelo(e, CFG, None) if o.modo == PERIODICO)
    assert periodico.sugerido == fila["sugerido"] <= fila["tope_unidades"]


def test_bandas_mandan_sin_datos_y_rojo() -> None:
    sin = opciones_de_modelo(_e(historia_meses=0, historia_dias=10), CFG, None)
    assert all(o.sugerido == 0 and o.nota == TEXTO_SIN_DATOS for o in sin)
    assert next(o for o in sin if o.modo == MINIMO_FIJO).bloqueado == TEXTO_MINIMO_SIN_DATOS
    con_piso = opciones_de_modelo(_e(historia_meses=0, historia_dias=10, piso=6.0), CFG, None)
    assert next(o for o in con_piso if o.modo == MINIMO_FIJO).bloqueado is None  # el piso es de la persona: se respeta
    rojo = opciones_de_modelo(_e(historia_meses=1, historia_dias=45), CFG, None)
    assert all(o.es_provisional for o in rojo)


def test_vista_previa_por_lista_y_por_proveedor_no_cambia_la_corrida() -> None:
    entrada = _entrada(_item("AR-1"), _item("AR-2", por_dia=1.0), _item("AR-3", proveedor_id=None))
    antes = calcular(entrada)
    filas = vista_previa(entrada, producto_ids=["AR-2"])
    assert [f.producto_id for f in filas] == ["AR-2"]
    actual = next(o for o in filas[0].opciones if o.es_actual)
    assert actual.sugerido == next(f for f in antes if f["producto_id"] == "AR-2")["sugerido"]
    assert [f.producto_id for f in vista_previa(entrada, proveedor_id="v")] == ["AR-1", "AR-2"]
    assert calcular(entrada) == antes
    assert [p.item.producto_id for p in preparar(entrada)] == ["AR-1", "AR-2", "AR-3"]


def test_vista_previa_por_segmento() -> None:
    entrada = _entrada(_item("AR-1"), _item("AR-2", es_critico=True))
    assert [f.producto_id for f in vista_previa(entrada, segmento_codigo="CRITICO", alcance="segmento")] == ["AR-2"]


def test_minimo_provisional_en_rojo_queda_bajo_los_topes_y_guardado_tambien() -> None:
    """Revisión T4: con poca historia y plazo largo, el mínimo que calcula Abasto no se salta los topes de rojo."""
    e = _e(historia_meses=2, historia_dias=60, plazo=40, stock=0.0, mes_mayor_unidades=66.0, dias_habiles_tope_cobertura=63.0)
    motor = calcular_fila(e, CFG)
    assert (motor["sugerido"], motor["tope_aplicado"]) == (60.0, "mes_mayor")  # 1 × mes mayor (66), en cajas de 12
    minimo = next(o for o in opciones_de_modelo(e, CFG, None) if o.modo == MINIMO_FIJO)
    assert minimo.minimo_lo_calcula_abasto and minimo.minimo_fijo == 60.0 and minimo.sugerido <= 60.0
    assert minimo.nota is not None and "topes de seguridad" in minimo.nota
    # Lo guardado es una regla del producto (no la recorta ningún tope): aun así pide lo mismo que mostró la vista previa.
    guardada = Politica(modo=MINIMO_FIJO, origen_modo="producto", minimo_fijo=minimo.minimo_fijo)
    despues = calcular_fila(replace(e, politica=guardada), CFG)
    assert despues["sugerido"] == minimo.sugerido <= motor["tope_unidades"]
    con_stock = calcular_fila(replace(e, stock=7.0, politica=guardada), CFG)
    assert con_stock["sugerido"] <= calcular_fila(replace(e, stock=7.0), CFG)["tope_unidades"]


def test_minimo_de_la_persona_no_se_recorta_ni_se_marca_como_de_abasto() -> None:
    pol = Politica(modo=MINIMO_FIJO, origen_modo="producto", minimo_fijo=144.0)
    e = _e(historia_meses=2, historia_dias=60, plazo=40, stock=0.0, mes_mayor_unidades=66.0, politica=pol)
    minimo = next(o for o in opciones_de_modelo(e, CFG, pol) if o.modo == MINIMO_FIJO)
    assert minimo.minimo_fijo == 144.0 and not minimo.minimo_lo_calcula_abasto


def test_en_un_grupo_la_regla_propia_del_producto_gana_y_la_vista_lo_muestra() -> None:
    pol = Politica(modo=CONTRA_PEDIDO, origen_modo="producto")
    e = _e(politica=pol)
    actual = calcular_fila(e, CFG)
    grupo = {o.modo: o for o in opciones_de_modelo(e, CFG, pol, alcance="proveedor")}
    texto = TEXTO_REGLA_PROPIA.format(modelo=TEXTO_MODO[CONTRA_PEDIDO])
    assert grupo[PERIODICO].bloqueado == texto and grupo[PERIODICO].sugerido == actual["sugerido"]
    assert grupo[CONTRA_PEDIDO].bloqueado is None and grupo[CONTRA_PEDIDO].es_actual
    # La de producto × sucursal gana también a la del producto.
    suc = Politica(modo=CONTRA_PEDIDO, origen_modo="producto_sucursal")
    producto = {o.modo: o for o in opciones_de_modelo(_e(politica=suc), CFG, suc)}
    assert producto[PERIODICO].bloqueado == TEXTO_REGLA_PROPIA_SUCURSAL.format(modelo=TEXTO_MODO[CONTRA_PEDIDO])
    # Una regla del mismo alcance se reemplaza: no bloquea.
    mismo = {o.modo: o for o in opciones_de_modelo(_e(politica=pol), CFG, pol)}
    assert mismo[PERIODICO].bloqueado is None


def test_minimo_que_ya_eligio_el_arbol_se_guarda_bajo_los_topes() -> None:
    nuevo = Estados(True, 1, 10, False, None, 0.0)
    e = _e(
        estados=nuevo, venta_mensual_esperada=20.0, demanda_mensual_propia=[14.0], stock=0.0,
        compra=datos_de_compra(1, 1, 1), historia_meses=1, historia_dias=40, mes_mayor_unidades=5.0,
    )  # fmt: skip
    fila = calcular_fila(e, CFG)
    assert (fila["modo"], fila["minimo_fijo"], fila["sugerido"]) == (MINIMO_FIJO, 13.0, 5.0)  # el tope recorta lo que pide
    minimo = next(o for o in opciones_de_modelo(e, CFG, None) if o.modo == MINIMO_FIJO)
    assert minimo.es_del_motor and minimo.minimo_lo_calcula_abasto and minimo.minimo_fijo == 5.0
    guardada = Politica(modo=MINIMO_FIJO, origen_modo="producto", minimo_fijo=minimo.minimo_fijo)
    assert calcular_fila(replace(e, politica=guardada), CFG)["sugerido"] == 5.0


def test_el_tope_con_bodega_vacia_no_cuenta_lo_calzado_y_el_minimo_provisional_no_sube() -> None:
    """Revisión final: una compra calzada de 15 u. no sube el tope de cobertura con la bodega vacía."""
    from abasto_motor.vista_modelos import _tope_con_bodega_vacia

    base = _e(dd=1.0, plazo=10, mes_mayor_unidades=0.0, dias_habiles_tope_cobertura=20.0, compra=datos_de_compra(1, 1, 1))
    con_calzada = replace(base, comprometido_calzado=15.0, transito=15.0)
    sin = _tope_con_bodega_vacia(base, CFG, Politica(), 5.0)
    con = _tope_con_bodega_vacia(con_calzada, CFG, Politica(), 5.0)
    assert sin is not None and con == sin
