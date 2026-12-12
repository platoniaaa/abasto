"""Rutas de invitaciones (07 RF-API-008; 01 RF-PLAT-030 a RF-PLAT-032; Tarea 12 de B1).

`/consultar` es pública (el token en el cuerpo es su control, T12-1) y `/aceptar` solo pide sesión: la persona aún no tiene
empresa. Las demás son de empresa y piden el permiso `usuarios.ver` o `usuarios.gestionar` de la matriz. `/consultar` y
`/aceptar` se declaran antes de `/{invitacion_id}`.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select, text

from abasto_api.autenticacion.contexto import (
    ContextoSolicitud,
    abrir_transaccion,
    contexto_de_empresa,
    contexto_de_usuario,
    registrar_ruta_publica_con_token,
)
from abasto_api.autenticacion.reautenticacion import segunda_clave_obligatoria
from abasto_api.autenticacion.tasa import LimitadorTasa, exigir_tasa
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, sesion_de_empresa
from abasto_api.claves import ClavesSolicitud
from abasto_api.controles import dependencias_de_empresa
from abasto_api.equipo.cola import encolar_correo_invitacion
from abasto_api.equipo.invitaciones import (
    ESPECIFICACION_INVITACIONES,
    a_salida,
    aceptar_invitacion,
    consulta_de_invitaciones,
    consultar_invitacion,
    crear_invitacion,
    invitacion,
    leer_invitacion,
    reenviar_invitacion,
    revocar_invitacion,
)
from abasto_api.equipo.reautenticacion import Reautenticacion
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.equipo import CrearInvitacion, InvitacionAceptada, InvitacionPublica, InvitacionSalida, TokenInvitacion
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
from abasto_api.respuestas import respuesta_creada
from abasto_api.revision_fila import RespuestaEditable, etag_de, exigir_if_match
from abasto_api.solicitud import solicitud_o_nueva

enrutador = APIRouter(prefix="/invitaciones", tags=["invitaciones"])

RUTA_CONSULTAR = "/api/v1/invitaciones/consultar"
UBICACION_SESION = "/api/v1/sesion"
CLAVE_DE_TASA = "tasa_invitaciones_por_dia"

registrar_ruta_publica_con_token("POST", RUTA_CONSULTAR)

_CORREO_DE_LA_PERSONA = text("SELECT correo FROM abasto.usuario WHERE id = app.usuario_actual()")

_control_crear = con_idempotencia(contexto_de_empresa)
_control_reenviar = con_idempotencia(contexto_de_empresa)
_control_revocar = con_idempotencia(contexto_de_empresa)
_control_aceptar = con_idempotencia(contexto_de_usuario)


async def _existe_invitacion(invitacion_id: UUID, solicitud: Request) -> None:
    """404 `NO_ENCONTRADO` si la invitación no es de la empresa del contexto (la RLS la oculta)."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, identidad) as sesion:
        fila = (await sesion.execute(select(invitacion.c.id).where(invitacion.c.id == invitacion_id))).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)


def _con_etag(salida: InvitacionSalida, ubicacion: str | None = None) -> JSONResponse:
    """La invitación como respuesta con `ETag` de su revisión y, si es nueva, `Location` (201)."""
    if ubicacion is not None:
        respuesta = respuesta_creada(salida, ubicacion)
    else:
        respuesta = JSONResponse(salida.model_dump(mode="json"))
    respuesta.headers["ETag"] = etag_de(salida.revision)
    return respuesta


async def _claves_y_reautenticacion(solicitud: Request) -> tuple[ClavesSolicitud, Reautenticacion]:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    claves: ClavesSolicitud = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    return claves, Reautenticacion.de(identidad, claves, datetime.now(UTC), obligatoria=segunda_clave_obligatoria(solicitud))


def _consumidor_de_tasa(solicitud: Request, claves: ClavesSolicitud) -> Callable[[], None]:
    """Un `Callable[[], None]` que cuenta una invitación de la empresa en `tasa_invitaciones_por_dia` (T12-12)."""
    limitador: LimitadorTasa = solicitud.app.state.limitador
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    limite = claves.limite(CLAVE_DE_TASA)
    sujeto = str(identidad.contexto.empresa_id)
    return lambda: limitador.consumir(limite, sujeto)


async def _encolar(solicitud: Request, invitacion_id: UUID) -> None:
    """Pide el correo después de confirmar. Nunca falla: si la cola no responde, la invitación queda `pendiente` (T12-7)."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    cola = solicitud.app.state.cola
    if cola is None or identidad.contexto.empresa_id is None:
        return
    await encolar_correo_invitacion(cola, invitacion_id, identidad.contexto.empresa_id, identidad.usuario_id)


@enrutador.get("", response_model=RespuestaLista[InvitacionSalida], dependencies=dependencias_de_empresa(Accion.USUARIOS_VER))
async def listar(solicitud: Request) -> RespuestaLista[InvitacionSalida]:
    """Las invitaciones de la empresa, lo más nuevo primero; filtros `estado` (el efectivo) y `rol`, y búsqueda por correo."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    parametros = leer_parametros(dict(solicitud.query_params), ESPECIFICACION_INVITACIONES, solicitud.app.state.claves)
    clave_hmac = solicitud.app.state.config.cursor_clave_hmac.get_secret_value().encode("utf-8")
    base = consulta_de_invitaciones()
    async with abrir_transaccion(solicitud, identidad) as sesion:
        filas = (await sesion.execute(aplicar(base, parametros, ESPECIFICACION_INVITACIONES, clave_hmac))).all()
        total = (await sesion.execute(consulta_total(base, parametros, ESPECIFICACION_INVITACIONES))).scalar_one()
    return RespuestaLista[InvitacionSalida](
        datos=[a_salida(f) for f in filas_de_la_pagina(filas, parametros)],
        pagina=armar_pagina(filas, parametros, ESPECIFICACION_INVITACIONES, clave_hmac, int(total)),
    )


