"""Fixture del binario de gitleaks para las pruebas de `seguridad`."""

import os
import sys
from pathlib import Path

import pytest

from infra.ci.ganchos import ruta_gitleaks


@pytest.fixture(scope="session")
def binario_gitleaks() -> Path:
    """El gitleaks de `binarios.toml` (o de `ABASTO_GITLEAKS`); la prueba falla si no existe, nunca se salta."""
    ruta = ruta_gitleaks(os.environ, sys.platform)
    if not ruta.is_file():
        pytest.fail(f"No se encontró gitleaks en {ruta}. Instálalo como dice infra/local/binarios.toml o define ABASTO_GITLEAKS.")
    return ruta
