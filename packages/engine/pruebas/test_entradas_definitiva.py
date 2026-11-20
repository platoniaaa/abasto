"""Políticas por alcance (RF-MOT-075), configuración versionada (RF-MOT-140) y equivalencias (RF-MOT-031)."""

from datetime import date

from abasto_motor.arbol import Asignada, Configuracion, configuracion_desde, resolver_politica, segmento
from abasto_motor.calendario import Calendario
from abasto_motor.demanda import HistoriaDia
from abasto_motor.equivalencias import Equivalencia, aplicar, productos_en_ciclo
from abasto_motor.motor import Entrada, Item, calcular


def test_cada_campo_sale_del_alcance_mas_especifico() -> None:
    asignadas = [
        Asignada("proveedor", modo="minimo_maximo", csl=0.9, motivo="regla del proveedor"),
        Asignada("producto_sucursal", csl=0.99, motivo="clave en esta sucursal"),
        Asignada("empresa", modo="periodico", piso=2, motivo="general"),
    ]
    p = resolver_politica(asignadas, "FA_VB")
    assert p is not None
    assert (p.modo, p.origen_modo) == ("minimo_maximo", "proveedor")
    assert (p.csl, p.origen_csl) == (0.99, "producto_sucursal")
    assert p.piso == 2


def test_la_de_segmento_vale_solo_para_su_segmento() -> None:
    asignadas = [Asignada("segmento", modo="contra_pedido", segmento_codigo="FD_VC", motivo="lentos")]
    assert resolver_politica(asignadas, "FA_VA") is None
    p = resolver_politica(asignadas, "FD_VC")
    assert p is not None and p.modo == "contra_pedido" and p.origen_modo == "segmento"


def test_codigo_de_segmento() -> None:
    assert segmento("F-A", "V-B", es_critico=False) == "FA_VB"
    assert segmento("F-D", None, es_critico=False) == "FD_VC"
    assert segmento("F-A", "V-A", es_critico=True) == "CRITICO"


def test_configuracion_desde_parametros_reemplaza_solo_lo_que_conoce() -> None:
    cfg = configuracion_desde({"poisson_lambda_max": 8, "tabla_csl": {"F-A|V-A": 0.99}, "clave_ajena": 1})
    assert cfg.poisson_lambda_max == 8
    assert cfg.tabla_csl[("F-A", "V-A")] == 0.99
    assert cfg.tabla_csl[("F-B", "V-B")] == Configuracion().tabla_csl[("F-B", "V-B")]
    assert cfg.lote_cobertura_dias_habiles == Configuracion().lote_cobertura_dias_habiles


def _item(producto: str, venta: float, stock: float) -> Item:
    ventas = {date(2026, m, 15): venta for m in range(1, 11)}
    return Item(producto, "s", producto, HistoriaDia(ventas_base=ventas), stock=stock)


def test_gd16_el_nuevo_hereda_historia_y_posicion_del_antiguo() -> None:
    items, ciclo = aplicar([_item("a", 10, 6), _item("b", 4, 2)], [Equivalencia("a", "b", 2)])
    antiguo, nuevo = items
    assert not ciclo
    assert antiguo.estado_ciclo_vida == "reemplazado"
    assert nuevo.historia.ventas_base[date(2026, 3, 15)] == 24
    assert nuevo.stock == 14


def test_cadena_se_acumula_en_el_ultimo_y_el_ciclo_se_ignora() -> None:
    items, _ = aplicar([_item("a", 1, 1), _item("b", 1, 1), _item("c", 1, 1)], [Equivalencia("a", "b"), Equivalencia("b", "c")])
    assert items[2].stock == 3
    items, ciclo = aplicar([_item("a", 1, 1), _item("b", 1, 1)], [Equivalencia("a", "b"), Equivalencia("b", "a")])
    assert ciclo == {"a", "b"}
    assert [i.estado_ciclo_vida for i in items] == ["activo", "activo"]


def test_ciclo_marca_reemplazo_ciclo_en_la_fila_y_su_explicacion() -> None:
    """RF-MOT-031.CA4: a → b → a no se aplica, y los dos llevan REEMPLAZO_CICLO hasta que se corrija; c → d sí se aplica."""
    equivalencias = [Equivalencia("a", "b"), Equivalencia("b", "a"), Equivalencia("c", "d")]
    assert productos_en_ciclo(equivalencias) == {"a", "b"}
    items, _ = aplicar([_item("a", 1, 1), _item("b", 1, 1), _item("c", 1, 1), _item("d", 1, 1)], equivalencias)
    assert [i.banderas_entrada for i in items] == [("REEMPLAZO_CICLO",), ("REEMPLAZO_CICLO",), (), ()]
    entrada = Entrada(date(2026, 10, 31), items, {}, {"s": Calendario()}, date(2026, 1, 15))
    filas = {f["producto_id"]: f for f in calcular(entrada)}
    assert "REEMPLAZO_CICLO" in filas["a"]["banderas"] and "REEMPLAZO_CICLO" in filas["b"]["banderas"]
    assert "REEMPLAZO_CICLO" not in filas["d"]["banderas"]
    assert any("forman un ciclo" in paso for paso in filas["a"]["explicacion"])
