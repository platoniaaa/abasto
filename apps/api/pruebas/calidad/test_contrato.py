"""El contrato OpenAPI guardado en el repositorio está al día con la aplicación (06 RNF-API-001.CA1)."""

import subprocess
import sys
from pathlib import Path

import pytest

from abasto_api.contrato import RUTA_CONTRATO, generar_contrato
from infra.rutas import RAIZ_REPO

MENSAJE_DESACTUALIZADO = 'apps/api/openapi.json está desactualizado: corre "uv run python -m abasto_api.contrato exportar"'


def _correr(*argumentos: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "abasto_api.contrato", *argumentos],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


@pytest.mark.criterio("RNF-API-001.CA1")
def test_contrato_guardado_al_dia() -> None:
    assert generar_contrato() == (RAIZ_REPO / "apps/api/openapi.json").read_text(encoding="utf-8")
    assert generar_contrato() == generar_contrato()


@pytest.mark.criterio("RNF-API-001.CA1")
def test_verificar_sale_con_1_si_el_contrato_esta_desactualizado(tmp_path: Path) -> None:
    desactualizado = tmp_path / "openapi.json"
    desactualizado.write_text("{}\n", encoding="utf-8")
    resultado = _correr("verificar", "--ruta", str(desactualizado))
    assert resultado.returncode == 1
    assert MENSAJE_DESACTUALIZADO in resultado.stderr


@pytest.mark.criterio("RNF-API-001.CA1")
def test_verificar_sale_con_0_si_esta_al_dia() -> None:
    resultado = _correr("verificar", "--ruta", str(RUTA_CONTRATO))
    assert resultado.returncode == 0, resultado.stderr


@pytest.mark.criterio("RNF-API-001.CA1")
def test_exportar_escribe_el_contrato_en_la_ruta_indicada(tmp_path: Path) -> None:
    destino = tmp_path / "openapi.json"
    assert _correr("exportar", "--ruta", str(destino)).returncode == 0
    assert destino.read_text(encoding="utf-8") == generar_contrato()
