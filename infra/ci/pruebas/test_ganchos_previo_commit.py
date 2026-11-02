"""Gancho previo al commit (06 RF-PRU-009.CA1): gitleaks sobre lo preparado, más ruff format y ruff check."""

import re
import secrets
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest
import yaml  # type: ignore[import-untyped]

from infra.ci.ganchos import ordenes_previas_al_commit, previo_al_commit, ruta_gitleaks
from infra.local.binarios import destino_gitleaks
from infra.pruebas_comunes import saltar_salvo_en_ci
from infra.rutas import RAIZ_REPO

GITLEAKS_DEL_EQUIPO = destino_gitleaks(sys.platform)


@pytest.mark.criterio("RF-PRU-009.CA1")
def test_ordenes_previas_al_commit() -> None:
    gitleaks = Path("gitleaks")
    assert ordenes_previas_al_commit(gitleaks) == [
        [str(gitleaks), "git", "--pre-commit", "--staged", "--redact", "--no-banner", "-v"],
        [sys.executable, "-m", "ruff", "format", "--check", "."],
        [sys.executable, "-m", "ruff", "check", "."],
    ]


@pytest.mark.criterio("RF-PRU-009.CA1")
def test_ruta_de_gitleaks_prefiere_el_entorno() -> None:
    assert ruta_gitleaks({"ABASTO_GITLEAKS": "otra/ruta/gitleaks"}, "win32") == Path("otra/ruta/gitleaks")
    assert ruta_gitleaks({"ABASTO_GITLEAKS": ""}, "win32") == destino_gitleaks("win32")
    assert ruta_gitleaks({}, "linux") == destino_gitleaks("linux")


class Corredor:
    """Doble de `subprocess`: guarda cada orden y devuelve los códigos de salida que se le indiquen, en orden."""

    def __init__(self, *codigos: int) -> None:
        self.codigos = list(codigos)
        self.ordenes: list[list[str]] = []

    def __call__(self, orden: Sequence[str], raiz: Path) -> int:
        self.ordenes.append(list(orden))
        return self.codigos.pop(0)


@pytest.mark.criterio("RF-PRU-009.CA1")
def test_previo_al_commit_en_verde(tmp_path: Path) -> None:
    gitleaks = tmp_path / "gitleaks"
    gitleaks.write_text("", encoding="utf-8")
    corredor = Corredor(0, 0, 0)
    assert previo_al_commit(raiz=tmp_path, gitleaks=gitleaks, correr=corredor) == 0
    assert len(corredor.ordenes) == 3


@pytest.mark.criterio("RF-PRU-009.CA1")
@pytest.mark.parametrize("codigos", [(1, 0, 0), (0, 1, 0), (0, 0, 1)])
def test_previo_al_commit_corre_las_tres_y_falla_si_una_falla(tmp_path: Path, codigos: tuple[int, int, int]) -> None:
    gitleaks = tmp_path / "gitleaks"
    gitleaks.write_text("", encoding="utf-8")
    corredor = Corredor(*codigos)
    assert previo_al_commit(raiz=tmp_path, gitleaks=gitleaks, correr=corredor) == 1
    assert len(corredor.ordenes) == 3


@pytest.mark.criterio("RF-PRU-009.CA1")
def test_previo_al_commit_sin_gitleaks_falla_y_no_deja_pasar(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    corredor = Corredor()
    assert previo_al_commit(raiz=tmp_path, gitleaks=tmp_path / "no_existe", correr=corredor) == 1
    assert corredor.ordenes == []
    assert "gitleaks" in capsys.readouterr().err


def repositorio(raiz: Path) -> None:
    for orden in (["init", "-q"], ["config", "user.email", "prueba@abasto.test"], ["config", "user.name", "Prueba"]):
        subprocess.run(["git", "-C", str(raiz), *orden], check=True, capture_output=True)


@pytest.mark.criterio("RF-PRU-009.CA1")
@pytest.mark.parametrize(("hay_secreto", "esperado"), [(True, 1), (False, 0)])
def test_gitleaks_real_bloquea_un_secreto_preparado(tmp_path: Path, hay_secreto: bool, esperado: int) -> None:
    if not GITLEAKS_DEL_EQUIPO.is_file():
        # El job `calidad` instala gitleaks (`infra/ci/instalar_gitleaks.sh`): en CI que falte es un error, no un salto.
        saltar_salvo_en_ci(f"No hay gitleaks en {GITLEAKS_DEL_EQUIPO} ([gitleaks.<sistema>].destino de binarios.toml)")
    repositorio(tmp_path)
    # Un token con la forma de uno de GitHub, generado al vuelo: ningún valor parecido a un secreto queda en el repositorio.
    valor = f"ghp_{secrets.token_hex(18)}"
    contenido = f"token = {valor}\n" if hay_secreto else "token = vacio\n"
    (tmp_path / "ajustes.txt").write_text(contenido, encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "ajustes.txt"], check=True, capture_output=True)
    orden = ordenes_previas_al_commit(GITLEAKS_DEL_EQUIPO)[0]
    resultado = subprocess.run(orden, cwd=tmp_path, capture_output=True, text=True, check=False)
    assert resultado.returncode == esperado, resultado.stderr
    salida = resultado.stdout + resultado.stderr
    if hay_secreto:
        assert "leaks found: 1" in salida
        # Con `-v` el bloqueo dice dónde está el hallazgo (archivo y línea) y, por `--redact`, no repite el valor.
        assert re.search(r"File:\s+ajustes\.txt", salida) and re.search(r"Line:\s+1\b", salida)
        assert valor not in salida


@pytest.mark.criterio("RF-PRU-009.CA1")
def test_sin_gitleaks_la_prueba_salta_en_el_equipo_y_falla_en_ci() -> None:
    with pytest.raises(pytest.skip.Exception, match="No hay gitleaks"):
        saltar_salvo_en_ci("No hay gitleaks", {})
    with pytest.raises(pytest.skip.Exception):
        saltar_salvo_en_ci("No hay gitleaks", {"CI": "false"})
    for valor in ("true", "TRUE", "1"):
        with pytest.raises(pytest.fail.Exception, match="No hay gitleaks"):
            saltar_salvo_en_ci("No hay gitleaks", {"CI": valor})


@pytest.mark.criterio("RF-PRU-009.CA1")
def test_calidad_instala_gitleaks_antes_de_las_pruebas() -> None:
    flujo = yaml.safe_load((RAIZ_REPO / ".github/workflows/verificaciones.yml").read_text(encoding="utf-8"))
    ordenes = [paso.get("run", "") for paso in flujo["jobs"]["calidad"]["steps"]]
    instala = next(i for i, orden in enumerate(ordenes) if orden.strip() == "bash infra/ci/instalar_gitleaks.sh")
    pruebas = next(i for i, orden in enumerate(ordenes) if "infra/ci/pruebas" in orden and "pytest" in orden)
    assert instala < pruebas
