"""Las migraciones de producción como correrían en Supabase alojado: todo sin superusuario (proto/despliegue).

`test_roles_sin_superusuario.py` prueba que `roles.sql` corre con un administrador sin SUPERUSER. Aquí se da el paso siguiente
del primer despliegue: con los roles creados así (y los de Supabase simulados), `desplegar.migrar` sube la base a la última
revisión usando solo `abasto_migraciones`, como el `preDeployCommand` de Render. Después se comprueba lo que Supabase no puede
arreglar por nosotros: que ninguna tabla de `abasto` quedó sin RLS, que las funciones SECURITY DEFINER son de `abasto_puerta`
(nunca de un superusuario) y que `abasto_api` entra y no salta RLS.

El clúster temporal usa el puerto 20996 si está libre. Se salta entera si el equipo no tiene el binario de PostgreSQL local.
"""

import importlib.util
import re
import secrets
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import psycopg
import pytest

from infra.local.bd_local import aplicar_roles, ejecutar_psql, leer_env, url_con_base, url_de_rol
from infra.local.levantar import detener, levantar
from infra.local.preparar_env import preparar_env, puerto_libre
from infra.rutas import RAIZ_REPO

PUERTO_PREFERIDO = 20996
GESTOR = "gestor_supabase"  # imita al `postgres` de Supabase: LOGIN CREATEROLE BYPASSRLS, sin SUPERUSER, dueño de la base
BASE = "abasto_nube"


def _desplegar() -> ModuleType:
    ruta = RAIZ_REPO / "apps/api/migraciones/desplegar.py"
    especificacion = importlib.util.spec_from_file_location("desplegar_migraciones", ruta)
    assert especificacion is not None and especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def entorno(tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, str]]:
    raiz: Path = tmp_path_factory.mktemp("como_supabase")
    preparar_env(raiz)
    archivo = raiz / ".env"
    actual = leer_env(archivo)["BD_PUERTO"]
    if puerto_libre(PUERTO_PREFERIDO):
        texto = archivo.read_text(encoding="utf-8")
        archivo.write_text(re.sub(rf"(?<=[:=]){actual}\b", str(PUERTO_PREFERIDO), texto), encoding="utf-8", newline="\n")
    try:
        levantar(raiz)
    except OSError as error:  # sin el binario (Linux, CI) o bloqueado por el Control de aplicaciones de Windows (WinError 4551)
        pytest.skip(f"Sin PostgreSQL local utilizable: {error}")
    try:
        yield leer_env(archivo)
    finally:
        detener(raiz)


def test_migraciones_corren_sin_superusuario_y_dejan_rls(entorno: dict[str, str]) -> None:
    admin = url_con_base(entorno["BD_ADMIN_URL"], "postgres")
    clave_gestor = secrets.token_urlsafe(16)
    for sentencia in (
        f"DROP DATABASE IF EXISTS {BASE} WITH (FORCE)",
        f"DROP ROLE IF EXISTS {GESTOR}",
        f"CREATE ROLE {GESTOR} LOGIN CREATEROLE BYPASSRLS NOSUPERUSER PASSWORD '{clave_gestor}'",
        f"CREATE DATABASE {BASE} OWNER {GESTOR}",
    ):
        ejecutar_psql(admin, ["-c", sentencia], entorno)
    puerto = entorno["BD_PUERTO"]
    # Los roles de Abasto ya existen en el clúster (los creó `levantar`); el gestor los vuelve a ajustar y da CREATE en su base.
    aplicar_roles(url_de_rol(GESTOR, clave_gestor, "127.0.0.1", puerto, BASE), entorno, simular_supabase=True)

    migraciones = url_de_rol("abasto_migraciones", entorno["BD_CLAVE_ABASTO_MIGRACIONES"], "127.0.0.1", puerto, BASE)
    antes, despues = _desplegar().migrar(migraciones, espera_segundos=30)
    assert antes is None and despues

    # Una segunda corrida (otro despliegue) no tiene nada que hacer.
    assert _desplegar().migrar(migraciones, espera_segundos=30) == (despues, despues)

    with psycopg.connect(url_con_base(entorno["BD_ADMIN_URL"], BASE), autocommit=True) as conexion:
        sin_rls = conexion.execute(
            "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE n.nspname = 'abasto' AND c.relkind = 'r' AND c.relname <> 'alembic_version'"
            " AND NOT (c.relrowsecurity AND c.relforcerowsecurity)"
        ).fetchall()
        definidores = conexion.execute(
            "SELECT p.proname, r.rolname, r.rolsuper FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace"
            " JOIN pg_roles r ON r.oid = p.proowner WHERE n.nspname = 'abasto' AND p.prosecdef"
        ).fetchall()
        superusuarios = conexion.execute(
            "SELECT DISTINCT r.rolname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
            " JOIN pg_roles r ON r.oid = c.relowner WHERE n.nspname IN ('abasto', 'procrastinate') AND r.rolsuper"
        ).fetchall()
    assert sin_rls == [], f"tablas de abasto sin RLS forzado: {sin_rls}"
    assert definidores, "se esperaban funciones SECURITY DEFINER (puertas)"
    assert not any(fila[2] for fila in definidores), f"funciones SECURITY DEFINER de un superusuario: {definidores}"
    assert superusuarios == [], f"objetos de un superusuario: {superusuarios}"

    api = url_de_rol("abasto_api", entorno["BD_CLAVE_ABASTO_API"], "127.0.0.1", puerto, BASE)
    with psycopg.connect(api, connect_timeout=5) as conexion:
        fila = conexion.execute("SELECT current_user, rolbypassrls FROM pg_roles WHERE rolname = current_user").fetchone()
    assert fila == ("abasto_api", False)
