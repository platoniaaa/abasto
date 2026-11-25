"""La cuenta de la persona: términos, nombre y baja (07 RF-API-008; 01 RF-PLAT-006.CA2, RF-PLAT-007, RF-PLAT-008; Tarea 10 de B1).

Son rutas "U" de 07: no llevan permiso de la matriz porque cualquier persona con sesión puede llamarlas (la fila «Bandeja,
preferencias y perfil propios» de 01 §3.5 es de todos los actores) y la transacción corre con el contexto de usuario sin empresa.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text

from abasto_api.auditoria.acciones import Accion
from abasto_api.autenticacion.contexto import (
    ContextoSolicitud,
    abrir_transaccion,
    contexto_de_usuario,
    contexto_de_usuario_con_terminos_pendientes,
    faltan_terminos,
)
from abasto_api.autenticacion.reautenticacion import exigir_reautenticacion_con_codigo
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.dependencias import adaptador_de_correo
from abasto_api.cuentas.baja import eliminar_cuenta
from abasto_api.cuentas.sesion import auditar_en_cada_empresa, leer_empresas
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_CAMPO
from abasto_api.esquemas.cuentas import AceptarTerminos, CambiarNombre, CuentaEliminada, UsuarioSalida
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion as AccionPermiso
from abasto_api.revision_fila import RespuestaEditable, comprobar_revision, exigir_if_match

enrutador = APIRouter(prefix="/usuarios/yo", tags=["usuarios"])

_USUARIO = text("SELECT id, correo, nombre, es_super_admin, revision FROM abasto.usuario WHERE id = app.usuario_actual()")
_BLOQUEAR_TERMINOS = text("SELECT terminos_version FROM abasto.usuario WHERE id = app.usuario_actual() FOR UPDATE")
_ACEPTAR_TERMINOS = text(
    "UPDATE abasto.usuario SET terminos_version = :version, terminos_aceptados_en = now() "
    "WHERE id = app.usuario_actual() RETURNING terminos_aceptados_en"
)
_BLOQUEAR_REVISION = text("SELECT revision, nombre FROM abasto.usuario WHERE id = app.usuario_actual() FOR UPDATE")
_CAMBIAR_NOMBRE = text("SELECT app.cambiar_nombre_usuario(app.usuario_actual(), :nombre)")

_contexto_de_baja = contexto_de_usuario_con_terminos_pendientes
"""`eliminar` y `aceptar_terminos` responden aunque los términos estén pendientes (07 RF-API-002.CA5)."""


async def exigir_que_no_sea_super_admin(solicitud: Request) -> None:
    """403 `SIN_PERMISO` si la cuenta es de super-admin: no se elimina desde el perfil."""
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    if identidad.es_super_admin:
        raise ErrorAbasto(
            CodigoError.SIN_PERMISO,
            mensaje="Una cuenta de super-admin no se elimina desde el perfil.",
            detalle={"accion": AccionPermiso.CUENTA_PROPIA.value},
        )


@enrutador.post("/aceptar_terminos", status_code=200, response_model=UsuarioSalida, response_class=RespuestaEditable)
async def aceptar_terminos(
    solicitud: Request,
    identidad: Annotated[ContextoSolicitud, Depends(contexto_de_usuario_con_terminos_pendientes)],
    _clave: Annotated[ClaveRegistrada, Depends(con_idempotencia(contexto_de_usuario_con_terminos_pendientes))],
    datos: AceptarTerminos,
) -> UsuarioSalida:
    """Acepta los términos vigentes. Con la versión que ya tiene, responde 200 sin escribir ni auditar."""
    vigente = identidad.terminos_version_vigente
    if datos.terminos_version != vigente:
        raise ErrorAbasto(
            CodigoError.VALIDACION,
            campos=[
                CampoInvalido(
                    campo="terminos_version",
                    codigo=CodigoCampo.VALOR_NO_PERMITIDO,
                    mensaje=MENSAJE_POR_CAMPO[CodigoCampo.VALOR_NO_PERMITIDO],
                )
            ],
        )
    aceptados_en: datetime | None = None
    async with abrir_transaccion(solicitud, identidad) as sesion:
        anterior = (await sesion.execute(_BLOQUEAR_TERMINOS)).scalar_one()
        if faltan_terminos(anterior, vigente):  # nunca vuelve a una versión anterior a la que ya aceptó
            aceptados_en = (await sesion.execute(_ACEPTAR_TERMINOS, {"version": vigente})).scalar_one()
        usuario = UsuarioSalida.model_validate((await sesion.execute(_USUARIO)).one())
    if aceptados_en is not None:
        motor = solicitud.app.state.motores.api
        await auditar_en_cada_empresa(
            motor,
            identidad,
            await leer_empresas(motor, identidad),
            Accion.USUARIO_TERMINOS_ACEPTADOS,
            identidad.usuario_id,
            {"terminos_version": anterior},
            {"terminos_version": vigente, "terminos_aceptados_en": aceptados_en},
        )
    return usuario


@enrutador.patch("", status_code=200, response_model=UsuarioSalida, response_class=RespuestaEditable)
async def cambiar_nombre(
    solicitud: Request,
    identidad: Annotated[ContextoSolicitud, Depends(contexto_de_usuario)],
    revision: Annotated[int, Depends(exigir_if_match)],
    datos: CambiarNombre,
) -> UsuarioSalida:
    """Cambia el nombre en todas las empresas (lo aplica `app.cambiar_nombre_usuario`, que escribe en Better Auth)."""
    async with abrir_transaccion(solicitud, identidad) as sesion:
        actual = (await sesion.execute(_BLOQUEAR_REVISION)).one()
        comprobar_revision(actual.revision, revision)
        if actual.nombre != datos.nombre:
            await sesion.execute(_CAMBIAR_NOMBRE, {"nombre": datos.nombre})
        usuario = UsuarioSalida.model_validate((await sesion.execute(_USUARIO)).one())
    if actual.nombre != datos.nombre:
        motor = solicitud.app.state.motores.api
        await auditar_en_cada_empresa(
            motor,
            identidad,
            await leer_empresas(motor, identidad),
            Accion.USUARIO_NOMBRE_CAMBIADO,
            identidad.usuario_id,
            None,
            {"campos": ["nombre"]},  # 06 RF-SEG-023.CA4: la auditoría no guarda nombres
        )
    return usuario


@enrutador.post(
    "/eliminar",
    status_code=202,
    response_model=CuentaEliminada,
    dependencies=[
        Depends(_contexto_de_baja),
        Depends(exigir_que_no_sea_super_admin),
        Depends(exigir_reautenticacion_con_codigo()),
    ],
)
async def eliminar(
    solicitud: Request,
    identidad: Annotated[ContextoSolicitud, Depends(_contexto_de_baja)],
    _clave: Annotated[ClaveRegistrada, Depends(con_idempotencia(_contexto_de_baja))],
    correo: Annotated[AdaptadorCorreo, Depends(adaptador_de_correo)],
) -> CuentaEliminada:
    """Elimina la cuenta: avisa al correo original, anonimiza a la persona y cierra sus sesiones (01 RF-PLAT-008)."""
    return await eliminar_cuenta(solicitud.app.state.motores.api, identidad, correo)
