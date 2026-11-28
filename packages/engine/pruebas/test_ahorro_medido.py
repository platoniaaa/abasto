"""Ahorro medido (spec 2026-11-27): lo que de verdad cambió desde que se compra con las sugerencias, contra la línea base."""

from datetime import date, timedelta

from hypothesis import given
from hypothesis import strategies as st

from abasto_motor.ahorro_medido import (
    ESTADO_FALTAN_FOTOS,
    ESTADO_MEDIDO,
    ESTADO_POCO_TIEMPO,
    ESTADO_SIN_LINEA_BASE,
    ESTADO_SIN_PANEL,
    ESTADO_SIN_USO,
    PARTE_COSTO_MANTENER,
    PARTE_HORAS,
    PARTE_INMOVILIZADO,
    PARTE_QUIEBRES,
    EntradaMedida,
    MedidaPeriodo,
    Periodo,
    elegir_periodos,
    medir_ahorro,
)


def _habiles(desde: date, hasta: date) -> set[date]:
    dias = set()
    d = desde
    while d <= hasta:
        if d.weekday() < 5:
            dias.add(d)
        d += timedelta(days=1)
    return dias


INICIO = date(2026, 9, 1)  # martes
DATOS = date(2026, 11, 20)
FOTOS = {"s1": _habiles(date(2026, 6, 1), DATOS)}


# --- Elegir los períodos -----------------------------------------------------------------------------------------------------


def test_sin_pedidos_desde_sugerencias_no_hay_medicion() -> None:
    e = elegir_periodos(None, DATOS, FOTOS, set())
    assert e.estado == ESTADO_SIN_USO and e.antes is None and e.ahora is None
    assert e.texto is not None and "Todavía no apruebas ni envías pedidos desde las sugerencias" in e.texto


def test_linea_base_de_8_semanas_antes_del_inicio_y_ahora_del_mismo_largo() -> None:
    e = elegir_periodos(INICIO, DATOS, FOTOS, set())
    assert e.estado == ESTADO_MEDIDO, e.texto
    assert e.antes == Periodo(date(2026, 7, 7), date(2026, 8, 31))
    assert e.ahora == Periodo(date(2026, 9, 26), DATOS)
    assert e.antes is not None and e.ahora is not None and e.antes.dias == e.ahora.dias == 56
    assert e.fraccion_antes == 1.0 and e.fraccion_ahora == 1.0


def test_la_linea_base_empieza_en_la_primera_foto_si_hay_menos_de_8_semanas() -> None:
    fotos = {"s1": _habiles(date(2026, 8, 3), DATOS)}
    e = elegir_periodos(INICIO, DATOS, fotos, set())
    assert e.estado == ESTADO_MEDIDO and e.antes == Periodo(date(2026, 8, 3), date(2026, 8, 31))
    assert e.ahora == Periodo(DATOS - timedelta(days=28), DATOS)  # dura lo mismo: 29 días


def test_menos_de_4_semanas_de_historia_no_es_una_linea_base_justa() -> None:
    fotos = {"s1": _habiles(date(2026, 8, 10), DATOS)}
    e = elegir_periodos(INICIO, DATOS, fotos, set())
    assert e.estado == ESTADO_SIN_LINEA_BASE and e.antes is None
    assert e.texto == (
        "No tengo suficientes fotos de stock de antes del 01-09-2026 para una línea base justa: necesito 4 semanas con foto "
        "en al menos 8 de cada 10 días hábiles."
    )


def test_pocos_dias_con_foto_en_la_linea_base_no_alcanza() -> None:
    habiles = sorted(_habiles(date(2026, 7, 7), date(2026, 8, 31)))
    fotos = {"s1": set(habiles[::2]) | _habiles(INICIO, DATOS)}  # la mitad de los días hábiles
    e = elegir_periodos(INICIO, DATOS, fotos, set())
    assert e.estado == ESTADO_SIN_LINEA_BASE and e.fraccion_antes is not None and e.fraccion_antes < 0.8


def test_una_sucursal_sin_fotos_seguidas_tambien_cuenta() -> None:
    fotos = {"s1": FOTOS["s1"], "s2": {date(2026, 7, 7), date(2026, 8, 31)} | _habiles(INICIO, DATOS)}
    assert elegir_periodos(INICIO, DATOS, fotos, set()).estado == ESTADO_SIN_LINEA_BASE


def test_con_menos_de_4_semanas_de_uso_hay_que_esperar() -> None:
    e = elegir_periodos(date(2026, 11, 1), DATOS, FOTOS, set())
    assert e.estado == ESTADO_POCO_TIEMPO
    assert e.texto == "Llevas 20 días comprando con las sugerencias: necesito al menos 4 semanas para comparar."


def test_con_menos_tiempo_de_uso_que_la_linea_base_ahora_empieza_en_el_inicio() -> None:
    e = elegir_periodos(date(2026, 10, 1), DATOS, FOTOS, set())
    assert e.estado == ESTADO_MEDIDO and e.ahora == Periodo(date(2026, 10, 1), DATOS)


