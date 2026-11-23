"""Compatibilidad del esquema nuevo con el código de la versión anterior (06 RF-PRU-008.CA3, RF-ARQ-012.CA3; desviación D6).

Uso: `uv run python -m infra.ci.compatibilidad_anterior --base <ref>`. Crea una base `abasto_compat_<hex8>` y le aplica las
migraciones de esta rama; después saca la referencia anterior en un worktree temporal y corre allí las pruebas de la API de esa
referencia (`apps/api/pruebas`, sin `aislamiento` ni `migraciones`, y sin las marcadas `objetos_rotos` ni `cabeza_propia`)
contra la base nueva, que la `conftest.py` de la referencia recibe en `BD_OBJETIVO_URL`.

La referencia es la etiqueta `v<año>.<mes>.<n>` más nueva; mientras no haya ninguna (no hay producción hasta B10), es `--base`
(D6: `origin/main`). Necesita el clúster local en marcha (`uv run python -m infra.local.levantar`) y `BD_ADMIN_URL` del `.env`.
La carga de datos sintéticos previa a la migración llega con la Tarea 17.
"""

import argparse
import importlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING

from abasto_api.ubicaciones import RUTA_MIGRACIONES
from infra.local.bd_local import borrar_base, crear_base, salida_en_utf8
from infra.pruebas_comunes import cargar_env
from infra.rutas import RAIZ_REPO

if TYPE_CHECKING:
    from utiles_bd import UrlsBase

ETIQUETA_DE_VERSION = re.compile(r"v(\d{4})\.(\d{2})\.(\d+)")
CONFTEST_DE_LA_API = "apps/api/pruebas/conftest.py"
VARIABLE_OBJETIVO = "BD_OBJETIVO_URL"
EXPRESION_DE_MARCAS = "not objetos_rotos and not cabeza_propia"
PLAZO_GIT_SEGUNDOS = 120


def referencia_anterior(etiquetas: Sequence[str], base: str) -> str:
    """La etiqueta más nueva que calza con `v<año>.<mes>.<n>` (D6), o `base` si no hay ninguna."""
    versiones = [
        (tuple(int(parte) for parte in m.groups()), etiqueta)
        for etiqueta in etiquetas
        if (m := ETIQUETA_DE_VERSION.fullmatch(etiqueta))
    ]
    return max(versiones)[1] if versiones else base


def _utiles_bd() -> ModuleType:
    """Importa `utiles_bd`, que vive con las pruebas de la API y no está en el `sys.path` de un `python -m`."""
    carpeta = str(RAIZ_REPO / "apps" / "api" / "pruebas")
    if carpeta not in sys.path:
        sys.path.append(carpeta)
    return importlib.import_module("utiles_bd")


def preparar_base_objetivo(url_admin: str, ubicacion: Path = RUTA_MIGRACIONES) -> UrlsBase:
    """Crea `abasto_compat_<hex8>` y la migra a la cabeza de `ubicacion` (las migraciones de la rama).

    Si la migración falla, borra la base y relanza el error. Quien la recibe la borra al terminar.
    """
    utiles = _utiles_bd()
    nombre = f"abasto_compat_{uuid.uuid4().hex[:8]}"
    crear_base(url_admin, nombre)
    try:
        urls: UrlsBase = utiles.urls_base(nombre)
        utiles.aplicar_migraciones_desde(ubicacion, urls.migraciones)
    except BaseException:
        borrar_base(url_admin, nombre)
        raise
    return urls


def pruebas_cabeza_propia_de_la_rama(raiz: Path = RAIZ_REPO) -> list[str]:
    """Los id de nodo de `apps/api/pruebas` que la rama marca `cabeza_propia` (pytest --collect-only, sin base de datos).

    La referencia puede ser anterior a esas marcas: una prueba atada a la cabeza o a los archivos de su propia versión no dice
    nada de la compatibilidad del esquema nuevo con el código viejo.
    """
    resultado = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "-p",
            "no:cacheprovider",
            "-m",
            "cabeza_propia",
            "apps/api/pruebas",
            "--ignore=apps/api/pruebas/aislamiento",
            "--ignore=apps/api/pruebas/migraciones",
        ],
        cwd=raiz,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if resultado.returncode not in (0, 5):  # 5: ninguna prueba seleccionada
        raise RuntimeError(f"No pude recolectar las pruebas cabeza_propia de la rama: {resultado.stdout}{resultado.stderr}")
    return [linea.strip() for linea in resultado.stdout.splitlines() if "::" in linea and not linea.startswith(" ")]


