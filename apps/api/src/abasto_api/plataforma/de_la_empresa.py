"""Lo que la empresa hace con la plataforma: pedir el plan Pago y seguirlo (01 RF-PLAT-070, 071) y decidir sobre el acceso de
soporte (01 RF-PLAT-090). Corre en la transacción de empresa de la ruta: la RLS limita todo a la empresa del contexto.

TODO(definitiva): avisos y correo de confirmación con `enlace_agenda_externa` (RF-PLAT-070.CA2), la 2FA al autorizar el acceso
(RF-PLAT-090.CA2, B10) y el vencimiento por el trabajador (RF-ADM-040.CA5, RF-ADM-042.CA2).
"""

from typing import Any, Final
from uuid import UUID

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.planes import PLAN_DE_INTEGRACION, es_plan_sin_pago, plan_efectivo
from abasto_api.plataforma.panel import ABIERTAS, SOPORTE_DURACION_MAX_HORAS

ORDEN_DE_ALCANCE: Final = {"lectura": 0, "lectura_escritura": 1}

_MIS_SOLICITUDES = text(
    """
    SELECT id, estado, origen, plan_codigo, contacto_nombre, contacto_correo, contacto_telefono, sucursales_estimadas,
           fecha_llamada,
           notas_cliente, creado_en, estado_cambiado_en, revision
      FROM abasto.solicitud_plan_pago ORDER BY creado_en DESC
    """
)
_MIS_ACCESOS = text(
    """
    SELECT id, estado, alcance, motivo, duracion_horas, solicitud_vence_en, autorizado_en, vence_en, terminado_en, creado_en,
           revision, (estado = 'autorizado' AND vence_en > now()) AS vigente,
           (SELECT count(*) FROM abasto.auditoria au WHERE au.acceso_soporte_id = a.id AND au.accion = 'soporte.lectura')
               AS lecturas
      FROM abasto.acceso_soporte a ORDER BY creado_en DESC
    """
)


async def mis_solicitudes(sesion: AsyncSession) -> list[dict[str, Any]]:
    """Sin las `notas` internas del fundador (07)."""
    return [dict(f) for f in (await sesion.execute(_MIS_SOLICITUDES)).mappings()]


async def puede_pedir_pago(sesion: AsyncSession) -> bool:
    estado = (await sesion.execute(text("SELECT estado FROM abasto.empresa WHERE id = app.empresa_actual()"))).scalar()
    efectivo = await plan_efectivo(sesion)
    return estado == "activa" and es_plan_sin_pago(efectivo.codigo_asignado)


async def crear_solicitud(
    sesion: AsyncSession,
    *,
    contacto_nombre: str,
    contacto_correo: str,
    contacto_telefono: str | None,
    sucursales_estimadas: int | None,
    notas_cliente: str | None,
    plan_codigo: str = PLAN_DE_INTEGRACION,
) -> UUID:
    """01 RF-PLAT-070.CA1, CA4 y CA5. `plan_codigo` es el plan que eligió: "1 sucursal" o "Multisucursal" (17-11-2026)."""
    if not await puede_pedir_pago(sesion):
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Tu empresa no puede pedir el plan Pago ahora.")
    await sesion.execute(text("SELECT id FROM abasto.empresa WHERE id = app.empresa_actual() FOR UPDATE"))
    abierta = (
        await sesion.execute(
            text("SELECT id, estado FROM abasto.solicitud_plan_pago WHERE estado = ANY(:a)"), {"a": list(ABIERTAS)}
        )
    ).first()
    if abierta is not None:
        raise ErrorAbasto(
            CodigoError.SOLICITUD_ABIERTA,
            mensaje="Tu empresa ya tiene una solicitud de plan Pago en curso.",
            detalle={"solicitud_id": str(abierta.id), "estado": abierta.estado},
        )
    nueva: UUID = (
        await sesion.execute(
            text(
                """
                INSERT INTO abasto.solicitud_plan_pago
                    (estado, origen, plan_codigo, contacto_nombre, contacto_correo, contacto_telefono, sucursales_estimadas,
                     notas_cliente)
                VALUES ('solicitada', 'desde_abasto', :plan, :nombre, :correo, :telefono, :sucursales, :notas)
                RETURNING id
                """
            ),
            {
                "nombre": contacto_nombre,
                "correo": contacto_correo,
                "telefono": contacto_telefono,
                "sucursales": sucursales_estimadas,
                "notas": notas_cliente,
                "plan": plan_codigo,
            },
        )
    ).scalar_one()
    await registrar_auditoria(
        sesion,
        Accion.SOLICITUD_PLAN_CREADA,
        "solicitud_plan_pago",
        nueva,
        None,
        {"id": nueva, "estado": "solicitada", "origen": "desde_abasto", "plan_codigo": plan_codigo},
    )
    return nueva


async def _fila(sesion: AsyncSession, tabla: str, fila_id: UUID) -> RowMapping:
    fila = (
        (await sesion.execute(text(f"SELECT * FROM abasto.{tabla} WHERE id = :id FOR UPDATE"), {"id": fila_id}))
        .mappings()
        .first()
    )
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


async def retirar_solicitud(sesion: AsyncSession, solicitud_id: UUID, usuario_id: UUID) -> RowMapping:
    """01 RF-PLAT-071.CA2 y CA3: solo antes de `integrando`."""
    fila = await _fila(sesion, "solicitud_plan_pago", solicitud_id)
    if fila["estado"] not in ("solicitada", "llamada_agendada"):
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA,
            mensaje="Ya estamos configurando tu cuenta. Si ya no quieres seguir, escríbenos.",
        )
    await sesion.execute(
        text(
            "UPDATE abasto.solicitud_plan_pago SET estado = 'descartada', motivo_descarte = 'retirada_por_cliente', "
            "descartada_en = now(), descartada_por = :u, estado_cambiado_en = now() WHERE id = :id"
        ),
        {"u": usuario_id, "id": solicitud_id},
    )
    await registrar_auditoria(
        sesion,
        Accion.SOLICITUD_PLAN_ESTADO_CAMBIADO,
        "solicitud_plan_pago",
        solicitud_id,
        {"id": solicitud_id, "estado": fila["estado"]},
        {"id": solicitud_id, "estado": "descartada"},
        {"motivo_descarte": "retirada_por_cliente"},
    )
    return fila


