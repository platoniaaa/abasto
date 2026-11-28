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


# Avisos de seguridad de npm que Dependabot marcó en `main` el 27-11-2026 (RF-ARQ-003.CA4): paquete, primera versión afectada
# (inclusive), versión que lo corrige y aviso. Se revisan sin red contra `package-lock.json`.
AVISOS_NPM: tuple[tuple[str, str, str, str], ...] = (
    ("@fastify/busboy", "1.0.0", "3.2.1", "GHSA-x8mw-p69m-v3mx"),
    ("@fastify/busboy", "0", "3.2.2", "GHSA-gxm5-99cw-xjw9"),
    ("ajv", "7.0.0-alpha.0", "8.18.0", "GHSA-2g4f-4pwh-qvx6"),
    ("better-auth", "0", "1.6.11", "GHSA-pw9m-5jxm-xr6h"),
    ("better-auth", "1.4.0-beta.18", "1.7.7", "GHSA-965c-763c-88jm"),
    ("better-auth", "0", "1.6.13", "GHSA-86j7-9j95-vpqj"),
    ("better-auth", "1.1.3", "1.6.22", "GHSA-qq9h-g4jm-xgf3"),
    ("better-auth", "1.3.8-beta.3", "1.7.0-rc.3", "GHSA-q84f-53jg-9ppm"),
    ("glob", "9.0.0", "14.0.2", "GHSA-3g3m-2fjr-6pw4"),
    ("js-yaml", "4.0.0", "4.3.2", "GHSA-2883-xcg3-v3hh"),
    ("lodash", "4.0.0", "4.18.0", "GHSA-r5fr-rjxr-66jc"),
    ("minimatch", "10.0.0", "10.2.3", "GHSA-23c5-xmqv-rm74"),
    ("minimatch", "7.0.0", "11.0.1", "GHSA-g3hv-75wg-m249"),
    ("path-to-regexp", "4.0.0", "6.3.0", "GHSA-9wv6-86v2-598j"),
    ("path-to-regexp", "8.0.0", "8.4.0", "GHSA-j3q9-mxjg-w52f"),
    ("smol-toml", "0", "1.7.1", "GHSA-7w5x-hrqm-74c2"),
    ("smol-toml", "0", "1.9.0", "GHSA-r4xh-jqrq-34v2"),
    ("tar", "0", "7.5.19", "GHSA-23hp-3jrh-7fpw"),
    ("tar", "0", "7.5.21", "GHSA-r292-9mhp-454m"),
    ("undici", "0", "5.29.0", "GHSA-cxrh-j4jr-qwg3"),
    ("undici", "4.5.0", "5.28.5", "GHSA-c76h-2ccp-4975"),
    ("undici", "0", "6.24.0", "GHSA-v9p9-hfj2-hcw8"),
    ("undici", "4.0.0", "6.29.1", "GHSA-2m5v-pch6-74hx"),
    ("zod", "0", "4.6.6", "GHSA-mrhx-c7xc-m3w5"),
)

# Copias del bloqueo que quedan vulnerables a propósito: su corrección exige un salto de versión mayor que la CLI de Vercel o
# typescript-eslint no declaran, o una versión con menos de 14 días. Cada una tiene su fila en «Avisos aceptados» de
# docs/operacion/versiones.md con el riesgo real.
# better-auth 1.4.22 de @better-auth/cli, en una constante aparte: gitleaks confunde el par con una clave.
_AVISO_CRITICO_DE_LA_CLI = "GHSA-965c-763c-88jm"
AVISOS_ACEPTADOS: dict[str, str] = {
    "node_modules/undici": "GHSA-2m5v-pch6-74hx",
    "node_modules/@fastify/busboy": "GHSA-x8mw-p69m-v3mx",
    "node_modules/@vercel/backends/node_modules/zod": "GHSA-mrhx-c7xc-m3w5",
    "node_modules/@vercel/express/node_modules/zod": "GHSA-mrhx-c7xc-m3w5",
    "node_modules/@vercel/hono/node_modules/zod": "GHSA-mrhx-c7xc-m3w5",
    "node_modules/@vercel/python-analysis/node_modules/zod": "GHSA-mrhx-c7xc-m3w5",
    "node_modules/glob": "GHSA-3g3m-2fjr-6pw4",
    "node_modules/@better-auth/cli/node_modules/better-auth": _AVISO_CRITICO_DE_LA_CLI,
    "node_modules/minimatch": "GHSA-g3hv-75wg-m249",
}


def _clave_semver(version: str) -> tuple[int, int, int, int, str]:
    principal, _, previa = version.partition("-")
    numeros = [int(parte) for parte in principal.split(".")] + [0, 0, 0]
    return (numeros[0], numeros[1], numeros[2], 0 if previa else 1, previa)


def _avisos_de(paquete: str, version: str) -> list[str]:
    clave = _clave_semver(version)
    return [
        aviso
        for nombre, desde, hasta, aviso in AVISOS_NPM
        if nombre == paquete and _clave_semver(desde) <= clave < _clave_semver(hasta)
    ]


def test_rangos_de_avisos_npm() -> None:
    assert _avisos_de("tar", "7.5.20") == ["GHSA-r292-9mhp-454m"]
    assert _avisos_de("tar", "7.5.22") == []
    assert _avisos_de("minimatch", "3.1.5") == []
    assert _avisos_de("minimatch", "10.2.6") == ["GHSA-g3hv-75wg-m249"]
    assert _avisos_de("better-auth", "1.7.10") == []
    assert "GHSA-965c-763c-88jm" in _avisos_de("better-auth", "1.4.22")
    assert _avisos_de("ajv", "6.15.0") == []
    assert _avisos_de("undici", "8.12.2") == []


@pytest.mark.criterio("RF-ARQ-003.CA4")
def test_bloqueo_npm_sin_versiones_con_avisos_corregidos() -> None:
    bloqueo = json.loads((RAIZ_REPO / "package-lock.json").read_text(encoding="utf-8"))["packages"]
    versiones = (RAIZ_REPO / "docs/operacion/versiones.md").read_text(encoding="utf-8")
    vulnerables: dict[str, list[str]] = {}
    for ruta, datos in bloqueo.items():
        if ruta and "version" in datos:
            avisos = _avisos_de(datos.get("name") or ruta.rsplit("node_modules/", 1)[-1], datos["version"])
            if avisos:
                vulnerables[ruta] = avisos
    sin_aceptar = {ruta: avisos for ruta, avisos in vulnerables.items() if ruta not in AVISOS_ACEPTADOS}
    assert sin_aceptar == {}
    for ruta, aviso in AVISOS_ACEPTADOS.items():
        assert aviso in vulnerables.get(ruta, []), f"{ruta} ya no tiene {aviso}: sácala de AVISOS_ACEPTADOS"
        assert any(f"`{ruta}`" in linea and aviso in linea for linea in versiones.splitlines()), ruta
