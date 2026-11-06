"""Base desechable para las pruebas de Vitest con base (`npm run prueba:bd -w apps/web`, decisión 14.16 del plan B1).

Uso: `uv run python -m infra.local.base_para_vitest crear` (imprime una línea JSON con el nombre y `BD_WEB_URL`),
`borrar --base <nombre>`, `super-admin --base <nombre> --usuario <id>`, `administrador --base <nombre> --usuario <id>`
(empresa con esa persona como Administradora), `auditoria --base <nombre> --usuario <id> --accion <accion>` (filas de
`abasto.auditoria` sobre esa persona, en JSON) y `dar-de-baja --base <nombre> --usuario <id>` (la baja que hace la web con
`app.borrar_cuenta_usuario`). La salida estándar lleva solo ese JSON.
"""

import argparse
import contextlib
import json
import os
import secrets
import sys
import uuid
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


def hacer_administrador(nombre: str, auth_user_id: str, entorno: Mapping[str, str] | None = None) -> str:
    """Crea una empresa con la membresía activa `administrador` de la persona y devuelve el id de la empresa.

    Va con `BD_MIGRACIONES_URL`, como `marcar_super_admin`: la web no escribe en `abasto.*`.
    """
    if not nombre.startswith(f"{PREFIJO}_"):
        raise ValueError("Solo se crean empresas en bases abasto_vitest_*")
    url = url_con_base(_entorno(entorno)["BD_MIGRACIONES_URL"], nombre)
    empresa_id = str(uuid.uuid4())
    with psycopg.connect(url) as conexion, conexion.transaction():
        fila = conexion.execute("SELECT id FROM abasto.usuario WHERE auth_user_id = %s", (auth_user_id,)).fetchone()
        if fila is None:
            raise ValueError("La persona no tiene fila en abasto.usuario")
        conexion.execute(
            "SELECT app.fijar_contexto(%s::uuid, NULL::uuid, 'sistema', 'todas', NULL::uuid, false, 'sistema', %s)",
            (empresa_id, str(uuid.uuid4())),
        )
        conexion.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, 'Empresa de prueba SpA')", (empresa_id,))
        conexion.execute(
            "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol) VALUES (%s, %s, 'administrador')", (empresa_id, fila[0])
        )
    return empresa_id


def dar_de_baja(nombre: str, auth_user_id: str, entorno: Mapping[str, str] | None = None) -> None:
    """Da de baja a la persona con `app.borrar_cuenta_usuario`, el camino que la web usa para una cuenta con membresías.

    `abasto_auth` no puede borrar a quien todavía es Administrador de una empresa (no tiene `UPDATE` en `abasto.membresia`) y la
    auditoría impide borrar la empresa: así queda la cuenta borrada sin dejar la limpieza de la prueba a medias.
    """
    if not nombre.startswith(f"{PREFIJO}_"):
        raise ValueError("Solo se da de baja en bases abasto_vitest_*")
    url = url_con_base(_entorno(entorno)["BD_MIGRACIONES_URL"], nombre)
    with psycopg.connect(url) as conexion, conexion.transaction():
        fila = conexion.execute("SELECT id FROM abasto.usuario WHERE auth_user_id = %s", (auth_user_id,)).fetchone()
        if fila is None:
            raise ValueError("La persona no tiene fila en abasto.usuario")
        conexion.execute(
            "SELECT app.fijar_contexto(NULL::uuid, NULL::uuid, 'sistema', 'todas', NULL::uuid, true, 'sistema', %s)",
            (str(uuid.uuid4()),),
        )
        # La base exige un Administrador por empresa viva: la empresa de la prueba pasa a `eliminada` como en el ciclo real.
        for (empresa_id,) in conexion.execute(
            "SELECT empresa_id FROM abasto.membresia WHERE usuario_id = %s AND rol = 'administrador' AND estado = 'activa'",
            (fila[0],),
        ).fetchall():
            conexion.execute(
                "UPDATE abasto.empresa SET estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', "
                "eliminacion_programada_en = now() WHERE id = %s",
                (empresa_id,),
            )
            conexion.execute(
                "UPDATE abasto.empresa SET estado = 'eliminada', eliminacion_programada_en = NULL, "
                "eliminada_en = now() WHERE id = %s",
                (empresa_id,),
            )
        conexion.execute("SELECT app.borrar_cuenta_usuario(%s)", (fila[0],))


def leer_auditoria(
    nombre: str, auth_user_id: str, accion: str, entorno: Mapping[str, str] | None = None
) -> list[dict[str, object]]:
    """Las filas de `abasto.auditoria` de esa acción sobre esa persona: `empresa_id` (o `None`), `actor_tipo` y `detalle`."""
    if not nombre.startswith(f"{PREFIJO}_"):
        raise ValueError("Solo se lee la auditoría de bases abasto_vitest_*")
    url = url_con_base(_entorno(entorno)["BD_MIGRACIONES_URL"], nombre)
    with psycopg.connect(url, autocommit=True) as conexion:
        filas = conexion.execute(
            "SELECT a.empresa_id::text, a.actor_tipo, a.detalle FROM abasto.auditoria a "
            "JOIN abasto.usuario u ON u.id = a.entidad_id WHERE u.auth_user_id = %s AND a.accion = %s "
            "ORDER BY a.empresa_id NULLS FIRST, a.instante",
            (auth_user_id, accion),
        ).fetchall()
    return [{"empresa_id": f[0], "actor_tipo": f[1], "detalle": f[2]} for f in filas]


def main(argv: Sequence[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description="Base desechable de las pruebas de Vitest con base.")
    sub = analizador.add_subparsers(dest="orden", required=True)
    sub.add_parser("crear")
    borrar_p = sub.add_parser("borrar")
    borrar_p.add_argument("--base", required=True)
    admin_p = sub.add_parser("super-admin")
    admin_p.add_argument("--base", required=True)
    admin_p.add_argument("--usuario", required=True)
    for orden in ("administrador", "auditoria", "dar-de-baja"):
        otro = sub.add_parser(orden)
        otro.add_argument("--base", required=True)
        otro.add_argument("--usuario", required=True)
        if orden == "auditoria":
            otro.add_argument("--accion", required=True)
    argumentos = analizador.parse_args(argv)
    if argumentos.orden == "crear":
        with contextlib.redirect_stdout(sys.stderr):  # Alembic escribe en la salida estándar: aquí solo va el JSON
            datos = crear()
        print(json.dumps(datos))
    elif argumentos.orden == "borrar":
        borrar(argumentos.base)
    elif argumentos.orden == "administrador":
        print(json.dumps({"empresa_id": hacer_administrador(argumentos.base, argumentos.usuario)}))
    elif argumentos.orden == "dar-de-baja":
        dar_de_baja(argumentos.base, argumentos.usuario)
    elif argumentos.orden == "auditoria":
        print(json.dumps(leer_auditoria(argumentos.base, argumentos.usuario, argumentos.accion)))
    else:
        marcar_super_admin(argumentos.base, argumentos.usuario)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
