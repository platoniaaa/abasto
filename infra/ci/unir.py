"""Único camino de unión a `main` (06 RF-PRU-006.CA2, 08 RF-MET-004.CA1 y RF-MET-005; D4).

Uso: `uv run python -m infra.ci.unir <pr>`. Sin reglas de rama en GitHub Free (D4), nada impide unir desde la web: este script
es el único camino que el equipo usa, y solo une un PR con las 9 verificaciones en verde, la rama al día con `main`, la etiqueta
`revision-aprobada` y un comentario `## Revisión independiente` de la cabeza actual del PR, mientras `main` no esté en rojo.

La revisión se ata al commit, no a la hora: el comentario nombra la cabeza que revisó con una línea propia `Cabeza: <sha>` (el
sha completo o un prefijo de 7 caracteres o más) y vale solo si ese sha es la cabeza actual del PR (`headRefOid`). La hora de un
commit la fija quien lo hace y no dice cuándo llegó al PR, así que no se compara con la del comentario.
"""

import argparse
import json
import string
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from infra.ci.verificaciones import VERIFICACIONES
from infra.local.bd_local import salida_en_utf8

ETIQUETA_REVISION_APROBADA = "revision-aprobada"
ETIQUETA_PRINCIPAL_EN_ROJO = "main-en-rojo"
ENCABEZADO_DE_REVISION = "## Revisión independiente"
ETIQUETA_DE_CABEZA = "Cabeza:"
LARGO_MINIMO_DE_CABEZA = 7  # un prefijo más corto de un sha no basta para identificar un commit
LARGO_DE_SHA = 40
ESTADO_VERDE = "SUCCESS"
PLAZO_GH_SEGUNDOS = 120
# `gh pr checks` sale con 1 si alguna verificación falló y con 8 si alguna sigue pendiente, aunque entregue el JSON pedido.
SALIDAS_DE_CHECKS_CON_JSON = (1, 8)


class ErrorGh(Exception):  # noqa: N818 -- los errores del proyecto llevan el prefijo `Error`, como `ErrorBdLocal`
    """`gh` no está instalado, no respondió o terminó con error."""


@dataclass(frozen=True)
class EstadoPr:
    numero: int
    sha: str
    es_borrador: bool
    verificaciones: Mapping[str, str]
    al_dia: bool
    etiquetas: frozenset[str]
    revision_posterior: bool  # hay un comentario de revisión independiente que nombra la cabeza actual (`sha`)
    principal_en_rojo: bool
    cabeza_revisada: str | None = None  # la cabeza que nombra la revisión más reciente, para decir de cuál es si no es la actual


def correr_gh(args: Sequence[str]) -> str:
    """Corre `gh <args>` y devuelve su salida estándar; lanza `ErrorGh` si `gh` falla (salvo lo de `gh pr checks`, ver arriba)."""
    nombre = " ".join(args[:2])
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
        raise ErrorGh(f"No se pudo correr gh {nombre}: {error}") from error
    es_checks_con_json = tuple(args[:2]) == ("pr", "checks") and resultado.returncode in SALIDAS_DE_CHECKS_CON_JSON
    if resultado.returncode == 0 or (es_checks_con_json and resultado.stdout.strip()):
        return resultado.stdout
    raise ErrorGh(f"gh {nombre} falló ({resultado.returncode}): {resultado.stderr.strip() or resultado.stdout.strip()}")


def motivos_para_no_unir(estado: EstadoPr) -> list[str]:
    """Todo lo que impide unir el PR, en el orden en que se lo dice a quien lo intenta; vacío si se puede unir."""
    motivos: list[str] = []
    if estado.es_borrador:
        motivos.append("El PR es un borrador")
    for nombre in VERIFICACIONES:
        if nombre not in estado.verificaciones:
            motivos.append(f"Falta la verificación {nombre}")
        elif estado.verificaciones[nombre] != ESTADO_VERDE:
            motivos.append(f"La verificación {nombre} no está en verde ({estado.verificaciones[nombre]})")
    if not estado.al_dia:
        motivos.append("La rama no está al día con main")
    if ETIQUETA_REVISION_APROBADA not in estado.etiquetas:
        motivos.append(f"Falta la revisión aprobada (etiqueta {ETIQUETA_REVISION_APROBADA})")
    if not estado.revision_posterior:
        if estado.cabeza_revisada is None:
            motivos.append("Falta el comentario de revisión independiente de la cabeza actual (línea Cabeza: <sha>)")
        else:
            motivos.append(f"La revisión es de otra cabeza: {estado.cabeza_revisada} y el PR está en {estado.sha}")
    if estado.principal_en_rojo:
        motivos.append("main está en rojo: primero se corrige o se revierte")
    return motivos


