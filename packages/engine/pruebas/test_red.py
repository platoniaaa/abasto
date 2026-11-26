"""Traslados desde la bodega central con números a mano (ver el docstring de `abasto_motor.red`)."""

from typing import Any

import pytest

from abasto_motor.red import (
    MOTIVO_PROACTIVO,
    MOTIVO_REACTIVO,
    TIPO_ENTRE_SUCURSALES,
    TIPO_REPARTO_CENTRAL,
    Participante,
    explicar_traslado,
    repartir,
    traslados_desde_central,
    traslados_entre_sucursales,
)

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


def test_si_a_la_central_no_le_alcanza_reparte_igualando_cobertura() -> None:
    # Central sin venta propia: S_CD = 0, así que le sobran sus 30 u (E = 30, despachable = mín(30, 30) = 30).
    # S1: IP 2, DD 1, N 17. S2: IP 6, DD 2, N 32, múltiplo 10. Σ N = 49 > 30 → T con (T − 2) + (2T − 6) = 30: T = 12,667,
    # x = 10,667 y 19,333 → pisos 10 y 19 (29); la que sobra va al mayor resto (S1): 11 y 19. Las dos quedan con ~12,7 días.
    central = _fila("cd", stock=30, posicion=30, dd=0, nivel=0, bruta=0)
    s1 = _fila("s1", stock=2, posicion=2, dd=1, nivel=19, bruta=17, riesgo=True)
    s2 = _fila("s2", stock=6, posicion=6, dd=2, nivel=38, bruta=32, multiplo=10)
    assert s2["sugerido"] == 40  # antes del traslado
    traslados = traslados_desde_central([s2, central, s1], "cd", CODIGOS)
    assert [(t.destino_id, t.cantidad, t.motivo) for t in traslados] == [
        ("s1", 11, MOTIVO_REACTIVO),
        ("s2", 19, MOTIVO_PROACTIVO),
    ]
    assert (s1["cantidad_bruta"], s1["sugerido"]) == (6, 6)
    assert (s2["cantidad_bruta"], s2["sugerido"]) == (13, 20)
    assert central["traslado_enviado"] == 30
    assert central["reparto_insuficiente"]


def test_nunca_deja_a_la_central_bajo_su_nivel_objetivo() -> None:
    # Central con venta propia: S_CD = 12 e IP 30 → E = 18. (T − 2) + (2T − 6) = 18: T = 8,667 → 6,667 y 11,333 → 7 y 11.
    central = _fila("cd", stock=30, posicion=30, dd=0.5, nivel=12, bruta=0)
    s1 = _fila("s1", stock=2, posicion=2, dd=1, nivel=19, bruta=17)
    s2 = _fila("s2", stock=6, posicion=6, dd=2, nivel=38, bruta=32, multiplo=10)
    traslados = traslados_desde_central([central, s1, s2], "cd", CODIGOS)
    assert [t.cantidad for t in traslados] == [7, 11]
    assert sum(t.cantidad for t in traslados) == 30 - 12
    assert s2["sugerido"] == 30


def test_gd37_reparto_igualando_cobertura() -> None:
    reparto = repartir([Participante("a", 6, 2, 1, "A"), Participante("b", 9, 1, 2, "B"), Participante("c", 4, 0, 0.5, "C")], 10)
    assert reparto == {"a": 2, "b": 6, "c": 2}


def test_con_stock_suficiente_cada_una_recibe_su_necesidad_y_la_prioridad_va_primero() -> None:
    assert repartir([Participante("a", 3, 0, 1), Participante("b", 4, 0, 1)], 10) == {"a": 3, "b": 4}
    reparto = repartir([Participante("a", 5, 0, 1, prioridad=2), Participante("b", 5, 0, 1, prioridad=1)], 6)
    assert reparto == {"a": 1, "b": 5}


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


# ---------------------------------------------------------------- entre sucursales (decisión del fundador, 18-11-2026)

CODIGOS_RED = {"s1": "S1", "s2": "S2", "s3": "S3"}


