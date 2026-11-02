"""Versiones de ejecución de Python y fijación de dependencias (06 RF-ARQ-003.CA1)."""

import json
import re
import tomllib
from datetime import datetime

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


# Excepciones explícitas a `exclude-newer` (RF-ARQ-003.CA3, decisión 15 del plan): un parche de seguridad por paquete, con su
# propio techo justo después de la versión que corrige el aviso. Cada una lleva su fila en docs/operacion/versiones.md.
EXCEPCIONES_DE_SEGURIDAD = {"certifi": ("2026-10-19T00:00:00Z", "2026.10.18", "PYSEC-2026-4320")}


@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_las_excepciones_a_exclude_newer_son_solo_los_parches_de_seguridad() -> None:
    uv = tomllib.loads((RAIZ_REPO / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["uv"]
    assert uv.get("exclude-newer-package", {}) == {nombre: techo for nombre, (techo, _, _) in EXCEPCIONES_DE_SEGURIDAD.items()}
    versiones = (RAIZ_REPO / "docs/operacion/versiones.md").read_text(encoding="utf-8")
    for nombre, (_techo, version, aviso) in EXCEPCIONES_DE_SEGURIDAD.items():
        assert any(f"| {nombre} | {version} |" in linea and aviso in linea for linea in versiones.splitlines()), nombre


@pytest.mark.criterio("RF-ARQ-003.CA1", "RF-ARQ-003.CA3")
def test_ningun_paquete_del_bloqueo_pasa_su_techo_de_fecha() -> None:
    """Todo paquete de `uv.lock` se publicó antes de `exclude-newer`, salvo los de `exclude-newer-package`, con su techo."""
    uv = tomllib.loads((RAIZ_REPO / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["uv"]
    techos: dict[str, str] = uv.get("exclude-newer-package", {})
    bloqueo = tomllib.loads((RAIZ_REPO / "uv.lock").read_text(encoding="utf-8"))
    fuera: list[str] = []
    versiones: dict[str, str] = {}
    for paquete in bloqueo["package"]:
        versiones[paquete["name"]] = paquete.get("version", "")
        techo = datetime.fromisoformat(techos.get(paquete["name"], uv["exclude-newer"]))
        archivos = [paquete["sdist"]] if "sdist" in paquete else []
        for archivo in [*archivos, *paquete.get("wheels", [])]:
            if "upload-time" in archivo and datetime.fromisoformat(archivo["upload-time"]) >= techo:
                fuera.append(f"{paquete['name']} {paquete.get('version')}")
    assert fuera == []
    for nombre, (_techo, version, _aviso) in EXCEPCIONES_DE_SEGURIDAD.items():
        assert versiones[nombre] == version
