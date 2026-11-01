"""Único camino de unión a `main` (06 RF-PRU-006.CA2, 08 RF-MET-004.CA1 y RF-MET-005; D4).

Uso: `uv run python -m infra.ci.unir <pr>`. Sin reglas de rama en GitHub Free (D4), nada impide unir desde la web: este script
es el único camino que el equipo usa, y solo une un PR con las 9 verificaciones en verde, la rama al día con `main`, la etiqueta
`revision-aprobada` y un comentario `## Revisión independiente` posterior al último commit, mientras `main` no esté en rojo.
"""

import argparse
import json
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from infra.ci.verificaciones import VERIFICACIONES
from infra.local.bd_local import salida_en_utf8

ETIQUETA_REVISION_APROBADA = "revision-aprobada"
ETIQUETA_PRINCIPAL_EN_ROJO = "main-en-rojo"
ENCABEZADO_DE_REVISION = "## Revisión independiente"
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
    revision_posterior: bool
    principal_en_rojo: bool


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
        motivos.append("Falta el comentario de revisión independiente posterior al último commit")
    if estado.principal_en_rojo:
        motivos.append("main está en rojo: primero se corrige o se revierte")
    return motivos


def _leer_json(gh: Callable[[Sequence[str]], str], args: Sequence[str]) -> Any:
    texto = gh(args)
    try:
        return json.loads(texto)
    except json.JSONDecodeError as error:
        raise ErrorGh(f"La respuesta de gh {' '.join(args[:2])} no es JSON: {error}") from error


def _instante(texto: str) -> datetime:
    return datetime.fromisoformat(texto)


def _estados_de(checks: Sequence[Mapping[str, str]]) -> dict[str, str]:
    """Una verificación repetida (por ejemplo, de una corrida anterior) cuenta con su peor estado: es verde si todas lo son."""
    estados: dict[str, str] = {}
    for check in checks:
        if estados.get(check["name"], ESTADO_VERDE) == ESTADO_VERDE:
            estados[check["name"]] = check["state"]
    return estados


def _hay_revision_posterior(vista: Mapping[str, Any]) -> bool:
    """Hay un comentario que empieza con `## Revisión independiente` creado después del commit más reciente del PR."""
    if not vista["commits"]:
        return False
    ultimo_commit = max(_instante(commit["committedDate"]) for commit in vista["commits"])
    return any(
        comentario["body"].lstrip("﻿ \t\r\n").startswith(ENCABEZADO_DE_REVISION)
        and _instante(comentario["createdAt"]) > ultimo_commit
        for comentario in vista["comments"]
    )


def leer_estado_pr(numero: int, gh: Callable[[Sequence[str]], str] = correr_gh) -> EstadoPr:
    """Lee de GitHub, con `gh`, todo lo que `motivos_para_no_unir` necesita.

    `al_dia` sale de la API de comparación (`behind_by == 0`), no de `mergeStateStatus`: sin reglas de rama (D4), GitHub no
    garantiza el estado `BEHIND`.
    """
    vista = _leer_json(gh, ["pr", "view", str(numero), "--json", "headRefOid,isDraft,labels,comments,commits"])
    checks = _leer_json(gh, ["pr", "checks", str(numero), "--json", "name,state"])
    avisos = _leer_json(gh, ["issue", "list", "--label", ETIQUETA_PRINCIPAL_EN_ROJO, "--state", "open", "--json", "number"])
    sha = vista["headRefOid"]
    comparacion = _leer_json(gh, ["api", f"repos/{{owner}}/{{repo}}/compare/main...{sha}"])
    return EstadoPr(
        numero=numero,
        sha=sha,
        es_borrador=bool(vista["isDraft"]),
        verificaciones=_estados_de(checks),
        al_dia=comparacion.get("behind_by") == 0,
        etiquetas=frozenset(etiqueta["name"] for etiqueta in vista["labels"]),
        revision_posterior=_hay_revision_posterior(vista),
        principal_en_rojo=bool(avisos),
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
