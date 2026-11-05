"""El adaptador único de correo de la API y del trabajador (06 RF-ARQ-010.CA2; Tarea 7 de B1, T7-l).

En B1 solo existe el buzón de archivos. El proveedor real se escribe en la fase nube contra la interfaz `AdaptadorCorreo`.
"""

from typing import Protocol

from abasto_api.correo.buzon import BuzonArchivos
from abasto_api.correo.mensaje import ErrorProveedorNoDisponible, MensajeCorreo, ResultadoEnvio
from abasto_api.correo.opciones import AMBIENTES_SIN_PROVEEDOR, OpcionesCorreo


class AdaptadorCorreo(Protocol):
    """Lo único que el resto de la API sabe del correo."""

    async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio: ...


def crear_adaptador_correo(opciones: OpcionesCorreo) -> AdaptadorCorreo:
    """El buzón de archivos en `local` y `ci`; en los demás ambientes lanza `ErrorProveedorNoDisponible`."""
    if opciones.ambiente in AMBIENTES_SIN_PROVEEDOR:
        return BuzonArchivos(opciones.carpeta_buzon, opciones.remitente, opciones.ambiente)
    raise ErrorProveedorNoDisponible
