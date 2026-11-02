"""La revisión esperada se lee también en el proceso de producción, donde `apps/api` no está en el `sys.path`."""

import os
import subprocess
import sys

import pytest

from abasto_api.bd.revision import cabeza_esperada


@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-027.CA5")
def test_revision_esperada_sin_apps_api_en_el_path() -> None:
    """Las revisiones importan `migraciones.utiles`: sin cuidado, la API de Render no podría leer su propia cabeza."""
    codigo = (
        "from abasto_api.bd.revision import cabeza_esperada, estado_de_revision;"
        "print(cabeza_esperada(), estado_de_revision('ffffffffffff'))"
    )
    entorno = {"SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}  # sin PYTHONPATH: nada que agregue `apps/api`
    resultado = subprocess.run(  # noqa: S603 -- ejecuta el intérprete de la prueba con código fijo
        [sys.executable, "-c", codigo], capture_output=True, text=True, check=False, env=entorno
    )
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout.split() == [cabeza_esperada(), "adelantada"]
