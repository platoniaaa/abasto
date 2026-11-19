"""El Excel de la OC no convierte en fórmula un texto del cliente (inyección en Excel)."""

import io
from datetime import date
from decimal import Decimal

from openpyxl import load_workbook

from abasto_api.compras.documentos import LineaDocumento, OrdenDocumento, orden_a_excel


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
