"""Punto de entrada de la API (`abasto-api`): uvicorn con el bucle de eventos que psycopg async necesita en Windows."""

import asyncio
import os

import uvicorn

from abasto_api.bd.adaptador import fabrica_de_bucle


def iniciar_api() -> None:
    """Sirve `abasto_api.aplicacion:crear_aplicacion` en `0.0.0.0:$PORT`, detrás del proxy de Render (`proxy_headers`).

    Corre uvicorn dentro de `asyncio.run` con `fabrica_de_bucle`: `uvicorn.run` sin subproceso usaría el `ProactorEventLoop`
    en Windows, con el que psycopg async no funciona.
    """
    servidor = uvicorn.Server(
        uvicorn.Config(
            "abasto_api.aplicacion:crear_aplicacion",
            factory=True,
            host="0.0.0.0",  # noqa: S104 -- Render enruta al puerto del contenedor
            port=int(os.environ["PORT"]),
            proxy_headers=True,
        )
    )
    asyncio.run(servidor.serve(), loop_factory=fabrica_de_bucle)
