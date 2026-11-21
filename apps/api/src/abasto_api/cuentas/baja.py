"""La baja de la cuenta de la persona (01 RF-PLAT-008; 07 RF-API-008, `POST /api/v1/usuarios/yo/eliminar`; Tarea 10 de B1).

El orden es el de las decisiones del plan: 1) lee sus empresas; 2) rechaza la baja si es el único Administrador activo de alguna;
3) avisa al correo original (antes de borrar, porque después la cuenta queda anonimizada); 4) deja `usuario.eliminado` en la
auditoría de cada empresa; 5) borra la cuenta con `app.borrar_cuenta_usuario`, que conserva el `id`, anonimiza el nombre y el
correo, desactiva las membresías y escribe la fila de plataforma.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.auditoria.acciones import Accion
from abasto_api.autenticacion.contexto import ContextoSolicitud
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, sesion_de_empresa
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.mensaje import ErrorCorreo, MensajeCorreo
from abasto_api.correo.plantillas import renderizar
from abasto_api.cuentas.sesion import auditar_en_cada_empresa, contexto_de_usuario_de, leer_empresas
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.errores.base_datos import traducir_error_bd
from abasto_api.esquemas.cuentas import CuentaEliminada, EmpresaDelUsuario
from abasto_api.solicitud import solicitud_o_nueva

ESTADOS_CON_ADMINISTRADOR = frozenset({"activa", "suspendida", "por_eliminar"})
"""Las empresas que no pueden quedar sin Administrador (00 §6.7)."""

_CUENTA = text("SELECT correo, nombre FROM abasto.usuario WHERE id = app.usuario_actual()")
_ADMINISTRADORES_ACTIVOS = text(
    "SELECT usuario_id FROM abasto.membresia WHERE empresa_id = app.empresa_actual() AND rol = 'administrador' "
    "AND estado = 'activa' FOR UPDATE"
)
_BORRAR = text("SELECT app.borrar_cuenta_usuario(app.usuario_actual())")
_OLVIDAR_DISPOSITIVOS = text("DELETE FROM abasto.dispositivo_conocido WHERE usuario_id = app.usuario_actual()")
"""Ley 21.719: las huellas de los navegadores se borran con la cuenta (también las purga `correo.diario`)."""
_ELIMINADO_EN = text("SELECT eliminado_en FROM abasto.usuario WHERE id = app.usuario_actual()")


def _ultimo_administrador(empresa: EmpresaDelUsuario) -> ErrorAbasto:
    return ErrorAbasto(
        CodigoError.ULTIMO_ADMINISTRADOR,
        mensaje=(
            f"Antes de eliminar tu cuenta, nombra a otro Administrador en {empresa.nombre_fantasia} "
            "o pide el borrado de la empresa."
        ),
        detalle={"empresa_id": str(empresa.empresa_id)},
    )


def _contexto_de_administrador(identidad: ContextoSolicitud, empresa: EmpresaDelUsuario) -> ContextoC7:
    return ContextoC7(
        empresa_id=empresa.empresa_id,
        usuario_id=identidad.usuario_id,
        rol=RolContexto.ADMINISTRADOR,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
        actor_tipo=ActorTipo.USUARIO,
        solicitud_id=solicitud_o_nueva(),
    )


async def _empresa_donde_es_el_ultimo(
    motor: AsyncEngine, identidad: ContextoSolicitud, empresas: list[EmpresaDelUsuario]
) -> EmpresaDelUsuario | None:
    """La primera empresa donde la persona es el único Administrador activo; `empresas` ya viene ordenada (`clave_alfabetica`)."""
    for empresa in empresas:
        if empresa.rol != RolContexto.ADMINISTRADOR or empresa.estado not in ESTADOS_CON_ADMINISTRADOR:
            continue
        async with sesion_de_empresa(motor, _contexto_de_administrador(identidad, empresa)) as sesion:
            administradores = (await sesion.execute(_ADMINISTRADORES_ACTIVOS)).all()
        if len(administradores) <= 1:
            return empresa
    return None


async def _avisar_al_correo_original(correo: AdaptadorCorreo, usuario_id: UUID, direccion: str, nombre: str | None) -> None:
    """Envía «Tu cuenta de Abasto fue eliminada». Si no sale, 503 `SERVICIO_NO_DISPONIBLE` (`correo`) y no cambia nada."""
    asunto, texto_plano, html = renderizar("cuenta_eliminada", {"nombre": nombre or ""})
    mensaje = MensajeCorreo(
        plantilla="cuenta_eliminada",
        destinatario=direccion,
        asunto=asunto,
        texto=texto_plano,
        html=html,
        entidad="usuario",
        entidad_id=usuario_id,
    )
    try:
        await correo.enviar(mensaje)
    except ErrorCorreo as error:  # solo lleva su código (nunca la dirección): el monitoreo lo ve; lo demás llega como 500
        raise ErrorAbasto(CodigoError.SERVICIO_NO_DISPONIBLE, detalle={"servicio": "correo"}, alertar=True) from error


async def eliminar_cuenta(motor: AsyncEngine, identidad: ContextoSolicitud, correo: AdaptadorCorreo) -> CuentaEliminada:
    """Da de baja la cuenta de `identidad`. Lanza 409 `ULTIMO_ADMINISTRADOR` o 503 `SERVICIO_NO_DISPONIBLE` (`correo`)."""
    empresas = await leer_empresas(motor, identidad)
    ultima = await _empresa_donde_es_el_ultimo(motor, identidad, empresas)
    if ultima is not None:
        raise _ultimo_administrador(ultima)

    async with sesion_de_empresa(motor, contexto_de_usuario_de(identidad)) as sesion:
        cuenta = (await sesion.execute(_CUENTA)).one()
    await _avisar_al_correo_original(correo, identidad.usuario_id, cuenta.correo, cuenta.nombre)

    await auditar_en_cada_empresa(
        motor, identidad, empresas, Accion.USUARIO_ELIMINADO, identidad.usuario_id, None, {"eliminado": True}
    )

    eliminado_en: datetime
    try:
        async with sesion_de_empresa(motor, contexto_de_usuario_de(identidad)) as sesion:
            await sesion.execute(_OLVIDAR_DISPOSITIVOS)
            await sesion.execute(_BORRAR)
            eliminado_en = (await sesion.execute(_ELIMINADO_EN)).scalar_one()
    except DBAPIError as error:  # dos Administradores que se dan de baja a la vez: lo rechaza el disparador diferido
        if traducir_error_bd(error).codigo is CodigoError.ULTIMO_ADMINISTRADOR:
            raise _ultimo_administrador(await _primera_de_administrador(empresas)) from None
        raise
    return CuentaEliminada(usuario_id=identidad.usuario_id, eliminado_en=eliminado_en)


async def _primera_de_administrador(empresas: list[EmpresaDelUsuario]) -> EmpresaDelUsuario:
    """La primera empresa de la lista donde la persona es Administrador (el disparador no dice cuál falló)."""
    for empresa in empresas:
        if empresa.rol == RolContexto.ADMINISTRADOR and empresa.estado in ESTADOS_CON_ADMINISTRADOR:
            return empresa
    raise ErrorAbasto(CodigoError.ULTIMO_ADMINISTRADOR, mensaje="Tu empresa necesita al menos un Administrador activo.")
