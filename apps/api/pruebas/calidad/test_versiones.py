"""Versiones de ejecución de Python y fijación de dependencias (06 RF-ARQ-003.CA1)."""

import json
import re
import tomllib
from datetime import date, datetime

import pytest

from infra.ci.fijacion import antiguedad_min_dias, corte_de, dependencias_directas
from infra.rutas import RAIZ_REPO

VERSIONES_MD = RAIZ_REPO / "docs/operacion/versiones.md"


@pytest.mark.criterio("RF-ARQ-003.CA1")
def test_versiones_de_ejecucion_python() -> None:
    assert (RAIZ_REPO / ".python-version").read_text().strip() == "3.14.10"
    for ruta in ("apps/api/pyproject.toml", "packages/engine/pyproject.toml"):
        assert tomllib.loads((RAIZ_REPO / ruta).read_text())["project"]["requires-python"] == ">=3.14,<3.15"
    assert tomllib.loads((RAIZ_REPO / "pyproject.toml").read_text())["tool"]["uv"]["exclude-newer"].endswith("T00:00:00Z")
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
# Vacío desde la segunda fijación (T1-c): certifi 2026.10.18 ya cumple los 14 días. Cada parche futuro agrega su entrada.
EXCEPCIONES_DE_SEGURIDAD: dict[str, tuple[str, str, str]] = {
    "opentelemetry-api": ("2026-10-30T00:00:00Z", "1.45.2", "CVE-2026-126360"),
}


@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_las_excepciones_a_exclude_newer_son_solo_los_parches_de_seguridad() -> None:
    uv = tomllib.loads((RAIZ_REPO / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["uv"]
    assert uv.get("exclude-newer-package", {}) == {nombre: techo for nombre, (techo, _, _) in EXCEPCIONES_DE_SEGURIDAD.items()}
    versiones = (RAIZ_REPO / "docs/operacion/versiones.md").read_text(encoding="utf-8")
    for nombre, (_techo, version, aviso) in EXCEPCIONES_DE_SEGURIDAD.items():
        assert any(f"| {nombre} | {version} |" in linea and aviso in linea for linea in versiones.splitlines()), nombre


# En npm no hay techo por paquete: la excepción es la versión exacta en el `package.json` y en `package-lock.json`, con su
# nota «Excepción de seguridad» y el aviso en docs/operacion/versiones.md; `.npmrc` sigue con el corte de uv.
EXCEPCIONES_NPM: dict[str, tuple[str, str]] = {
    "next": ("16.4.5", "GHSA-mfr8-8qww-v76h"),
    "eslint-config-next": ("16.4.5", "GHSA-mfr8-8qww-v76h"),
    "@sentry/nextjs": ("11.12.0", "GHSA-3g3m-2fjr-6pw4"),
    "eslint": ("10.15.0", "GHSA-g3hv-75wg-m249"),
}


@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_excepciones_de_seguridad_npm_registradas_y_bloqueadas() -> None:
    bloqueo = json.loads((RAIZ_REPO / "package-lock.json").read_text(encoding="utf-8"))["packages"]
    versiones = (RAIZ_REPO / "docs/operacion/versiones.md").read_text(encoding="utf-8")
    for nombre, (version, aviso) in EXCEPCIONES_NPM.items():
        # La copia que usa la web: la de su workspace si npm la dejó ahí (eslint 10 junto a la 9 de eslint-config-next).
        ruta = next(r for r in (f"apps/web/node_modules/{nombre}", f"node_modules/{nombre}") if r in bloqueo)
        assert bloqueo[ruta]["version"] == version, nombre
        assert any(
            f"| {nombre} | {version} |" in linea and "Excepción de seguridad" in linea and aviso in linea
            for linea in versiones.splitlines()
        ), nombre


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


def _segunda_fijacion() -> tuple[date, date]:
    coincidencia = re.search(
        r"^Segunda fijación: (\d{4}-\d{2}-\d{2}) · corte (\d{4}-\d{2}-\d{2})$", VERSIONES_MD.read_text(encoding="utf-8"), re.M
    )
    assert coincidencia is not None, "falta la línea «Segunda fijación: AAAA-MM-DD · corte AAAA-MM-DD» en versiones.md"
    return date.fromisoformat(coincidencia.group(1)), date.fromisoformat(coincidencia.group(2))


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_corte_de_la_regla_de_14_dias_es_el_mismo_en_uv_y_npm() -> None:
    fijacion, corte = _segunda_fijacion()
    assert corte == corte_de(fijacion)
    assert fijacion <= date.today()
    uv = tomllib.loads((RAIZ_REPO / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["uv"]
    assert uv["exclude-newer"] == f"{corte.isoformat()}T00:00:00Z"
    assert f"before={corte.isoformat()}" in (RAIZ_REPO / ".npmrc").read_text(encoding="utf-8").splitlines()


def _filas_de_la_segunda_fijacion() -> dict[str, tuple[str, int, str]]:
    seccion = VERSIONES_MD.read_text(encoding="utf-8").split("## Segunda fijación", 1)[1].split("\n## ", 1)[0]
    filas: dict[str, tuple[str, int, str]] = {}
    for linea in seccion.splitlines():
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        if linea.startswith("|") and len(celdas) == 5 and re.fullmatch(r"\d+", celdas[3]):
            for nombre in celdas[0].split(","):
                filas[nombre.strip()] = (celdas[1], int(celdas[3]), celdas[4])
    return filas


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_segunda_fijacion_registrada_en_versiones() -> None:
    filas = _filas_de_la_segunda_fijacion()
    for (ecosistema, nombre), version in dependencias_directas(RAIZ_REPO).items():
        assert nombre in filas, f"{ecosistema}:{nombre} no está en la tabla de la segunda fijación"
        assert filas[nombre][0] == version, nombre
        assert filas[nombre][1] >= antiguedad_min_dias() or filas[nombre][2].startswith("Excepción"), nombre
    for runtime in ("Python", "uv", "Node.js"):
        assert filas[runtime][2].startswith("Excepción de runtime"), runtime  # T1-a
    for nuevo in ("better-auth", "pg", "@better-auth/cli", "@types/pg", "pyjwt"):
        assert nuevo in filas, nuevo
