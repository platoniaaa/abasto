"""Ayudantes de git del gancho previo al empuje (`es_ancestro_git`, `flujos_de_git`) y la entrada de línea de comandos."""

import io
import subprocess
from pathlib import Path

import pytest

from infra.ci import ganchos
from infra.ci.ganchos import es_ancestro_git, flujos_de_git, main

CERO = "0" * 40
FLUJO_A = "on:\n  push:\n    branches: [main]\n"
FLUJO_B = "on: pull_request\n"


def git(raiz: Path, *args: str) -> str:
    resultado = subprocess.run(["git", "-C", str(raiz), *args], check=True, capture_output=True, text=True, encoding="utf-8")
    return resultado.stdout.strip()


def confirmar(raiz: Path, mensaje: str, **archivos: str) -> str:
    for ruta, texto in archivos.items():
        destino = raiz / ruta.replace("__", "/")
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto, encoding="utf-8", newline="\n")
    git(raiz, "add", "-A")
    git(raiz, "commit", "-q", "-m", mensaje)
    return git(raiz, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "prueba@abasto.test")
    git(tmp_path, "config", "user.name", "Prueba")
    git(tmp_path, "config", "commit.gpgsign", "false")
    git(tmp_path, "config", "core.hooksPath", "sin-ganchos")
    return tmp_path


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_es_ancestro_git(repo: Path) -> None:
    primero = confirmar(repo, "primero", LEEME="uno\n")
    segundo = confirmar(repo, "segundo", LEEME="dos\n")
    git(repo, "checkout", "-q", "-b", "otra", primero)
    desviado = confirmar(repo, "desviado", OTRO="x\n")
    assert es_ancestro_git(primero, segundo, repo) is True
    assert es_ancestro_git(segundo, primero, repo) is False
    assert es_ancestro_git(segundo, desviado, repo) is False
    assert es_ancestro_git("f" * 40, segundo, repo) is False  # un commit que no se conoce cuenta como empuje forzado


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujos_de_git_solo_trae_los_flujos_que_cambian(repo: Path) -> None:
    primero = confirmar(repo, "primero", LEEME="uno\n")
    segundo = confirmar(
        repo,
        "flujos",
        **{".github__workflows__a.yml": FLUJO_A, ".github__workflows__b.yaml": FLUJO_B},
        **{".github__workflows__leeme.md": "no es un flujo\n", ".github__otro.yml": "no es de flujos\n"},
    )
    tercero = confirmar(repo, "cambia a", **{".github__workflows__a.yml": FLUJO_B})
    assert flujos_de_git(primero, segundo, repo) == {".github/workflows/a.yml": FLUJO_A, ".github/workflows/b.yaml": FLUJO_B}
    assert flujos_de_git(segundo, tercero, repo) == {".github/workflows/a.yml": FLUJO_B}


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujos_de_git_ignora_un_flujo_borrado(repo: Path) -> None:
    confirmar(repo, "primero", **{".github__workflows__a.yml": FLUJO_A})
    antes = git(repo, "rev-parse", "HEAD")
    git(repo, "rm", "-q", ".github/workflows/a.yml")
    git(repo, "commit", "-q", "-m", "borra")
    assert flujos_de_git(antes, git(repo, "rev-parse", "HEAD"), repo) == {}


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujos_de_git_en_rama_nueva_compara_con_origin_main(repo: Path) -> None:
    base = confirmar(repo, "base", **{".github__workflows__a.yml": FLUJO_A})
    git(repo, "update-ref", "refs/remotes/origin/main", base)
    git(repo, "checkout", "-q", "-b", "b0/t01")
    cabeza = confirmar(repo, "rama", **{".github__workflows__b.yaml": FLUJO_B})
    assert flujos_de_git(CERO, cabeza, repo) == {".github/workflows/b.yaml": FLUJO_B}


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujos_de_git_sin_origin_main_trae_todos_los_flujos(repo: Path) -> None:
    confirmar(repo, "a", **{".github__workflows__a.yml": FLUJO_A})
    cabeza = confirmar(repo, "b", **{".github__workflows__b.yaml": FLUJO_B})
    esperado = {".github/workflows/a.yml": FLUJO_A, ".github/workflows/b.yaml": FLUJO_B}
    assert flujos_de_git(CERO, cabeza, repo) == esperado
    assert flujos_de_git("f" * 40, cabeza, repo) == esperado  # una base que no se conoce se trata como "todo es nuevo"


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_main_previo_empuje_rechaza_main(capsys: pytest.CaptureFixture[str]) -> None:
    entrada = io.StringIO(f"refs/heads/b0/t01 {'a' * 40} refs/heads/main {'b' * 40}\n")
    assert main(["previo-empuje"], entrada) == 1
    assert "No se empuja a main: abre un PR y únelo con infra/ci/unir.py" in capsys.readouterr().err


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_main_previo_empuje_deja_pasar_un_avance_normal(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    primero = confirmar(repo, "primero", LEEME="uno\n")
    segundo = confirmar(repo, "segundo", LEEME="dos\n")
    monkeypatch.chdir(repo)
    assert main(["previo-empuje"], io.StringIO(f"refs/heads/b0/t01 {segundo} refs/heads/b0/t01 {primero}\n")) == 0


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_main_previo_empuje_rechaza_un_empuje_forzado(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    primero = confirmar(repo, "primero", LEEME="uno\n")
    segundo = confirmar(repo, "segundo", LEEME="dos\n")
    monkeypatch.chdir(repo)
    assert main(["previo-empuje"], io.StringIO(f"refs/heads/b0/t01 {primero} refs/heads/b0/t01 {segundo}\n")) == 1
    assert "No se permiten empujes forzados" in capsys.readouterr().err


@pytest.mark.criterio("RF-PRU-009.CA1")
def test_main_previo_commit_devuelve_el_codigo_del_gancho(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ganchos, "previo_al_commit", lambda: 7)
    assert main(["previo-commit"]) == 7
