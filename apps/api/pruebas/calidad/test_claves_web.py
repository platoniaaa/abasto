"""Las claves que la web lee de la semilla están al día en `claves_web.generado.json` (D38 del plan de B1)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from abasto_api.claves_web import CLAVES_FIJAS, MENSAJE_DESACTUALIZADO, RUTA_EXPORTACION, claves_de_la_web, exportar_claves_web
from abasto_api.semilla import valores_configuracion_semilla


def _correr(*argumentos: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "abasto_api.claves_web", *argumentos],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


@pytest.mark.criterio("RF-SEG-026.CA2")
def test_el_archivo_de_la_web_coincide_con_la_semilla() -> None:
    assert RUTA_EXPORTACION.read_text(encoding="utf-8") == exportar_claves_web()
    guardado = json.loads(RUTA_EXPORTACION.read_text(encoding="utf-8"))
    semilla = valores_configuracion_semilla()
    assert guardado["terminos_version_vigente"] == semilla["terminos_version_vigente"] == "2"
    assert guardado["avisos_refresco_segundos"] == semilla["avisos_refresco_segundos"] == 60


@pytest.mark.criterio("RF-SEG-026.CA2")
def test_trae_todos_los_plazos_de_retencion_y_las_claves_fijas() -> None:
    claves = claves_de_la_web()
    retencion = sorted(c for c in valores_configuracion_semilla() if c.startswith("retencion_"))
    assert len(retencion) == 19
    assert sorted(c for c in claves if c.startswith("retencion_")) == retencion
    assert set(CLAVES_FIJAS) <= set(claves)
    assert list(claves) == sorted(claves)


@pytest.mark.criterio("RF-SEG-026.CA2")
def test_verificar_sale_con_1_si_el_archivo_esta_desactualizado(tmp_path: Path) -> None:
    desactualizado = tmp_path / "claves.json"
    desactualizado.write_text("{}\n", encoding="utf-8")
    resultado = _correr("verificar", "--ruta", str(desactualizado))
    assert resultado.returncode == 1
    assert MENSAJE_DESACTUALIZADO in resultado.stderr


@pytest.mark.criterio("RF-SEG-026.CA2")
def test_verificar_sale_con_0_si_esta_al_dia_y_exportar_lo_escribe(tmp_path: Path) -> None:
    destino = tmp_path / "claves.json"
    assert _correr("exportar", "--ruta", str(destino)).returncode == 0
    assert destino.read_text(encoding="utf-8") == exportar_claves_web()
    assert _correr("verificar", "--ruta", str(destino)).returncode == 0
    assert _correr("verificar").returncode == 0


@pytest.mark.criterio("RF-SEG-026.CA2")
def test_sin_una_clave_fija_en_la_semilla_falla_con_su_nombre(tmp_path: Path) -> None:
    carpeta = tmp_path / "20261101_referencia"
    carpeta.mkdir()
    (carpeta / "configuracion_plataforma.json").write_text(
        json.dumps({"terminos_version_vigente": {"valor": "1", "motivo": "prueba"}}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="avisos_refresco_segundos"):
        claves_de_la_web(tmp_path)
