"""Envoltorios de sh de `.githooks`: solo llaman a `infra.ci.ganchos` (06 RF-PRU-009.CA1, RF-PRU-006.CA3)."""

import shutil
import subprocess

import pytest

from infra.rutas import RAIZ_REPO

GANCHOS = {"pre-commit": "previo-commit", "pre-push": "previo-empuje"}


@pytest.mark.criterio("RF-PRU-009.CA1", "RF-PRU-006.CA3")
@pytest.mark.parametrize(("archivo", "subcomando"), GANCHOS.items())
def test_el_envoltorio_llama_al_gancho_de_python(archivo: str, subcomando: str) -> None:
    contenido = (RAIZ_REPO / ".githooks" / archivo).read_bytes()
    assert b"\r" not in contenido, "un gancho con fin de línea de Windows no corre en sh"
    lineas = contenido.decode("utf-8").splitlines()
    assert lineas[0] == "#!/bin/sh"
    # Desde c89014a el envoltorio sincroniza con `uv sync --frozen` y corre con infra/local/py.sh (intérprete base si
    # Windows bloquea el python.exe del .venv).
    assert "uv sync --frozen --quiet || exit 1" in lineas
    assert f'exec sh "$(git rev-parse --show-toplevel)/infra/local/py.sh" -m infra.ci.ganchos {subcomando}' in lineas


@pytest.mark.criterio("RF-PRU-009.CA1", "RF-PRU-006.CA3")
@pytest.mark.parametrize("archivo", GANCHOS)
def test_el_envoltorio_es_ejecutable_en_git(archivo: str) -> None:
    resultado = subprocess.run(
        ["git", "-C", str(RAIZ_REPO), "ls-files", "--stage", f".githooks/{archivo}"],
        capture_output=True,
        text=True,
        check=False,
    )
    # Un gancho que sale del índice de git es una falla, no un salto: sin él, el clon nuevo no tiene la barrera.
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout.startswith("100755"), f"El gancho no está en el índice como ejecutable: {resultado.stdout!r}"


@pytest.mark.criterio("RF-PRU-006.CA3")
@pytest.mark.skipif(shutil.which("sh") is None or shutil.which("uv") is None, reason="Hace falta sh y uv en el PATH")
def test_pre_push_rechaza_main_de_punta_a_punta() -> None:
    linea = f"refs/heads/b0/t01 {'a' * 40} refs/heads/main {'b' * 40}\n"
    resultado = subprocess.run(
        ["sh", str(RAIZ_REPO / ".githooks" / "pre-push"), "origin", "https://ejemplo.invalid/abasto.git"],
        input=linea,
        cwd=RAIZ_REPO,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert resultado.returncode == 1, resultado.stderr
    assert "No se empuja a main: abre un PR y únelo con infra/ci/unir.py" in resultado.stderr
