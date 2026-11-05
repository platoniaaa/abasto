"""Las pruebas de la web que la cuarentena reconoce son las mismas que vitest ejecuta (06 RF-PRU-006.CA5)."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from infra.ci.cuarentena import CARPETAS_AJENAS, PRUEBA_TYPESCRIPT
from infra.rutas import RAIZ_REPO

WEB = RAIZ_REPO / "apps" / "web"


def _archivos_de_prueba_en_disco() -> set[str]:
    """Archivos bajo `apps/web/src` que `PRUEBA_TYPESCRIPT` (el criterio de la cuarentena) trata como prueba."""
    return {
        ruta.relative_to(WEB).as_posix()
        for ruta in (WEB / "src").rglob("*")
        if ruta.is_file() and PRUEBA_TYPESCRIPT.search(ruta.name) and not CARPETAS_AJENAS.intersection(ruta.parts)
    }


def _archivos_que_vitest_ejecutaria() -> set[str]:
    node = shutil.which("node")
    vitest = next((c for c in (WEB / "node_modules", RAIZ_REPO / "node_modules") if (c / "vitest" / "vitest.mjs").exists()), None)
    if node is None or vitest is None:
        pytest.skip("Falta node o las dependencias de la web (npm ci)")
    archivos: set[str] = set()
    # `--typecheck` suma los `*.test-d.*`, que son pruebas de tipos y solo se evalúan en ese modo. La configuración con base
    # (`npm run prueba:bd`, decisión 14.16 del plan B1) ejecuta los `*.bd.test.ts`, que `npm run prueba` excluye.
    for configuracion in ("vitest.config.ts", "vitest.bd.config.ts"):
        resultado = subprocess.run(  # noqa: S603
            [node, str(vitest / "vitest" / "vitest.mjs"), "list", "--filesOnly", "--json", "--typecheck", "-c", configuracion],
            cwd=WEB,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
            check=True,
        )
        texto = resultado.stdout
        listado = json.loads(texto[texto.index("[") :])
        archivos |= {Path(entrada["file"]).relative_to(WEB).as_posix() for entrada in listado}
    return archivos


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_vitest_ejecuta_todo_archivo_que_la_cuarentena_trata_como_prueba() -> None:
    en_disco = _archivos_de_prueba_en_disco()
    assert en_disco, "No se encontró ninguna prueba en apps/web/src"
    assert _archivos_que_vitest_ejecutaria() == en_disco
