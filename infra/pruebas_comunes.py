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
from collections.abc import Collection, Iterator, Mapping
from pathlib import Path
from typing import Any, NoReturn

import psycopg
import pytest

from infra.local.bd_local import leer_env
from infra.local.levantar import detener, levantar
from infra.local.preparar_env import VARIABLES_DE_PUERTO
from infra.rutas import RAIZ_REPO


def cargar_env(raiz: Path = RAIZ_REPO, *, con_prioridad: Collection[str] = ()) -> None:
    """Aplica cada valor de `raiz/.env` sin pisar las variables que ya existan; no hace nada si el archivo no existe.

    Las variables de `con_prioridad` sí se pisan: sirve cuando `levantar` acaba de reescribirlas en `.env` (el puerto) y el
    entorno del proceso conserva el valor viejo que cargó al importar este módulo.
    """
    ruta = raiz / ".env"
    if ruta.is_file():
        for nombre, valor in leer_env(ruta).items():
            if nombre in con_prioridad:
                os.environ[nombre] = valor
            else:
                os.environ.setdefault(nombre, valor)


def saltar_salvo_en_ci(motivo: str, entorno: Mapping[str, str] = os.environ) -> NoReturn:
    """Salta la prueba en el equipo, pero la hace fallar en CI (`CI=true`, que GitHub Actions define en todo job).

    Es para lo que CI siempre debe tener (una herramienta que el job instala): ahí, que falte es un error del job, y un salto
    lo dejaría en verde sin haber corrido la prueba.
    """
    if entorno.get("CI", "").strip().lower() in {"true", "1"}:
        pytest.fail(f"{motivo}. En CI (CI=true) esto no se salta: el job debe tenerlo.")
    pytest.skip(motivo)


def _conectar_admin() -> psycopg.Connection[Any] | None:
    url = os.environ.get("BD_ADMIN_URL")
    if not url:
        return None
    try:
        return psycopg.connect(url, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        return None


_OTRAS_CONEXIONES = "SELECT count(*) FROM pg_stat_activity WHERE backend_type = 'client backend' AND pid <> pg_backend_pid()"


@pytest.fixture(scope="session")
def conexion_admin() -> Iterator[psycopg.Connection[Any]]:
    """Conexión de administración (`postgres`, superusuario) a la base del ambiente: la única definición, para `apps/api` e
    `infra/ci`. Las fixtures de sesión que crean bases (`base_migrada`, `base_de_lectura`) la declaran como parámetro, para que
    pytest las desmonte antes que a ella.

    Si la base no responde, levanta el clúster local, recarga el puerto del `.env` y reconecta. Al terminar cierra la conexión
    y, si levantó el clúster aquí y nadie más está conectado (otra corrida en el mismo worktree), lo detiene.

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
        otras = _contar_otras_conexiones(conexion) if arrancado_aqui else 0
        conexion.close()
        if arrancado_aqui and otras == 0:
            detener(RAIZ_REPO)


def _contar_otras_conexiones(conexion: psycopg.Connection[Any]) -> int:
    """Las conexiones de cliente al clúster que no son `conexion`; si no se pueden contar, se supone que hay (no se detiene)."""
    try:
        fila = conexion.execute(_OTRAS_CONEXIONES).fetchone()
    except psycopg.Error:
        return 1
    return 1 if fila is None else int(fila[0])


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
