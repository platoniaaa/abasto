"""Las dos decisiones de `principal.yml` que leen GitHub: de dónde viene un commit de `main` y si ya estaba verificado (D4).

Uso en el flujo, con el Python del runner y sin `uv sync` (solo la biblioteca estándar y `infra.ci.verificaciones`; por eso no
importa `unir.py`, que arrastra la base local):

    python3 -m infra.ci.principal origen --sha <sha> --antes <sha anterior> --forzado true|false
    python3 -m infra.ci.principal ya_verificado --sha <sha> --salida $GITHUB_OUTPUT

`origen` sale con 1, tras abrir el aviso `empuje-directo`, si el commit no viene de un PR unido o el empuje fue forzado: así
`principal.yml` queda en rojo y no publica. El primer empuje (`--antes` con 40 ceros) pasa, igual que en el gancho `pre-push`.

`ya_verificado` escribe `resultado=si` solo si el árbol del commit es idéntico al de la cabeza del PR unido y las 9 verificaciones
de esa cabeza están en `SUCCESS` (`unir.py` exige la rama al día, así que es el caso normal); en cualquier duda escribe `no` y
el flujo vuelve a verificar. Necesita `GH_TOKEN` y `GH_REPO` (`<dueño>/<repositorio>`) en el entorno.
"""

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from infra.ci.verificaciones import VERIFICACIONES

CEROS = "0" * 40
RAMA_PRINCIPAL = "main"
ETIQUETA_EMPUJE_DIRECTO = "empuje-directo"
ESTADO_VERDE = "SUCCESS"
PLAZO_GH_SEGUNDOS = 120
PLAZO_GIT_SEGUNDOS = 60

Gh = Callable[[Sequence[str]], str]
ArbolLocal = Callable[[str], str]


class ErrorGh(Exception):  # noqa: N818 -- los errores del proyecto llevan el prefijo `Error`
    """`gh` o `git` no respondió o terminó con error."""


