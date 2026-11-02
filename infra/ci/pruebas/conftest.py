"""Fixtures de las pruebas de `infra/ci` que necesitan la base local."""

import os
from collections.abc import Iterator
from typing import Any

import psycopg
import pytest

from infra.local.levantar import detener, levantar
from infra.local.preparar_env import VARIABLES_DE_PUERTO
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
    """Conexión de `postgres` a la base del ambiente, para las pruebas de `infra/ci` marcadas `bd`.

    Misma regla que la de `apps/api/pruebas/conftest.py`: si la base no responde, levanta el clúster local y lo detiene al final.
    Es solo para preparar bases y leer el catálogo: como superusuario salta la RLS.
    """
    conexion = _conectar_admin()
    arrancado_aqui = conexion is None
    if conexion is None:
        levantar(RAIZ_REPO)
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
