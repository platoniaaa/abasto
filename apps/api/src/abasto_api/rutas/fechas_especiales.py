"""El calendario de fechas especiales de la empresa (spec 2026-11-27-temporadas): verlo con `motor.ver` (Administrador,
Comprador y soporte) y cambiarlo con `motor.editar` (Administrador y soporte LE), con `If-Match` y la revisión de la empresa."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.compras import fechas_especiales as servicio
from abasto_api.controles import dependencias_de_empresa
from abasto_api.permisos import Accion
from abasto_api.revision_fila import RespuestaEditable, exigir_if_match

enrutador = APIRouter(prefix="/fechas-especiales", tags=["motor"])

_VER = dependencias_de_empresa(Accion.MOTOR_VER)
_EDITAR = dependencias_de_empresa(Accion.MOTOR_EDITAR)


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


@enrutador.get("", response_model=servicio.FechasSalida, status_code=200, response_class=RespuestaEditable, dependencies=_VER)
async def ver(solicitud: Request) -> servicio.FechasSalida:
    """Las fechas especiales con que calcula Abasto, si son las de Chile y las de Chile para volver a ellas."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await servicio.ver(sesion)


@enrutador.put("", response_model=servicio.FechasSalida, status_code=200, response_class=RespuestaEditable, dependencies=_EDITAR)
async def cambiar(
    solicitud: Request, revision: Annotated[int, Depends(exigir_if_match)], cuerpo: servicio.CambioFechas
) -> servicio.FechasSalida:
    """Reemplaza la lista entera; `fechas: null` vuelve al calendario de Chile. Se nota en el próximo cálculo."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await servicio.cambiar(sesion, revision, cuerpo)