def _leer_json(gh: Callable[[Sequence[str]], str], args: Sequence[str]) -> Any:
    texto = gh(args)
    try:
        return json.loads(texto)
    except json.JSONDecodeError as error:
        raise ErrorGh(f"La respuesta de gh {' '.join(args[:2])} no es JSON: {error}") from error


def _estados_de(checks: Sequence[Mapping[str, str]]) -> dict[str, str]:
    """Una verificación repetida (por ejemplo, de una corrida anterior) cuenta con su peor estado: es verde si todas lo son."""
    estados: dict[str, str] = {}
    for check in checks:
        if estados.get(check["name"], ESTADO_VERDE) == ESTADO_VERDE:
            estados[check["name"]] = check["state"]
    return estados


def _cabeza_que_nombra(cuerpo: str) -> str | None:
    """El sha (en minúsculas) de la única línea `Cabeza: <sha>` de un comentario de revisión independiente.

    `None` si el comentario no empieza con `## Revisión independiente`, si no tiene esa línea o tiene más de una (no se sabría
    cuál vale), o si lo que sigue no es un sha: de 7 a 40 caracteres hexadecimales.
    """
    texto = cuerpo.lstrip("\ufeff \t\r\n")
    if not texto.startswith(ENCABEZADO_DE_REVISION):
        return None
    lineas = [linea.strip() for linea in texto.splitlines() if linea.strip().startswith(ETIQUETA_DE_CABEZA)]
    if len(lineas) != 1:
        return None
    sha = lineas[0].removeprefix(ETIQUETA_DE_CABEZA).strip().lower()
    if LARGO_MINIMO_DE_CABEZA <= len(sha) <= LARGO_DE_SHA and all(caracter in string.hexdigits for caracter in sha):
        return sha
    return None


def _cabezas_revisadas(vista: Mapping[str, Any]) -> list[str]:
    """La cabeza que nombra cada comentario de revisión independiente del PR, en el orden en que se comentó."""
    nombradas = (_cabeza_que_nombra(comentario["body"]) for comentario in vista["comments"])
    return [cabeza for cabeza in nombradas if cabeza is not None]


def leer_estado_pr(numero: int, gh: Callable[[Sequence[str]], str] = correr_gh) -> EstadoPr:
    """Lee de GitHub, con `gh`, todo lo que `motivos_para_no_unir` necesita.

    `al_dia` sale de la API de comparación (`behind_by == 0`), no de `mergeStateStatus`: sin reglas de rama (D4), GitHub no
    garantiza el estado `BEHIND`. `revision_posterior` es verdadero si algún comentario de revisión independiente nombra la
    cabeza actual del PR (`Cabeza: <sha>`, igual a `headRefOid` o un prefijo de 7 caracteres o más); un comentario siempre es
    posterior a la creación de su PR, y la hora de los commits no interviene (ver el módulo).
    """
    vista = _leer_json(gh, ["pr", "view", str(numero), "--json", "headRefOid,isDraft,labels,comments,commits"])
    checks = _leer_json(gh, ["pr", "checks", str(numero), "--json", "name,state"])
    avisos = _leer_json(gh, ["issue", "list", "--label", ETIQUETA_PRINCIPAL_EN_ROJO, "--state", "open", "--json", "number"])
    sha = vista["headRefOid"]
    comparacion = _leer_json(gh, ["api", f"repos/{{owner}}/{{repo}}/compare/main...{sha}"])
    cabezas = _cabezas_revisadas(vista)
    return EstadoPr(
        numero=numero,
        sha=sha,
        es_borrador=bool(vista["isDraft"]),
        verificaciones=_estados_de(checks),
        al_dia=comparacion.get("behind_by") == 0,
        etiquetas=frozenset(etiqueta["name"] for etiqueta in vista["labels"]),
        revision_posterior=any(sha.lower().startswith(cabeza) for cabeza in cabezas),
        principal_en_rojo=bool(avisos),
        cabeza_revisada=cabezas[-1] if cabezas else None,
    )


def main(argv: Sequence[str] | None = None, gh: Callable[[Sequence[str]], str] = correr_gh) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m infra.ci.unir", description="Une un PR a main con squash si cumple las condiciones."
    )
    parser.add_argument("pr", type=int, help="número del PR")
    numero = parser.parse_args(argv).pr
    try:
        estado = leer_estado_pr(numero, gh)
        motivos = motivos_para_no_unir(estado)
        if motivos:
            for motivo in motivos:
                print(motivo, file=sys.stderr)
            return 1
        gh(["pr", "merge", str(numero), "--squash", "--match-head-commit", estado.sha, "--delete-branch"])
    except ErrorGh as error:
        print(f"No se unió el PR #{numero}: {error}", file=sys.stderr)
        return 1
    print(f"PR #{numero} unido en {estado.sha}")
    return 0


if __name__ == "__main__":
    salida_en_utf8()
    raise SystemExit(main())