def correr_gh(args: Sequence[str]) -> str:
    """Corre `gh <args>` y devuelve su salida estándar; `ErrorGh` si falla (`gh pr checks` sale con 8 si algo está pendiente)."""
    try:
        resultado = subprocess.run(
            ["gh", *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=PLAZO_GH_SEGUNDOS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ErrorGh(f"No se pudo correr gh {' '.join(args[:2])}: {error}") from error
    con_json_aunque_falle = tuple(args[:2]) == ("pr", "checks") and resultado.returncode in (1, 8) and resultado.stdout.strip()
    if resultado.returncode == 0 or con_json_aunque_falle:
        return resultado.stdout
    raise ErrorGh(
        f"gh {' '.join(args[:2])} falló ({resultado.returncode}): {resultado.stderr.strip() or resultado.stdout.strip()}"
    )


def arbol_de_git(sha: str) -> str:
    """El árbol del commit `sha` en el checkout actual (`git rev-parse <sha>^{tree}`)."""
    try:
        resultado = subprocess.run(
            ["git", "rev-parse", f"{sha}^{{tree}}"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=PLAZO_GIT_SEGUNDOS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ErrorGh(f"No se pudo correr git rev-parse: {error}") from error
    if resultado.returncode != 0:
        raise ErrorGh(f"git rev-parse {sha}^{{tree}} falló: {resultado.stderr.strip()}")
    return resultado.stdout.strip()


def _json(texto: str, que: str) -> Any:
    try:
        return json.loads(texto)
    except json.JSONDecodeError as error:
        raise ErrorGh(f"La respuesta de {que} no es JSON: {error}") from error


def pr_unido_del_commit(gh: Gh, repo: str, sha: str) -> dict[str, Any] | None:
    """El PR unido a `main` que trajo el commit `sha` (`gh api repos/<repo>/commits/<sha>/pulls`), o `None` si no hay ninguno."""
    prs = _json(gh(["api", f"repos/{repo}/commits/{sha}/pulls"]), "gh api commits/pulls")
    if not isinstance(prs, list):
        raise ErrorGh("La respuesta de gh api commits/pulls no es una lista.")
    for pr in prs:
        if pr.get("merged_at") and pr.get("base", {}).get("ref") == RAMA_PRINCIPAL:
            return dict(pr)
    return None


def _abrir_aviso_de_empuje(gh: Gh, sha: str, motivo: str, entorno: Mapping[str, str]) -> None:
    corrida = "/".join(
        [
            entorno.get("GITHUB_SERVER_URL", ""),
            entorno.get("GITHUB_REPOSITORY", ""),
            "actions/runs",
            entorno.get("GITHUB_RUN_ID", ""),
        ]
    )
    cuerpo = f"El commit {sha} llegó a main sin pasar por un PR unido con infra/ci/unir.py: {motivo}. Corrida: {corrida}."
    gh(["issue", "create", "--label", ETIQUETA_EMPUJE_DIRECTO, "--title", f"Empuje directo a main: {sha[:7]}", "--body", cuerpo])


def origen(gh: Gh, repo: str, sha: str, antes: str, forzado: bool, entorno: Mapping[str, str] | None = None) -> int:
    """0 si el commit viene de un PR unido (o es el primer empuje); si no, abre el aviso `empuje-directo` y devuelve 1."""
    entorno = os.environ if entorno is None else entorno
    if antes == CEROS and not forzado:
        print("Primer empuje a main: se acepta.")
        return 0
    if forzado:
        motivo = "el empuje fue forzado"
    else:
        try:
            pr = pr_unido_del_commit(gh, repo, sha)
        except ErrorGh as error:
            print(f"No se pudo saber de dónde viene el commit; no se publica: {error}", file=sys.stderr)
            return 1
        if pr is not None:
            print(f"El commit {sha[:7]} viene del PR #{pr.get('number')}.")
            return 0
        motivo = "ningún PR unido lo contiene"
    print(f"Empuje directo a main: {motivo}.", file=sys.stderr)
    try:
        _abrir_aviso_de_empuje(gh, sha, motivo, entorno)
    except ErrorGh as error:
        print(f"Tampoco se pudo abrir el aviso {ETIQUETA_EMPUJE_DIRECTO}: {error}", file=sys.stderr)
    return 1


def _verificaciones_en_verde(gh: Gh, repo: str, numero: int) -> bool:
    checks = _json(gh(["pr", "checks", str(numero), "--repo", repo, "--json", "name,state"]), "gh pr checks")
    estados: dict[str, list[str]] = {}
    for check in checks:
        estados.setdefault(str(check["name"]), []).append(str(check["state"]))
    return all(estados.get(nombre) and all(e == ESTADO_VERDE for e in estados[nombre]) for nombre in VERIFICACIONES)


def ya_verificado(gh: Gh, repo: str, sha: str, arbol_local: ArbolLocal = arbol_de_git) -> bool:
    """`True` si el árbol del commit es el de la cabeza del PR unido y esa cabeza tiene sus 9 verificaciones en verde."""
    pr = pr_unido_del_commit(gh, repo, sha)
    if pr is None:
        print("El commit no viene de un PR unido: hay que verificarlo.")
        return False
    cabeza = str(pr["head"]["sha"])
    arbol_de_la_cabeza = _json(gh(["api", f"repos/{repo}/git/commits/{cabeza}"]), "gh api git/commits")["tree"]["sha"]
    if arbol_local(sha) != arbol_de_la_cabeza:
        print(f"El árbol de {sha[:7]} no es el de la cabeza {cabeza[:7]} del PR #{pr['number']}: hay que verificarlo.")
        return False
    if not _verificaciones_en_verde(gh, repo, int(pr["number"])):
        print(f"La cabeza {cabeza[:7]} del PR #{pr['number']} no tiene sus {len(VERIFICACIONES)} verificaciones en verde.")
        return False
    print(f"El commit {sha[:7]} ya fue verificado en la cabeza {cabeza[:7]} del PR #{pr['number']}.")
    return True


def _a_bool(texto: str) -> bool:
    return texto.strip().lower() == "true"


def main(
    argv: Sequence[str] | None = None,
    *,
    gh: Gh = correr_gh,
    arbol_local: ArbolLocal = arbol_de_git,
    entorno: Mapping[str, str] | None = None,
) -> int:
    entorno = os.environ if entorno is None else entorno
    analizador = argparse.ArgumentParser(prog="python -m infra.ci.principal", description=__doc__)
    ordenes = analizador.add_subparsers(dest="orden", required=True)
    de_origen = ordenes.add_parser("origen", help="comprueba que el commit viene de un PR unido")
    de_origen.add_argument("--sha", required=True)
    de_origen.add_argument("--antes", required=True, help="sha de main antes del empuje (40 ceros en el primero)")
    de_origen.add_argument("--forzado", default="false", help="true si el empuje fue forzado")
    de_verificado = ordenes.add_parser("ya_verificado", help="dice si el árbol del commit ya pasó las 9 verificaciones")
    de_verificado.add_argument("--sha", required=True)
    de_verificado.add_argument("--salida", type=Path, required=True, help="archivo de salidas del paso ($GITHUB_OUTPUT)")
    datos = analizador.parse_args(argv)
    repo = entorno.get("GH_REPO", "")
    if not repo:
        print("Falta GH_REPO (<dueño>/<repositorio>).", file=sys.stderr)
        return 2
    if datos.orden == "origen":
        return origen(gh, repo, datos.sha, datos.antes, _a_bool(datos.forzado), entorno)
    try:
        resultado = ya_verificado(gh, repo, datos.sha, arbol_local)
    except (ErrorGh, KeyError, TypeError, ValueError) as error:
        print(f"No se pudo comprobar si ya estaba verificado; se verifica de nuevo: {error}", file=sys.stderr)
        resultado = False
    with datos.salida.open("a", encoding="utf-8", newline="\n") as archivo:
        archivo.write(f"resultado={'si' if resultado else 'no'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
