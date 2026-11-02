"""Antigüedad mínima de las dependencias nuevas (06 RF-ARQ-003.CA3, decisión 8 del plan).

Una dependencia se adopta con `dependencia_antiguedad_min_dias_corridos` (14) días o más de publicada, salvo un PR con la
etiqueta `parche-seguridad` que cite el aviso (GHSA, CVE o PYSEC).

Uso: `uv run python -m infra.ci.antiguedad --base <ref>`. Compara `uv.lock` y `package-lock.json` de la cabeza (los del disco)
con los de `<ref>` (`git show <ref>:uv.lock`), consulta la fecha de publicación de cada versión nueva en PyPI y en el registro
de npm, y sale con 1 si alguna incumple. Las etiquetas del PR llegan separadas por comas en `ETIQUETAS_PR` y su cuerpo en
`CUERPO_PR`; sin ellas, el PR no tiene etiquetas.
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from urllib.parse import quote

import httpx

from abasto_api.semilla import valores_configuracion_semilla
from infra.rutas import RAIZ_REPO

Ecosistema = Literal["pypi", "npm"]

ETIQUETA_PARCHE = "parche-seguridad"
_AVISO_CITADO = re.compile(r"\b(?:GHSA(?:-[0-9a-z]{4}){3}|CVE-\d{4}-\d{4,}|PYSEC-\d{4}-\d+)\b", re.IGNORECASE)
_PETICIONES_A_LA_VEZ = 8


@dataclass(frozen=True)
class Paquete:
    ecosistema: Ecosistema
    nombre: str
    version: str


def _paquetes_uv(texto: str) -> set[Paquete]:
    """Los `[[package]]` de `uv.lock`, sin los del propio workspace (fuente editable o virtual)."""
    paquetes: set[Paquete] = set()
    for entrada in tomllib.loads(texto).get("package", []):
        fuente = entrada.get("source", {})
        if "editable" in fuente or "virtual" in fuente or "version" not in entrada:
            continue
        paquetes.add(Paquete("pypi", entrada["name"], entrada["version"]))
    return paquetes


def _paquetes_npm(texto: str) -> set[Paquete]:
    """Las entradas `node_modules/...` de `package-lock.json`, sin los enlaces del workspace."""
    paquetes: set[Paquete] = set()
    for ruta, entrada in json.loads(texto).get("packages", {}).items():
        if "node_modules/" not in ruta or entrada.get("link") or "version" not in entrada:
            continue
        paquetes.add(Paquete("npm", ruta.rsplit("node_modules/", 1)[1], entrada["version"]))
    return paquetes


def _leer(texto: str, ecosistema: Ecosistema) -> set[Paquete]:
    return _paquetes_uv(texto) if ecosistema == "pypi" else _paquetes_npm(texto)


def versiones_nuevas(base: str | None, cabeza: str, ecosistema: Ecosistema) -> list[Paquete]:
    """Los paquetes (nombre y versión) que están en `cabeza` y no en `base`; ambos son el contenido del archivo de bloqueo.

    Sin `base` (`None`), todo lo de `cabeza` es nuevo. El resultado va ordenado por nombre y versión.
    """
    anteriores = _leer(base, ecosistema) if base is not None else set()
    return sorted(_leer(cabeza, ecosistema) - anteriores, key=lambda p: (p.nombre, p.version))


async def fecha_publicacion(cliente: httpx.AsyncClient, paquete: Paquete) -> datetime:
    """Cuándo se publicó la versión: la primera subida en PyPI y `time[<versión>]` en el registro de npm."""
    if paquete.ecosistema == "pypi":
        respuesta = await cliente.get(f"https://pypi.org/pypi/{paquete.nombre}/{paquete.version}/json")
        respuesta.raise_for_status()
        subidas = [datetime.fromisoformat(a["upload_time_iso_8601"]) for a in respuesta.json()["urls"]]
        if not subidas:
            raise ValueError(f"PyPI no informa archivos de {paquete.nombre} {paquete.version}")
        return min(subidas)
    respuesta = await cliente.get(f"https://registry.npmjs.org/{quote(paquete.nombre, safe='@')}")
    respuesta.raise_for_status()
    return datetime.fromisoformat(respuesta.json()["time"][paquete.version])


def rechazadas(
    fechas: Mapping[Paquete, datetime], hoy: datetime, minimo_dias: int, etiquetas: set[str], cuerpo_pr: str
) -> list[str]:
    """Los motivos de rechazo; vacío si todas las versiones cumplen.

    Una versión con menos de `minimo_dias` días pasa solo si el PR tiene la etiqueta `parche-seguridad` y su cuerpo cita un
    aviso. Con la etiqueta pero sin cita, se rechaza con un único mensaje.
    """
    motivos: list[str] = []
    for paquete in sorted(fechas, key=lambda p: (p.nombre, p.version)):
        dias = (hoy - fechas[paquete]).days
        if dias >= minimo_dias:
            continue
        if ETIQUETA_PARCHE in etiquetas:
            motivo = f"La etiqueta {ETIQUETA_PARCHE} exige citar el aviso (GHSA, CVE o PYSEC)"
            if not _AVISO_CITADO.search(cuerpo_pr) and motivo not in motivos:
                motivos.append(motivo)
            continue
        motivos.append(f"{paquete.nombre} {paquete.version} tiene {dias} días de publicada (mínimo {minimo_dias})")
    return motivos


def _contenido_en(raiz: Path, referencia: str, archivo: str) -> str | None:
    resultado = subprocess.run(["git", "-C", str(raiz), "show", f"{referencia}:{archivo}"], capture_output=True, check=False)
    return resultado.stdout.decode("utf-8") if resultado.returncode == 0 else None


async def _fechas(paquetes: Sequence[Paquete]) -> dict[Paquete, datetime]:
    turno = asyncio.Semaphore(_PETICIONES_A_LA_VEZ)

    async def consultar(cliente: httpx.AsyncClient, paquete: Paquete) -> datetime:
        async with turno:
            return await fecha_publicacion(cliente, paquete)

    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as cliente:
        resultados = await asyncio.gather(*(consultar(cliente, p) for p in paquetes))
    return dict(zip(paquetes, resultados, strict=True))


def main(argv: Sequence[str] | None = None, *, raiz: Path = RAIZ_REPO, hoy: datetime | None = None) -> int:
    analizador = argparse.ArgumentParser(description="Rechaza dependencias nuevas con menos días de publicadas que el mínimo.")
    analizador.add_argument("--base", required=True, help="referencia de git con los archivos de bloqueo de antes del cambio")
    argumentos = analizador.parse_args(argv)

    nuevos: list[Paquete] = []
    bloqueos: list[tuple[str, Ecosistema]] = [("uv.lock", "pypi"), ("package-lock.json", "npm")]
    for archivo, ecosistema in bloqueos:
        ruta = raiz / archivo
        if ruta.is_file():
            cabeza = ruta.read_text(encoding="utf-8")
            nuevos += versiones_nuevas(_contenido_en(raiz, argumentos.base, archivo), cabeza, ecosistema)
    minimo = valores_configuracion_semilla()["dependencia_antiguedad_min_dias_corridos"]
    if not isinstance(minimo, int):
        raise TypeError("dependencia_antiguedad_min_dias_corridos debe ser un entero")
    etiquetas = {e.strip() for e in os.environ.get("ETIQUETAS_PR", "").split(",") if e.strip()}
    try:
        fechas = asyncio.run(_fechas(nuevos))
    except (httpx.HTTPError, ValueError, KeyError) as error:
        print(f"No se pudo consultar la fecha de publicación: {error!r}", file=sys.stderr)
        return 1
    motivos = rechazadas(fechas, hoy or datetime.now(UTC), minimo, etiquetas, os.environ.get("CUERPO_PR", ""))
    for motivo in motivos:
        print(motivo, file=sys.stderr)
    print(f"{len(nuevos)} versiones nuevas revisadas, {len(motivos)} rechazadas")
    return 1 if motivos else 0


if __name__ == "__main__":
    sys.exit(main())
