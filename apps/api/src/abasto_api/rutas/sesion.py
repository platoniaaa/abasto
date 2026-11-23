"""La sesión de la persona (07 RF-API-008; 01 RF-PLAT-012; Tarea 10 de B1).

`GET /sesion` la exime de términos pendientes y de los estados de la empresa (07 RF-API-002.CA5 y CA6).
`POST /sesion/empresa_activa` no trae cuerpo: la web ya activó la organización en Better Auth y pidió un token nuevo;
esta ruta valida que ese `emp` sea una membresía activa, guarda la preferencia y responde la sesión (el `empresa_id`
nunca sale del cliente, RF-PLAT-012.CA4).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from abasto_api.autenticacion.contexto import ContextoSolicitud, contexto_de_cambio_de_empresa, contexto_de_sesion
from abasto_api.autenticacion.reautenticacion import segunda_clave_obligatoria
from abasto_api.cuentas.sesion import armar_sesion, fijar_empresa_activa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.cuentas import RespuestaSesion

enrutador = APIRouter(tags=["sesion"])


async def _responder(solicitud: Request, identidad: ContextoSolicitud) -> RespuestaSesion:
    motor = solicitud.app.state.motores.api
    claves = await solicitud.app.state.claves_solicitud.vigentes(motor)
    return await armar_sesion(motor, identidad, claves, segunda_clave_obligatoria=segunda_clave_obligatoria(solicitud))


@enrutador.get("/sesion", response_model=RespuestaSesion)
async def obtener_sesion(
    solicitud: Request, identidad: Annotated[ContextoSolicitud, Depends(contexto_de_sesion)]
) -> RespuestaSesion:
    """Quién es la persona, sus empresas y la empresa que abre, con el plan (C6) de esa empresa."""
    return await _responder(solicitud, identidad)


@enrutador.post("/sesion/empresa_activa", response_model=RespuestaSesion)
async def fijar_activa(
    solicitud: Request, identidad: Annotated[ContextoSolicitud, Depends(contexto_de_cambio_de_empresa)]
) -> RespuestaSesion:
    """Guarda la empresa del token como la última usada. 403 `SIN_EMPRESA_ACTIVA` o `MEMBRESIA_DESACTIVADA` si no es suya."""
    if identidad.emp is None or identidad.sa:
        raise ErrorAbasto(CodigoError.SIN_EMPRESA_ACTIVA)
    await fijar_empresa_activa(solicitud.app.state.motores.api, identidad, identidad.emp)
    return await _responder(solicitud, identidad)
