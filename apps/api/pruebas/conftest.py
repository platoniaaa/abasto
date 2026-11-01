"""Fixtures de base de datos de las pruebas de la API (06 RF-ARQ-011: el ambiente local trae su propio PostgreSQL).

También corre como `xfail` las pruebas en cuarentena vigente (06 RF-PRU-006.CA5).
"""

import os
import uuid
from collections.abc import Iterator
from datetime import date
from typing import Any

import psycopg
import pytest
from utiles_bd import UrlsBase, migraciones_con_revision_que_falla, urls_base  # noqa: F401 -- la fixture se registra al importarla

from infra.ci.cuarentena import marcar_cuarentenas_vigentes
from infra.local.bd_local import aplicar_migraciones, borrar_base, crear_base
from infra.local.levantar import detener, levantar
from infra.local.preparar_env import VARIABLES_DE_PUERTO
from infra.pruebas_comunes import cargar_env
from infra.rutas import RAIZ_REPO


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Una prueba en `cuarentena` vigente se corre como `xfail(strict=False)`; vencida, corre y falla de verdad."""
    marcar_cuarentenas_vigentes(items, date.today())


def _conectar_admin() -> psycopg.Connection[Any] | None:
    url = os.environ.get("BD_ADMIN_URL")
    if not url:
        return None
    try:
        return psycopg.connect(url, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        return None


@pytest.fixture(scope="session")
def conexion_admin() -> Iterator[psycopg.Connection[Any]]:
    """Conexión de administración (`postgres`, superusuario) a la base del ambiente. Si no responde, levanta el clúster local y lo
    detiene al terminar.

    Es solo para preparar fixtures y leer el catálogo (crear roles y bases, `pg_authid`, el registro del servidor): como
    superusuario salta la RLS, así que una prueba que compruebe datos de empresas con ella esconde una fuga. Eso se comprueba
    con `UrlsBase.api`, `trabajador` o `auth`, que no saltan RLS.
    """
    conexion = _conectar_admin()
    arrancado_aqui = conexion is None
    if conexion is None:
        levantar(RAIZ_REPO)
        # `levantar` puede haber cambiado el puerto del .env (estaba ocupado): lo del .env manda sobre lo cargado al importar.
        cargar_env(con_prioridad=VARIABLES_DE_PUERTO)
        conexion = _conectar_admin()
        if conexion is None:
            raise RuntimeError("La base local no responde después de levantarla (revisa .local/pg/postgres.log).")
    try:
        yield conexion
    finally:
        conexion.close()
        if arrancado_aqui:
            detener(RAIZ_REPO)


@pytest.fixture
def base_vacia(conexion_admin: psycopg.Connection[Any]) -> Iterator[UrlsBase]:
    """Una base `abasto_prueba_<hex8>` nueva y vacía, con los roles del clúster; se borra al terminar la prueba."""
    nombre = f"abasto_prueba_{uuid.uuid4().hex[:8]}"
    url_admin = os.environ["BD_ADMIN_URL"]
    crear_base(url_admin, nombre)
    try:
        yield urls_base(nombre)
    finally:
        borrar_base(url_admin, nombre)


def _nombre_nuevo(prefijo: str) -> str:
    return f"{prefijo}_{uuid.uuid4().hex[:8]}"


@pytest.fixture(scope="session")
def base_migrada(conexion_admin: psycopg.Connection[Any]) -> Iterator[UrlsBase]:
    """Plantilla `abasto_plantilla_<hex8>`, migrada a la cabeza una sola vez por sesión, y sus URL.

    Nadie vuelve a conectarse a ella: PostgreSQL no copia una base con conexiones abiertas, y de ella salen `base_desechable` y
    `conexion_migrada`. Para leer o escribir, usa esas dos.
    """
    nombre = _nombre_nuevo("abasto_plantilla")
    url_admin = os.environ["BD_ADMIN_URL"]
    crear_base(url_admin, nombre)
    try:
        urls = urls_base(nombre)
        aplicar_migraciones(urls.migraciones)
        yield urls
    finally:
        borrar_base(url_admin, nombre)


@pytest.fixture
def base_desechable(base_migrada: UrlsBase, conexion_admin: psycopg.Connection[Any]) -> Iterator[UrlsBase]:
    """Una copia `abasto_prueba_<hex8>` de la plantilla migrada, para la prueba que la modifica; se borra al terminar."""
    nombre = _nombre_nuevo("abasto_prueba")
    url_admin = os.environ["BD_ADMIN_URL"]
    crear_base(url_admin, nombre, plantilla=base_migrada.nombre)
    try:
        yield urls_base(nombre)
    finally:
        borrar_base(url_admin, nombre)


@pytest.fixture(scope="session")
def conexion_migrada(base_migrada: UrlsBase, conexion_admin: psycopg.Connection[Any]) -> Iterator[psycopg.Connection[Any]]:
    """Conexión de lectura al esquema migrado: `abasto_migraciones`, en autocommit y con `default_transaction_read_only = on`.

    Es una copia `abasto_lectura_<hex8>` de la plantilla, compartida por toda la sesión. En autocommit, un error esperado (una
    violación de CHECK, por ejemplo) no deja abortada la transacción de las pruebas que vienen después; y en solo lectura, una
    prueba que escriba falla en vez de contaminar a las demás. Las pruebas que escriben usan `conexion_desechable`.
    """
    nombre = _nombre_nuevo("abasto_lectura")
    url_admin = os.environ["BD_ADMIN_URL"]
    crear_base(url_admin, nombre, plantilla=base_migrada.nombre)
    conexion: psycopg.Connection[Any] | None = None
    try:
        conexion = psycopg.connect(urls_base(nombre).migraciones, autocommit=True)
        conexion.execute("SET default_transaction_read_only = on")
        yield conexion
    finally:
        if conexion is not None:
            conexion.close()
        borrar_base(url_admin, nombre)


@pytest.fixture
def conexion_desechable(base_desechable: UrlsBase) -> Iterator[psycopg.Connection[Any]]:
    """Conexión de `postgres` (superusuario, en autocommit) a `base_desechable`: para crear tablas y modificar el esquema."""
    with psycopg.connect(base_desechable.admin, autocommit=True) as conexion:
        yield conexion
