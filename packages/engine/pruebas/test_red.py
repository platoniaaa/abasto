"""Traslados desde la bodega central con números a mano (ver el docstring de `abasto_motor.red`)."""

from typing import Any

import pytest

from abasto_motor.red import MOTIVO_PROACTIVO, MOTIVO_REACTIVO, explicar_traslado, traslados_desde_central

CODIGOS = {"cd": "CD", "s1": "S1", "s2": "S2"}


def _fila(
    sucursal: str,
    *,
    stock: float | None,
    posicion: float,
    dd: float,
    nivel: float,
    bruta: float,
    multiplo: float = 1.0,
    minimo: float = 0.0,
    riesgo: bool = False,
    producto: str = "p",
) -> dict[str, Any]:
    sugerido = 0.0 if bruta <= 0 else -(-max(bruta, minimo) // multiplo) * multiplo
    return {
        "producto_id": producto,
        "sucursal_id": sucursal,
        "stock": stock,
        "posicion": posicion,
        "dd": dd,
        "nivel_objetivo": nivel,
        "cantidad_bruta": bruta,
        "sugerido": sugerido,
        "minimo": minimo,
        "multiplo": multiplo,
        "riesgo_quiebre": riesgo,
    }


def test_la_central_reparte_su_exceso_primero_al_que_tiene_menos_cobertura() -> None:
    # Central sin venta propia: S_CD = 0, así que le sobran sus 30 u (E = 30, despachable = mín(30, 30) = 30).
    # S1: IP 2, DD 1 → cobertura 2; le faltan 19 − 2 = 17. S2: IP 6, DD 2 → cobertura 3; le faltan 38 − 6 = 32, múltiplo 10.
    # S1 va primero: recibe 17 y no compra. A S2 le quedan 30 − 17 = 13: le faltan 32 − 13 = 19 → compra 20 (múltiplo 10).
    central = _fila("cd", stock=30, posicion=30, dd=0, nivel=0, bruta=0)
    s1 = _fila("s1", stock=2, posicion=2, dd=1, nivel=19, bruta=17, riesgo=True)
    s2 = _fila("s2", stock=6, posicion=6, dd=2, nivel=38, bruta=32, multiplo=10)
    assert s2["sugerido"] == 40  # antes del traslado
    traslados = traslados_desde_central([s2, central, s1], "cd", CODIGOS)
    assert [(t.destino_id, t.cantidad, t.motivo) for t in traslados] == [
        ("s1", 17, MOTIVO_REACTIVO),
        ("s2", 13, MOTIVO_PROACTIVO),
    ]
    assert (s1["cantidad_bruta"], s1["sugerido"]) == (0, 0)
    assert (s2["cantidad_bruta"], s2["sugerido"]) == (19, 20)
    assert central["traslado_enviado"] == 30


def test_nunca_deja_a_la_central_bajo_su_nivel_objetivo() -> None:
    # Central con venta propia: S_CD = 12 e IP 30 → E = 18. S1 pide 17 (queda 1) y S2 recibe ese 1: 32 − 1 = 31 → compra 40.
    central = _fila("cd", stock=30, posicion=30, dd=0.5, nivel=12, bruta=0)
    s1 = _fila("s1", stock=2, posicion=2, dd=1, nivel=19, bruta=17)
    s2 = _fila("s2", stock=6, posicion=6, dd=2, nivel=38, bruta=32, multiplo=10)
    traslados = traslados_desde_central([central, s1, s2], "cd", CODIGOS)
    assert [t.cantidad for t in traslados] == [17, 1]
    assert sum(t.cantidad for t in traslados) == 30 - 12
    assert s2["sugerido"] == 40


def test_lo_que_viene_en_camino_no_se_despacha() -> None:
    # IP 25 (stock 5 + tránsito 20), S_CD 0 → E = 25, pero en la bodega hay 5: despachable = mín(25, 5) = 5.
    central = _fila("cd", stock=5, posicion=25, dd=0, nivel=0, bruta=0)
    s1 = _fila("s1", stock=0, posicion=0, dd=1, nivel=19, bruta=19, minimo=12, multiplo=12)
    (traslado,) = traslados_desde_central([central, s1], "cd", CODIGOS)
    assert traslado.cantidad == 5
    assert (s1["cantidad_bruta"], s1["sugerido"]) == (14, 24)  # 19 − 5 = 14 → sube al múltiplo 12: 24


def test_sin_exceso_sin_stock_o_sin_central_no_hay_traslado() -> None:
    llena = _fila("s1", stock=2, posicion=2, dd=1, nivel=19, bruta=17)
    justa = _fila("cd", stock=10, posicion=10, dd=1, nivel=10, bruta=0)
    assert traslados_desde_central([justa, llena], "cd", CODIGOS) == []
    sin_foto = _fila("cd", stock=None, posicion=0, dd=0, nivel=0, bruta=0)
    assert traslados_desde_central([sin_foto, llena], "cd", CODIGOS) == []
    assert traslados_desde_central([llena], "cd", CODIGOS) == []
    assert llena["sugerido"] == 17


def test_cantidades_enteras_y_por_producto() -> None:
    # 7,6 u de exceso: se trasladan 7 (piso). Otro producto sin central en la red no se toca.
    central = _fila("cd", stock=7.6, posicion=7.6, dd=0, nivel=0, bruta=0)
    s1 = _fila("s1", stock=0, posicion=0, dd=1, nivel=10, bruta=10)
    otro = _fila("s1", stock=0, posicion=0, dd=1, nivel=10, bruta=10, producto="q")
    (traslado,) = traslados_desde_central([central, s1, otro], "cd", CODIGOS)
    assert (traslado.producto_id, traslado.cantidad, s1["cantidad_bruta"]) == ("p", 7, pytest.approx(3))
    assert otro["sugerido"] == 10


def test_explicacion() -> None:
    central = _fila("cd", stock=30, posicion=30, dd=0, nivel=0, bruta=0)
    s1 = _fila("s1", stock=2, posicion=2, dd=1, nivel=19, bruta=17, riesgo=True)
    (traslado,) = traslados_desde_central([central, s1], "cd", CODIGOS)
    assert explicar_traslado(traslado, "Bodega Central") == [
        "Antes de comprar, trae 17 u desde Bodega Central: le sobran 30 u sobre su nivel objetivo.",
        "Tu sucursal se quedaría sin stock antes de que llegue una compra normal.",
    ]
