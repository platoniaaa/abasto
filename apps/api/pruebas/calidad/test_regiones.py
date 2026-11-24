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


@pytest.mark.criterio("RF-ARQ-004.CA2")
def test_blueprint_de_produccion() -> None:
    """Producción (B10): Virginia, API y trabajador aparte, migraciones antes de publicar y ningún secreto escrito."""
    datos = yaml.safe_load((RAIZ_REPO / "infra/render.produccion.yaml").read_text(encoding="utf-8"))
    servicios = {s["name"]: s for s in datos["services"]}
    assert {s["region"] for s in servicios.values()} == {"virginia"}
    api, trabajador = servicios["abasto-api"], servicios["abasto-trabajador"]
    assert (api["preDeployCommand"], api["startCommand"], api["healthCheckPath"]) == (
        ".venv/bin/python apps/api/migraciones/desplegar.py",
        ".venv/bin/abasto-api",
        "/api/v1/salud",
    )
    assert trabajador["type"] == "worker" and trabajador["startCommand"] == ".venv/bin/abasto-trabajador"
    variables = [v for grupo in datos["envVarGroups"] for v in grupo["envVars"]] + [
        v for s in servicios.values() for v in s["envVars"] if "key" in v
    ]
    secretos = {
        "BD_API_URL",
        "BD_TRABAJADOR_URL",
        "BD_MIGRACIONES_URL",
        "CURSOR_CLAVE_HMAC",
        "ABASTO_ENLACES_CLAVE",
        "CORREO_CLAVE_TRABAJADOR",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "WHATSAPP_TOKEN",
        "WHATSAPP_SECRETO_APP",
        "TEAMS_APP_SECRETO",
        "ABASTO_IP_CLAVE_WEB",
    }
    for v in variables:
        if v["key"] in secretos:
            assert v.get("sync") is False and "value" not in v, v["key"]
    assert "RESPALDO_CLAVE_PRIVADA" not in {v["key"] for v in variables}  # RF-OPS-007.CA5: ningún servicio la tiene
    comunes = {v["key"]: v for v in datos["envVarGroups"][0]["envVars"]}
    assert comunes["PYTHON_VERSION"]["value"] == (RAIZ_REPO / ".python-version").read_text(encoding="utf-8").strip()
    assert comunes["TRABAJADOR_EN_PROCESO"]["value"] == "no"
