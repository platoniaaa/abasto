"""Puntos de entrada de la API (`abasto-api`) y del trabajador (`abasto-trabajador`).

Ambos corren con el bucle de eventos que psycopg async necesita en Windows. En producción el trabajador va dentro del servicio de
la API (C2, D2); `abasto-trabajador` sirve para correrlo solo, en local.
"""

import asyncio
import logging
import os
import signal
from typing import Any

import uvicorn

from abasto_api.aplicacion import leer_claves
from abasto_api.arranque import EstadoArranque, comprobar_arranque, vigilar_arranque
from abasto_api.bd.adaptador import ErrorRolIndebido, crear_motores, fabrica_de_bucle
from abasto_api.claves import ClavesPlataforma
from abasto_api.config import cargar_configuracion
from abasto_api.monitoreo import capturar_excepcion, iniciar_monitoreo
from abasto_api.registros import configurar_registros
from abasto_api.trabajador import concurrencia_en_proceso, crear_app_procrastinate, servir_trabajador
from abasto_api.trabajos.encolado import EncoladorProcrastinate, configurar_encolador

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


def _cancelar_con_senales(tarea: asyncio.Task[Any]) -> None:
    """SIGINT y SIGTERM cancelan `tarea`. Aquí no hay uvicorn, así que el proceso instala sus propios manejadores.

    El `SelectorEventLoop` de Windows no admite `add_signal_handler`: ahí se usa `signal.signal`, que avisa al bucle con
    `call_soon_threadsafe`.
    """
    bucle = asyncio.get_running_loop()
    for senal in (signal.SIGINT, signal.SIGTERM):
        try:
            bucle.add_signal_handler(senal, tarea.cancel)
        except NotImplementedError:
            signal.signal(senal, lambda *_: bucle.call_soon_threadsafe(tarea.cancel))


async def _correr_trabajador() -> None:
    config = cargar_configuracion(verifica_tokens=False)  # el trabajador no verifica tokens: no exige las variables de la web
    iniciar_monitoreo(config)
    configurar_registros(config)
    registro = logging.getLogger("abasto_api.arranque")
    claves = ClavesPlataforma.por_defecto()
    motores = crear_motores(config, claves)
    try:
        estado = EstadoArranque()
        try:
            await comprobar_arranque(motores, estado, True)
        except ErrorRolIndebido as error:
            registro.error("El trabajador no arranca: %s", error)
            capturar_excepcion(error)
            raise
        if not estado.lista:
            registro.warning(
                "El trabajador espera a la base (%s); se reintenta cada %s s.",
                estado.motivo,
                claves.api_reintento_despues_segundos,
            )
            await vigilar_arranque(motores, estado, True, intervalo_segundos=claves.api_reintento_despues_segundos)
        claves = await leer_claves(motores, claves)
        tarea = asyncio.current_task()
        if tarea is not None:
            _cancelar_con_senales(tarea)
        cola = crear_app_procrastinate(config, claves, motores.trabajador)
        configurar_encolador(EncoladorProcrastinate(cola))  # el trabajador encola con su propia cola
        await servir_trabajador(cola, concurrencia_en_proceso(claves))
    except asyncio.CancelledError:
        registro.info("El trabajador se detuvo.")
    finally:
        await motores.api.dispose()
        await motores.trabajador.dispose()


def iniciar_trabajador() -> None:
    """Corre solo el trabajador de Procrastinate (`abasto-trabajador`), con el rol `abasto_worker`.

    Primero el monitoreo y los registros, después la comprobación de roles y de revisión (la de la API) y al final el trabajo, con
    sus propios manejadores de señales.
    """
    asyncio.run(_correr_trabajador(), loop_factory=fabrica_de_bucle)
