"""El producto: verlo y marcarlo o desmarcarlo como de temporada (la bandera `ESTACIONAL_CANDIDATO` del motor pide
confirmarlo). Ver pide `productos.ver`; cambiar, `productos.editar` y `If-Match` con la revisión de la fila (07 RF-API-006)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.compras import productos as servicio
from abasto_api.controles import dependencias_de_empresa
from abasto_api.permisos import Accion
from abasto_api.revision_fila import RespuestaEditable, exigir_if_match

enrutador = APIRouter(prefix="/productos", tags=["productos"])


async def producto_existente(producto_id: UUID, solicitud: Request) -> None:
    """404 `NO_ENCONTRADO` si el producto no existe en la empresa (lo ajeno se ve igual que lo inexistente)."""
    async with abrir_transaccion(solicitud, solicitud.state.contexto_solicitud) as sesion:
        await servicio.producto(sesion, producto_id)


_VER = dependencias_de_empresa(Accion.PRODUCTOS_VER, existencia=producto_existente)
_EDITAR = dependencias_de_empresa(Accion.PRODUCTOS_EDITAR, existencia=producto_existente)


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


@enrutador.get(
    "/{producto_id}", response_model=servicio.ProductoSalida, status_code=200, response_class=RespuestaEditable, dependencies=_VER
)
async def ver(solicitud: Request, producto_id: UUID) -> servicio.ProductoSalida:
    """El código, la descripción, si está marcado como de temporada y la revisión de la fila."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return servicio.salida(await servicio.producto(sesion, producto_id))


@enrutador.patch(
    "/{producto_id}",
    response_model=servicio.ProductoSalida,
    status_code=200,
    response_class=RespuestaEditable,
    dependencies=_EDITAR,
)
async def cambiar(
    solicitud: Request,
    producto_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    cuerpo: servicio.CambioProducto,
) -> servicio.ProductoSalida:
    """«Sí, es de temporada» o lo contrario; se nota en el próximo cálculo."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await servicio.cambiar(sesion, producto_id, revision, cuerpo)
