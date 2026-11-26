"""Pedir y cancelar el borrado de una empresa (01 RF-PLAT-081, RF-PLAT-082 y RF-ADM-021; 00 §6.7).

Lo usan las rutas de la empresa (su Administrador) y las del panel (el super-admin, a pedido escrito). Las dos dejan la empresa
`por_eliminar` con su plazo (`eliminacion_gracia_dias_corridos`); aquí no se borra nada: eso es solo del trabajador
(`trabajos.borrado_empresa`), con el plazo cumplido.

El plazo no depende de este código: en la base, el disparador `empresa_vigilar_eliminacion` pone el instante del pedido, aplica
el piso y no deja adelantar la fecha.

Los avisos salen por correo (`correos_ciclo.envios_del_borrado`) y no por la bandeja: mientras está por eliminar nadie de la
empresa entra a ella.
"""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.bd.adaptador import contexto_vigente, sesion_de_empresa, sesion_de_plataforma
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.registros import obtener_registrador
from abasto_api.revision_fila import comprobar_revision
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo, contexto_de_trabajo

MENSAJE_NOMBRE = "El nombre no coincide. Escríbelo tal como aparece."
MENSAJE_PLAZO = "El plazo para cancelar terminó."
MENSAJE_SOLO_SUPER_ADMIN = "Tu empresa estaba suspendida antes de este pedido. Escríbenos para cancelar el borrado."

_FILA = text(
    "SELECT id, nombre_fantasia, estado, estado_antes_de_eliminar, eliminacion_pedida_en, eliminacion_programada_en, revision, "
    "motivo_suspension, eliminacion_programada_en <= now() AS plazo_vencido, "
    "greatest(7, (app.configuracion_vigente('eliminacion_gracia_dias_corridos') #>> '{}')::int) AS gracia_dias, "
    "(app.configuracion_vigente('retencion_respaldo_dias_corridos') #>> '{}')::int AS respaldo_dias, "
    "now() + make_interval(days => greatest(7, (app.configuracion_vigente('eliminacion_gracia_dias_corridos') #>> '{}')::int)) "
    "AS fecha_si_se_pide_ahora FROM abasto.empresa WHERE id = :id"
)
_FILA_BLOQUEADA = text(f"{_FILA.text} FOR UPDATE")
_PROGRAMAR = text(
    "UPDATE abasto.empresa SET estado = 'por_eliminar', estado_antes_de_eliminar = estado, eliminacion_pedida_en = now(), "
    "eliminacion_pedida_por = app.usuario_actual(), eliminacion_pedida_por_tipo = :tipo, "
    "eliminacion_programada_en = now() + make_interval(days => :dias) WHERE id = :id RETURNING eliminacion_programada_en"
)
_CANCELAR = text(
    "UPDATE abasto.empresa SET estado = 'activa', estado_antes_de_eliminar = NULL, eliminacion_pedida_en = NULL, "
    "eliminacion_pedida_por = NULL, eliminacion_pedida_por_tipo = NULL, eliminacion_programada_en = NULL WHERE id = :id"
)
_REVOCAR_ACCESOS = text(
    "UPDATE abasto.acceso_soporte SET estado = 'revocado', terminado_en = now() "
    "WHERE empresa_id = :id AND estado = 'autorizado' RETURNING id"
)


async def leer(sesion: AsyncSession, empresa_id: UUID, *, bloquear: bool = False) -> RowMapping:
    """La empresa con su borrado programado y los plazos vigentes; 404 si el contexto no la ve o ya fue eliminada."""
    fila = (await sesion.execute(_FILA_BLOQUEADA if bloquear else _FILA, {"id": empresa_id})).mappings().first()
    if fila is None or fila["estado"] == "eliminada":
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


