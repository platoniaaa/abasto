"""Los levantar_*.ps1 dejan el cliente simulado salvo que esté la clave del proveedor elegido."""

import os
import shutil
import subprocess

import pytest

from infra.rutas import RAIZ_REPO

LOCAL = RAIZ_REPO / "infra/local"


def test_todos_los_levantar_usan_la_misma_regla() -> None:
    archivos = sorted(LOCAL.glob("levantar_30?0.ps1"))
    assert len(archivos) == 9
    for archivo in archivos:
        texto = archivo.read_text(encoding="utf-8-sig")
        assert 'ABASTO_ABASTIN_SIMULADO = & "$PSScriptRoot\\simulado_ia.ps1"' in texto, archivo.name


@pytest.mark.skipif(shutil.which("powershell") is None, reason="solo Windows trae Windows PowerShell")
@pytest.mark.parametrize(
    ("entorno", "simulado"),
    [
        ({}, "1"),
        ({"GEMINI_API_KEY": "falsa"}, "1"),
        ({"GEMINI_API_KEY": "falsa", "ABASTO_IA_PROVEEDOR": "claude"}, "1"),
        ({"ANTHROPIC_API_KEY": "falsa"}, "0"),
        ({"ANTHROPIC_API_KEY": "  "}, "1"),
        ({"ANTHROPIC_API_KEY": "falsa", "ABASTO_IA_PROVEEDOR": "gemini"}, "1"),
        ({"GEMINI_API_KEY": "falsa", "ABASTO_IA_PROVEEDOR": " Gemini "}, "0"),
    ],
)
def test_simulado_segun_la_clave_del_proveedor(entorno: dict[str, str], simulado: str) -> None:
    variables = ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "ABASTO_IA_PROVEEDOR")
    limpio = {k: v for k, v in os.environ.items() if k.upper() not in variables}
    orden = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(LOCAL / "simulado_ia.ps1")]
    salida = subprocess.run(orden, env=limpio | entorno, capture_output=True, text=True, check=True, timeout=60)  # noqa: S603
    assert salida.stdout.strip() == simulado
