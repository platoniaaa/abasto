"""Genera el DDL de Better Auth con su CLI contra una base vacía y desechable (07 RF-BD-026.CA1 y RF-BD-027.CA8, T1-d de B1).

Uso: `uv run python -m infra.local.ddl_better_auth` imprime el DDL; con `--escribir` lo guarda en
`apps/api/migraciones/datos/better_auth_<versión>_esquema.sql`, con la versión de `better-auth` de `package-lock.json`.

La CLI (`generate`, adaptador de `pg`) compara contra la base a la que apunta `BD_GENERAR_URL`. Por eso se crea `abasto_ba_<hex8>`
en el clúster local, se corre la CLI y se borra la base siempre. La CLI no se conecta a la base de Abasto ni necesita un rol de
Abasto. Al hijo solo le llega `BD_GENERAR_URL` de las variables `BD_*`.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path

from abasto_api.ubicaciones import RUTA_DATOS_MIGRACIONES
from infra.ci.fijacion import version_en_package_lock
from infra.local.bd_local import PLAZO_PSQL_SEGUNDOS, borrar_base, crear_base, leer_env, salida_en_utf8, url_con_base
from infra.rutas import RAIZ_REPO

CARPETA_WEB = RAIZ_REPO / "apps" / "web"
CONFIGURACION_DE_LA_CLI = "src/lib/auth/esquema.ts"


class ErrorDdlBetterAuth(RuntimeError):  # noqa: N818 -- los errores del proyecto llevan el prefijo `Error`, como `ErrorBdLocal`
    """La CLI de Better Auth no generó el DDL."""


def normalizar_ddl(texto: str) -> str:
    """Saltos `\\n`, sin espacios al final de línea y exactamente un `\\n` final."""
    lineas = [linea.rstrip() for linea in texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return "\n".join(lineas).rstrip("\n") + "\n"


def version_de_better_auth(raiz: Path = RAIZ_REPO) -> str:
    """La versión de `better-auth` que fija `package-lock.json`."""
    try:
        return version_en_package_lock(raiz / "package-lock.json", "better-auth")
    except LookupError as error:
        raise ErrorDdlBetterAuth("better-auth no está en package-lock.json") from error


def _entorno_del_hijo(entorno: Mapping[str, str], url_generar: str) -> dict[str, str]:
    hijo = {clave: valor for clave, valor in entorno.items() if not clave.startswith("BD_")}
    hijo["BD_GENERAR_URL"] = url_generar
    return hijo


def generar_ddl(url_admin: str, entorno: Mapping[str, str] | None = None) -> str:
    """Crea una base vacía, corre `@better-auth/cli generate` contra ella y devuelve el DDL normalizado. Siempre borra la base."""
    npx = shutil.which("npx")
    if npx is None:
        raise ErrorDdlBetterAuth("npx no está en el PATH")
    base = f"abasto_ba_{uuid.uuid4().hex[:8]}"
    crear_base(url_admin, base)
    try:
        with tempfile.TemporaryDirectory(prefix="abasto-ba-") as carpeta:
            salida = Path(carpeta) / "ddl.sql"
            resultado = subprocess.run(
                [
                    npx,
                    "--no-install",
                    "@better-auth/cli",
                    "generate",
                    "--config",
                    CONFIGURACION_DE_LA_CLI,
                    "--output",
                    str(salida),
                    "--yes",
                ],
                cwd=CARPETA_WEB,
                env=_entorno_del_hijo(os.environ if entorno is None else entorno, url_con_base(url_admin, base)),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=PLAZO_PSQL_SEGUNDOS,
                check=False,
            )
            if resultado.returncode != 0 or not salida.is_file():
                cola = "\n".join((resultado.stdout + resultado.stderr).splitlines()[-20:])
                raise ErrorDdlBetterAuth(f"la CLI de Better Auth terminó con {resultado.returncode} y no dejó el DDL:\n{cola}")
            return normalizar_ddl(salida.read_text(encoding="utf-8"))
    finally:
        borrar_base(url_admin, base)


def _url_admin(entorno: Mapping[str, str]) -> str:
    url = entorno.get("BD_ADMIN_URL")
    if not url:
        env = RAIZ_REPO / ".env"
        if env.is_file():
            url = leer_env(env).get("BD_ADMIN_URL")
    if not url:
        raise ErrorDdlBetterAuth("falta BD_ADMIN_URL: levanta la base con `uv run python -m infra.local.levantar`")
    return url


def main(argv: Sequence[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(prog="infra.local.ddl_better_auth", description=__doc__)
    analizador.add_argument("--escribir", action="store_true", help="guarda el DDL en apps/api/migraciones/datos")
    args = analizador.parse_args(argv)
    salida_en_utf8()
    try:
        ddl = generar_ddl(_url_admin(os.environ))
        if not args.escribir:
            sys.stdout.write(ddl)
            return 0
        destino = RUTA_DATOS_MIGRACIONES / f"better_auth_{version_de_better_auth()}_esquema.sql"
        destino.write_bytes(ddl.encode("utf-8"))
        print(f"escrito {destino.relative_to(RAIZ_REPO).as_posix()} ({len(re.findall('create table', ddl, flags=re.I))} tablas)")
        return 0
    except ErrorDdlBetterAuth as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
