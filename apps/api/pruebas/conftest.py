"""Fixtures de base de datos de las pruebas de la API (06 RF-ARQ-011: el ambiente local trae su propio PostgreSQL)."""

import os
import uuid
from collections.abc import Iterator
from typing import Any

import psycopg
import pytest
from utiles_bd import UrlsBase, urls_base

from infra.local.bd_local import borrar_base, crear_base
from infra.local.levantar import detener, levantar
from infra.pruebas_comunes import cargar_env
from infra.rutas import RAIZ_REPO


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
    """Conexión de administración a la base del ambiente. Si no responde, levanta el clúster local y lo detiene al terminar."""
    conexion = _conectar_admin()
    arrancado_aqui = conexion is None
    if conexion is None:
        levantar(RAIZ_REPO)
        cargar_env()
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
