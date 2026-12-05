"""El formato de las OC «para tu sistema» de la empresa (bloque 5): verlo y cambiarlo con `empresa.editar` (Administrador y
soporte con escritura, que queda auditado), con `If-Match` y la revisión propia del formato."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.compras import formato_sistema as servicio
from abasto_api.controles import dependencias_de_empresa
from abasto_api.permisos import Accion
from abasto_api.revision_fila import RespuestaEditable, exigir_if_match

enrutador = APIRouter(prefix="/empresa/formato-oc", tags=["empresa"])

_EDITAR = dependencias_de_empresa(Accion.EMPRESA_EDITAR)


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


@enrutador.get("", response_model=servicio.FormatoSalida, status_code=200, response_class=RespuestaEditable, dependencies=_EDITAR)
async def ver(solicitud: Request) -> servicio.FormatoSalida:
    """El formato con que salen las descargas, si es el de por defecto y las plantillas para partir de ellas."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await servicio.ver_formato(sesion)


@enrutador.put("", response_model=servicio.FormatoSalida, status_code=200, response_class=RespuestaEditable, dependencies=_EDITAR)
async def cambiar(
    solicitud: Request, revision: Annotated[int, Depends(exigir_if_match)], cuerpo: servicio.CambioFormato
) -> servicio.FormatoSalida:
    """Reemplaza el formato entero; `formato: null` vuelve a la plantilla de Chile. Vale para las próximas descargas."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await servicio.cambiar_formato(sesion, revision, cuerpo)
