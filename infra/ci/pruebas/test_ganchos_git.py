"""Ayudantes de git del gancho previo al empuje (`es_ancestro_git`, `flujos_de_git`) y la entrada de línea de comandos."""

import io
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from infra.ci import ganchos
from infra.ci.ganchos import ErrorAlRevisarFlujos, es_ancestro_git, flujos_de_git, main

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


def git_que_falla(
    contra: str, codigo: int = 128, salida: bytes = b"", error: bytes = b"fatal: simulado"
) -> Callable[..., subprocess.CompletedProcess[bytes]]:
    """Un `_git` que falla (o devuelve `salida` vacía) solo para la subórden `contra`, y que en lo demás es el de verdad."""
    real = ganchos._git

    def falso(args: Sequence[str], raiz: Path | None = None) -> subprocess.CompletedProcess[bytes]:
        if args[0] == contra:
            return subprocess.CompletedProcess(["git", *args], codigo, salida, error)
        return real(args, raiz)

    return falso


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujos_de_git_con_un_sha_local_inexistente_falla_en_vez_de_no_ver_nada(repo: Path) -> None:
    primero = confirmar(repo, "primero", LEEME="uno\n")
    with pytest.raises(ErrorAlRevisarFlujos, match=r"git diff falló \(128\)"):
        flujos_de_git(primero, "f" * 40, repo)
    with pytest.raises(ErrorAlRevisarFlujos, match=r"git diff falló"):
        flujos_de_git(CERO, "f" * 40, repo)  # rama nueva: tampoco hay con qué comparar


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_main_previo_empuje_rechaza_si_git_no_puede_revisar_los_flujos(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    confirmar(repo, "primero", LEEME="uno\n")
    monkeypatch.chdir(repo)
    assert main(["previo-empuje"], io.StringIO(f"refs/heads/b0/t01 {'f' * 40} refs/heads/b0/t01 {CERO}\n")) == 1
    assert capsys.readouterr().err.startswith("No se pudieron revisar los flujos: ")


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujos_de_git_falla_si_no_puede_calcular_el_arbol_vacio(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cabeza = confirmar(repo, "primero", LEEME="uno\n")  # sin origin/main: la base es el árbol vacío
    monkeypatch.setattr(ganchos, "_git", git_que_falla("hash-object"))
    with pytest.raises(ErrorAlRevisarFlujos, match=r"git hash-object falló \(128\): fatal: simulado"):
        flujos_de_git(CERO, cabeza, repo)


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujos_de_git_falla_si_el_arbol_vacio_viene_vacio(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cabeza = confirmar(repo, "primero", LEEME="uno\n")
    monkeypatch.setattr(ganchos, "_git", git_que_falla("hash-object", codigo=0, error=b""))
    with pytest.raises(ErrorAlRevisarFlujos, match=r"git hash-object no entregó el árbol vacío"):
        flujos_de_git(CERO, cabeza, repo)


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujos_de_git_falla_si_no_puede_leer_un_flujo(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    primero = confirmar(repo, "primero", LEEME="uno\n")
    segundo = confirmar(repo, "flujo", **{".github__workflows__a.yml": FLUJO_B})
    monkeypatch.setattr(ganchos, "_git", git_que_falla("cat-file", error=b"fatal: no se puede leer\nel blob"))
    with pytest.raises(ErrorAlRevisarFlujos, match=r"git cat-file falló \(128\): fatal: no se puede leer el blob"):
        flujos_de_git(primero, segundo, repo)


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujos_de_git_falla_si_git_no_responde(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cabeza = confirmar(repo, "primero", LEEME="uno\n")

    def sin_respuesta(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[bytes]:
        raise subprocess.TimeoutExpired("git", 60)

    monkeypatch.setattr("infra.ci.ganchos.subprocess.run", sin_respuesta)
    with pytest.raises(ErrorAlRevisarFlujos, match=r"git merge-base no se pudo correr"):
        flujos_de_git(CERO, cabeza, repo)
