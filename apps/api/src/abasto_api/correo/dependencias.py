"""El adaptador de correo de la API como dependencia de FastAPI (06 RF-ARQ-010.CA2; Tarea 10 de B1)."""

import logging

from fastapi import Request

from abasto_api.config import Configuracion
from abasto_api.correo.adaptador import AdaptadorCorreo, crear_adaptador_correo
from abasto_api.correo.mensaje import ErrorCorreo, ErrorProveedorNoDisponible, MensajeCorreo, ResultadoEnvio
from abasto_api.correo.opciones import opciones_de_correo

_REGISTRO = logging.getLogger("abasto_api.correo.dependencias")


class AdaptadorNoDisponible:
    """El adaptador de un ambiente sin proveedor o sin configurar: todo envío falla con su código (la ruta responde 503)."""

    def __init__(self, error: ErrorCorreo) -> None:
        self._error = error

    async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio:
        raise self._error


def adaptador_de_correo(solicitud: Request) -> AdaptadorCorreo:
    """El adaptador de la aplicación (`app.state.correo`), que se arma la primera vez que se pide.

    Nunca lanza: si el ambiente no tiene proveedor o falta su configuración, devuelve un adaptador cuyo envío falla, así el
    error se ve en el orden de controles de la ruta y no antes (07 RF-API-007.CA1).
    """
    estado = solicitud.app.state
    if getattr(estado, "correo", None) is None:
        config: Configuracion = estado.config
        try:
            estado.correo = crear_adaptador_correo(opciones_de_correo(config))
        except ErrorCorreo as error:
            return AdaptadorNoDisponible(error)
        except Exception as error:  # noqa: BLE001 -- una variable de correo mal escrita no debe caer como 500 antes del envío
            _REGISTRO.error("no se pudo armar el adaptador de correo: %s", type(error).__name__)  # solo el tipo, nunca el texto
            return AdaptadorNoDisponible(ErrorProveedorNoDisponible())
    adaptador: AdaptadorCorreo = estado.correo
    return adaptador
