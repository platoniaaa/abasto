"""Complemento de pytest compartido por todo el monorepo (se carga desde el `conftest.py` raíz).

Desde pytest 8.4, una prueba `async def` sin complemento falla. Aquí se marca con `anyio` toda prueba
corrutina y se fija el bucle de asyncio: en Windows, psycopg en modo async no funciona con el
`ProactorEventLoop` que se usa por defecto, así que se exige un `SelectorEventLoop`.

También carga el `.env` del worktree con `os.environ.setdefault` (la configuración de la aplicación nunca lo lee): lo que ya
esté definido en el entorno, por ejemplo en CI, manda sobre el archivo.
"""

import asyncio
import inspect
import os
import sys
from typing import Any

import pytest

from infra.local.bd_local import leer_env
from infra.rutas import RAIZ_REPO


def cargar_env() -> None:
    """Aplica cada valor de `RAIZ_REPO/.env` sin pisar las variables que ya existan; no hace nada si el archivo no existe."""
    ruta = RAIZ_REPO / ".env"
    if ruta.is_file():
        for nombre, valor in leer_env(ruta).items():
            os.environ.setdefault(nombre, valor)


cargar_env()


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Marca con `pytest.mark.anyio` toda prueba corrutina."""
    for item in items:
        if isinstance(item, pytest.Function) and inspect.iscoroutinefunction(item.obj):
            item.add_marker(pytest.mark.anyio)


@pytest.fixture(scope="session")
def anyio_backend() -> str | tuple[str, dict[str, Any]]:
    if sys.platform == "win32":
        return ("asyncio", {"loop_factory": asyncio.SelectorEventLoop})
    return "asyncio"