@enrutador.post(
    "",
    status_code=201,
    response_model=InvitacionSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR),
)
async def crear(
    solicitud: Request, _clave: Annotated[ClaveRegistrada, Depends(_control_crear)], datos: CrearInvitacion
) -> JSONResponse:
    """Invita a una persona. El correo sale por el trabajador, después de confirmar (D25)."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    claves, reautenticacion = await _claves_y_reautenticacion(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        nueva = await crear_invitacion(sesion, datos, reautenticacion, _consumidor_de_tasa(solicitud, claves))
        salida = await leer_invitacion(sesion, nueva)
    await _encolar(solicitud, nueva)
    return _con_etag(salida, f"/api/v1/invitaciones/{nueva}")


@enrutador.post(
    "/consultar",
    response_model=InvitacionPublica,
    # Pública: el tope por IP de los enlaces públicos se cuenta antes de abrir la sesión (revisión 12-12-2026 #37).
    # Mismo límite por IP que el enlace del proveedor, con su propio contador (revisión 12-12-2026 #18).
    dependencies=[Depends(exigir_tasa("tasa_enlace_proveedor_por_minuto", ambito="invitacion"))],
)
async def consultar(solicitud: Request, datos: TokenInvitacion) -> InvitacionPublica:
    """Los datos de la página de la invitación, para quien aún no tiene cuenta. Solo `POST`: el token no va en la URL (T12-1)."""
    anonimo = ContextoC7(
        empresa_id=None,
        usuario_id=None,
        rol=RolContexto.USUARIO,
        sucursal_ids=TODAS,  # `app.fijar_contexto` solo admite una lista de sucursales para el Encargado
        acceso_soporte_id=None,
        es_plataforma=False,
        actor_tipo=ActorTipo.SISTEMA,
        solicitud_id=solicitud_o_nueva(),
    )
    async with sesion_de_empresa(solicitud.app.state.motores.api, anonimo) as sesion:
        return await consultar_invitacion(sesion, datos.token)


@enrutador.post(
    "/aceptar",
    status_code=201,
    response_model=InvitacionAceptada,
    dependencies=[Depends(contexto_de_usuario)],
)
async def aceptar(
    solicitud: Request,
    identidad: Annotated[ContextoSolicitud, Depends(contexto_de_usuario)],
    _clave: Annotated[ClaveRegistrada, Depends(_control_aceptar)],
    datos: TokenInvitacion,
) -> JSONResponse:
    """Acepta la invitación con la sesión de quien la recibió: crea su membresía y no crea ninguna empresa."""
    async with abrir_transaccion(solicitud, identidad) as sesion:
        correo = (await sesion.execute(_CORREO_DE_LA_PERSONA)).scalar_one()
        aceptada = await aceptar_invitacion(sesion, datos.token, str(correo), identidad.es_super_admin)
    return respuesta_creada(aceptada, UBICACION_SESION)


@enrutador.get(
    "/{invitacion_id}",
    status_code=200,
    response_model=InvitacionSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.USUARIOS_VER, existencia=_existe_invitacion),
)
async def obtener(invitacion_id: UUID, solicitud: Request) -> InvitacionSalida:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, identidad) as sesion:
        return await leer_invitacion(sesion, invitacion_id)


@enrutador.post(
    "/{invitacion_id}/reenviar",
    status_code=200,
    responses={201: {"model": InvitacionSalida, "description": "La invitación ya estaba vencida: se creó una nueva."}},
    response_model=InvitacionSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR, existencia=_existe_invitacion),
)
async def reenviar(
    invitacion_id: UUID,
    solicitud: Request,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_control_reenviar)],
) -> JSONResponse:
    """Reenvía la invitación con otro enlace y otro vencimiento: 200 con la misma fila, o 201 con una nueva si ya estaba
    `vencida` en la base (T12-6)."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    claves, reautenticacion = await _claves_y_reautenticacion(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        destino, es_nueva = await reenviar_invitacion(
            sesion, invitacion_id, revision, _consumidor_de_tasa(solicitud, claves), reautenticacion
        )
        salida = await leer_invitacion(sesion, destino)
    await _encolar(solicitud, destino)
    return _con_etag(salida, f"/api/v1/invitaciones/{destino}" if es_nueva else None)


@enrutador.post(
    "/{invitacion_id}/revocar",
    status_code=200,
    response_model=InvitacionSalida,
    response_class=RespuestaEditable,
    dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR, existencia=_existe_invitacion),
)
async def revocar(
    invitacion_id: UUID,
    solicitud: Request,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_control_revocar)],
) -> JSONResponse:
    """Revoca la invitación: su enlace deja de servir y libera el cupo."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await revocar_invitacion(sesion, invitacion_id, revision)
        salida = await leer_invitacion(sesion, invitacion_id)
    return _con_etag(salida)