def test_a_la_que_le_sobra_le_traslada_a_la_que_le_falta_antes_de_comprar() -> None:
    # S1 vende 1 u/día y tiene nivel objetivo S = 20, pero tiene 50 u: E = 50 − 20 = 30, despachable = mín(30, 50) = 30.
    # S2: IP 4, nivel 24, le faltan 20 (múltiplo 6: compraría 24). Recibe 20 de S1 y no compra nada.
    # S1 queda con 50 − 20 = 30 u ≥ 20: nunca bajo su nivel objetivo.
    s1 = _fila("s1", stock=50, posicion=50, dd=1, nivel=20, bruta=0)
    s2 = _fila("s2", stock=4, posicion=4, dd=2, nivel=24, bruta=20, multiplo=6, riesgo=True)
    assert s2["sugerido"] == 24
    (traslado,) = traslados_entre_sucursales([s1, s2], None, CODIGOS_RED)
    assert (traslado.origen_id, traslado.destino_id, traslado.cantidad, traslado.motivo, traslado.tipo) == (
        "s1",
        "s2",
        20,
        MOTIVO_REACTIVO,
        TIPO_ENTRE_SUCURSALES,
    )
    assert (s2["cantidad_bruta"], s2["sugerido"]) == (0, 0)
    assert s1["posicion"] - s1["traslado_enviado"] >= s1["nivel_objetivo"]


def test_lo_que_no_alcanza_se_compra_y_el_origen_no_baja_de_su_nivel() -> None:
    # S1: IP 26, S 20 → E = 6; en bodega solo 5 (el resto viene en camino): despachable = mín(6, 5) = 5.
    # S3 (cobertura 0 / 1 = 0) va antes que S2 (cobertura 3 / 1 = 3). S3 necesita 4: recibe 4. A S2 le quedan 5 − 4 = 1:
    # le faltan 10 → recibe 1 y compra 9 → con mínimo 12 compra 12. Sale en total 5 = despachable: S1 queda con IP 21 ≥ 20.
    s1 = _fila("s1", stock=5, posicion=26, dd=1, nivel=20, bruta=0)
    s2 = _fila("s2", stock=3, posicion=3, dd=1, nivel=13, bruta=10, minimo=12)
    s3 = _fila("s3", stock=0, posicion=0, dd=1, nivel=4, bruta=4)
    traslados = traslados_entre_sucursales([s2, s1, s3], None, CODIGOS_RED)
    assert [(t.destino_id, t.cantidad) for t in traslados] == [("s3", 4), ("s2", 1)]
    assert (s2["cantidad_bruta"], s2["sugerido"]) == (9, 12)
    assert s1["posicion"] - sum(t.cantidad for t in traslados) == 21


def test_el_destino_toma_primero_del_origen_que_mas_tiene() -> None:
    # S1 despacha 3 y S3 despacha 8: S2 necesita 10 → 8 de S3 y 2 de S1.
    s1 = _fila("s1", stock=13, posicion=13, dd=1, nivel=10, bruta=0)
    s2 = _fila("s2", stock=0, posicion=0, dd=1, nivel=10, bruta=10)
    s3 = _fila("s3", stock=18, posicion=18, dd=1, nivel=10, bruta=0)
    traslados = traslados_entre_sucursales([s1, s2, s3], None, CODIGOS_RED)
    assert [(t.origen_id, t.cantidad) for t in traslados] == [("s3", 8), ("s1", 2)]
    assert s2["sugerido"] == 0


def test_la_central_reparte_primero_y_lo_que_sigue_faltando_sale_de_otra_sucursal() -> None:
    # CD despacha 6 (E = 6). S1 necesita 10: recibe 6 de la central y le faltan 4, que le manda S2 (E = 30 − 20 = 10).
    central = _fila("cd", stock=6, posicion=6, dd=0, nivel=0, bruta=0)
    s1 = _fila("s1", stock=0, posicion=0, dd=1, nivel=10, bruta=10)
    s2 = _fila("s2", stock=30, posicion=30, dd=1, nivel=20, bruta=0)
    codigos = {**CODIGOS, **CODIGOS_RED}
    desde_central = traslados_desde_central([central, s1, s2], "cd", codigos)
    laterales = traslados_entre_sucursales([central, s1, s2], "cd", codigos)
    assert [(t.origen_id, t.cantidad, t.tipo) for t in desde_central + laterales] == [
        ("cd", 6, TIPO_REPARTO_CENTRAL),
        ("s2", 4, TIPO_ENTRE_SUCURSALES),
    ]
    assert s1["sugerido"] == 0


