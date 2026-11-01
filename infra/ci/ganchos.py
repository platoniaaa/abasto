"""Ganchos locales de git (06 RF-PRU-006.CA3, RF-PRU-009.CA1, RF-SEG-014.CA3; D4 y D5).

Los envoltorios de sh de `.githooks/` solo llaman a esta CLI: `python -m infra.ci.ganchos previo-commit|previo-empuje`.

- `previo-commit`: gitleaks sobre lo preparado, `ruff format --check` y `ruff check`.
- `previo-empuje`: lee de la entrada estándar las líneas `<ref local> <sha local> <ref remota> <sha remoto>` que git entrega al
  gancho `pre-push`. Rechaza empujar a `main` (la unión pasa por `infra/ci/unir.py`), los empujes forzados y los flujos de GitHub
  Actions que reciben los secretos del repositorio desde otra rama. Sin reglas de rama en GitHub Free (D4), esto es disciplina
  local, no una imposición del sistema.
"""

import argparse
import os
import subprocess
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any, TextIO

import yaml  # type: ignore[import-untyped]

from infra.local.bd_local import salida_en_utf8
from infra.local.binarios import destino_gitleaks
from infra.rutas import RAIZ_REPO

CERO = "0" * 40
REF_PRINCIPAL = "refs/heads/main"
CARPETA_DE_FLUJOS = PurePosixPath(".github/workflows")
EXTENSIONES_DE_FLUJO = (".yml", ".yaml")
PLAZO_GIT_SEGUNDOS = 60

MENSAJE_EMPUJE_A_MAIN = "No se empuja a main: abre un PR y únelo con infra/ci/unir.py"
MENSAJE_EMPUJE_FORZADO = "No se permiten empujes forzados"

# Con alguno de estos filtros, un `push` también se dispara fuera de `main`: `tags` y `tags-ignore` en cualquier etiqueta, que un
# agente puede poner sobre un commit de su rama (GitHub usa el flujo de ese commit), y `branches-ignore` en casi todas las ramas.
FILTROS_DE_PUSH_QUE_SALEN_DE_MAIN = frozenset({"branches-ignore", "tags", "tags-ignore"})


def _nombres_de_disparadores(disparadores: Any) -> set[str]:
    """`on: push`, `on: [push, pull_request]` y `on: {push: ...}` nombran sus disparadores de tres maneras."""
    if isinstance(disparadores, str):
        return {disparadores}
    if isinstance(disparadores, list | dict):
        return {str(nombre) for nombre in disparadores}
    return set()


def _push_fuera_de_main(disparadores: Any) -> bool:
    if "push" not in _nombres_de_disparadores(disparadores):
        return False
    if not isinstance(disparadores, dict):
        return True  # `on: push` o `on: [push, ...]`: todas las ramas
    filtros = disparadores["push"]
    if not isinstance(filtros, dict):
        return True  # `push:` sin filtros: todas las ramas
    if FILTROS_DE_PUSH_QUE_SALEN_DE_MAIN & filtros.keys():
        return True
    ramas = filtros.get("branches")
    if isinstance(ramas, str):
        ramas = [ramas]
    return bool(ramas != ["main"])


def _problemas_de_flujos(flujos: Mapping[str, str]) -> list[str]:
    problemas: list[str] = []
    for ruta in sorted(flujos):
        try:
            flujo = yaml.safe_load(flujos[ruta])
        except yaml.YAMLError:
            problemas.append(f"El flujo {ruta} no es un YAML válido")
            continue
        # PyYAML (YAML 1.1) lee la clave `on` como el booleano `True`.
        disparadores = flujo.get("on", flujo.get(True)) if isinstance(flujo, dict) else None
        if _push_fuera_de_main(disparadores):
            problemas.append(f"El flujo {ruta} se dispara con push fuera de main")
        if "pull_request_target" in _nombres_de_disparadores(disparadores):
            problemas.append(f"El flujo {ruta} usa pull_request_target")
    return problemas


def previo_al_empuje(
    lineas: Iterable[str],
    es_ancestro: Callable[[str, str], bool],
    flujos_de: Callable[[str, str], Mapping[str, str]],
) -> tuple[int, str]:
    """Devuelve `(0, "")` si se puede empujar, o `(1, motivos)` con un motivo por línea de texto.

    `es_ancestro(remoto, local)` dice si el sha remoto es ancestro del local (un avance normal). `flujos_de(remoto, local)`
    devuelve el
    contenido de cada `.github/workflows/*.yml` que cambia entre los dos commits; con un remoto en cero (rama nueva), el que
    comparte el empuje respecto de lo que ya hay en `main`.
    """
    problemas: list[str] = []
    for linea in lineas:
        if not linea.strip():
            continue
        partes = linea.split()
        if len(partes) != 4:
            problemas.append(f"Línea de empuje no válida: {linea.strip()}")
            continue
        _ref_local, sha_local, ref_remota, sha_remoto = partes
        if ref_remota == REF_PRINCIPAL and sha_remoto != CERO:
            problemas.append(MENSAJE_EMPUJE_A_MAIN)  # solo el primer empuje de main (remoto en cero) pasa
            continue
        if sha_local == CERO:
            continue  # borrar una rama: no hay nada que revisar
        if sha_remoto != CERO and not es_ancestro(sha_remoto, sha_local):
            problemas.append(MENSAJE_EMPUJE_FORZADO)
        problemas.extend(_problemas_de_flujos(flujos_de(sha_remoto, sha_local)))
    sin_repetir = list(dict.fromkeys(problemas))
    return (1, "\n".join(sin_repetir)) if sin_repetir else (0, "")


