"""Fixtures de las pruebas de `infra/ci` que necesitan la base local."""

from collections.abc import Iterator
from typing import Any

import psycopg
import pytest

from infra.pruebas_comunes import conexion_admin_de_sesion


@pytest.fixture(scope="session")
def conexion_admin() -> Iterator[psycopg.Connection[Any]]:
    """Conexión de `postgres` a la base del ambiente, para las pruebas de `infra/ci` marcadas `bd`.

    Misma regla que la de `apps/api/pruebas/conftest.py` (ambas delegan en `infra.pruebas_comunes`). Es solo para preparar
    bases y leer el catálogo: como superusuario salta la RLS.
    """
    yield from conexion_admin_de_sesion()
