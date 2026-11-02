"""gitleaks detecta un secreto (06 RF-PRU-009.CA1 y RF-SEG-014.CA1)."""

import subprocess
from pathlib import Path

import pytest


@pytest.mark.criterio("RF-PRU-009.CA1", "RF-SEG-014.CA1")
def test_gitleaks_detecta_un_secreto(tmp_path: Path, binario_gitleaks: Path) -> None:
    (tmp_path / "x.env").write_text("token = " + "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8" + "\n", encoding="utf-8")
    assert subprocess.run([binario_gitleaks, "dir", str(tmp_path), "--no-banner"], capture_output=True).returncode == 1


@pytest.mark.criterio("RF-PRU-009.CA1", "RF-SEG-014.CA1")
def test_gitleaks_no_se_queja_de_un_texto_limpio(tmp_path: Path, binario_gitleaks: Path) -> None:
    (tmp_path / "x.txt").write_text("nada secreto aquí\n", encoding="utf-8")
    assert subprocess.run([binario_gitleaks, "dir", str(tmp_path), "--no-banner"], capture_output=True).returncode == 0