async def programar(
    sesion: AsyncSession,
    empresa_id: UUID,
    confirmacion_nombre: str,
    revision: int,
    *,
    tipo: str,
    detalle: dict[str, Any],
) -> datetime:
    """`activa | suspendida -> por_eliminar`. `tipo` es `administrador` o `super_admin`. Devuelve cuándo se borraría."""
    fila = await leer(sesion, empresa_id, bloquear=True)
    comprobar_revision(int(fila["revision"]), revision)
    if fila["estado"] not in ("activa", "suspendida"):
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="El borrado de esta empresa ya está programado.")
    if confirmacion_nombre != fila["nombre_fantasia"]:
        raise ErrorAbasto(CodigoError.NOMBRE_NO_COINCIDE, mensaje=MENSAJE_NOMBRE)
    sin_empresa = contexto_vigente(sesion).es_plataforma
    programada: datetime = (
        await sesion.execute(_PROGRAMAR, {"id": empresa_id, "tipo": tipo, "dias": int(fila["gracia_dias"])})
    ).scalar_one()
    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_BORRADO_PROGRAMADO,
        "empresa",
        empresa_id,
        {"estado": fila["estado"]},
        {"estado": "por_eliminar", "eliminacion_programada_en": programada, "eliminacion_pedida_por_tipo": tipo},
        {"empresa_id": str(empresa_id)} | detalle,
        sin_empresa=sin_empresa,
    )
    # 01 RF-PLAT-080.CA5: todo acceso de soporte vigente se corta en la misma transacción.
    for (acceso_id,) in (await sesion.execute(_REVOCAR_ACCESOS, {"id": empresa_id})).all():
        await registrar_auditoria(
            sesion,
            Accion.ACCESO_SOPORTE_REVOCADO,
            "acceso_soporte",
            acceso_id,
            {"estado": "autorizado"},
            {"estado": "revocado"},
            {"empresa_id": str(empresa_id), "motivo": "empresa_por_eliminar"},
            sin_empresa=sin_empresa,
        )
    return programada


async def cancelar(sesion: AsyncSession, empresa_id: UUID, revision: int, detalle: dict[str, Any]) -> str:
    """`por_eliminar -> activa`, y de vuelta a `suspendida` si lo estaba (solo el super-admin). Devuelve el estado final."""
    fila = await leer(sesion, empresa_id, bloquear=True)
    comprobar_revision(int(fila["revision"]), revision)
    if fila["estado"] != "por_eliminar":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Esta empresa no tiene un borrado programado.")
    if fila["plazo_vencido"]:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=MENSAJE_PLAZO)
    plataforma = contexto_vigente(sesion).es_plataforma
    vuelve_suspendida = fila["estado_antes_de_eliminar"] == "suspendida"
    if vuelve_suspendida and not plataforma:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=MENSAJE_SOLO_SUPER_ADMIN)
    await sesion.execute(_CANCELAR, {"id": empresa_id})
    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_BORRADO_CANCELADO,
        "empresa",
        empresa_id,
        {"estado": "por_eliminar", "eliminacion_programada_en": fila["eliminacion_programada_en"]},
        {"estado": "activa", "eliminacion_programada_en": None},
        {"empresa_id": str(empresa_id)} | detalle,
        sin_empresa=plataforma,
    )
    if not vuelve_suspendida:
        return "activa"
    # 01 RF-PLAT-082.CA3: pedir y cancelar no salta la suspensión; el motivo nunca se borró.
    await sesion.execute(text("UPDATE abasto.empresa SET estado = 'suspendida' WHERE id = :id"), {"id": empresa_id})
    await registrar_auditoria(
        sesion,
        Accion.EMPRESA_SUSPENDIDA,
        "empresa",
        empresa_id,
        {"estado": "activa"},
        {"estado": "suspendida", "motivo_suspension": fila["motivo_suspension"]},
        {"empresa_id": str(empresa_id), "motivo": "borrado_cancelado"},
        sin_empresa=True,
    )
    return "suspendida"


