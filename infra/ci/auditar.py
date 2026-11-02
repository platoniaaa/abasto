"""Clasifica los reportes de `npm audit` y `pip-audit` (06 RF-PRU-009.CA2 y CA3, decisión 15 del plan).

- npm: una vulnerabilidad `high` o `critical` con corrección disponible bloquea; sin corrección deja un aviso. Las `moderate` y
  `low` no bloquean ni avisan.
- pip-audit no informa la gravedad: toda vulnerabilidad con versión corregida bloquea, y una sin corrección deja un aviso.

Uso: `uv run python -m infra.ci.auditar --npm <json> --pip <json> --avisos <salida.md>`. Sale con 1 si algo bloquea y con 2 si un
reporte falta, está vacío o no es de una auditoría completa (nunca cuenta como limpio). Los avisos
se escriben en `<salida.md>` (solo si hay), para que el flujo abra un aviso con la etiqueta `aviso-seguridad`.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

GRAVEDADES_QUE_BLOQUEAN = frozenset({"high", "critical"})


class ReporteInvalidoError(Exception):
    """El reporte no es de una auditoría que terminó: no se puede decir que no hay vulnerabilidades."""


@dataclass(frozen=True)
class Clasificacion:
    bloquean: list[str]
    avisos: list[str]


def clasificar_npm(reporte: dict[str, Any]) -> Clasificacion:
    if "error" in reporte:
        raise ReporteInvalidoError(f"npm audit falló: {reporte['error']}")
    vulnerabilidades = reporte.get("vulnerabilities")
    if not isinstance(vulnerabilidades, dict):
        raise ReporteInvalidoError("el reporte de npm audit no trae `vulnerabilities`")
    bloquean: list[str] = []
    avisos: list[str] = []
    for nombre, datos in vulnerabilidades.items():
        gravedad = datos.get("severity")
        if gravedad not in GRAVEDADES_QUE_BLOQUEAN:
            continue
        if datos.get("fixAvailable"):
            bloquean.append(f"{nombre} ({gravedad})")
        else:
            avisos.append(f"{nombre} ({gravedad}): sin corrección disponible")
    return Clasificacion(bloquean, avisos)


def clasificar_pip(reporte: dict[str, Any]) -> Clasificacion:
    dependencias = reporte.get("dependencies")
    if not isinstance(dependencias, list):
        raise ReporteInvalidoError("el reporte de pip-audit no trae `dependencies`")
    bloquean: list[str] = []
    avisos: list[str] = []
    for paquete in dependencias:
        for vulnerabilidad in paquete.get("vulns", []):
            origen = f"{paquete['name']} {paquete['version']} ({vulnerabilidad['id']})"
            correcciones = vulnerabilidad.get("fix_versions", [])
            if correcciones:
                bloquean.append(f"{origen}: corregido en {', '.join(correcciones)}")
            else:
                avisos.append(f"{origen}: sin corrección disponible")
    return Clasificacion(bloquean, avisos)


def _leer(ruta: str) -> dict[str, Any]:
    try:
        texto = Path(ruta).read_text(encoding="utf-8").strip()
    except OSError as error:
        raise ReporteInvalidoError(f"no se pudo leer {ruta}: {error}") from error
    if not texto:
        raise ReporteInvalidoError(f"{ruta} está vacío: la herramienta de auditoría no dejó reporte")
    try:
        resultado = json.loads(texto)
    except json.JSONDecodeError as error:
        raise ReporteInvalidoError(f"{ruta} no es JSON: {error}") from error
    if not isinstance(resultado, dict):
        raise ReporteInvalidoError(f"{ruta} no es un objeto JSON")
    return resultado


def main(argv: Sequence[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description="Decide qué vulnerabilidades bloquean y cuáles solo dejan un aviso.")
    analizador.add_argument("--npm", required=True, help="salida JSON de `npm audit --omit=dev --json`")
    analizador.add_argument("--pip", required=True, help="salida JSON de `pip-audit --format json`")
    analizador.add_argument("--avisos", required=True, help="archivo Markdown donde se escriben los avisos (solo si hay)")
    argumentos = analizador.parse_args(argv)

    try:
        npm = clasificar_npm(_leer(argumentos.npm))
        pip = clasificar_pip(_leer(argumentos.pip))
    except ReporteInvalidoError as error:
        print(f"ERROR de auditoría, no se puede dar por limpia: {error}", file=sys.stderr)
        return 2
    bloquean = [f"npm: {linea}" for linea in npm.bloquean] + [f"pip: {linea}" for linea in pip.bloquean]
    avisos = [f"npm: {linea}" for linea in npm.avisos] + [f"pip: {linea}" for linea in pip.avisos]

    for linea in bloquean:
        print(f"BLOQUEA {linea}", file=sys.stderr)
    if avisos:
        Path(argumentos.avisos).write_text(
            "Vulnerabilidades sin corrección disponible:\n\n" + "\n".join(f"- {linea}" for linea in avisos) + "\n",
            encoding="utf-8",
        )
    print(f"{len(bloquean)} bloquean, {len(avisos)} avisos")
    return 1 if bloquean else 0


if __name__ == "__main__":
    sys.exit(main())
