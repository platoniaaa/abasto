"""Complemento de pytest compartido por todo el monorepo (se carga desde el `conftest.py` raíz).

Desde pytest 8.4, una prueba `async def` sin complemento falla. Aquí se marca con `anyio` toda prueba
corrutina y se fija el bucle de asyncio: en Windows, psycopg en modo async no funciona con el
`ProactorEventLoop` que se usa por defecto, así que se exige un `SelectorEventLoop`.
"""

import asyncio
import inspect
import sys
from typing import Any

import pytest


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
