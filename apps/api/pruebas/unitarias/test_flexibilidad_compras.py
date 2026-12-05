"""Flexibilidad de compras (bloque 4), las partes sin base de datos: vigencia de «No reponer», venta del día de una calzada
entregada, aviso sobre el doble, adherencia simple, documento para el proveedor y reglas de los pedidos de sucursal."""

from collections import namedtuple
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from abasto_api.compras.indicadores_04 import LineaEnviada, adherencia
from abasto_api.compras.motor_entrada import (
    EntregaCalzada,
    fecha_de_vigencia,
    politicas_vigentes,
    separar_ventas_calzadas,
)
from abasto_api.compras.no_reponer import marca_de, motivo_de_la_regla, texto_aviso_sucursales
from abasto_api.compras.servicio import agrupar_por_producto, sobre_el_doble
from abasto_api.compras.solicitudes import TEXTO_OTRA_SUCURSAL, exigir_sucursal_permitida
from abasto_api.errores import ErrorAbasto

HOY = date(2026, 12, 5)


# ------------------------------------------------------------------------------------------------------------ No reponer


def test_una_regla_que_rige_desde_manana_no_se_usa_en_la_corrida_de_hoy() -> None:
    hoy = SimpleNamespace(vigente_desde=HOY, modo="no_comprar")
    manana = SimpleNamespace(vigente_desde=date(2026, 12, 6), modo="no_comprar")
    sin_fecha = SimpleNamespace(vigente_desde=None, modo="periodico")
    assert politicas_vigentes([hoy, manana, sin_fecha], HOY) == [hoy, sin_fecha]


def test_una_marca_hecha_hoy_rige_aunque_los_datos_sean_de_ayer() -> None:
    ayer = date(2026, 12, 4)
    marca_de_hoy = SimpleNamespace(vigente_desde=HOY, modo="no_comprar")
    assert fecha_de_vigencia(ayer, HOY) == HOY
    assert politicas_vigentes([marca_de_hoy], fecha_de_vigencia(ayer, HOY)) == [marca_de_hoy]
    # Si los datos son más nuevos que el reloj (zona horaria, carga adelantada), manda la fecha de los datos.
    assert fecha_de_vigencia(date(2026, 12, 6), HOY) == date(2026, 12, 6)


def test_el_aviso_de_las_sucursales_donde_manda_otra_regla() -> None:
    assert texto_aviso_sucursales([]) is None
    assert texto_aviso_sucursales(["Centro"]) == (
        "En Centro manda otra regla de este producto: ahí Abasto lo sigue reponiendo. Cámbiala en Configuración > Reglas o"
        " marca No reponer en esa sucursal."
    )
    assert (texto_aviso_sucursales(["Centro", "Norte", "Sur"]) or "").startswith("En Centro, Norte y Sur mandan otras reglas")


@pytest.mark.parametrize(
    ("codigo", "texto", "esperado"),
    [
        ("descontinuado_proveedor", None, "Descontinuado por el proveedor"),
        ("sale_de_linea", "  ", "Sale de la línea"),
        ("sale_de_linea", "queda en liquidación", "Sale de la línea: queda en liquidación"),
        ("otro", " Lo reemplaza la marca nueva ", "Lo reemplaza la marca nueva"),
    ],
)
def test_el_motivo_de_la_regla(codigo: str, texto: str | None, esperado: str) -> None:
    assert motivo_de_la_regla(codigo, texto) == esperado


def test_otro_motivo_pide_texto_y_un_codigo_desconocido_no_vale() -> None:
    with pytest.raises(ErrorAbasto) as error:
        motivo_de_la_regla("otro", "   ")
    assert error.value.mensaje == "Cuéntanos en pocas palabras por qué no lo repones."
    with pytest.raises(ErrorAbasto):
        motivo_de_la_regla("liquidar", None)


def test_la_marca_sale_de_las_columnas_de_la_consulta() -> None:
    sucursal = uuid4()
    fila = SimpleNamespace(no_reponer_motivo="Sale de la línea", no_reponer_desde=HOY, no_reponer_sucursal_id=sucursal)
    marca = marca_de(fila)
    assert marca is not None and (marca.motivo, marca.desde, marca.sucursal_id) == ("Sale de la línea", HOY, sucursal)
    assert marca_de(SimpleNamespace(no_reponer_motivo=None)) is None
    assert marca_de(SimpleNamespace()) is None


# -------------------------------------------------------------------------------------------------------- compra calzada


def test_la_venta_del_dia_de_entrega_pasa_a_especial_con_tope_en_la_venta() -> None:
    a, b = ("P1", "S1"), ("P2", "S1")
    dia, otro_dia = date(2026, 12, 1), date(2026, 12, 2)
    ventas = {
        a: {"base": {dia: 10.0, otro_dia: 4.0}},
        b: {"base": {dia: 3.0}, "especial": {dia: 1.0}},
    }
    entregas = [
        EntregaCalzada(a, dia, 6.0, dia),
        EntregaCalzada(b, dia, 5.0, dia),
        EntregaCalzada(("P9", "S1"), dia, 2.0, dia),
    ]
    separar_ventas_calzadas(ventas, entregas)
    assert ventas[a] == {"base": {dia: 4.0, otro_dia: 4.0}, "especial": {dia: 6.0}}
    # Se entregaron 5 pero en la ventana solo hubo 3 de venta base: se mueven 3 y el día queda sin venta base.
    assert ventas[b] == {"base": {}, "especial": {dia: 4.0}}


