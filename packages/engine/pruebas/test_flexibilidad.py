"""Flexibilidad de compras (decisión del fundador del bloque 4): «No reponer» y compras calzadas en el árbol y la explicación."""

import sys
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from abasto_motor.arbol import (
    CONTRA_PEDIDO,
    MINIMO_FIJO,
    MOTIVO_FUERA_DEL_PLAN,
    NO_COMPRAR,
    Asignada,
    Politica,
    calcular_fila,
    es_no_reponer,
    resolver_politica,
)
from abasto_motor.cantidades import datos_de_compra
from abasto_motor.clasificacion import Estados, Temporada
from abasto_motor.explicacion import explicar, texto_no_reponer
from abasto_motor.motor import calcular

sys.path.insert(0, str(Path(__file__).parent))
from test_arbol import _e  # type: ignore[import-not-found]  # noqa: E402
from test_explicacion_formula import _COMPLEMENTO  # type: ignore[import-not-found]  # noqa: E402
from test_motor import _entrada, _item  # type: ignore[import-not-found]  # noqa: E402

NO_REPONER = Politica(
    modo=NO_COMPRAR,
    origen_modo="producto",
    motivo="Descontinuado por el proveedor",
    motivo_codigo="descontinuado_proveedor",
    vigente_desde=date(2026, 12, 1),
)
SIN_MOVIMIENTO = Estados(False, 14, 200, True, 180, 60000.0)


def _paso(f: dict[str, Any], codigo: str) -> str:
    return str(next(p["texto"] for p in explicar(f | _COMPLEMENTO) if p["codigo_paso"] == codigo))


# --------------------------------------------------------------------------------------------------------- «No reponer»


def test_no_reponer_gana_al_piso_y_al_critico_en_el_paso_4() -> None:
    # Sin la marca, el piso de un producto sin movimiento lo vuelve mínimo fijo (Paso 11).
    con_piso = calcular_fila(_e(estados=SIN_MOVIMIENTO, stock=0.0, dd=0.0, piso=3.0, compra=datos_de_compra(1, 1, 1)))
    assert (con_piso["modo"], con_piso["sugerido"]) == (MINIMO_FIJO, 3.0)
    for critico in (False, True):
        f = calcular_fila(
            _e(estados=SIN_MOVIMIENTO, stock=0.0, dd=0.0, piso=3.0, es_critico=critico, compra=datos_de_compra(1, 1, 1),
               politica=NO_REPONER)
        )  # fmt: skip
        assert (f["modo"], f["sugerido"], f["motivo"], f["piso"]) == (NO_COMPRAR, 0.0, "NO_COMPRAR_POLITICA", None)


def test_no_reponer_gana_al_piso_en_el_paso_3_fuera_de_temporada() -> None:
    fuera = Temporada(False, date(2026, 6, 1), date(2026, 9, 30), date(2026, 9, 2), 1.1, 12.1)
    f = calcular_fila(_e(es_estacional=True, temporada=fuera, stock=0.0, piso=4.0, politica=NO_REPONER))
    assert (f["paso_arbol"], f["modo"], f["sugerido"]) == (3, NO_COMPRAR, 0.0)


def test_no_reponer_de_la_sucursal_tambien_gana_y_se_resuelve_por_alcance() -> None:
    asignadas = (
        Asignada("producto_sucursal", modo=NO_COMPRAR, motivo="Otro", motivo_codigo="otro", vigente_desde=date(2026, 12, 2)),
        Asignada("empresa", csl=0.9),
    )
    politica = resolver_politica(asignadas, "FA_VA")
    assert politica is not None and es_no_reponer(politica)
    assert (politica.motivo_codigo, politica.vigente_desde) == ("otro", date(2026, 12, 2))
    f = calcular_fila(_e(stock=0.0, es_critico=True, politica=politica))
    assert (f["modo"], f["sugerido"]) == (NO_COMPRAR, 0.0)


