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
from utiles_bd import UrlsBase, urls_base

from infra.ci.cuarentena import marcar_cuarentenas_vigentes
from infra.local.bd_local import borrar_base, crear_base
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
