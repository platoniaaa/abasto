"""El Excel de la OC no convierte en fórmula un texto del cliente (inyección en Excel)."""

import io
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from openpyxl import load_workbook

from abasto_api.compras.documentos import LineaDocumento, OrdenDocumento, orden_a_excel
from abasto_api.compras.proveedor_confirma import csv_para_portal


def test_textos_que_parecen_formula_quedan_como_texto() -> None:
    lineas = (
        LineaDocumento('=HYPERLINK("http://x")', "+1+2", Decimal(2), Decimal(100), Decimal(200)),
        LineaDocumento("@SUMA", "-3", Decimal(1), Decimal(5), Decimal(5)),
    )
    orden = OrdenDocumento("=Empresa", 7, "Proveedor", "Centro", "aprobada", date(2026, 11, 19), Decimal(205), lineas)
    hoja = load_workbook(io.BytesIO(orden_a_excel(orden))).active
    assert hoja is not None
    celdas = [c for fila in hoja.iter_rows() for c in fila if isinstance(c.value, str) and c.value[:1] in "=+-@"]
    assert {c.value for c in celdas} >= {'=HYPERLINK("http://x")', "+1+2", "@SUMA", "-3", "=Empresa"}
    assert all(c.data_type == "s" for c in celdas)


def test_el_excel_marca_como_texto_lo_que_la_regla_comun_ve_como_formula() -> None:
    """Ancho completo, espacios antes del signo y signos incrustados también quedan como texto, sin cambiar su valor."""
    lineas = (LineaDocumento("＝HYPERLINK(1)", '  "=x', Decimal(1), Decimal(1), Decimal(1)),)
    orden = OrdenDocumento("Empresa", 8, "Proveedor", "Centro", "aprobada", date(2026, 11, 19), Decimal(1), lineas)
    hoja = load_workbook(io.BytesIO(orden_a_excel(orden))).active
    assert hoja is not None
    celdas = {c.value: c for fila in hoja.iter_rows() for c in fila if c.value in ("＝HYPERLINK(1)", '  "=x')}
    assert len(celdas) == 2
    assert all(c.data_type == "s" for c in celdas.values())


def test_el_csv_del_portal_usa_la_regla_comun_y_no_cambia_lo_normal() -> None:
    linea = SimpleNamespace
    lineas = [
        linea(codigo="A-001", descripcion="Tornillo 3/8", unidad_base="unidad", cantidad=Decimal("12.50")),
        linea(codigo="=1+1", descripcion="Caja; 10 un", unidad_base="caja", cantidad=Decimal("2")),
        linea(codigo="＝X", descripcion='  "@y', unidad_base="unidad", cantidad=Decimal("1")),
    ]
    texto = csv_para_portal(lineas).decode("utf-8")
    assert texto.startswith("﻿codigo;descripcion;unidad;cantidad\r\n")
    filas = texto.lstrip("﻿").split("\r\n")
    assert filas[1] == "A-001;Tornillo 3/8;unidad;12,5"
    assert filas[2] == '\'=1+1;"Caja; 10 un";caja;2'
    assert filas[3] == '\'＝X;"\'  ""@y";unidad;1'