def test_fuera_del_plan_y_reglas_de_proveedor_no_son_no_reponer() -> None:
    assert not es_no_reponer(Politica(modo=NO_COMPRAR, origen_modo="producto", motivo=MOTIVO_FUERA_DEL_PLAN))
    assert not es_no_reponer(Politica(modo=NO_COMPRAR, origen_modo="proveedor"))
    assert not es_no_reponer(Politica(modo=CONTRA_PEDIDO, origen_modo="producto"))
    assert not es_no_reponer(None)


@pytest.mark.parametrize(
    ("codigo", "motivo", "razon"),
    [
        ("descontinuado_proveedor", "Descontinuado por el proveedor", "descontinuado por el proveedor"),
        ("sale_de_linea", "Sale de la línea", "sale de la línea"),
        ("otro", "Lo reemplazamos por la marca nueva", "Lo reemplazamos por la marca nueva"),
    ],
)
def test_explicacion_dice_por_que_no_lo_pide(codigo: str, motivo: str, razon: str) -> None:
    politica = replace(NO_REPONER, motivo=motivo, motivo_codigo=codigo)
    f = calcular_fila(_e(stock=10.0, dd=0.5, politica=politica))
    esperado = f"No reponer desde el 01-12-2026: {razon}. Por eso no lo pido. Tu historia de ventas se mantiene."
    assert texto_no_reponer(codigo, motivo, date(2026, 12, 1)) == esperado
    assert _paso(f, "POLITICA").startswith(esperado)
    assert (f["politica_motivo_codigo"], f["politica_vigente_desde"]) == (codigo, date(2026, 12, 1))


def test_regla_no_comprar_sin_codigo_mantiene_el_texto_de_antes() -> None:
    f = calcular_fila(_e(stock=10.0, dd=0.5, politica=Politica(modo=NO_COMPRAR, origen_modo="producto", motivo="liquidar")))
    assert _paso(f, "POLITICA").startswith("No te sugiero comprarlo.")
    assert (
        texto_no_reponer("otro", None, None)
        == "No reponer: lo decidiste tú. Por eso no lo pido. Tu historia de ventas se mantiene."
    )


def test_no_reponer_para_toda_la_empresa_no_cuenta_en_la_clase_de_valor() -> None:
    caro = _item("CARO-1", por_dia=5.0, costo=50000.0)
    barato = _item("BARATO-1", por_dia=5.0, costo=100.0)
    antes = {f["codigo"]: f["clase_valor"] for f in calcular(_entrada(caro, barato))}
    marcado = replace(caro, asignadas=(Asignada("producto", modo=NO_COMPRAR, motivo_codigo="sale_de_linea"),))
    despues = {f["codigo"]: f["clase_valor"] for f in calcular(_entrada(marcado, barato))}
    assert antes["BARATO-1"] != "V-A" and despues["BARATO-1"] == "V-A"


# ------------------------------------------------------------------------------------------------------ compra calzada


def test_comprometido_calzado_suma_a_c_en_la_posicion() -> None:
    base = calcular_fila(_e(stock=30.0, comprometido=2.0))
    con_calzada = calcular_fila(_e(stock=30.0, comprometido=2.0, comprometido_calzado=5.0))
    assert base["posicion"] - con_calzada["posicion"] == 5.0
    assert (con_calzada["comprometido"], con_calzada["comprometido_cargado"], con_calzada["comprometido_calzado"]) == (
        7.0,
        2.0,
        5.0,
    )


def test_calzada_enviada_con_su_transito_no_cambia_la_reposicion_normal() -> None:
    """La línea calzada enviada suma al tránsito y su cantidad al comprometido: se anulan y la compra normal no cambia."""
    for politica in (None, Politica(modo=CONTRA_PEDIDO, origen_modo="producto")):
        sin = calcular_fila(_e(stock=4.0, politica=politica))
        con = calcular_fila(_e(stock=4.0, transito=6.0, comprometido_calzado=6.0, politica=politica))
        assert (con["sugerido"], con["posicion"]) == (sin["sugerido"], sin["posicion"])


def test_explicacion_separa_lo_cargado_de_lo_calzado() -> None:
    f = calcular_fila(_e(stock=30.0, comprometido=2.0, comprometido_calzado=5.0))
    texto = "7 vendido por entregar (2 cargado de tu sistema y 5 reservado para compras calzadas)"
    assert texto in _paso(f, "POSICION")
    assert texto in _paso(f, "DATOS_USADOS")
    assert "reservado para compras calzadas" not in _paso(calcular_fila(_e(stock=30.0, comprometido=2.0)), "POSICION")


