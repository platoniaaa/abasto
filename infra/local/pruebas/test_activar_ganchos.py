"""`activar_ganchos` apunta `core.hooksPath` de git a `.githooks` (06 RF-PRU-009.CA1, RF-PRU-006.CA3)."""

import subprocess
from pathlib import Path

import pytest

from infra.local import preparar_env
from infra.local.preparar_env import activar_ganchos


def configuracion(raiz: Path, clave: str) -> str:
    resultado = subprocess.run(["git", "-C", str(raiz), "config", "--get", clave], capture_output=True, text=True, check=False)
    return resultado.stdout.strip()


@pytest.mark.criterio("RF-PRU-009.CA1", "RF-PRU-006.CA3")
def test_activar_ganchos_apunta_a_githooks(tmp_path: Path) -> None:
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True, capture_output=True)
    assert activar_ganchos(tmp_path) is True
    assert configuracion(tmp_path, "core.hooksPath") == ".githooks"
    assert activar_ganchos(tmp_path) is True  # repetible
    assert configuracion(tmp_path, "core.hooksPath") == ".githooks"


@pytest.mark.criterio("RF-PRU-009.CA1", "RF-PRU-006.CA3")
def test_activar_ganchos_fuera_de_un_repositorio_no_falla(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert activar_ganchos(tmp_path) is False


@pytest.mark.criterio("RF-PRU-009.CA1", "RF-PRU-006.CA3")
def test_preparar_env_activa_los_ganchos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True, capture_output=True)
    monkeypatch.setattr(preparar_env, "RAIZ_REPO", tmp_path)
    monkeypatch.setattr(preparar_env, "salida_en_utf8", lambda: None)
    assert preparar_env.main() == 0
    assert configuracion(tmp_path, "core.hooksPath") == ".githooks"
    assert "Ganchos de git activados" in capsys.readouterr().out
