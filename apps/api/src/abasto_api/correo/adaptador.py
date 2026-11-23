"""El adaptador único de correo de la API y del trabajador (06 RF-ARQ-010.CA2; Tarea 7 de B1, T7-l; B10).

- `local` y `ci`: siempre el buzón de archivos.
- `pruebas` y `produccion`: Resend si `ABASTO_CORREO_PROVEEDOR=resend` (con `CORREO_CLAVE_TRABAJADOR`); sin proveedor elegido
  lanza `ErrorProveedorNoDisponible`, como antes de B10.
"""

from typing import Protocol

from abasto_api.correo.buzon import BuzonArchivos
from abasto_api.correo.mensaje import ErrorProveedorNoDisponible, MensajeCorreo, ResultadoEnvio
from abasto_api.correo.opciones import AMBIENTES_SIN_PROVEEDOR, PROVEEDOR_RESEND, OpcionesCorreo
from abasto_api.correo.resend import CorreoResend


class AdaptadorCorreo(Protocol):
    """Lo único que el resto de la API sabe del correo."""

    async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio: ...


def crear_adaptador_correo(opciones: OpcionesCorreo) -> AdaptadorCorreo:
    """El buzón en `local` y `ci`; Resend donde se eligió; si no, `ErrorProveedorNoDisponible`."""
    if opciones.ambiente in AMBIENTES_SIN_PROVEEDOR:
        return BuzonArchivos(opciones.carpeta_buzon, opciones.remitentes, opciones.ambiente)
    if opciones.proveedor == PROVEEDOR_RESEND and opciones.clave_proveedor is not None:
        return CorreoResend(opciones.clave_proveedor, opciones.remitentes, opciones.ambiente)
    raise ErrorProveedorNoDisponible