_ABRIR_ALERTA = text(
    "INSERT INTO abasto.alerta_plataforma (empresa_id, tipo, detalle) VALUES (app.empresa_actual(), :tipo, '{}'::jsonb) "
    "ON CONFLICT DO NOTHING"
)
_CERRAR_ALERTAS = text(
    "UPDATE abasto.alerta_plataforma SET estado = 'atendida', atendida_en = now(), nota = 'Cerrada: se canceló el borrado' "
    "WHERE empresa_id = app.empresa_actual() AND estado = 'abierta' AND tipo IN ('borrado_solicitado', 'borrado_fallido')"
)
_VENCER_SOLICITUDES = text(
    "UPDATE abasto.acceso_soporte SET estado = 'vencido', terminado_en = now() "
    "WHERE empresa_id = app.empresa_actual() AND estado = 'solicitado' RETURNING id"
)
_ESTADO = text("SELECT estado FROM abasto.empresa WHERE id = app.empresa_actual()")


async def ajustar_como_sistema(motor: AsyncEngine, empresa_id: UUID, traza: str | None = None) -> None:
    """Deja la alerta del panel y los pedidos de soporte como corresponde al estado de la empresa. Repetirlo no cambia nada.

    Va aparte, con el contexto `sistema` de la empresa: la RLS no deja a un Administrador tocar `alerta_plataforma`, ni a la
    plataforma vencer un pedido de soporte. El trabajador lo repite en cada pasada.
    """
    async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, traza or str(uuid4()), None)) as sesion:
        estado = (await sesion.execute(_ESTADO)).scalar()
        if estado in ("activa", "suspendida"):
            await sesion.execute(_CERRAR_ALERTAS)
            return
        if estado != "por_eliminar":
            return
        await sesion.execute(_ABRIR_ALERTA, {"tipo": "borrado_solicitado"})
        for (acceso_id,) in (await sesion.execute(_VENCER_SOLICITUDES)).all():
            await registrar_auditoria(
                sesion,
                Accion.ACCESO_SOPORTE_VENCIDO,
                "acceso_soporte",
                acceso_id,
                {"estado": "solicitado"},
                {"estado": "vencido"},
                {"motivo": "empresa_por_eliminar"},
            )


async def ajustar_sin_fallar(motor: AsyncEngine, empresa_id: UUID, traza: str) -> None:
    """`ajustar_como_sistema` después de confirmar el cambio: si falla, el cambio ya quedó y el trabajador lo repite."""
    try:
        await ajustar_como_sistema(motor, empresa_id, traza)
    except Exception as error:  # noqa: BLE001 -- el pedido ya está confirmado
        obtener_registrador("api").error(f"no se ajustaron la alerta y los accesos del borrado ({type(error).__name__})")
        capturar_excepcion(error)


HORAS_DE_ATRASO = 24
"""06 RF-SEG-028.CA1: el borrado corre dentro de las 24 horas siguientes al plazo; pasado eso, el panel lo ve."""
_ATRASADAS = text(
    "SELECT id FROM abasto.empresa WHERE estado = 'por_eliminar' "
    "AND eliminacion_programada_en < now() - make_interval(hours => :horas) ORDER BY id"
)


async def alertar_atrasados(motor: AsyncEngine, traza: str) -> int:
    """Abre `borrado_fallido` para cada empresa que debió borrarse hace más de 24 horas y sigue ahí. Devuelve cuántas son.

    No depende del trabajo que borra (puede estar detenido): la corre un trabajo aparte y también la API al abrir el panel.
    """
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(traza)) as sesion:
        atrasadas = [UUID(str(f.id)) for f in await sesion.execute(_ATRASADAS, {"horas": HORAS_DE_ATRASO})]
    for empresa_id in atrasadas:
        async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, traza, None)) as sesion:
            await sesion.execute(_ABRIR_ALERTA, {"tipo": "borrado_fallido"})
    if atrasadas:
        obtener_registrador("trabajador").error(f"borrado de empresas atrasado: {len(atrasadas)}")
    return len(atrasadas)


async def alertar_atrasados_sin_fallar(motor: AsyncEngine, traza: str) -> None:
    """`alertar_atrasados` para quien solo pasaba por ahí (el panel): si falla, queda en el monitoreo y el panel abre igual."""
    try:
        await alertar_atrasados(motor, traza)
    except Exception as error:  # noqa: BLE001 -- el panel no se cae por una alerta
        capturar_excepcion(error)
