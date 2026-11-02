"""Regiones de Vercel y de Render escritas en el repositorio (06 RF-ARQ-004.CA2) y Python de Render (RF-ARQ-003.CA1)."""

import json

import pytest
import yaml  # type: ignore[import-untyped]
from utiles_especificacion import criterio_de

from infra.rutas import RAIZ_REPO, RUTA_06


@pytest.mark.criterio("RF-ARQ-004.CA2")
def test_regiones_escritas_como_en_el_requisito() -> None:
    texto = criterio_de(RUTA_06, "RF-ARQ-004", "CA2")
    assert '"regions": ["iad1"]' in texto and "region: virginia" in texto
    assert json.loads((RAIZ_REPO / "apps/web/vercel.json").read_text(encoding="utf-8"))["regions"] == ["iad1"]
    servicios = yaml.safe_load((RAIZ_REPO / "infra/render.yaml").read_text(encoding="utf-8"))["services"]
    assert {s["region"] for s in servicios} == {"virginia"}


@pytest.mark.criterio("RF-ARQ-003.CA1")
def test_render_usa_la_python_del_repositorio() -> None:
    [servicio] = yaml.safe_load((RAIZ_REPO / "infra/render.yaml").read_text(encoding="utf-8"))["services"]
    variables = {v["key"]: v for v in servicio["envVars"]}
    assert variables["PYTHON_VERSION"]["value"] == (RAIZ_REPO / ".python-version").read_text(encoding="utf-8").strip()
    assert servicio["plan"] == "free"
    assert all(
        variables[k].get("sync") is False for k in ("BD_API_URL", "BD_TRABAJADOR_URL", "CURSOR_CLAVE_HMAC", "SENTRY_DSN_API")
    )
    assert (servicio["healthCheckPath"], servicio["startCommand"]) == ("/api/v1/salud", ".venv/bin/abasto-api")
    assert "--require-hashes" in servicio["buildCommand"]
