"""RUT del proveedor y código del producto en el proveedor desde las planillas (bloque 5: OC para tu sistema)."""

import io
from datetime import date
from typing import Any

import pytest
from openpyxl import Workbook

from abasto_api.compras import lector
from abasto_api.compras.planillas import leer_planilla

HOY = date(2026, 12, 5)


def _xlsx(filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _filas(tipo: str, filas: list[list[Any]], dos_pasos: bool) -> tuple[list[dict[str, Any]], list[Any]]:
    contenido = _xlsx(filas)
    if dos_pasos:
        lectura = lector.analizar(tipo, contenido, "p.xlsx", hoy=HOY).lectura  # type: ignore[arg-type]
    else:
        lectura = leer_planilla(tipo, contenido)  # type: ignore[arg-type]
    return [f for _, f in lectura.filas], lectura.errores


@pytest.mark.parametrize("dos_pasos", [False, True])
def test_con_codigo_y_rut_el_rut_se_guarda_aparte(dos_pasos: bool) -> None:
    filas, errores = _filas(
        "proveedores", [["RUT", "Código", "Nombre", "Plazo"], ["76.123.451-k", "PV1", "Proveedor Uno", 5]], dos_pasos
    )
    assert errores == []
    assert filas[0]["codigo"] == "PV1"
    assert filas[0]["rut"] == "76123451-K"


@pytest.mark.parametrize("dos_pasos", [False, True])
def test_solo_rut_sigue_siendo_el_codigo_y_tambien_el_rut_si_es_valido(dos_pasos: bool) -> None:
    filas, errores = _filas(
        "proveedores",
        [["RUT", "Nombre", "Plazo"], ["76123451-K", "Proveedor Uno", 5], ["PV-2", "Proveedor Dos", 5]],
        dos_pasos,
    )
    assert errores == []
    assert filas[0]["codigo"] == "76123451-K"
    assert filas[0]["rut"] == "76123451-K"
    assert filas[1]["codigo"] == "PV-2"
    assert "rut" not in filas[1]


@pytest.mark.parametrize("dos_pasos", [False, True])
def test_un_rut_invalido_en_su_columna_es_error_de_la_fila(dos_pasos: bool) -> None:
    _, errores = _filas(
        "proveedores", [["Código proveedor", "Nombre", "Plazo", "RUT proveedor"], ["PV1", "Uno", 5, "76123451-0"]], dos_pasos
    )
    assert len(errores) == 1
    assert "no es un RUT válido" in errores[0].mensaje


@pytest.mark.parametrize("dos_pasos", [False, True])
@pytest.mark.parametrize("encabezado", ["Código en el proveedor", "Código del proveedor", "SKU proveedor"])
def test_codigo_del_producto_en_el_proveedor(dos_pasos: bool, encabezado: str) -> None:
    filas, errores = _filas(
        "productos",
        [["Código producto", "Descripción", "Costo", "Proveedor", encabezado], ["000123", "Tornillo", 100, "PV1", " FD-9 "]],
        dos_pasos,
    )
    assert errores == []
    assert filas[0]["codigo_producto"] == "000123"
    assert filas[0]["proveedor"] == "PV1"
    assert filas[0]["codigo_proveedor"] == "FD-9"


def test_codigo_proveedor_sigue_siendo_el_proveedor_principal() -> None:
    """«Código proveedor» en la planilla de productos ya era el proveedor principal: no cambia."""
    filas, errores = _filas("productos", [["Código", "Descripción", "Costo", "Código proveedor"], ["A", "B", 1, "PV1"]], False)
    assert errores == []
    assert filas[0]["proveedor"] == "PV1"
    assert "codigo_proveedor" not in filas[0]


def test_codigo_en_el_proveedor_de_mas_de_60_caracteres_es_error() -> None:
    _, errores = _filas(
        "productos", [["Código", "Descripción", "Costo", "Proveedor", "SKU proveedor"], ["A", "B", 1, "PV1", "x" * 61]], False
    )
    assert len(errores) == 1
    assert "60 caracteres" in errores[0].mensaje
