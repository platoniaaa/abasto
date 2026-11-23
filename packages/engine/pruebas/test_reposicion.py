"""Reposición con números calculados a mano (ver el docstring de `abasto_motor.reposicion`)."""

from datetime import date, timedelta
from typing import Any

import polars as pl
import pytest

from abasto_motor.reposicion import (
    MOTIVO_COMPRAR,
    MOTIVO_SIN_PROVEEDOR,
    MOTIVO_SIN_STOCK,
    MOTIVO_SIN_VENTAS,
    MOTIVO_SOBRESTOCK,
    MOTIVO_SUFICIENTE,
    Parametros,
    calcular,
    dias_de_ventana,
    explicar,
    factor_seguridad,
    redondear_cantidad,
)

CORTE = date(2026, 10, 31)
P7 = Parametros(nivel_servicio=0.95, dias_recientes=10, dias_cobertura=7)


def _ventas(cantidades: list[float], producto: str = "p") -> pl.DataFrame:
    fechas = [CORTE - timedelta(days=i) for i in range(len(cantidades))]
    return pl.DataFrame(
        {"producto_id": [producto] * len(fechas), "sucursal_id": ["s"] * len(fechas), "fecha": fechas, "cantidad": cantidades},
        schema={"producto_id": pl.String, "sucursal_id": pl.String, "fecha": pl.Date, "cantidad": pl.Float64},
    )


def _item(
    stock: float | None = 30.0, transito: float = 0.0, plazo: float | None = 9.0, minimo: float = 0.0, multiplo: float = 1.0
) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "producto_id": ["p"],
            "sucursal_id": ["s"],
            "stock": [stock],
            "transito": [transito],
            "plazo": [plazo],
            "minimo": [minimo],
            "multiplo": [multiplo],
        },
        schema={
            "producto_id": pl.String,
            "sucursal_id": pl.String,
            "stock": pl.Float64,
            "transito": pl.Float64,
            "plazo": pl.Float64,
            "minimo": pl.Float64,
            "multiplo": pl.Float64,
        },
    )


def _fila(item: pl.DataFrame, ventas: pl.DataFrame, dias: int = 10, p: Parametros = P7) -> dict[str, Any]:
    return calcular(item, ventas, CORTE, dias, p).to_dicts()[0]


ALTERNADA = [3.0, 5.0] * 5  # suma 40, DD 4; Σq² = 170; varianza (170 − 10 × 16) / 9 = 10/9; σ = 1,054093


@pytest.mark.parametrize(
    ("csl", "k"), [(0.80, 0.842), (0.85, 1.036), (0.90, 1.282), (0.95, 1.645), (0.97, 1.881), (0.98, 2.054), (0.99, 2.326)]
)
def test_factor_de_seguridad_de_03(csl: float, k: float) -> None:
    assert factor_seguridad(csl) == k


@pytest.mark.parametrize(
    ("bruta", "minimo", "multiplo", "esperada"),
    [(39.2, 24, 12, 48), (5, 24, 12, 24), (5, 30, 12, 36), (24, 0, 12, 24), (0.4, 0, 1, 1), (0, 24, 12, 0), (-3, 24, 12, 0)],
)
def test_redondeo_a_minimo_y_multiplo(bruta: float, minimo: float, multiplo: float, esperada: float) -> None:
    assert redondear_cantidad(bruta, minimo, multiplo) == esperada


def test_caso_completo_a_mano() -> None:
    fila = _fila(_item(minimo=24, multiplo=12), _ventas(ALTERNADA))
    assert fila["dd"] == pytest.approx(4)
    assert fila["sigma"] == pytest.approx(1.054093, abs=1e-6)
    assert fila["stock_seguridad"] == pytest.approx(5.201948, abs=1e-5)  # 1,645 × 1,054093 × 3
    assert fila["punto_reorden"] == pytest.approx(41.201948, abs=1e-5)  # 4 × 9 + SS
    assert fila["nivel_objetivo"] == pytest.approx(69.201948, abs=1e-5)  # s + 4 × 7
    assert fila["posicion"] == 30
    assert fila["cantidad_bruta"] == pytest.approx(39.201948, abs=1e-5)
    assert fila["sugerido"] == 48  # máx(39,2; 24) al múltiplo de 12
    assert fila["riesgo_quiebre"] is True  # 30 / 4 = 7,5 días < 9
    assert fila["dias_para_agotar"] == pytest.approx(7.5)
    assert fila["exceso"] == 0
    assert fila["motivo"] == MOTIVO_COMPRAR


