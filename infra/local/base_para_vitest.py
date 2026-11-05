"""Base desechable para las pruebas de Vitest con base (`npm run prueba:bd -w apps/web`, decisión 14.16 del plan B1).

Uso: `uv run python -m infra.local.base_para_vitest crear` (imprime una línea JSON con el nombre y `BD_WEB_URL`),
`borrar --base <nombre>` y `super-admin --base <nombre> --usuario <id>`. La salida estándar lleva solo ese JSON.
"""

import argparse
import contextlib
import json
import os
import secrets
import sys
from collections.abc import Mapping, Sequence

import psycopg

from infra.local.bd_local import aplicar_migraciones, borrar_base, crear_base, url_con_base
from infra.pruebas_comunes import cargar_env

PREFIJO = "abasto_vitest"


def _entorno(entorno: Mapping[str, str] | None) -> Mapping[str, str]:
    if entorno is None:
        cargar_env()
        return os.environ
    return entorno


def crear(entorno: Mapping[str, str] | None = None) -> dict[str, str]:
    """Crea `abasto_vitest_<hex8>`, la migra a la cabeza y devuelve su nombre y la URL de `abasto_auth` hacia ella."""
    env = _entorno(entorno)
    nombre = f"{PREFIJO}_{secrets.token_hex(4)}"
    crear_base(env["BD_ADMIN_URL"], nombre)
    try:
        aplicar_migraciones(url_con_base(env["BD_MIGRACIONES_URL"], nombre))
    except Exception:
        borrar_base(env["BD_ADMIN_URL"], nombre)
        raise
    return {"nombre": nombre, "BD_WEB_URL": url_con_base(env["BD_WEB_URL"], nombre)}


def borrar(nombre: str, entorno: Mapping[str, str] | None = None) -> None:
    """Borra una base `abasto_vitest_*`; con otro nombre lanza `ValueError` sin tocar nada."""
    if not nombre.startswith(f"{PREFIJO}_"):
        raise ValueError("Solo se borran bases abasto_vitest_*")
    borrar_base(_entorno(entorno)["BD_ADMIN_URL"], nombre)


def marcar_super_admin(nombre: str, auth_user_id: str, entorno: Mapping[str, str] | None = None) -> None:
    """`UPDATE better_auth."user" SET role = 'admin'` con `BD_MIGRACIONES_URL`: la decisión 5.2 solo deja pasar esa conexión."""
    if not nombre.startswith(f"{PREFIJO}_"):
        raise ValueError("Solo se marcan super-admin en bases abasto_vitest_*")
    url = url_con_base(_entorno(entorno)["BD_MIGRACIONES_URL"], nombre)
    with psycopg.connect(url, autocommit=True) as conexion:
        conexion.execute("UPDATE better_auth.\"user\" SET role = 'admin' WHERE id = %s", (auth_user_id,))


def main(argv: Sequence[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description="Base desechable de las pruebas de Vitest con base.")
    sub = analizador.add_subparsers(dest="orden", required=True)
    sub.add_parser("crear")
    borrar_p = sub.add_parser("borrar")
    borrar_p.add_argument("--base", required=True)
    admin_p = sub.add_parser("super-admin")
    admin_p.add_argument("--base", required=True)
    admin_p.add_argument("--usuario", required=True)
    argumentos = analizador.parse_args(argv)
    if argumentos.orden == "crear":
        with contextlib.redirect_stdout(sys.stderr):  # Alembic escribe en la salida estándar: aquí solo va el JSON
            datos = crear()
        print(json.dumps(datos))
    elif argumentos.orden == "borrar":
        borrar(argumentos.base)
    else:
        marcar_super_admin(argumentos.base, argumentos.usuario)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
