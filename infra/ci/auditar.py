"""Clasifica los reportes de `npm audit` y `pip-audit` (06 RF-PRU-009.CA2 y CA3, decisión 15 del plan).

- npm: una vulnerabilidad `high` o `critical` con corrección disponible bloquea; sin corrección deja un aviso. Las `moderate` y
  `low` no bloquean ni avisan.
- pip-audit no informa la gravedad: toda vulnerabilidad con versión corregida bloquea, y una sin corrección deja un aviso.

Uso: `uv run python -m infra.ci.auditar --npm <json> --pip <json> --avisos <salida.md>`. Sale con 1 si algo bloquea. Los avisos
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


@dataclass(frozen=True)
class Clasificacion:
    bloquean: list[str]
    avisos: list[str]


def clasificar_npm(reporte: dict[str, Any]) -> Clasificacion:
    bloquean: list[str] = []
    avisos: list[str] = []
    for nombre, datos in reporte.get("vulnerabilities", {}).items():
        gravedad = datos.get("severity")
        if gravedad not in GRAVEDADES_QUE_BLOQUEAN:
            continue
        if datos.get("fixAvailable"):
            bloquean.append(f"{nombre} ({gravedad})")
        else:
            avisos.append(f"{nombre} ({gravedad}): sin corrección disponible")
    return Clasificacion(bloquean, avisos)


def clasificar_pip(reporte: dict[str, Any]) -> Clasificacion:
    bloquean: list[str] = []
    avisos: list[str] = []
    for paquete in reporte.get("dependencies", []):
        for vulnerabilidad in paquete.get("vulns", []):
            origen = f"{paquete['name']} {paquete['version']} ({vulnerabilidad['id']})"
            correcciones = vulnerabilidad.get("fix_versions", [])
            if correcciones:
                bloquean.append(f"{origen}: corregido en {', '.join(correcciones)}")
            else:
                avisos.append(f"{origen}: sin corrección disponible")
    return Clasificacion(bloquean, avisos)


def _leer(ruta: str) -> dict[str, Any]:
    texto = Path(ruta).read_text(encoding="utf-8").strip()
    resultado: dict[str, Any] = json.loads(texto) if texto else {}
    return resultado


def main(argv: Sequence[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description="Decide qué vulnerabilidades bloquean y cuáles solo dejan un aviso.")
    analizador.add_argument("--npm", required=True, help="salida JSON de `npm audit --omit=dev --json`")
    analizador.add_argument("--pip", required=True, help="salida JSON de `pip-audit --format json`")
    analizador.add_argument("--avisos", required=True, help="archivo Markdown donde se escriben los avisos (solo si hay)")
    argumentos = analizador.parse_args(argv)

    npm = clasificar_npm(_leer(argumentos.npm))
    pip = clasificar_pip(_leer(argumentos.pip))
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