def test_sin_fotos_recientes_no_se_compara() -> None:
    fotos = {"s1": _habiles(date(2026, 6, 1), date(2026, 10, 31))}
    e = elegir_periodos(INICIO, DATOS, fotos, set())
    assert e.estado == ESTADO_FALTAN_FOTOS
    assert e.texto == "Te faltan fotos de stock en las últimas semanas para comparar de forma justa."


def test_los_feriados_no_cuentan_como_dias_sin_foto() -> None:
    feriados = {date(2026, 9, 18), date(2026, 9, 19)}  # el 19 es sábado
    fotos = {"s1": FOTOS["s1"] - feriados}
    e = elegir_periodos(INICIO, DATOS, fotos, feriados)
    assert e.estado == ESTADO_MEDIDO and e.fraccion_ahora == 1.0


# --- Medir -------------------------------------------------------------------------------------------------------------------


ANTES = Periodo(date(2026, 7, 7), date(2026, 8, 31))
AHORA = Periodo(date(2026, 9, 26), DATOS)


def _entrada(**c: object) -> EntradaMedida:
    base: dict[str, object] = {
        "antes": ANTES,
        "ahora": AHORA,
        "medida_antes": MedidaPeriodo(
            dias_par_medidos=400, dias_par_quiebre=40, inventario_promedio_clp=12_000_000.0, cmv_clp=6_000_000.0, dias_habiles=40
        ),
        "medida_ahora": MedidaPeriodo(
            dias_par_medidos=400, dias_par_quiebre=20, inventario_promedio_clp=9_000_000.0, cmv_clp=6_000_000.0, dias_habiles=40
        ),
        "pares_panel": 12,
        "pares_con_venta": 10,
        "pares_sin_costo": 1,
        "pares_solo_antes": 2,
        "pares_solo_ahora": 3,
        "lineas_sugeridas": 60,
        "pedidos_sugeridos": 8,
        "minutos_por_producto": 2.0,
        "minutos_por_pedido": 15.0,
    }
    base.update(c)
    return EntradaMedida(**base)  # type: ignore[arg-type]


def _partes(m: object) -> dict[str, dict[str, object]]:
    return {p["parte"]: p for p in m.partes}  # type: ignore[attr-defined]


def test_cuatro_partes_con_su_formula_y_sus_numeros() -> None:
    m = medir_ahorro(_entrada())
    assert m.estado == ESTADO_MEDIDO
    p = _partes(m)
    assert list(p) == [PARTE_QUIEBRES, PARTE_INMOVILIZADO, PARTE_COSTO_MANTENER, PARTE_HORAS]
    # Tasa de quiebre 10% → 5%: (0,1 − 0,05) × 400 = 20 días.
    assert p[PARTE_QUIEBRES]["valor"] == 20
    assert p[PARTE_QUIEBRES]["formula_con_numeros"] == "(10% − 5%) × 400 días medidos = 20 días"
    # DOI 80 → 60 días hábiles; venta diaria a costo $150.000: (80 − 60) × 150.000 = $3.000.000, una sola vez.
    assert p[PARTE_INMOVILIZADO]["valor"] == 3_000_000
    assert p[PARTE_INMOVILIZADO]["rotulo"] == "una sola vez"
    assert (
        p[PARTE_INMOVILIZADO]["formula_con_numeros"]
        == "(80 − 60 días de inventario) × $150.000 de venta diaria a costo = $3.000.000"
    )
    assert p[PARTE_COSTO_MANTENER]["valor"] == 750_000 and p[PARTE_COSTO_MANTENER]["rotulo"] == "al año"
    assert p[PARTE_COSTO_MANTENER]["estimado"] is True and p[PARTE_COSTO_MANTENER]["rango"] == [450_000, 1_050_000]
    # (60 × 2 + 8 × 15) / 60 = 4 horas en 56 días → 4 × 30 / 56 ≈ 2,1 horas al mes.
    assert p[PARTE_HORAS]["valor"] == 2.1 and p[PARTE_HORAS]["estimado"] is True
    assert p[PARTE_HORAS]["formula_con_numeros"] == "(60 × 2 + 8 × 15) / 60 = 4 horas en 56 días → 2,1 horas al mes"
    assert all(not x["sin_ganancia"] and x["falta"] is None for x in p.values())


def test_la_disponibilidad_de_los_dos_periodos_va_en_el_mismo_bloque() -> None:
    m = medir_ahorro(_entrada())
    assert m.antes["disponibilidad"] == 0.9 and m.ahora["disponibilidad"] == 0.95
    assert m.antes["dias_inventario"] == 80 and m.ahora["dias_inventario"] == 60
    assert m.cambio_disponibilidad_pp == 5.0


def test_los_supuestos_y_avisos_siempre_visibles() -> None:
    m = medir_ahorro(_entrada())
    assert m.supuestos["pares_panel"] == 12 and m.supuestos["costo_mantener_anual"] == 0.25
    assert m.supuestos["pares_nuevos"] == 3 and m.supuestos["pares_que_salieron"] == 2 and m.supuestos["pares_sin_costo"] == 1
    assert "Esto compara lo que pasó; no prueba que el cambio se deba solo a Abasto." in m.avisos
    # Julio-agosto contra septiembre-noviembre: aviso de temporada.
    assert any(a.startswith("Comparas septiembre a noviembre de 2026 con julio a agosto de 2026.") for a in m.avisos)