def test_la_venta_de_la_calzada_se_busca_en_los_dias_cercanos_a_la_entrega() -> None:
    """El cliente pagó (y se facturó) el 01-12 y la entrega se marcó el 05-12: se mueve el pico del 01-12, no la venta normal."""
    par = ("P1", "S1")
    ventas = {par: {"base": {date(2026, 12, d): v for d, v in [(1, 52.0), (2, 3.0), (3, 2.0), (4, 3.0), (5, 2.0)]}}}
    separar_ventas_calzadas(ventas, [EntregaCalzada(par, date(2026, 12, 5), 50.0, date(2026, 11, 28))])
    assert ventas[par]["especial"] == {date(2026, 12, 1): 50.0}
    assert ventas[par]["base"] == {date(2026, 12, d): v for d, v in [(1, 2.0), (2, 3.0), (3, 2.0), (4, 3.0), (5, 2.0)]}


def test_la_ventana_no_va_antes_de_registrar_la_calzada_ni_mas_alla_de_tres_dias_despues() -> None:
    par = ("P1", "S1")
    antes, registro, entrega, lejos = date(2026, 11, 20), date(2026, 12, 1), date(2026, 12, 3), date(2026, 12, 7)
    ventas = {par: {"base": {antes: 40.0, registro: 4.0, date(2026, 12, 6): 5.0, lejos: 30.0}}}
    separar_ventas_calzadas(ventas, [EntregaCalzada(par, entrega, 20.0, registro)])
    # Solo cuentan el 01-12 (registro) y el 06-12 (3 días después): 9 de las 20.
    assert ventas[par]["especial"] == {date(2026, 12, 6): 5.0, registro: 4.0}
    assert ventas[par]["base"] == {antes: 40.0, lejos: 30.0}


# ----------------------------------------------------------------------------------------------- comprar más de lo sugerido


@pytest.mark.parametrize(
    ("cantidad", "sugerido", "esperado"),
    [(21, 10, True), (20, 10, False), (5, 10, False), (3, 0, False), (3, None, False), (Decimal("20.5"), Decimal(10), True)],
)
def test_el_aviso_sobre_el_doble(cantidad: float, sugerido: float | None, esperado: bool) -> None:
    assert sobre_el_doble(cantidad, sugerido) is esperado


def _linea(tipo: str, cantidad: float, sugerida: float | None, costo: float = 100.0) -> LineaEnviada:
    return LineaEnviada(tipo, Decimal(str(cantidad)), None if sugerida is None else Decimal(str(sugerida)), Decimal(str(costo)))


def test_adherencia_simple_de_8_a_12_sobre_10_es_seguida_y_las_calzadas_no_cuentan() -> None:
    lineas = [
        _linea("reposicion", 8, 10),
        _linea("reposicion", 12, 10),
        _linea("reposicion", 13, 10),  # de más: 3 × $100
        _linea("reposicion", 5, 10),
        _linea("pedido_sucursal", 2, None),  # fuera de sugerencia: $200
        _linea("calzada", 50, None, 1000.0),  # compra para clientes: aparte
    ]
    indicador = adherencia(lineas)
    assert (indicador.estado, indicador.valor, indicador.unidad) == ("calculado", 50.0, "%")
    assert indicador.texto == (
        "De lo que Abasto sugirió, compraste lo sugerido (±20%) en 50% de las líneas. Compraste de más $500 y fuera de"
        " sugerencia $200."
    )
    assert indicador.detalle["lineas_seguidas"] == 2 and indicador.detalle["compra_para_clientes_clp"] == 50000
    assert indicador.detalle["sobrecompra_clp"] == 500  # 2 × $100 de la línea de 12 más 3 × $100 de la de 13
    assert indicador.detalle["fuera_de_sugerencia_fraccion"] == round(200 / (3800 + 200), 4)


def test_sin_lineas_sugeridas_enviadas_la_adherencia_dice_que_falta() -> None:
    indicador = adherencia([_linea("calzada", 5, None), _linea("pedido_sucursal", 1, None)])
    assert indicador.estado == "faltan_datos" and indicador.valor is None
    assert indicador.motivo == "Todavía no enviaste OC este mes con productos que Abasto haya sugerido."


# --------------------------------------------------------------------------------------------- documento para el proveedor


def test_el_documento_suma_por_producto_y_no_lleva_referencias_del_cliente() -> None:
    Fila = namedtuple("Fila", "codigo descripcion cantidad costo_unitario_clp monto_linea_clp tipo_linea calzadas")
    lineas = [
        Fila("B1", "Producto B", Decimal(2), Decimal(500), Decimal(1000), "reposicion", []),
        Fila("A1", "Producto A", Decimal(48), Decimal(1000), Decimal(48000), "reposicion", []),
        Fila("A1", "Producto A", Decimal(3), Decimal(1000), Decimal(3000), "calzada", [{"referencia_cliente": "COT-77"}]),
    ]
    documento = agrupar_por_producto(lineas)
    assert [(x.codigo, x.cantidad, x.monto_linea_clp) for x in documento] == [
        ("A1", Decimal(51), Decimal(51000)),
        ("B1", Decimal(2), Decimal(1000)),
    ]
    assert "COT-77" not in repr(documento)


# ------------------------------------------------------------------------------------------------------ pedidos de sucursal


def test_el_encargado_pide_solo_para_sus_sucursales() -> None:
    propia, ajena = uuid4(), uuid4()
    exigir_sucursal_permitida(propia, (propia,))
    exigir_sucursal_permitida(ajena, "todas")
    with pytest.raises(ErrorAbasto) as error:
        exigir_sucursal_permitida(ajena, (propia,))
    assert error.value.mensaje == TEXTO_OTRA_SUCURSAL