def _git(args: Sequence[str], raiz: Path | None = None) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], cwd=raiz, input=b"", capture_output=True, timeout=PLAZO_GIT_SEGUNDOS, check=False)


def es_ancestro_git(base: str, cabeza: str, raiz: Path | None = None) -> bool:
    """`git merge-base --is-ancestor`; un commit que no se conoce cuenta como "no es ancestro" (empuje forzado)."""
    return _git(["merge-base", "--is-ancestor", base, cabeza], raiz).returncode == 0


def _base_de_comparacion(remoto: str, local: str, raiz: Path | None) -> str:
    if remoto != CERO and _git(["cat-file", "-e", f"{remoto}^{{commit}}"], raiz).returncode == 0:
        return remoto
    # Rama nueva (o remoto que no se conoce): se compara con lo que ya está en main; sin `origin/main`, todo es nuevo.
    base = _git(["merge-base", local, "origin/main"], raiz)
    if base.returncode == 0 and base.stdout.strip():
        return base.stdout.decode("utf-8").strip()
    return _git(["hash-object", "-t", "tree", "--stdin"], raiz).stdout.decode("utf-8").strip()


def flujos_de_git(remoto: str, local: str, raiz: Path | None = None) -> dict[str, str]:
    """Contenido, en `local`, de cada `.github/workflows/*.yml|yaml` que cambia entre `remoto` y `local` (sin los borrados)."""
    base = _base_de_comparacion(remoto, local, raiz)
    cambiados = _git(
        ["diff", "--name-only", "-z", "--no-renames", "--diff-filter=d", base, local, "--", CARPETA_DE_FLUJOS.as_posix()], raiz
    )
    flujos: dict[str, str] = {}
    for crudo in cambiados.stdout.split(b"\0"):
        if not crudo:
            continue
        ruta = PurePosixPath(crudo.decode("utf-8"))
        if ruta.parent != CARPETA_DE_FLUJOS or ruta.suffix not in EXTENSIONES_DE_FLUJO:
            continue
        contenido = _git(["cat-file", "blob", f"{local}:{ruta.as_posix()}"], raiz)
        if contenido.returncode == 0:
            flujos[ruta.as_posix()] = contenido.stdout.decode("utf-8", errors="replace")
    return flujos


def ruta_gitleaks(entorno: Mapping[str, str], sistema: str) -> Path:
    """`ABASTO_GITLEAKS` si está definida; si no, el destino de `[gitleaks.<sistema>]` en `binarios.toml`."""
    declarada = entorno.get("ABASTO_GITLEAKS")
    return Path(declarada) if declarada else destino_gitleaks(sistema)


def ordenes_previas_al_commit(gitleaks: Path) -> list[list[str]]:
    return [
        [str(gitleaks), "git", "--pre-commit", "--staged", "--redact", "--no-banner"],
        [sys.executable, "-m", "ruff", "format", "--check", "."],
        [sys.executable, "-m", "ruff", "check", "."],
    ]


def _correr(orden: Sequence[str], raiz: Path) -> int:
    try:
        return subprocess.run(list(orden), cwd=raiz, stdin=subprocess.DEVNULL, check=False).returncode
    except OSError as error:
        print(f"No se pudo correr {orden[0]}: {error}", file=sys.stderr)
        return 1


def previo_al_commit(
    *,
    raiz: Path = RAIZ_REPO,
    gitleaks: Path | None = None,
    correr: Callable[[Sequence[str], Path], int] = _correr,
) -> int:
    """Corre gitleaks sobre lo preparado, `ruff format --check` y `ruff check`; devuelve 0 solo si los tres pasan.

    Sin gitleaks el gancho falla en vez de saltarse el análisis de secretos (06 RF-PRU-009.CA1).
    """
    gitleaks = gitleaks or ruta_gitleaks(os.environ, sys.platform)
    if not gitleaks.is_file():
        print(
            f"No se encontró gitleaks en {gitleaks}. Instálalo como dice infra/local/binarios.toml o define ABASTO_GITLEAKS.",
            file=sys.stderr,
        )
        return 1
    codigos = [correr(orden, raiz) for orden in ordenes_previas_al_commit(gitleaks)]
    return 0 if all(codigo == 0 for codigo in codigos) else 1


def main(argv: Sequence[str] | None = None, entrada: TextIO | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m infra.ci.ganchos", description="Ganchos locales de git de Abasto.")
    parser.add_argument("gancho", choices=("previo-commit", "previo-empuje"), help="gancho que se corre")
    args = parser.parse_args(argv)
    if args.gancho == "previo-commit":
        return previo_al_commit()
    codigo, mensaje = previo_al_empuje((entrada or sys.stdin).read().splitlines(), es_ancestro_git, flujos_de_git)
    if mensaje:
        print(mensaje, file=sys.stderr)
    return codigo


if __name__ == "__main__":
    salida_en_utf8()
    raise SystemExit(main())
