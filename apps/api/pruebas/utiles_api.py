"""Ayudantes de las pruebas de la API: el cliente de pruebas y la espera falsa del vigilante de arranque."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from abasto_api.bd.adaptador import fabrica_de_bucle


def cliente_de(app: FastAPI) -> TestClient:
    """`TestClient` de `app` con el `SelectorEventLoop` de Windows (`fabrica_de_bucle`); toda prueba crea su cliente así.

    Úsalo como administrador de contexto (`with cliente_de(app) as cliente`) para que corra el lifespan de la aplicación.
    """
    return TestClient(app, backend_options={"loop_factory": fabrica_de_bucle})


async def dormir_falso(_segundos: float) -> None:
    """Reemplazo de `asyncio.sleep` que no espera, para probar el vigilante de arranque sin demoras."""