def deselecciones_en_la_referencia(nodos: Sequence[str], worktree: Path) -> list[str]:
    """`--deselect <nodo>` por cada nodo `cabeza_propia` de la rama cuyo archivo también existe en la referencia."""
    argumentos: list[str] = []
    for nodo in nodos:
        if (worktree / nodo.split("::", 1)[0]).is_file():
            argumentos += ["--deselect", nodo]
    return argumentos


def comando_de_compatibilidad(worktree: Path, urls: UrlsBase, excluidas: Sequence[str] = ()) -> tuple[list[str], dict[str, str]]:
    """El comando (y su entorno completo) que corre en `worktree` las pruebas de la API de la referencia contra `urls`.

    `excluidas` son los nodos que la rama marca `cabeza_propia` (`pruebas_cabeza_propia_de_la_rama`); solo se deseleccionan los
    que existen en ambas.

    El entorno lleva `BD_OBJETIVO_URL` y fija el entorno virtual de uv dentro del worktree: así `uv run` no toca el de la rama.
    """
    argumentos = [
        "uv",
        "run",
        "pytest",
        "apps/api/pruebas",
        "--ignore=apps/api/pruebas/aislamiento",
        "--ignore=apps/api/pruebas/migraciones",
        "-m",
        EXPRESION_DE_MARCAS,
        *deselecciones_en_la_referencia(excluidas, worktree),
    ]
    entorno = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    entorno[VARIABLE_OBJETIVO] = urls.migraciones
    entorno["UV_PROJECT_ENVIRONMENT"] = str(worktree / ".venv")
    return argumentos, entorno


def _git(*argumentos: str, cwd: Path = RAIZ_REPO) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *argumentos],
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=PLAZO_GIT_SEGUNDOS,
        check=False,
    )


def _conftest_admite_objetivo(referencia: str) -> bool:
    resultado = _git("show", f"{referencia}:{CONFTEST_DE_LA_API}")
    return resultado.returncode == 0 and VARIABLE_OBJETIVO in resultado.stdout


def main(argv: Sequence[str] | None = None) -> int:
    salida_en_utf8()
    analizador = argparse.ArgumentParser(
        description="Corre las pruebas de la API de la versión anterior contra el esquema nuevo."
    )
    analizador.add_argument("--base", default="origin/main", help="referencia si aún no hay etiquetas v<año>.<mes>.<n> (D6)")
    base = analizador.parse_args(argv).base

    cargar_env()
    url_admin = os.environ.get("BD_ADMIN_URL")
    if not url_admin:
        print("Falta BD_ADMIN_URL: corre `uv run python -m infra.local.preparar_env` y levanta la base local.", file=sys.stderr)
        return 1
    etiquetas = _git("tag", "--list").stdout.split()
    referencia = referencia_anterior(etiquetas, base)
    if not _conftest_admite_objetivo(referencia):
        print(f"La referencia {referencia} no admite {VARIABLE_OBJETIVO}", file=sys.stderr)
        return 1

    temporal = Path(tempfile.mkdtemp(prefix="abasto_compat_"))
    worktree = temporal / "referencia"
    creado = _git("worktree", "add", "--detach", str(worktree), referencia)
    if creado.returncode != 0:
        shutil.rmtree(temporal, ignore_errors=True)
        print(f"No pude sacar {referencia} a una carpeta temporal: {creado.stderr.strip()}", file=sys.stderr)
        return 1
    urls = None
    try:
        urls = preparar_base_objetivo(url_admin)
        argumentos, entorno = comando_de_compatibilidad(worktree, urls, pruebas_cabeza_propia_de_la_rama())
        codigo = subprocess.run(argumentos, cwd=worktree, env=entorno, stdin=subprocess.DEVNULL, check=False).returncode
    finally:
        if urls is not None:
            borrar_base(url_admin, urls.nombre)
        _git("worktree", "remove", "--force", str(worktree))
        shutil.rmtree(temporal, ignore_errors=True)
    if codigo != 0:
        print(f"Compatibilidad con {referencia}: las pruebas fallaron contra el esquema nuevo (código {codigo})", file=sys.stderr)
        return codigo
    print(f"Compatibilidad con {referencia}: pruebas en verde contra el esquema nuevo")
    return 0


if __name__ == "__main__":
    sys.exit(main())