def test_sin_exceso_sin_foto_o_menos_de_una_unidad_no_hay_traslado_entre_sucursales() -> None:
    falta = _fila("s2", stock=0, posicion=0, dd=1, nivel=10, bruta=10)
    justa = _fila("s1", stock=10, posicion=10, dd=1, nivel=10, bruta=0)
    sin_foto = _fila("s3", stock=None, posicion=40, dd=1, nivel=10, bruta=0)
    casi = _fila("s1", stock=10.5, posicion=10.5, dd=1, nivel=10, bruta=0)
    assert traslados_entre_sucursales([justa, falta, sin_foto], None, CODIGOS_RED) == []
    assert traslados_entre_sucursales([casi, falta], None, CODIGOS_RED) == []
    assert falta["sugerido"] == 10


def test_explicacion_entre_sucursales() -> None:
    s1 = _fila("s1", stock=50, posicion=50, dd=1, nivel=20, bruta=0)
    s2 = _fila("s2", stock=4, posicion=4, dd=2, nivel=24, bruta=20)
    (traslado,) = traslados_entre_sucursales([s1, s2], None, CODIGOS_RED)
    assert explicar_traslado(traslado, "Sucursal Norte") == [
        "Antes de comprar, trae 20 u desde Sucursal Norte: le sobran 30 u sobre su nivel objetivo.",
        "Sucursal Norte queda con al menos 20 u, su nivel objetivo: el traslado no la deja corta.",
    ]


def test_el_traslado_no_deshace_el_tope_por_mes_mayor() -> None:
    # Bruta 1000, pero el tope por mes mayor la dejó en 300. Recibe 100 de S1: le faltan 900, pero la compra sigue en 300.
    s1 = _fila("s1", stock=200, posicion=200, dd=1, nivel=100, bruta=0)
    s2 = _fila("s2", stock=0, posicion=0, dd=10, nivel=1000, bruta=1000)
    s2.update(sugerido=300.0, tope_aplicado="mes_mayor", tope_unidades=300.0)
    (traslado,) = traslados_entre_sucursales([s1, s2], None, CODIGOS_RED)
    assert traslado.cantidad == 100
    assert (s2["cantidad_bruta"], s2["sugerido"]) == (900, 300)


def test_el_traslado_baja_el_tope_de_cobertura_en_lo_recibido() -> None:
    # El tope de cobertura (300) mide lo que llega en total: con 100 trasladadas, la compra baja a 200.
    s1 = _fila("s1", stock=200, posicion=200, dd=1, nivel=100, bruta=0)
    s2 = _fila("s2", stock=0, posicion=0, dd=10, nivel=1000, bruta=1000, multiplo=6)
    s2.update(sugerido=300.0, tope_aplicado="cobertura", tope_unidades=300.0)
    traslados_entre_sucursales([s1, s2], None, CODIGOS_RED)
    assert s2["sugerido"] == 198  # piso de 200 al múltiplo 6


def test_el_traslado_no_hace_comprar_sin_historia() -> None:
    # Banda sin_datos: el motor no sugiere (0) aunque falten 50. Con 10 trasladadas sigue sin sugerir compra.
    central = _fila("cd", stock=10, posicion=10, dd=0, nivel=0, bruta=0)
    s1 = _fila("s1", stock=0, posicion=0, dd=1, nivel=50, bruta=50)
    s1.update(sugerido=0.0, banda_historia="sin_datos", motivo="SIN_DATOS")
    traslados_desde_central([central, s1], "cd", CODIGOS)
    assert (s1["cantidad_bruta"], s1["sugerido"], s1["motivo"]) == (40, 0, "SIN_DATOS")


def test_si_bajo_el_tope_no_alcanza_el_minimo_no_compra() -> None:
    # Tope de cobertura 15 con mínimo 12: recibe 5 y bajo el tope quedan 10 < 12, así que no compra.
    s1 = _fila("s1", stock=25, posicion=25, dd=1, nivel=20, bruta=0)
    s2 = _fila("s2", stock=0, posicion=0, dd=1, nivel=40, bruta=40, minimo=12)
    s2.update(sugerido=15.0, tope_aplicado="cobertura", tope_unidades=15.0)
    traslados_entre_sucursales([s1, s2], None, CODIGOS_RED)
    assert s2["sugerido"] == 0
