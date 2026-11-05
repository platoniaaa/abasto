"""La exportación de la matriz de permisos para la web y la regla de no repetirla (Tarea 8 de B1; D24, RNF-PLAT-003.CA1)."""

import json
import subprocess
import sys

import pytest

from abasto_api.permisos import MATRIZ, RUTA_EXPORTACION, Accion, Actor, exportar_matriz
from infra.ci.importaciones import reglas_de_permiso_fuera_de_la_matriz
from infra.rutas import RAIZ_REPO


@pytest.mark.criterio("RNF-PLAT-003.CA1")
def test_exportacion_igual_a_la_matriz() -> None:
    guardado = json.loads(RUTA_EXPORTACION.read_text(encoding="utf-8"))
    assert guardado["actores"] == [a.value for a in Actor]
    assert guardado["matriz"] == {a.value: [x.value for x in Actor if x in MATRIZ[a]] for a in Accion}
    assert guardado["textos"]["empresa.editar"] == "editar los datos de la empresa"
    assert RUTA_EXPORTACION.read_text(encoding="utf-8") == exportar_matriz()


@pytest.mark.criterio("RNF-PLAT-003.CA1")
def test_verificar_sale_con_1_si_esta_desactualizada(tmp_path) -> None:
    viejo = tmp_path / "permisos.generado.json"
    viejo.write_text("{}\n", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "-m", "abasto_api.permisos", "--verificar", "--ruta", str(viejo)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert r.returncode == 1 and 'corre "uv run python -m abasto_api.permisos --exportar"' in r.stderr


@pytest.mark.criterio("RNF-PLAT-003.CA1")
def test_sin_reglas_de_permiso_fuera_de_la_matriz(tmp_path) -> None:
    assert reglas_de_permiso_fuera_de_la_matriz(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text("def f(rol):\n    return rol == 'administrador'\n", encoding="utf-8")
    assert reglas_de_permiso_fuera_de_la_matriz(tmp_path) == [("x.py", 2)]