async def mis_accesos(sesion: AsyncSession) -> list[dict[str, Any]]:
    return [dict(f) for f in (await sesion.execute(_MIS_ACCESOS)).mappings()]


def _validar_duracion(horas: int) -> None:
    if not 1 <= horas <= SOPORTE_DURACION_MAX_HORAS:
        raise ErrorAbasto(CodigoError.DURACION_FUERA_DE_RANGO, mensaje="La duración va de 1 hora a 30 días.")


async def autorizar(
    sesion: AsyncSession, acceso_id: UUID, usuario_id: UUID, alcance: str | None, duracion_horas: int | None
) -> None:
    """01 RF-PLAT-090.CA2: puede bajar el alcance y acortar la duración, nunca subirlos."""
    fila = await _fila(sesion, "acceso_soporte", acceso_id)
    if fila["estado"] != "solicitado":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Este pedido ya no espera respuesta.")
    alcance = alcance or fila["alcance"]
    horas = duracion_horas or fila["duracion_horas"]
    if ORDEN_DE_ALCANCE[alcance] > ORDEN_DE_ALCANCE[fila["alcance"]] or horas > fila["duracion_horas"]:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Puedes achicar el alcance o la duración, pero no agrandarlos.")
    _validar_duracion(horas)
    await sesion.execute(
        text(
            "UPDATE abasto.acceso_soporte SET estado = 'autorizado', alcance = :alcance, duracion_horas = :horas, "
            "autorizado_por = :u, autorizado_en = now(), vence_en = now() + make_interval(hours => :horas) WHERE id = :id"
        ),
        {"alcance": alcance, "horas": horas, "u": usuario_id, "id": acceso_id},
    )
    await registrar_auditoria(
        sesion,
        Accion.ACCESO_SOPORTE_AUTORIZADO,
        "acceso_soporte",
        acceso_id,
        {"id": acceso_id, "estado": "solicitado"},
        {"id": acceso_id, "estado": "autorizado", "alcance": alcance, "duracion_horas": horas},
    )


async def dar_acceso_directo(sesion: AsyncSession, usuario_id: UUID, alcance: str, duracion_horas: int, motivo: str) -> UUID:
    """01 RF-PLAT-090.CA3: nace `autorizado`, sin pedido previo."""
    _validar_duracion(duracion_horas)
    abierto = await sesion.execute(
        text("SELECT 1 FROM abasto.acceso_soporte WHERE estado = 'solicitado' OR (estado = 'autorizado' AND vence_en > now())")
    )
    if abierto.first() is not None:
        raise ErrorAbasto(
            CodigoError.ACCESO_SOPORTE_VIGENTE, mensaje="La empresa ya tiene un acceso de soporte pedido o vigente."
        )
    nuevo: UUID = (
        await sesion.execute(
            text(
                """
                INSERT INTO abasto.acceso_soporte
                    (estado, alcance, motivo, duracion_horas, autorizado_por, autorizado_en, vence_en)
                VALUES ('autorizado', :alcance, :motivo, :horas, :u, now(), now() + make_interval(hours => :horas))
                RETURNING id
                """
            ),
            {"alcance": alcance, "motivo": motivo, "horas": duracion_horas, "u": usuario_id},
        )
    ).scalar_one()
    await registrar_auditoria(
        sesion,
        Accion.ACCESO_SOPORTE_AUTORIZADO,
        "acceso_soporte",
        nuevo,
        None,
        {"id": nuevo, "estado": "autorizado", "alcance": alcance, "duracion_horas": duracion_horas},
    )
    return nuevo


async def rechazar(sesion: AsyncSession, acceso_id: UUID, usuario_id: UUID) -> None:
    fila = await _fila(sesion, "acceso_soporte", acceso_id)
    if fila["estado"] != "solicitado":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Este pedido ya no espera respuesta.")
    await sesion.execute(
        text("UPDATE abasto.acceso_soporte SET estado = 'rechazado', terminado_en = now(), terminado_por = :u WHERE id = :id"),
        {"u": usuario_id, "id": acceso_id},
    )
    await registrar_auditoria(
        sesion,
        Accion.ACCESO_SOPORTE_RECHAZADO,
        "acceso_soporte",
        acceso_id,
        {"id": acceso_id, "estado": "solicitado"},
        {"id": acceso_id, "estado": "rechazado"},
    )


async def revocar(sesion: AsyncSession, acceso_id: UUID, usuario_id: UUID) -> None:
    """01 RF-PLAT-090.CA5: desde la siguiente petición el super-admin ya no entra."""
    fila = await _fila(sesion, "acceso_soporte", acceso_id)
    if fila["estado"] != "autorizado":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Este acceso no está autorizado.")
    await sesion.execute(
        text("UPDATE abasto.acceso_soporte SET estado = 'revocado', terminado_en = now(), terminado_por = :u WHERE id = :id"),
        {"u": usuario_id, "id": acceso_id},
    )
    await registrar_auditoria(
        sesion,
        Accion.ACCESO_SOPORTE_REVOCADO,
        "acceso_soporte",
        acceso_id,
        {"id": acceso_id, "estado": "autorizado"},
        {"id": acceso_id, "estado": "revocado"},
    )
