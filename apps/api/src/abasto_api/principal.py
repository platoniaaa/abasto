"""Punto de entrada de la API (`abasto-api`): uvicorn con el bucle de eventos que psycopg async necesita en Windows."""

import asyncio
import os
from typing import Any

import uvicorn

from abasto_api.bd.adaptador import fabrica_de_bucle

_FABRICA = "abasto_api.aplicacion:crear_aplicacion"


def configuracion_de_servidor(aplicacion: Any, puerto: int, host: str = "0.0.0.0") -> uvicorn.Config:  # noqa: S104 -- Render enruta al puerto del contenedor
    """La configuración de uvicorn de la API: sin su registro de accesos ni su configuración de registros.

    `access_log=False`: esa línea de texto lleva la dirección cruda, con la consulta (`?correo=...`), y la reemplaza la línea JSON
    de `MiddlewareSolicitud`, que solo lleva la plantilla de la ruta (06 RF-OPS-004.CA3). `log_config=None`: uvicorn no instala
    sus formatos de texto; `configurar_registros` deja sus registradores escribiendo JSON.
    """
    return uvicorn.Config(
        aplicacion,
        factory=isinstance(aplicacion, str),
        host=host,
        port=puerto,
        proxy_headers=True,
        access_log=False,
        log_config=None,
    )


def iniciar_api() -> None:
    """Sirve `abasto_api.aplicacion:crear_aplicacion` en `0.0.0.0:$PORT`, detrás del proxy de Render (`proxy_headers`).

    Corre uvicorn dentro de `asyncio.run` con `fabrica_de_bucle`: `uvicorn.run` sin subproceso usaría el `ProactorEventLoop`
    en Windows, con el que psycopg async no funciona.
    """
    servidor = uvicorn.Server(configuracion_de_servidor(_FABRICA, int(os.environ["PORT"])))
    asyncio.run(servidor.serve(), loop_factory=fabrica_de_bucle)
