"""`instalar_gitleaks.sh` verifica el SHA256 de `binarios.toml` antes de instalar nada (Tarea 21, RF-PRU-009.CA1)."""

import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

from infra.rutas import RAIZ_REPO

SCRIPT = RAIZ_REPO / "infra" / "ci" / "instalar_gitleaks.sh"
CURL_FALSO = (
    '#!/usr/bin/env bash\nwhile [ $# -gt 0 ]; do if [ "$1" = "--output" ]; then cp "$TARBALL_FALSO" "$2"; fi; shift; done\n'
)
GITLEAKS_FALSO = b"#!/bin/sh\necho gitleaks version 8.30.1\n"


def _bash() -> str:
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("No hay bash para probar el script")
    sondeo = subprocess.run(
        [bash, "-c", "command -v sha256sum tar install mktemp"], capture_output=True, text=True, check=False, timeout=30
    )
    if sondeo.returncode != 0:
        pytest.skip("Este bash no trae sha256sum, tar, install y mktemp")
    return bash


def _tar_con_gitleaks() -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        miembro = tarfile.TarInfo("gitleaks")
        miembro.size = len(GITLEAKS_FALSO)
        miembro.mode = 0o755
        tar.addfile(miembro, io.BytesIO(GITLEAKS_FALSO))
    return buffer.getvalue()


def _correr(tmp_path: Path, suma_declarada: str, contenido: bytes) -> tuple[subprocess.CompletedProcess[str], Path]:
    bash = _bash()
    tarball = tmp_path / "falso.tar.gz"
    tarball.write_bytes(contenido)
    carpeta_curl = tmp_path / "bin"
    carpeta_curl.mkdir()
    (carpeta_curl / "curl").write_text(CURL_FALSO, encoding="utf-8", newline="\n")
    # Sin bit de ejecución, bash en Linux ignora este curl falso y usa el real del PATH.
    (carpeta_curl / "curl").chmod(0o755)
    destino = tmp_path / "instalado" / "gitleaks"
    toml = tmp_path / "binarios.toml"
    toml.write_text(
        f'[gitleaks.linux]\nversion = "8.30.1"\nurl = "https://ejemplo.test/gitleaks.tar.gz"\nsha256 = "{suma_declarada}"\n'
        f'destino = "{destino.as_posix()}"\n',
        encoding="utf-8",
    )
    entorno = {
        **os.environ,
        "PATH": f"{carpeta_curl}{os.pathsep}{os.environ['PATH']}",
        "TARBALL_FALSO": tarball.as_posix(),
        "PYTHON": Path(sys.executable).as_posix(),
        "TMPDIR": tmp_path.as_posix(),
    }
    resultado = subprocess.run(
        [bash, SCRIPT.as_posix(), toml.as_posix()], env=entorno, capture_output=True, text=True, check=False, timeout=120
    )
    return resultado, destino


@pytest.mark.criterio("RF-PRU-009.CA1")
def test_instala_el_binario_si_la_suma_coincide(tmp_path: Path) -> None:
    contenido = _tar_con_gitleaks()
    resultado, destino = _correr(tmp_path, hashlib.sha256(contenido).hexdigest(), contenido)
    assert resultado.returncode == 0, resultado.stderr
    assert destino.read_bytes() == GITLEAKS_FALSO
    assert "gitleaks 8.30.1 instalado" in resultado.stdout


@pytest.mark.criterio("RF-PRU-009.CA1")
def test_no_instala_nada_si_la_suma_no_coincide(tmp_path: Path) -> None:
    resultado, destino = _correr(tmp_path, "0" * 64, _tar_con_gitleaks())
    assert resultado.returncode != 0
    assert "SHA256" in resultado.stderr
    assert not destino.exists()


def test_el_script_lee_la_url_y_la_suma_de_binarios_toml() -> None:
    texto = SCRIPT.read_text(encoding="utf-8")
    assert '["gitleaks"]["linux"]' in texto and "sha256sum --check" in texto and "--proto '=https'" in texto
