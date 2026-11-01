"""Crea el `.env` de un worktree: copia `.env.example`, le pone valores locales, claves propias y un puerto libre.

Uso: `uv run python -m infra.local.preparar_env`. No sobrescribe un `.env` que ya existe (06 RF-ARQ-011.CA3, 08 RF-MET-010.CA1).
"""

import re
import secrets
import socket
import sys
import zlib
from collections.abc import Callable
from pathlib import Path

from infra.local.bd_local import ROLES_CON_SESION, leer_env, salida_en_utf8, url_de_rol
from infra.local.binarios import destino_gitleaks, destino_postgres_windows
from infra.rutas import RAIZ_REPO

RUTA_EJEMPLO: Path = RAIZ_REPO / ".env.example"

PUERTO_BASE = 20000  # por debajo de los puertos dinámicos de Windows (49152 a 65535)
PUERTOS_POR_WORKTREE = 1000
PRIMER_PUERTO_DINAMICO = 49152
BASE_LOCAL = "abasto"
PUERTO_DE_LA_API = "8000"


def puerto_libre(puerto: int) -> bool:
    """Un puerto está libre si se puede enlazar en 127.0.0.1 (en Windows, `bind` falla si otro proceso ya lo tiene)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as conexion:
        try:
            conexion.bind(("127.0.0.1", puerto))
        except OSError:
            return False
    return True


def puerto_de_worktree(raiz: Path, libre: Callable[[int], bool] = puerto_libre) -> int:
    """Puerto de PostgreSQL de un worktree: parte de uno estable según su ruta y avanza mientras esté ocupado."""
    puerto = PUERTO_BASE + zlib.crc32(str(raiz.resolve()).lower().encode()) % PUERTOS_POR_WORKTREE
    while not libre(puerto):
        puerto += 1
        if puerto >= PRIMER_PUERTO_DINAMICO:
            raise RuntimeError(f"No hay un puerto libre entre {PUERTO_BASE} y {PRIMER_PUERTO_DINAMICO - 1}.")
    return puerto


def _clave() -> str:
    return secrets.token_urlsafe(32)


def _en_env(valor: str) -> str:
    """Un valor con espacios o `#` va entre comillas, como lo entienden `uv --env-file` y `leer_env`."""
    return f'"{valor}"' if re.search(r"[\s#]", valor) else valor


def preparar_env(raiz: Path) -> bool:
    """Crea `raiz/.env` a partir de `.env.example`. Devuelve `False` (sin tocar nada) si ya existe."""
    destino = raiz / ".env"
    if destino.exists():
        return False
    puerto = puerto_de_worktree(raiz)
    claves = {f"BD_CLAVE_{rol.upper()}": _clave() for rol in ("postgres", *ROLES_CON_SESION)}
    url = {
        rol: url_de_rol(rol, claves[f"BD_CLAVE_{rol.upper()}"], "127.0.0.1", puerto, BASE_LOCAL)
        for rol in ("postgres", *ROLES_CON_SESION)
    }
    en_windows = sys.platform == "win32"
    valores = {
        "ABASTO_AMBIENTE": "local",
        "ABASTO_VERSION": "local",
        "PORT": PUERTO_DE_LA_API,
        "BD_HOST": "127.0.0.1",
        "BD_PUERTO": str(puerto),
        "BD_NOMBRE": BASE_LOCAL,
        **claves,
        "BD_ADMIN_URL": url["postgres"],
        "BD_MIGRACIONES_URL": url["abasto_migraciones"],
        "BD_API_URL": url["abasto_api"],
        "BD_TRABAJADOR_URL": url["abasto_worker"],
        "ABASTO_PG_BIN": destino_postgres_windows().as_posix() if en_windows else "",
        "ABASTO_GITLEAKS": destino_gitleaks(sys.platform).as_posix(),
        "PLAYWRIGHT_BROWSERS_PATH": (Path.home() / ".cache" / "ms-playwright").as_posix(),
        "TRABAJADOR_EN_PROCESO": "no",
        "CURSOR_CLAVE_HMAC": _clave(),
    }
    desconocidas = set(valores) - set(leer_env(RUTA_EJEMPLO))
    if desconocidas:
        raise RuntimeError(f".env.example no declara: {', '.join(sorted(desconocidas))}")
    lineas = []
    for linea in RUTA_EJEMPLO.read_text(encoding="utf-8").splitlines():
        nombre, igual, _ = linea.partition("=")
        if igual and not nombre.startswith("#") and nombre.strip() in valores:
            linea = f"{nombre.strip()}={_en_env(valores[nombre.strip()])}"
        lineas.append(linea)
    try:
        # "x": si otro proceso lo creó entre la comprobación y aquí, no se pisa.
        with destino.open("x", encoding="utf-8", newline="\n") as archivo:
            archivo.write("\n".join(lineas) + "\n")
    except FileExistsError:
        return False
    return True


def main() -> int:
    salida_en_utf8()
    if preparar_env(RAIZ_REPO):
        print(f".env creado en {RAIZ_REPO} con el puerto {leer_env(RAIZ_REPO / '.env')['BD_PUERTO']} para PostgreSQL.")
    else:
        print(f".env ya existe en {RAIZ_REPO}; no se cambió.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
