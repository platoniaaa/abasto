"""Lectura de `infra/local/binarios.toml` (Tarea 0): dónde viven los binarios portátiles del equipo."""

import os
import re
import tomllib
from pathlib import Path
from typing import Any

from infra.rutas import RAIZ_REPO

RUTA_BINARIOS: Path = RAIZ_REPO / "infra" / "local" / "binarios.toml"


def leer_binarios() -> dict[str, Any]:
    with RUTA_BINARIOS.open("rb") as archivo:
        return tomllib.load(archivo)


def expandir_ruta(texto: str) -> Path:
    """Expande `%VARIABLE%` (con las variables del proceso) y `~`; una variable que no existe se deja como está."""
    sin_variables = re.sub(r"%(\w+)%", lambda m: os.environ.get(m.group(1), m.group(0)), texto)
    return Path(os.path.expanduser(sin_variables))


def destino_postgres_windows() -> Path:
    """Carpeta `bin` del PostgreSQL portátil de Windows (`[postgres.windows].destino`)."""
    return expandir_ruta(str(leer_binarios()["postgres"]["windows"]["destino"]))


def destino_gitleaks(sistema: str) -> Path:
    """Ruta del ejecutable de gitleaks: `[gitleaks.windows].destino` en Windows y `[gitleaks.linux].destino` en el resto."""
    tabla = "windows" if sistema == "win32" else "linux"
    return expandir_ruta(str(leer_binarios()["gitleaks"][tabla]["destino"]))