def test_mas_dias_sin_stock_no_es_ahorro() -> None:
    m = medir_ahorro(_entrada(medida_ahora=MedidaPeriodo(400, 60, 9_000_000.0, 6_000_000.0, 40)))
    q = _partes(m)[PARTE_QUIEBRES]
    assert q["valor"] == 0 and q["sin_ganancia"] is True
    assert q["texto_aviso"] == "Tus días sin stock subieron: 20 días más que con tu forma de comprar de antes."
    # Bajó el inventario, pero también la disponibilidad: no se rotula como ahorro ni se calcula el costo de mantener.
    inm = _partes(m)[PARTE_INMOVILIZADO]
    assert inm["valor"] == 3_000_000 and inm["es_ahorro"] is False
    assert inm["texto_aviso"] == (
        "Ojo: bajó tu inventario, pero también tu disponibilidad. Parte de esta baja puede estar costándote ventas."
    )
    assert _partes(m)[PARTE_COSTO_MANTENER]["valor"] is None


def test_si_el_inventario_subio_se_dice_en_vez_de_ahorro() -> None:
    m = medir_ahorro(_entrada(medida_ahora=MedidaPeriodo(400, 20, 15_000_000.0, 6_000_000.0, 40)))
    inm = _partes(m)[PARTE_INMOVILIZADO]
    assert inm["valor"] == 0 and inm["sin_ganancia"] is True and inm["es_ahorro"] is False
    assert inm["texto_aviso"] == "Comparado con tus ventas, tu inventario subió: hoy tienes $3.000.000 más que en tu línea base."
    assert _partes(m)[PARTE_COSTO_MANTENER]["valor"] is None


def test_sin_ventas_no_hay_dias_de_inventario() -> None:
    m = medir_ahorro(_entrada(medida_ahora=MedidaPeriodo(400, 20, 9_000_000.0, 0.0, 40)))
    inm = _partes(m)[PARTE_INMOVILIZADO]
    assert inm["valor"] is None and inm["falta"] == "Sin ventas en el período."
    assert m.ahora["dias_inventario"] is None


def test_sin_productos_que_vendan_no_hay_tasa_de_quiebre() -> None:
    m = medir_ahorro(
        _entrada(
            pares_con_venta=0,
            medida_antes=MedidaPeriodo(0, 0, 12_000_000.0, 6_000_000.0, 40),
            medida_ahora=MedidaPeriodo(0, 0, 9_000_000.0, 6_000_000.0, 40),
        )
    )
    q = _partes(m)[PARTE_QUIEBRES]
    assert q["valor"] is None and q["falta"] == "Ningún producto del panel vendió en tu línea base."
    assert m.antes["disponibilidad"] is None


def test_sin_costos_no_hay_plata() -> None:
    m = medir_ahorro(
        _entrada(medida_antes=MedidaPeriodo(400, 40, None, 0.0, 40), medida_ahora=MedidaPeriodo(400, 20, None, 0.0, 40))
    )
    inm = _partes(m)[PARTE_INMOVILIZADO]
    assert inm["valor"] is None and inm["falta"] == "Tus productos no tienen costo: no puedo valorizar el inventario."


def test_sin_pedidos_en_el_periodo_las_horas_son_cero() -> None:
    h = _partes(medir_ahorro(_entrada(lineas_sugeridas=0, pedidos_sugeridos=0)))[PARTE_HORAS]
    assert h["valor"] == 0


def test_sin_panel_no_se_mide() -> None:
    m = medir_ahorro(_entrada(pares_panel=0))
    assert m.estado == ESTADO_SIN_PANEL and m.partes == []
    assert m.texto == "No hay productos con fotos de stock en los dos períodos para comparar."


def test_con_h_de_la_empresa_no_es_estimado() -> None:
    c = _partes(medir_ahorro(_entrada(costo_mantener_anual=0.2, costo_mantener_por_defecto=False)))[PARTE_COSTO_MANTENER]
    assert c["valor"] == 600_000 and c["estimado"] is False and c["rango"] is None


@given(
    st.integers(1, 2000),
    st.integers(0, 2000),
    st.integers(0, 2000),
    st.floats(0, 1e8),
    st.floats(0, 1e8),
    st.floats(1, 1e8),
    st.floats(1, 1e8),
)
def test_nunca_negativo(medidos: int, q_a: int, q_h: int, i_a: float, i_h: float, c_a: float, c_h: float) -> None:
    m = medir_ahorro(
        _entrada(
            medida_antes=MedidaPeriodo(medidos, min(q_a, medidos), i_a, c_a, 40),
            medida_ahora=MedidaPeriodo(medidos, min(q_h, medidos), i_h, c_h, 40),
        )
    )
    for p in m.partes:
        assert p["valor"] is None or p["valor"] >= 0
