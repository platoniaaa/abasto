"""El envío de una OC por correo desde la propia orden (04 RF-COM-011).

Vive aparte porque 07 comprueba cada función del plan en el módulo de su recurso: enviar pedidos al proveedor es de los planes
pagados (`envio_pedidos_proveedor`). En Gratis la persona descarga la orden, la manda ella y la marca como enviada.
"""

from uuid import UUID

from fastapi import APIRouter, Request

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.compras import comprador
from abasto_api.controles import dependencias_de_empresa
from abasto_api.permisos import Accion
from abasto_api.planes import ClaveFuncion, exigir_funcion
from abasto_api.rutas.comprador import EnvioSalida, _responder_envio

enrutador = APIRouter(tags=["comprador digital"])

_ENVIAR = dependencias_de_empresa(Accion.ORDENES_COMPRA_ENVIAR)


@enrutador.post("/ordenes/{orden_id}/enviar_correo", response_model=EnvioSalida, dependencies=_ENVIAR)
async def enviar_correo(solicitud: Request, orden_id: UUID) -> EnvioSalida:
    """Envía por correo una OC aprobada: después de completar el correo del proveedor o si el envío falló."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.ENVIO_PEDIDOS_PROVEEDOR)
        envio = await comprador.preparar_envio(sesion, orden_id)
    return await _responder_envio(solicitud, identidad, envio)
