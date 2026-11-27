"""«¿Por qué esta cantidad?» (spec 2026-11-25, T4): fórmula simbólica y con números, y los datos usados."""

import copy
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from abasto_motor.arbol import (
    CONTRA_PEDIDO,
    MINIMO_FIJO,
    MINIMO_MAXIMO,
    NO_COMPRAR,
    PERIODICO,
    Politica,
    calcular_fila,
)
from abasto_motor.cantidades import datos_de_compra
from abasto_motor.explicacion import (
    FORMULA_POR_MODO,
    FORMULA_VARIANTE,
    PASOS_DETALLE,
    datos_usados,
    explicar,
    formula,
    n,
)
from abasto_motor.motor import calcular

sys.path.insert(0, str(Path(__file__).parent))
from test_arbol import FD, _e  # type: ignore[import-not-found]  # noqa: E402
from test_motor import _entrada, _item  # type: ignore[import-not-found]  # noqa: E402

_COMPLEMENTO = {
    "serie": [], "unidades_reconstruidas": 0.0, "unidades_especiales": 0.0, "recortados": [], "tope_winsor": None,
    "h_medio": 22, "meses_sigma": 12, "dias_censurados_ventana": 0, "ventana_censura": 120, "tasa_censura": 0.0,
    "proveedor": "Proveedor Uno", "proximo_dia_pedido": None, "siguiente_dia_pedido": None,
}  # fmt: skip


def _fila(modo: str | None = None, **cambios: Any) -> dict[str, Any]:
    politica = Politica(modo=modo, origen_modo="producto", minimo_fijo=40.0 if modo == MINIMO_FIJO else None)
    e = _e(politica=politica if modo else None, **cambios)
    return calcular_fila(e) | _COMPLEMENTO


@pytest.mark.parametrize("modo", [PERIODICO, MINIMO_MAXIMO, MINIMO_FIJO, CONTRA_PEDIDO, NO_COMPRAR])
def test_con_numeros_trae_los_numeros_exactos_de_la_fila(modo: str) -> None:
    f = _fila(modo)
    assert f["modo"] == modo
    fo = formula(f)
    for campo in ("sugerido", "nivel_objetivo", "posicion"):
        assert n(f[campo]) in fo["con_numeros"], (campo, fo["con_numeros"])
    assert FORMULA_POR_MODO[modo].split(";")[0] in fo["simbolica"] or modo in (PERIODICO, MINIMO_MAXIMO)


def test_periodico_normal_muestra_s_ss_y_la_posicion() -> None:
    f = _fila()  # GD-22: S = 72,17; IP 30; Q bruta 42,17 → 48 (caja de 12)
    fo = formula(f)
    assert fo["simbolica"].startswith(FORMULA_POR_MODO["periodico"])
    assert "Q = 72,17 − 30 = 42,17 → 48 u. (caja de 12, mínimo 12)" in fo["con_numeros"]
    assert "S = 3·15 + 27,17 = 72,17" in fo["con_numeros"]
    assert "SS = 1,645·20·√(15 / 22) = 27,17" in fo["con_numeros"]
    assert "IP = 30 + 0 − 0 = 30" in fo["con_numeros"]


def test_variantes_poisson_y_lote() -> None:
    lento = _fila(dd=0.1, sigma_mensual=1.0, stock=1.0, frecuencia=FD, compra=datos_de_compra(1, 1, 1))
    assert lento["distribucion"] == "poisson"
    assert formula(lento)["simbolica"].startswith(FORMULA_VARIANTE["periodico_poisson"])
    assert "Poisson⁻¹(" in formula(lento)["con_numeros"]
    rss = _fila(dd=0.5, sigma_mensual=3.0, stock=1.0, compra=datos_de_compra(12, 12, 24))
    assert rss["variante"] == "rss" and rss["punto_pedido"] is not None
    assert formula(rss)["simbolica"].startswith(
        FORMULA_VARIANTE[f"periodico_rss{'_poisson' if rss['distribucion'] == 'poisson' else ''}"]
    )
    assert f"s = {n(rss['punto_pedido'])}" in formula(rss)["con_numeros"]


def test_minimo_fijo_cubierto_dice_que_no_pides() -> None:
    f = _fila(MINIMO_FIJO, stock=50.0)
    assert f["sugerido"] == 0
    assert "IP = 50 ≥ mínimo = 40: no pides" in formula(f)["con_numeros"]


