"""Versiones de ejecución de Python y fijación de dependencias (06 RF-ARQ-003.CA1)."""

import json
import re
import tomllib

import pytest

from infra.rutas import RAIZ_REPO


@pytest.mark.criterio("RF-ARQ-003.CA1")
def test_versiones_de_ejecucion_python() -> None:
    assert (RAIZ_REPO / ".python-version").read_text().strip() == "3.14.10"
    for ruta in ("apps/api/pyproject.toml", "packages/engine/pyproject.toml"):
        assert tomllib.loads((RAIZ_REPO / ruta).read_text())["project"]["requires-python"] == ">=3.14,<3.15"
    assert tomllib.loads((RAIZ_REPO / "pyproject.toml").read_text())["tool"]["uv"]["exclude-newer"] == "2026-10-18T00:00:00Z"
    assert (RAIZ_REPO / "uv.lock").is_file()
    for ruta in ("apps/api/pyproject.toml", "packages/engine/pyproject.toml"):
        sistema = tomllib.loads((RAIZ_REPO / ruta).read_text())["build-system"]
        assert sistema["build-backend"] == "uv_build" and re.fullmatch(r"uv_build>=0\.\d+\.\d+,<0\.14", sistema["requires"][0])


@pytest.mark.criterio("RF-ARQ-003.CA1")
def test_versiones_de_ejecucion_node() -> None:
    assert (RAIZ_REPO / ".nvmrc").read_text().strip() == "24.22.2"
    assert json.loads((RAIZ_REPO / "package.json").read_text())["engines"]["node"] == "24.x"
    assert (RAIZ_REPO / "package-lock.json").is_file()
