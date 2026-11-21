"""Rutas de membresías (07 RF-API-008; 01 RF-PLAT-033 y RF-PLAT-034; Tarea 12 de B1).

No hay ruta `DELETE`: una membresía se desactiva, no se borra (RF-PLAT-034.CA5).
"""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa
from abasto_api.autenticacion.reautenticacion import segunda_clave_obligatoria
from abasto_api.controles import dependencias_de_empresa
from abasto_api.equipo.membresias import (
    ESPECIFICACION_MEMBRESIAS,
    a_salida,
    activar_membresia,
    cambiar_membresia,
    consulta_de_membresias,
    desactivar_membresia,
    membresia,
    traducir_ultimo_administrador,
)
from abasto_api.equipo.reautenticacion import Reautenticacion
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.equipo import CambiarMembresia, MembresiaSalida
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.paginacion import (
    RespuestaLista,
    aplicar,
    armar_pagina,
    consulta_total,
    filas_de_la_pagina,
    leer_parametros,
)
from abasto_api.permisos import Accion
from abasto_api.revision_fila import RespuestaEditable, exigir_if_match

enrutador = APIRouter(prefix="/membresias", tags=["membresias"])

_control_desactivar = con_idempotencia(contexto_de_empresa)
_control_activar = con_idempotencia(contexto_de_empresa)


async def _existe_membresia(membresia_id: UUID, solicitud: Request) -> None:
    """404 `NO_ENCONTRADO` si la membresía no es de la empresa del contexto (la RLS la oculta)."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, identidad) as sesion:
        fila = (await sesion.execute(select(membresia.c.id).where(membresia.c.id == membresia_id))).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)


async def _reautenticacion(solicitud: Request) -> Reautenticacion:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    return Reautenticacion.de(identidad, claves, datetime.now(UTC), obligatoria=segunda_clave_obligatoria(solicitud))


def _traducida(error: DBAPIError) -> Exception:
    """El 409 `ULTIMO_ADMINISTRADOR` del disparador diferido, que salta al confirmar; cualquier otro error sigue su camino."""
    return traducir_ultimo_administrador(error) or error


@enrutador.get("", response_model=RespuestaLista[MembresiaSalida], dependencies=dependencias_de_empresa(Accion.USUARIOS_VER))
async def listar(solicitud: Request) -> RespuestaLista[MembresiaSalida]:
    """Las membresías de la empresa, de la más antigua a la más nueva; filtros `rol` y `estado`, y búsqueda por nombre."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    parametros = leer_parametros(dict(solicitud.query_params), ESPECIFICACION_MEMBRESIAS, solicitud.app.state.claves)
    clave_hmac = solicitud.app.state.config.cursor_clave_hmac.get_secret_value().encode("utf-8")
    base = consulta_de_membresias()
    async with abrir_transaccion(solicitud, identidad) as sesion:
        filas = (await sesion.execute(aplicar(base, parametros, ESPECIFICACION_MEMBRESIAS, clave_hmac))).all()
        total = (await sesion.execute(consulta_total(base, parametros, ESPECIFICACION_MEMBRESIAS))).scalar_one()
    return RespuestaLista[MembresiaSalida](
        datos=[a_salida(f) for f in filas_de_la_pagina(filas, parametros)],
        pagina=armar_pagina(filas, parametros, ESPECIFICACION_MEMBRESIAS, clave_hmac, int(total)),
    )


@enrutador.patch(
    "/{membresia_id}",
    status_code=200,
    response_model=MembresiaSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR, existencia=_existe_membresia),
)
async def cambiar(
    membresia_id: UUID,
    solicitud: Request,
    revision: Annotated[int, Depends(exigir_if_match)],
    datos: CambiarMembresia,
) -> MembresiaSalida:
    """Cambia el rol, las sucursales o ambos. Dar o quitar el rol Administrador pide reautenticación (T12-3)."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    reautenticacion = await _reautenticacion(solicitud)
    try:
        async with abrir_transaccion(solicitud, identidad) as sesion:
            return await cambiar_membresia(sesion, membresia_id, revision, datos, reautenticacion)
    except DBAPIError as error:
        raise _traducida(error) from None


@enrutador.post(
    "/{membresia_id}/desactivar",
    status_code=200,
    response_model=MembresiaSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR, existencia=_existe_membresia),
)
async def desactivar(
    membresia_id: UUID,
    solicitud: Request,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_control_desactivar)],
) -> MembresiaSalida:
    """Desactiva la membresía: la persona pierde el acceso desde su siguiente petición."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    try:
        async with abrir_transaccion(solicitud, identidad) as sesion:
            return await desactivar_membresia(sesion, membresia_id, revision)
    except DBAPIError as error:
        raise _traducida(error) from None


@enrutador.post(
    "/{membresia_id}/activar",
    status_code=200,
    response_model=MembresiaSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR, existencia=_existe_membresia),
)
async def activar(
    membresia_id: UUID,
    solicitud: Request,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_control_activar)],
) -> MembresiaSalida:
    """Reactiva la membresía si hay cupo. La de un Administrador pide reautenticación."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    reautenticacion = await _reautenticacion(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        return await activar_membresia(sesion, membresia_id, revision, reautenticacion)