def test_tope_aparece_en_la_flecha() -> None:
    f = _fila(stock=0.0, historia_meses=1, historia_dias=40, mes_mayor_unidades=20.0)  # rojo: tope 1 × mes mayor
    assert f["tope_aplicado"] is not None
    assert f"con el tope de {n(f['tope_unidades'])} u.: {n(f['sugerido'])} u." in formula(f)["con_numeros"]


def test_datos_usados_refleja_la_fila() -> None:
    f = _fila(historia_meses=8, historia_dias=250, comprometido=2.0, transito=6.0)
    du = datos_usados(f)
    assert (du.meses_ventas, du.dias_ventas, du.banda_historia) == (8, 250, "amarillo")
    assert (du.plazo_dias_habiles, du.fuente_plazo, du.n_recepciones_plazo) == (10, "medido_sucursal", 5)
    assert du.fuente_plazo_texto == "mediana de tus últimas 5 recepciones en esta sucursal"
    assert (du.stock, du.transito, du.comprometido) == (30.0, 6.0, 2.0)
    assert (du.semaforo, du.semaforo_motivos) == (f["semaforo"], f["semaforo_motivos"])


def test_explicar_agrega_formula_y_datos_al_inicio_sin_cambiar_la_fila() -> None:
    f = _fila()
    antes = copy.deepcopy(f)
    pasos = explicar(f)
    assert f == antes  # RNF-MOT-004: explicar no toca ningún número
    assert [p["codigo_paso"] for p in pasos][:3] == ["FORMULA", "DATOS_USADOS", "DATOS"]
    assert pasos[0]["detalle"] == formula(f)
    assert pasos[1]["detalle"]["meses_ventas"] == f["historia_meses"]
    for paso in pasos[:2]:
        for campo, valor in paso["valores"].items():
            assert f[campo] == valor


def test_motor_completo_deja_el_detalle_fuera_del_texto_corrido() -> None:
    (f,) = calcular(_entrada(_item()))
    codigos = [p["codigo_paso"] for p in f["explicacion_pasos"]]
    assert codigos[:2] == ["FORMULA", "DATOS_USADOS"]
    textos = {p["codigo_paso"]: p["texto"] for p in f["explicacion_pasos"]}
    assert all(textos[c] not in f["explicacion"] for c in PASOS_DETALLE)
    assert len(f["explicacion"]) == len(codigos) - 2
    assert f"{n(f['h_medio'])})" in f["explicacion_pasos"][0]["detalle"]["con_numeros"] or f["distribucion"] == "poisson"


def test_falta_stock_no_rompe_la_formula() -> None:
    f = _fila(stock=None)
    assert "sin stock cargado" in formula(f)["con_numeros"]
    assert replace(_e(), stock=None).stock is None


def test_nuevo_sin_venta_esperada_no_dice_que_la_ingresaste() -> None:
    from abasto_motor.clasificacion import Estados

    nuevo = Estados(True, 1, 10, False, None, 0.0)
    f = _fila(estados=nuevo, demanda_mensual_propia=[12.0], stock=3.0, compra=datos_de_compra(1, 1, 1))
    assert "NUEVO_SIN_REFERENCIA" in f["banderas"]
    texto = next(p["texto"] for p in explicar(f) if p["codigo_paso"] == "POLITICA")
    assert "esperas vender" not in texto and "llevas vendido" in texto
    con_ref = _fila(estados=nuevo, venta_mensual_esperada=20.0, demanda_mensual_propia=[14.0], stock=3.0,
                    compra=datos_de_compra(1, 1, 1))  # fmt: skip
    assert "esperas vender" in next(p["texto"] for p in explicar(con_ref) if p["codigo_paso"] == "POLITICA")


def test_no_comprar_no_muestra_el_paso_del_monto_minimo() -> None:
    items = (_item(stock=14.0), _item("AR-2", stock=14.0, estado_ciclo_vida="descontinuado"))
    filas = {f["codigo"]: f for f in calcular(_entrada(*items, monto_minimo_clp=500000.0, costo_flete_clp=10000.0))}
    assert any(p["codigo_paso"] == "MONTO_MINIMO" for p in explicar(filas["AR-1"]))
    assert filas["AR-2"]["modo"] == NO_COMPRAR
    assert not any(p["codigo_paso"] == "MONTO_MINIMO" for p in explicar(filas["AR-2"]))
