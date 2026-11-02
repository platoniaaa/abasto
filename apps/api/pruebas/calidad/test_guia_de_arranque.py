"""El README de la raíz explica cómo preparar un equipo y levantar lo local (06 RF-ARQ-011.CA3).

Sin esta guía hay que deducir el orden de los comandos de comentarios y del plan. La prueba exige que el archivo exista, que
nombre los comandos que de verdad existen y que las versiones y huellas que cita sean las de `binarios.toml` y `.nvmrc`.
"""

import tomllib

import pytest

from infra.rutas import RAIZ_REPO

README = RAIZ_REPO / "README.md"

COMANDOS = (
    "uv sync --frozen",
    "npm ci",
    "uv run python -m infra.local.preparar_env",
    "uv run python -m infra.local.levantar",
    "uv run python -m infra.local.levantar --detener",
    "uv run --env-file .env abasto-api",
    "uv run --env-file .env abasto-trabajador",
    "npm run start -w apps/web",
    "uv run python -m infra.ci.verificar_local",
    "uv run python -m infra.ci.verificar_local --recorridos",
    "/api/v1/salud",
)


def texto() -> str:
    assert README.is_file(), "falta README.md en la raíz del repositorio"
    return README.read_text(encoding="utf-8")


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_el_readme_nombra_los_comandos_de_arranque() -> None:
    contenido = texto()
    assert [c for c in COMANDOS if c not in contenido] == []


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_el_readme_ordena_los_pasos() -> None:
    contenido = texto()
    orden = [contenido.index(c) for c in COMANDOS[:4]]
    assert orden == sorted(orden)


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_el_readme_cita_los_binarios_con_su_huella() -> None:
    binarios = tomllib.loads((RAIZ_REPO / "infra/local/binarios.toml").read_text(encoding="utf-8"))
    contenido = texto()
    assert (RAIZ_REPO / ".nvmrc").read_text(encoding="utf-8").strip() in contenido
    for tabla in (binarios["postgres"]["windows"], binarios["gitleaks"]["windows"]):
        assert tabla["version"] in contenido and tabla["url"] in contenido and tabla["sha256"] in contenido
    assert "vc_redist.x64.exe" in contenido and "ABASTO_PG_BIN" in contenido and "ABASTO_GITLEAKS" in contenido
