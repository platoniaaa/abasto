"""Fixtures de las pruebas de `infra/local`."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from infra.local.binarios import destino_postgres_windows
from infra.local.levantar import detener
from infra.local.preparar_env import preparar_env

# Archivos que inicializan clústeres propios (`initdb`): necesitan el PostgreSQL portátil del equipo local.
ARCHIVOS_CON_CLUSTER_PROPIO = ("test_levantar.py", "test_roles_sin_superusuario.py", "test_migrar_como_supabase.py")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Los archivos de `ARCHIVOS_CON_CLUSTER_PROPIO` se saltan enteros sin el binario del PostgreSQL portátil (Linux y CI)."""
    if (destino_postgres_windows() / "postgres.exe").is_file():
        return
    salto = pytest.mark.skip(reason="No hay PostgreSQL portátil en [postgres.windows].destino de infra/local/binarios.toml")
    saltados = {Path(__file__).parent / nombre for nombre in ARCHIVOS_CON_CLUSTER_PROPIO}
    for item in items:
        if item.path in saltados:
            item.add_marker(salto)


@pytest.fixture
def cluster_temporal(tmp_path: Path) -> Iterator[Callable[[str], Path]]:
    """Fábrica de carpetas de worktree temporales con su `.env`; al terminar detiene el clúster de cada una."""
    creadas: list[Path] = []

    def fabrica(nombre: str) -> Path:
        raiz = tmp_path / nombre
        raiz.mkdir()
        preparar_env(raiz)
        creadas.append(raiz)
        return raiz

    try:
        yield fabrica
    finally:
        for raiz in creadas:
            detener(raiz)