def test_los_dias_sin_venta_cuentan_en_el_promedio_y_la_desviacion() -> None:
    # 20 u en un solo día de 10: DD 2; varianza (400 − 10 × 4) / 9 = 40; σ = 6,324555
    fila = _fila(_item(), _ventas([20.0]))
    assert fila["dd"] == pytest.approx(2)
    assert fila["sigma"] == pytest.approx(6.324555, abs=1e-6)


def test_lo_vendido_fuera_de_la_ventana_no_cuenta() -> None:
    fila = _fila(_item(), _ventas([1.0] * 10 + [999.0]))
    assert fila["dd"] == pytest.approx(1)


def test_las_devoluciones_se_descuentan_del_dia_y_no_lo_dejan_negativo() -> None:
    ventas = pl.concat([_ventas([10.0, 4.0]), _ventas([-4.0, -9.0])])  # día 1: 6; día 2: −5 → 0
    assert _fila(_item(), ventas)["dd"] == pytest.approx(0.6)


def test_el_transito_entra_a_la_posicion_y_evita_pedir_dos_veces() -> None:
    fila = _fila(_item(transito=20), _ventas(ALTERNADA))
    assert fila["posicion"] == 50
    assert fila["sugerido"] == 0
    assert fila["riesgo_quiebre"] is False
    assert fila["motivo"] == MOTIVO_SUFICIENTE


def test_justo_en_el_punto_de_reorden_se_pide() -> None:
    constante = [4.0] * 10  # σ 0: s = 36, S = 64
    assert _fila(_item(stock=36), _ventas(constante))["sugerido"] == 28
    assert _fila(_item(stock=36.5), _ventas(constante))["sugerido"] == 0


def test_stock_negativo_cuenta_como_cero() -> None:
    fila = _fila(_item(stock=-5), _ventas([4.0] * 10))
    assert fila["posicion"] == 0
    assert fila["sugerido"] == 64


def test_sobrestock() -> None:
    fila = _fila(_item(stock=100, multiplo=12), _ventas([4.0] * 10))  # 100 − (64 + 12)
    assert fila["exceso"] == 24
    assert fila["sugerido"] == 0
    assert fila["motivo"] == MOTIVO_SOBRESTOCK


def test_sin_ventas_no_se_compra_y_no_divide_por_cero() -> None:
    fila = _fila(_item(stock=0), _ventas([]))
    assert (fila["dd"], fila["sugerido"], fila["motivo"], fila["dias_para_agotar"]) == (0, 0, MOTIVO_SIN_VENTAS, None)
    assert fila["riesgo_quiebre"] is False


def test_sin_stock_cargado_o_sin_proveedor_no_inventa_cantidad() -> None:
    assert _fila(_item(stock=None), _ventas(ALTERNADA))["motivo"] == MOTIVO_SIN_STOCK
    assert _fila(_item(stock=None), _ventas(ALTERNADA))["sugerido"] == 0
    assert _fila(_item(plazo=None), _ventas(ALTERNADA))["motivo"] == MOTIVO_SIN_PROVEEDOR
    assert _fila(_item(plazo=None), _ventas(ALTERNADA))["sugerido"] == 0


def test_ventana_acotada_por_la_historia() -> None:
    assert dias_de_ventana(CORTE, CORTE - timedelta(days=4), Parametros(dias_recientes=90)) == 5
    assert dias_de_ventana(CORTE, CORTE - timedelta(days=400), Parametros(dias_recientes=90)) == 90


def test_explicacion_usa_los_mismos_numeros() -> None:
    fila = _fila(_item(minimo=24, multiplo=12), _ventas(ALTERNADA))
    texto = " ".join(explicar(fila, 10, P7))
    assert "4 u/día" in texto
    assert "5,2 u" in texto
    assert "41,2 u" in texto
    assert "se piden 48 u" in texto
    assert "Riesgo de quiebre" in texto