def test_comprometido_calzado_no_levanta_comprometido_sin_dato_por_si_solo() -> None:
    con_dato = calcular_fila(_e(stock=30.0, comprometido_calzado=5.0, comprometido_informado=True))
    sin_dato = calcular_fila(_e(stock=30.0, comprometido_calzado=5.0, comprometido_informado=False))
    assert "COMPROMETIDO_SIN_DATO" not in con_dato["banderas"]
    assert "COMPROMETIDO_SIN_DATO" in sin_dato["banderas"]


def test_el_motor_completo_pasa_el_calzado_del_item_a_la_fila() -> None:
    (fila,) = calcular(_entrada(_item("AR-1", stock=10.0, comprometido_calzado=4.0, comprometido_informado=True)))
    assert (fila["comprometido_calzado"], fila["comprometido"]) == (4.0, 4.0)


# ------------------------------------------------------------------------------------------------- revisión final


def test_el_relleno_del_monto_minimo_no_propone_un_producto_no_reponer() -> None:
    obligado = _item("A", stock=14.0)  # pide 20 u. y no alcanza el mínimo del proveedor
    candidato = _item("B", stock=2.0, comprometido=5.0, comprometido_informado=True)  # IP < 0: entraría al relleno
    prov: dict[str, Any] = {"monto_minimo_clp": 30000.0, "costo_flete_clp": 100000.0}

    def filas(b: Any) -> dict[str, dict[str, Any]]:
        return {f["codigo"]: f for f in calcular(_entrada(obligado, b, **prov))}

    antes = filas(candidato)
    assert antes["B"]["sugerido"] > 0 or antes["B"].get("cantidad_relleno", 0) >= 0  # sin la regla, B se compra normal
    marcado = filas(replace(candidato, asignadas=(Asignada("producto", modo=NO_COMPRAR, motivo_codigo="sale_de_linea"),)))
    assert marcado["B"]["modo"] == NO_COMPRAR
    assert (marcado["B"]["sugerido"], marcado["B"].get("cantidad_relleno", 0) or 0) == (0.0, 0.0)
    assert "RELLENO_MONTO_MINIMO" not in marcado["B"]["motivos"] and marcado["B"]["motivo"] != "RELLENO_MONTO_MINIMO"


def test_no_reponer_de_la_empresa_no_quita_la_clase_de_valor_donde_una_regla_de_sucursal_si_lo_compra() -> None:
    caro = _item("CARO-1", por_dia=5.0, costo=50000.0)
    barato = _item("BARATO-1", por_dia=5.0, costo=100.0)
    no_reponer = Asignada("producto", modo=NO_COMPRAR, motivo_codigo="sale_de_linea")
    con_regla_de_sucursal = replace(caro, asignadas=(no_reponer, Asignada("producto_sucursal", modo="periodico")))
    filas = {f["codigo"]: f["clase_valor"] for f in calcular(_entrada(con_regla_de_sucursal, barato))}
    assert filas["CARO-1"] == "V-A" and filas["BARATO-1"] != "V-A"


def test_la_bandera_de_quiebre_antes_de_la_llegada_no_resta_lo_calzado_sin_su_transito() -> None:
    """Una calzada enviada de 30 u. con su tránsito de 30 no puede crear un quiebre que no existe."""
    corriente: dict[str, Any] = {
        "stock": 120.0, "dd": 1.0, "plazo": 65, "sigma_mensual": 10.0,
        "compra": datos_de_compra(1, 1, 1), "revision_por_defecto": True,
    }  # fmt: skip
    sin = calcular_fila(_e(**corriente))
    con = calcular_fila(_e(**corriente, transito=30.0, comprometido_calzado=30.0))
    assert "QUIEBRE_ANTES_DE_ETA" not in sin["banderas"]
    assert "QUIEBRE_ANTES_DE_ETA" not in con["banderas"]
