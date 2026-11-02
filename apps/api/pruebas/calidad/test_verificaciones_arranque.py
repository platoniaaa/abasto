"""Informe de las verificaciones técnicas de arranque sin cuentas (08 §3.2 y RF-ETP-010.CA3)."""

import re
from pathlib import Path

import pytest
from utiles_especificacion import _celdas

from infra.rutas import RAIZ_REPO

OBLIGATORIAS: frozenset[str] = frozenset(
    {
        "1",
        "2",
        "3-DOC-SENTRY-PY",
        "3-DOC-XLSXWRITER",
        "3-DOC-SUPA-SUBIDA",
        "3-DOC-AWS-S3",
        "3-DOC-SUPA-PGAUDIT",
        "4-RENDER",
        "4-CLAUDE",
    }
)
TECNICAS: frozenset[str] = frozenset(
    {
        "V-PROC-314",
        "V-PROC-ESQUEMA",
        "V-NEXT-TS7",
        "V-TSESLINT-TS7",
        "V-UUID7",
        "V-PYD-DECIMAL",
        "V-PW-EDGE",
        "V-RENDER-VIRGINIA",
        "V-RENDER-BLUEPRINT",
        "V-RENDER-GANCHO-REF",
        "V-VERCEL-CLI",
        "V-VERCEL-MONOREPO",
        "V-SUPA-LISTEN",
        "V-SUPA-VERIFY-FULL",
        "V-SUPA-DATA-API-SSL",
    }
)
PENDIENTES_CON_CUENTAS: set[str] = {
    "1",
    "3-DOC-SUPA-PGAUDIT",
    "V-PW-EDGE",
    "V-RENDER-VIRGINIA",
    "V-RENDER-BLUEPRINT",
    "V-RENDER-GANCHO-REF",
    "V-VERCEL-CLI",
    "V-VERCEL-MONOREPO",
    "V-SUPA-LISTEN",
    "V-SUPA-VERIFY-FULL",
    "V-SUPA-DATA-API-SSL",
}
"""Las filas que solo se pueden comprobar con cuentas. Las Tareas 24 a 26 las resuelven y vacían este conjunto."""

COLUMNAS = ["ID", "verificación", "resultado", "fuente", "consecuencia", "dueño"]


def filas_informe(ruta: Path) -> dict[str, dict[str, str]]:
    """Las filas de la tabla del informe, por ID, con sus columnas (`verificación` a `dueño`)."""
    filas: dict[str, dict[str, str]] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if not linea.startswith("|"):
            continue
        celdas = _celdas(linea)
        if len(celdas) != len(COLUMNAS) or celdas[0] == "ID" or set(celdas[0]) <= {"-", ":", " "}:
            continue
        id_ = celdas[0].strip("`")
        assert id_ not in filas, f"fila repetida: {id_}"
        filas[id_] = dict(zip(COLUMNAS[1:], celdas[1:], strict=True))
    return filas


@pytest.mark.criterio("RF-ETP-010.CA3")
def test_informe_completo() -> None:
    filas = filas_informe(RAIZ_REPO / "docs/operacion/verificaciones-arranque.md")
    assert OBLIGATORIAS | TECNICAS <= set(filas)
    for id_, f in filas.items():
        assert f["resultado"] in {"cumple", "no_cumple", "parcial", "pendiente_cuentas"}, id_
        assert f["resultado"] == "pendiente_cuentas" or re.search(r"https?://\S+ \(\d{2}-\d{2}-\d{4}\)", f["fuente"]), id_
        if f["resultado"] in {"no_cumple", "parcial"}:
            assert f["consecuencia"].strip() and f["dueño"].strip() and re.search(r"RF-[A-Z]{2,4}-\d{3}", f["consecuencia"]), id_
    assert {i for i, f in filas.items() if f["resultado"] == "pendiente_cuentas"} <= PENDIENTES_CON_CUENTAS
