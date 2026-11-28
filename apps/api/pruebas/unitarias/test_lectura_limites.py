"""Fechas y cantidades fuera de rango en el archivo son errores de su fila, no errores internos. Datos sintéticos."""

from datetime import date

import pytest

from abasto_api.compras import lector
from abasto_api.compras.planillas import TipoPlanilla

HOY = date(2026, 11, 4)


def _errores(tipo: TipoPlanilla, contenido: str) -> list[tuple[int, str, str]]:
    analisis = lector.analizar(tipo, contenido.encode(), "a.csv", hoy=HOY)
    return [(e.fila, e.columna, e.mensaje) for e in analisis.lectura.errores]


@pytest.mark.parametrize("fecha", ["05-03-0026", "0026-03-05", "03-11-2016"])
def test_una_fecha_de_hace_mas_de_10_anos_es_error_de_su_fila(fecha: str) -> None:
    contenido = f"Fecha;Código;Sucursal;Cantidad\n{fecha};A1;Centro;3\n05-03-2026;B2;Centro;4\n"
    assert _errores("ventas", contenido) == [(2, "Fecha", "Fecha: no puede ser anterior al 04-11-2016: son más de 10 años.")]


def test_la_fecha_del_stock_tambien_tiene_el_minimo() -> None:
    contenido = "Código;Sucursal;Stock;Fecha\nA1;Centro;3;01-01-0026\n"
    assert _errores("stock", contenido) == [(2, "Fecha", "Fecha: no puede ser anterior al 04-11-2016: son más de 10 años.")]


def test_un_mes_de_hace_mas_de_10_anos_es_error_de_su_fila() -> None:
    contenido = "Mes;Código;Sucursal;Cantidad\nmar-0026;A1;Centro;3\n"
    assert (2, "Mes", "Mes: no puede ser anterior al 04-11-2016: son más de 10 años.") in _errores("ventas", contenido)


def test_24_meses_de_historia_se_leen_sin_errores() -> None:
    filas = "".join(f"01-{m:02d}-{a};A1;Centro;1\n" for a in (2024, 2025) for m in range(1, 13))
    assert _errores("ventas", "Fecha;Código;Sucursal;Cantidad\n" + filas + "04-11-2016;A1;Centro;1\n") == []


@pytest.mark.parametrize("cantidad", ["1e30", "-10000000000", "1e1000000"])
def test_una_venta_diaria_desmesurada_es_error_de_su_fila(cantidad: str) -> None:
    contenido = f"Fecha;Código;Sucursal;Cantidad\n05-03-2026;A1;Centro;{cantidad}\n05-03-2026;B2;Centro;4\n"
    assert _errores("ventas", contenido) == [(2, "Cantidad", "Cantidad: es un número demasiado grande.")]


@pytest.mark.parametrize(("columna", "fila"), [("Stock", "A1;Centro;1e30;0"), ("Comprometido", "A1;Centro;5;1e30")])
def test_un_stock_desmesurado_es_error_de_su_fila(columna: str, fila: str) -> None:
    contenido = f"Código;Sucursal;Stock;Comprometido\n{fila}\n"
    assert _errores("stock", contenido) == [(2, columna, f"{columna}: es un número demasiado grande.")]


def test_la_mayor_cantidad_que_cabe_se_acepta() -> None:
    assert _errores("stock", "Código;Sucursal;Stock\nA1;Centro;9999999999.9999\n") == []
