"""Clasificación de los reportes de npm audit y pip-audit (06 RF-PRU-009.CA2 y CA3)."""

import json
from pathlib import Path
from typing import Any

import pytest

from infra.ci.auditar import Clasificacion, ReporteInvalidoError, clasificar_npm, clasificar_pip, main


@pytest.mark.criterio("RF-PRU-009.CA2", "RF-PRU-009.CA3")
def test_clasificar_npm() -> None:
    reporte = {
        "vulnerabilities": {
            "a": {"severity": "high", "fixAvailable": True},
            "b": {"severity": "critical", "fixAvailable": False},
            "c": {"severity": "moderate", "fixAvailable": True},
        }
    }
    assert clasificar_npm(reporte) == Clasificacion(bloquean=["a (high)"], avisos=["b (critical): sin corrección disponible"])


@pytest.mark.criterio("RF-PRU-009.CA2", "RF-PRU-009.CA3")
def test_clasificar_pip() -> None:
    reporte = {
        "dependencies": [
            {"name": "x", "version": "1", "vulns": [{"id": "PYSEC-1", "fix_versions": ["2"]}]},
            {"name": "y", "version": "1", "vulns": [{"id": "PYSEC-2", "fix_versions": []}]},
            {"name": "z", "version": "1", "vulns": []},
            {"name": "w", "skip_reason": "no está en PyPI"},
        ]
    }
    assert clasificar_pip(reporte) == Clasificacion(
        bloquean=["x 1 (PYSEC-1): corregido en 2"], avisos=["y 1 (PYSEC-2): sin corrección disponible"]
    )


@pytest.mark.criterio("RF-PRU-009.CA2", "RF-PRU-009.CA3")
def test_reportes_completos_sin_hallazgos_no_dan_nada() -> None:
    assert clasificar_npm({"vulnerabilities": {}}) == Clasificacion(bloquean=[], avisos=[])
    assert clasificar_pip({"dependencies": []}) == Clasificacion(bloquean=[], avisos=[])


@pytest.mark.criterio("RF-PRU-009.CA2", "RF-PRU-009.CA3")
@pytest.mark.parametrize("reporte", [{}, {"error": {"code": "ENOAUDIT"}}, {"vulnerabilities": None}])
def test_un_reporte_npm_incompleto_es_un_error(reporte: dict[str, Any]) -> None:
    with pytest.raises(ReporteInvalidoError):
        clasificar_npm(reporte)


@pytest.mark.criterio("RF-PRU-009.CA2", "RF-PRU-009.CA3")
@pytest.mark.parametrize("reporte", [{}, {"dependencies": None}])
def test_un_reporte_pip_incompleto_es_un_error(reporte: dict[str, Any]) -> None:
    with pytest.raises(ReporteInvalidoError):
        clasificar_pip(reporte)


@pytest.mark.criterio("RF-PRU-009.CA2", "RF-PRU-009.CA3")
@pytest.mark.parametrize("contenido", ["", "  \n", "no es json", "[]", '{"error": "sin red"}'])
def test_la_cli_sale_con_2_si_un_reporte_falla(tmp_path: Path, capsys: pytest.CaptureFixture[str], contenido: str) -> None:
    bueno = _escribir(tmp_path / "bueno.json", {"vulnerabilities": {}, "dependencies": []})
    malo = tmp_path / "malo.json"
    malo.write_text(contenido, encoding="utf-8")
    avisos = str(tmp_path / "avisos.md")
    assert main(["--npm", str(malo), "--pip", bueno, "--avisos", avisos]) == 2
    assert "ERROR de auditoría" in capsys.readouterr().err
    assert main(["--npm", bueno, "--pip", str(malo), "--avisos", avisos]) == 2
    assert main(["--npm", bueno, "--pip", str(tmp_path / "falta.json"), "--avisos", avisos]) == 2


def _escribir(ruta: Path, contenido: dict[str, Any]) -> str:
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    return str(ruta)


@pytest.mark.criterio("RF-PRU-009.CA2", "RF-PRU-009.CA3")
def test_la_cli_sale_con_1_si_algo_bloquea_y_deja_los_avisos(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    npm = _escribir(tmp_path / "npm.json", {"vulnerabilities": {"a": {"severity": "high", "fixAvailable": True}}})
    pip = _escribir(
        tmp_path / "pip.json", {"dependencies": [{"name": "y", "version": "1", "vulns": [{"id": "PYSEC-2", "fix_versions": []}]}]}
    )
    avisos = tmp_path / "avisos.md"
    assert main(["--npm", npm, "--pip", pip, "--avisos", str(avisos)]) == 1
    assert "a (high)" in capsys.readouterr().err
    assert "y 1 (PYSEC-2): sin corrección disponible" in avisos.read_text(encoding="utf-8")


@pytest.mark.criterio("RF-PRU-009.CA2", "RF-PRU-009.CA3")
def test_la_cli_sale_con_0_si_solo_hay_avisos_y_no_escribe_el_archivo_si_no_hay(tmp_path: Path) -> None:
    npm = _escribir(tmp_path / "npm.json", {"vulnerabilities": {"b": {"severity": "critical", "fixAvailable": False}}})
    pip = _escribir(tmp_path / "pip.json", {"dependencies": []})
    avisos = tmp_path / "avisos.md"
    assert main(["--npm", npm, "--pip", pip, "--avisos", str(avisos)]) == 0
    assert "b (critical)" in avisos.read_text(encoding="utf-8")
    limpio = _escribir(tmp_path / "limpio.json", {"vulnerabilities": {}, "dependencies": []})
    otro = tmp_path / "otro.md"
    assert main(["--npm", limpio, "--pip", limpio, "--avisos", str(otro)]) == 0
    assert not otro.exists()
