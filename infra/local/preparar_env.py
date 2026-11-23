"""Crea el `.env` de un worktree: copia `.env.example`, le pone valores locales, claves propias y un puerto libre.

Uso: `uv run python -m infra.local.preparar_env`. No sobrescribe un `.env` que ya existe (06 RF-ARQ-011.CA3, 08 RF-MET-010.CA1).
También activa los ganchos de git de `.githooks` (`git config core.hooksPath .githooks`, Tarea 20).

`BD_ADMIN_URL` conecta como `postgres`, el superusuario del clúster local, y salta toda RLS. Existe solo para las
herramientas locales (`infra/local`), CI y la preparación de fixtures y de catálogo (crear roles y bases, leer `pg_authid`).
Nunca se usa para comprobar lo que ve una empresa ni la lee código de `apps/api/src` o `apps/web`; lo vigila
`calidad/test_bd_admin_fuera_de_la_app.py`.
"""

import os
import re
import secrets
import socket
import subprocess
import sys
import zlib
from collections.abc import Callable, Mapping
from datetime import date
from pathlib import Path

from infra.local.bd_local import ROLES_CON_SESION, leer_env, salida_en_utf8, url_con_puerto, url_de_rol
from infra.local.binarios import destino_gitleaks, destino_postgres_windows
from infra.rutas import RAIZ_REPO

RUTA_EJEMPLO: Path = RAIZ_REPO / ".env.example"

PUERTO_BASE = 20000  # por debajo de los puertos dinámicos de Windows (49152 a 65535)
PUERTOS_POR_WORKTREE = 1000
PRIMER_PUERTO_DINAMICO = 49152
BASE_LOCAL = "abasto"
PUERTO_DE_LA_API = "8000"
URL_WEB_LOCAL = "http://localhost:3000"
CARPETA_DE_GANCHOS = ".githooks"
PLAZO_GIT_SEGUNDOS = 60

# Variable de `.env` con la URL de cada rol de la base local. `BD_ADMIN_URL` es de preparación y catálogo, no de la aplicación.
URL_DE_ROL: dict[str, str] = {
    "BD_ADMIN_URL": "postgres",
    "BD_MIGRACIONES_URL": "abasto_migraciones",
    "BD_API_URL": "abasto_api",
    "BD_TRABAJADOR_URL": "abasto_worker",
    "BD_WEB_URL": "abasto_auth",
}
# Valores de `.env` que dependen del puerto: `levantar` los reescribe si tiene que cambiarlo.
VARIABLES_DE_PUERTO: tuple[str, ...] = ("BD_PUERTO", *URL_DE_ROL)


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


def _valores_locales(raiz: Path, existentes: Mapping[str, str]) -> dict[str, str]:
    """Los valores locales de `.env`. Lo que `existentes` ya trae (el puerto y las claves de los roles) se conserva."""
    puerto = int(existentes["BD_PUERTO"]) if existentes.get("BD_PUERTO") else puerto_de_worktree(raiz)
    claves = {
        f"BD_CLAVE_{rol.upper()}": existentes.get(f"BD_CLAVE_{rol.upper()}") or _clave()
        for rol in ("postgres", *ROLES_CON_SESION)
    }
    url = {
        variable: url_de_rol(rol, claves[f"BD_CLAVE_{rol.upper()}"], "127.0.0.1", puerto, BASE_LOCAL)
        for variable, rol in URL_DE_ROL.items()
    }
    en_windows = sys.platform == "win32"
    return {
        "ABASTO_AMBIENTE": "local",
        "ABASTO_VERSION": "local",
        "PORT": PUERTO_DE_LA_API,
        "BD_HOST": "127.0.0.1",
        "BD_PUERTO": str(puerto),
        "BD_NOMBRE": BASE_LOCAL,
        **claves,
        **url,
        "ABASTO_PG_BIN": destino_postgres_windows().as_posix() if en_windows else "",
        "ABASTO_GITLEAKS": destino_gitleaks(sys.platform).as_posix(),
        "PLAYWRIGHT_BROWSERS_PATH": (Path.home() / ".cache" / "ms-playwright").as_posix(),
        "TRABAJADOR_EN_PROCESO": "no",
        "ABASTO_BUZON_DIR": (raiz / ".buzon").as_posix(),
        "ABASTO_WEB_URL": URL_WEB_LOCAL,
        "CURSOR_CLAVE_HMAC": _clave(),
        "ABASTO_ENLACES_CLAVE": _clave(),
        "BETTER_AUTH_URL": URL_WEB_LOCAL,
        "BETTER_AUTH_SECRET": _clave(),
        "API_URL": f"http://127.0.0.1:{PUERTO_DE_LA_API}",
        # D17: Google queda apagado hasta que el fundador escriba su cliente OAuth (Tarea 18).
        "GOOGLE_CLIENT_ID": "",
        "GOOGLE_CLIENT_SECRET": "",
        "ABASTO_WEB_ORIGEN": "http://localhost:3000",
        "ABASTO_WEB_JWKS_URL": "http://localhost:3000/api/auth/jwks",
    }


def preparar_env(raiz: Path) -> bool:
    """Crea `raiz/.env` a partir de `.env.example`. Devuelve `False` (sin tocar nada) si ya existe."""
    destino = raiz / ".env"
    if destino.exists():
        return False
    valores = _valores_locales(raiz, {})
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


def completar_env(raiz: Path) -> list[str]:
    """Agrega a un `.env` ya creado las variables de `.env.example` que le faltan, con su valor local (decisión 14.19).

    No toca las que ya están; los valores nuevos se calculan con las claves y el puerto que el archivo ya trae. Devuelve los
    nombres agregados (vacío si no faltaba ninguna). Una variable sin valor local conocido se agrega vacía.
    """
    ruta = raiz / ".env"
    actuales = leer_env(ruta)
    faltan = [nombre for nombre in leer_env(RUTA_EJEMPLO) if nombre not in actuales]
    if not faltan:
        return []
    locales = _valores_locales(raiz, actuales)
    lineas = [f"{nombre}={_en_env(locales.get(nombre, ''))}" for nombre in faltan]
    texto = ruta.read_text(encoding="utf-8")
    separador = "" if texto.endswith("\n") or not texto else "\n"
    bloque = f"{separador}\n# Agregadas por completar_env ({date.today().isoformat()})\n" + "\n".join(lineas) + "\n"
    with ruta.open("a", encoding="utf-8", newline="\n") as archivo:
        archivo.write(bloque)
    return faltan


def reescribir_puerto(raiz: Path, puerto: int) -> None:
    """Cambia `BD_PUERTO` y el puerto de las cinco URL de `raiz/.env`; todo lo demás (claves, comentarios, orden) queda igual.

    Son valores derivados y solo locales: `levantar` los reescribe cuando el puerto elegido al crear el `.env` ya está ocupado.
    """
    ruta = raiz / ".env"
    actuales = leer_env(ruta)
    nuevos = {"BD_PUERTO": str(puerto)} | {v: url_con_puerto(actuales[v], puerto) for v in URL_DE_ROL if actuales.get(v)}
    lineas = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        nombre, igual, _ = linea.partition("=")
        clave = nombre.strip().removeprefix("export ").strip()
        if igual and not clave.startswith("#") and clave in nuevos:
            linea = f"{clave}={_en_env(nuevos[clave])}"
        lineas.append(linea)
    temporal = ruta.with_name(".env.nuevo")
    try:
        with temporal.open("w", encoding="utf-8", newline="\n") as archivo:
            archivo.write("\n".join(lineas) + "\n")
        os.replace(temporal, ruta)  # atómico: nadie lee un .env a medias
    finally:
        temporal.unlink(missing_ok=True)


def activar_ganchos(raiz: Path) -> bool:
    """Apunta `core.hooksPath` de git a `.githooks` (06 RF-PRU-009.CA1, RF-PRU-006.CA3). Es repetible.

    La configuración queda en el repositorio y vale para todos sus worktrees: cada uno usa los ganchos de su propia carpeta
    `.githooks`, así que un worktree que aún no los tiene (porque no ha puesto su rama al día con `main`) no corre ninguno.
    Devuelve `False` si git no está o `raiz` no es un repositorio.
    """
    try:
        resultado = subprocess.run(
            ["git", "-C", str(raiz), "config", "core.hooksPath", CARPETA_DE_GANCHOS],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=PLAZO_GIT_SEGUNDOS,
            check=False,
        )
    except OSError, subprocess.TimeoutExpired:
        return False
    return resultado.returncode == 0


def main() -> int:
    salida_en_utf8()
    if preparar_env(RAIZ_REPO):
        print(f".env creado en {RAIZ_REPO} con el puerto {leer_env(RAIZ_REPO / '.env')['BD_PUERTO']} para PostgreSQL.")
    else:
        print(f".env ya existe en {RAIZ_REPO}; no se cambió.")
    if activar_ganchos(RAIZ_REPO):
        print(f"Ganchos de git activados ({CARPETA_DE_GANCHOS}).")
    else:
        print(
            f"No se pudieron activar los ganchos de git. Corre: git config core.hooksPath {CARPETA_DE_GANCHOS}", file=sys.stderr
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
