"""Lo que la empresa hace con la plataforma: pedir el plan Pago y seguirlo (01 RF-PLAT-070, 071) y decidir sobre el acceso de
soporte (01 RF-PLAT-090). Corre en la transacción de empresa de la ruta: la RLS limita todo a la empresa del contexto.

TODO(definitiva): avisos y correo de confirmación con `enlace_agenda_externa` (RF-PLAT-070.CA2), la 2FA al autorizar el acceso
(RF-PLAT-090.CA2, B10) y el vencimiento por el trabajador (RF-ADM-040.CA5, RF-ADM-042.CA2).
"""

import json
from datetime import UTC, date, datetime
from typing import Any, Final, Literal
from uuid import UUID, uuid4

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.planes import (
    FILA_PLAN_ASIGNADO,
    PLAN_DE_INTEGRACION,
    PLANES_CON_INTEGRACION,
    PLANES_OFRECIDOS,
    CanceladoQueCorre,
    activar_plan_pago,
    cancelado_que_cerro,
    es_plan_sin_pago,
    hubo_factura_desde,
    plan_efectivo,
)
from abasto_api.plataforma import agenda, cobro, precios
from abasto_api.plataforma.panel import ABIERTAS, validar_duracion_soporte, vencer_accesos
from abasto_api.privacidad import contiene_correo
from abasto_api.trabajos.correos_ciclo import NOMBRE_PLAN

ORDEN_DE_ALCANCE: Final = {"lectura": 0, "lectura_escritura": 1}

_MIS_SOLICITUDES = text(
    """
    SELECT id, estado, origen, plan_codigo, contacto_nombre, contacto_correo, contacto_telefono, sucursales_estimadas,
           fecha_llamada, notas_cliente, creado_en, estado_cambiado_en, revision, periodicidad, condiciones,
           transferencia_confirmar_antes_de, transferencia_confirmada_en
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
    """Sin un plan de pago, o con uno que ya canceló y todavía corre: puede cambiarse sin esperar (spec 2026-12-16)."""
    estado = (await sesion.execute(text("SELECT estado FROM abasto.empresa WHERE id = app.empresa_actual()"))).scalar()
    efectivo = await plan_efectivo(sesion)
    return estado == "activa" and (es_plan_sin_pago(efectivo.codigo_asignado) or efectivo.termina_en is not None)


async def _exigir_que_pueda_pedir(sesion: AsyncSession, plan_codigo: str, mensaje: str) -> None:
    """409 si la empresa no puede pedir `plan_codigo`. Bloquea la empresa antes de mirar: arrepentirse de cancelar y pedir otro
    plan a la vez no pueden pasar los dos."""
    await sesion.execute(text("SELECT id FROM abasto.empresa WHERE id = app.empresa_actual() FOR UPDATE"))
    if not await puede_pedir_pago(sesion):
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=mensaje)
    actual = await plan_efectivo(sesion)
    if actual.termina_en is None:
        return
    if plan_codigo == actual.codigo_asignado:
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA,
            mensaje="Ese es el plan que cancelaste y todavía está activo: para conservarlo, elige «Seguir con mi plan».",
        )
    if plan_codigo not in PLANES_CON_INTEGRACION:  # se activa al contratar: cortaría los días que ya pagó
        ultimo_dia = cobro.ultimo_dia_antes_de(actual.termina_en)
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA,
            mensaje=f"Tu plan actual sigue pagado hasta el {ultimo_dia:%d-%m-%Y}. Puedes contratar este desde el día siguiente.",
        )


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
    await _exigir_que_pueda_pedir(sesion, plan_codigo, "Tu empresa no puede pedir el plan Pago ahora.")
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


Periodicidad = Literal["mensual", "anual"]


async def _abierta_o_error(sesion: AsyncSession, plan_codigo: str) -> None:
    await _exigir_que_pueda_pedir(sesion, plan_codigo, "Tu empresa no puede contratar un plan ahora.")
    abierta = (
        await sesion.execute(
            text("SELECT id, estado FROM abasto.solicitud_plan_pago WHERE estado = ANY(:a)"), {"a": list(ABIERTAS)}
        )
    ).first()
    if abierta is not None:
        raise ErrorAbasto(
            CodigoError.SOLICITUD_ABIERTA,
            mensaje="Tu empresa ya tiene una contratación en curso.",
            detalle={"solicitud_id": str(abierta.id), "estado": abierta.estado},
        )


async def contratar(
    sesion: AsyncSession,
    usuario_id: UUID,
    *,
    plan_codigo: str,
    periodicidad: Periodicidad,
    contacto_nombre: str,
    contacto_correo: str,
    contacto_telefono: str | None,
    sucursales_estimadas: int | None,
    fecha_puesta_en_marcha: date | None,
    notas_cliente: str | None,
) -> dict[str, Any]:
    """«Contratar» (01 RF-PLAT-073.CA4; decisión del fundador del 18-11-2026).

    «1 sucursal» queda activa al confirmar: la solicitud nace `activo`, el plan se asigna en la misma transacción con cobro por
    transferencia y el fundador tiene `transferencia_plazo_confirmacion_dias` para confirmar el pago (hoy no se ofrece en la web,
    cambio del fundador del 18-11-2026, pero la API lo admite). Premium (`pago`) y Corporativo nacen en `llamada_agendada` con la
    fecha de puesta en marcha elegida y siguen la integración de RF-PLAT-070 y RF-ADM-011; en Corporativo la carga de pedidos en
    los portales B2B se coordina en la puesta en marcha (TODO(definitiva): la carga real en portales).
    TODO(definitiva): precio en pesos con la UF del día al facturar; hoy `precio_acordado_clp` queda nulo y manda la UF.
    """
    if plan_codigo not in PLANES_OFRECIDOS:
        # Revisión 12-12-2026 #29: «1 sucursal» se activaba sola, sin pago ni fundador, y daba los límites de un plan pagado.
        # Hasta que el fundador lo vuelva a ofrecer (y defina cómo se activa), la API solo contrata lo que la web ofrece.
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Ese plan no se puede contratar desde Abasto. Escríbenos y lo vemos.")
    await _abierta_o_error(sesion, plan_codigo)
    condiciones = await precios.vigentes(sesion)
    # Sin precio fijado (Corporativo «a conversar»), la copia queda con `mensual_uf` nulo.
    precio_plan = dict(condiciones["precios"]["planes"].get(plan_codigo) or {"mensual_uf": None, "puesta_en_marcha_uf": 0})
    gratis = bool(precio_plan.get("puesta_en_marcha_gratis_anual")) and periodicidad == "anual"
    precio_plan["puesta_en_marcha_a_pagar_uf"] = 0 if gratis else precio_plan.get("puesta_en_marcha_uf", 0)
    precio_plan["iva_incluido"] = condiciones["precios"].get("iva_incluido", False)
    directo = plan_codigo not in PLANES_CON_INTEGRACION
    # Agenda propia (decisión del fundador del 20-11-2026, RF-PLAT-074): la solicitud nace `solicitada` y el cliente elige altiro
    # la hora de su reunión. La fecha suelta de antes se rechaza: dejaba la solicitud «agendada» sin reunión ni recordatorio.
    if not directo and fecha_puesta_en_marcha is not None:
        raise ErrorAbasto(
            CodigoError.VALIDACION, mensaje="La puesta en marcha se agenda eligiendo un horario en la agenda, no con una fecha."
        )
    agendada = False
    estado = "activo" if directo else "solicitada"
    plazo = int(condiciones["transferencia_plazo_confirmacion_dias"] or 5)
    nueva: UUID = (
        await sesion.execute(
            text(
                """
                INSERT INTO abasto.solicitud_plan_pago
                    (estado, origen, plan_codigo, contacto_nombre, contacto_correo, contacto_telefono, sucursales_estimadas,
                     notas_cliente, periodicidad, condiciones, fecha_llamada, agendada_en, activada_en,
                     transferencia_confirmar_antes_de)
                VALUES (:estado, 'desde_abasto', :plan, :nombre, :correo, :telefono, :sucursales, :notas, :periodicidad,
                        CAST(:condiciones AS jsonb), :fecha,
                        CASE WHEN :agendada THEN now() END,
                        CASE WHEN :directo THEN now() END,
                        CASE WHEN :directo THEN now() + make_interval(days => :plazo) END)
                RETURNING id
                """
            ),
            {
                "estado": estado,
                "plan": plan_codigo,
                "nombre": contacto_nombre,
                "correo": contacto_correo,
                "telefono": contacto_telefono,
                "sucursales": sucursales_estimadas,
                "notas": notas_cliente,
                "periodicidad": periodicidad,
                "condiciones": json.dumps(precio_plan),
                "fecha": None if directo else fecha_puesta_en_marcha,
                "directo": directo,
                "agendada": agendada,
                "plazo": plazo,
            },
        )
    ).scalar_one()
    await registrar_auditoria(
        sesion,
        Accion.SOLICITUD_PLAN_CREADA,
        "solicitud_plan_pago",
        nueva,
        None,
        {"id": nueva, "estado": estado, "origen": "desde_abasto", "plan_codigo": plan_codigo, "periodicidad": periodicidad},
    )
    if directo:
        empresa_id = (await sesion.execute(text("SELECT app.empresa_actual()"))).scalar_one()
        plan_id = await activar_plan_pago(
            sesion,
            empresa_id,
            activado_por=usuario_id,
            solicitud_plan_pago_id=nueva,
            precio_acordado_clp=None,
            forma_cobro="transferencia",
            limites_propios=None,
            motivo=f"Contratación directa ({periodicidad})",
            codigo=plan_codigo,
        )
        await registrar_auditoria(
            sesion,
            Accion.PLAN_ASIGNADO_CREADO,
            FILA_PLAN_ASIGNADO,
            plan_id,
            None,
            {"id": plan_id, "plan_codigo": plan_codigo, "forma_cobro": "transferencia", "periodicidad": periodicidad},
            {"solicitud_plan_pago_id": str(nueva)},
        )
    return {
        "id": nueva,
        "estado": estado,
        "plan_codigo": plan_codigo,
        "periodicidad": periodicidad,
        "condiciones": precio_plan,
        "transferencia_datos": condiciones["transferencia_datos"] if directo else None,
        "enlace_agenda": condiciones["enlace_agenda"],
        "reunion_pendiente": estado == "solicitada" and plan_codigo in PLANES_CON_INTEGRACION,
    }


async def _fila(sesion: AsyncSession, tabla: str, fila_id: UUID) -> RowMapping:
    fila = (
        (await sesion.execute(text(f"SELECT * FROM abasto.{tabla} WHERE id = :id FOR UPDATE"), {"id": fila_id}))
        .mappings()
        .first()
    )
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


async def retirar_solicitud(sesion: AsyncSession, solicitud_id: UUID, usuario_id: UUID) -> dict[str, Any]:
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
    cancelada = await agenda.cancelar_de_la_solicitud(sesion, solicitud_id, usuario_id, motivo="El cliente retiró la solicitud")
    return {**dict(fila), "reunion_cancelada_id": cancelada}


async def mis_accesos(sesion: AsyncSession) -> list[dict[str, Any]]:
    return [dict(f) for f in (await sesion.execute(_MIS_ACCESOS)).mappings()]


def pedido_vencido(vence_en: datetime | None, ahora: datetime | None = None) -> bool:
    """Si un pedido de soporte ya pasó su `solicitud_vence_en` (sin fecha no vence: filas de antes de la columna)."""
    return vence_en is not None and vence_en <= (ahora or datetime.now(UTC))


async def autorizar(
    sesion: AsyncSession, acceso_id: UUID, usuario_id: UUID, alcance: str | None, duracion_horas: int | None
) -> None:
    """01 RF-PLAT-090.CA2: puede bajar el alcance y acortar la duración, nunca subirlos."""
    fila = await _fila(sesion, "acceso_soporte", acceso_id)
    if fila["estado"] != "solicitado":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Este pedido ya no espera respuesta.")
    if pedido_vencido(fila.get("solicitud_vence_en")):
        # Revisión 12-12-2026 #32: un pedido viejo, de otro momento y otro motivo, ya no abre el acceso.
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Este pedido venció. Si todavía hace falta, que lo pidan de nuevo."
        )
    alcance = alcance or fila["alcance"]
    horas = duracion_horas or fila["duracion_horas"]
    if ORDEN_DE_ALCANCE[alcance] > ORDEN_DE_ALCANCE[fila["alcance"]] or horas > fila["duracion_horas"]:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Puedes achicar el alcance o la duración, pero no agrandarlos.")
    await validar_duracion_soporte(sesion, horas)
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
    await validar_duracion_soporte(sesion, duracion_horas)
    await vencer_accesos(sesion)  # revisión 12-12-2026 #32; con auditoría (tercera vuelta, N11)
    abierto = await sesion.execute(text("SELECT 1 FROM abasto.acceso_soporte WHERE estado IN ('solicitado', 'autorizado')"))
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


# --- cancelación del plan de pago por el cliente (specs 2026-11-27-cobro.md §3 y 2026-12-16-cancelar-fin-de-periodo.md)

_CONTRATACION_ACTIVA = text(
    "SELECT id, plan_codigo FROM abasto.solicitud_plan_pago WHERE estado = 'activo' "
    "ORDER BY activada_en DESC NULLS LAST FOR UPDATE"
)
_CONTRATO_DE_AHORA: Final = (
    "SELECT empresa_id, activada_en, transferencia_confirmada_en, transferencia_confirmar_antes_de, "
    "condiciones ->> 'precio_acordado_clp' AS precio FROM abasto.solicitud_plan_pago WHERE empresa_id = app.empresa_actual() "
    "AND estado = 'activo' ORDER BY activada_en DESC NULLS LAST LIMIT 1"
)
TEXTO_CANCELADO: Final = (
    "Se canceló el plan de pago y la empresa volvió al plan Gratis. Los datos y la configuración quedan guardados."
)


def texto_cancelado(ultimo_dia: date | None, vuelve_a: str | None = None) -> str:
    """Lo que dicen el correo y el aviso: sigue hasta el último día pagado, vuelve al plan que tenía pagado o ya es Gratis."""
    if ultimo_dia is None:
        return TEXTO_CANCELADO
    if vuelve_a is not None:
        return (
            f"Se canceló el plan nuevo: la empresa vuelve al plan {NOMBRE_PLAN.get(vuelve_a, vuelve_a)}, que ya tenía pagado "
            f"hasta el {ultimo_dia:%d-%m-%Y}. Después pasa al plan Gratis. No habrá cobros nuevos, y los datos y la "
            "configuración quedan guardados."
        )
    return (
        f"Se canceló el plan de pago: sigue activo hasta el {ultimo_dia:%d-%m-%Y} y después la empresa vuelve al plan Gratis. "
        "No habrá cobros nuevos, y los datos y la configuración quedan guardados. Antes de esa fecha, un Administrador puede "
        "deshacerlo en Plan y soporte."
    )


async def _plan_que_recupera(sesion: AsyncSession) -> CanceladoQueCorre | None:
    """Si el contrato de ahora reemplazó a uno cancelado con días pagados, ese plan: cancelar sin haber pagado el nuevo no le
    quita lo que ya tenía (spec 2026-12-16)."""
    contrato = (await sesion.execute(text(_CONTRATO_DE_AHORA))).first()
    if contrato is None or contrato.activada_en is None:
        return None
    # Si ya pagó algún período del nuevo, aunque esté vencido, los días del anterior se los descontaron: no vuelven.
    if contrato.transferencia_confirmada_en is not None:
        if contrato.precio != "0":  # con precio 0 pagó solo la puesta en marcha
            return None
    elif contrato.transferencia_confirmar_antes_de is None and await hubo_factura_desde(sesion, contrato.activada_en):
        return None
    return await cancelado_que_cerro(sesion, contrato.empresa_id, contrato.activada_en)


async def cancelar_plan(sesion: AsyncSession, usuario_id: UUID, motivo: str | None) -> dict[str, Any]:
    """El Administrador cancela su plan de pago, sin borrar ni desactivar nada.

    Si hay un período pagado (`cobro.ultimo_dia_pagado`), el plan sigue hasta su último día y después C6 responde Gratis solo
    (decisión del fundador del 16-12-2026); si no, vuelve a Gratis en esta transacción. En los dos casos no se cobra nada nuevo.

    Gratis tiene límites suaves (25-11-2026), así que sucursales, usuarios e historia quedan como estaban; solo se apagan las
    funciones de pago (C6 desde la siguiente petición). Lo que quedó por pagar no se borra: lo ve el fundador. Sin plan de pago
    asignado (Gratis, o una contratación que sigue en integración), 409 `TRANSICION_NO_PERMITIDA`.
    """
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- evita el ciclo planes ↔ avisos
    from abasto_api.planes import (  # noqa: PLC0415
        PLAN_POR_DEFECTO,
        PLANES_ELEGIBLES,
        asignado_vigente_para_cancelar,
        asignar_plan,
        programar_termino,
    )

    vigente = await asignado_vigente_para_cancelar(sesion)
    if vigente is None or vigente.codigo not in PLANES_ELEGIBLES:
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA,
            mensaje="Tu empresa no tiene un plan de pago que cancelar. Si estás en la puesta en marcha, retira tu solicitud.",
        )
    if vigente.termina_en is not None:
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA,
            mensaje=f"Ya cancelaste tu plan: sigue activo hasta el {cobro.ultimo_dia_antes_de(vigente.termina_en):%d-%m-%Y}.",
        )
    empresa_id = (await sesion.execute(text("SELECT app.empresa_actual()"))).scalar_one()
    texto_motivo = (motivo or "").strip() or None
    ultimo_dia = await cobro.ultimo_dia_pagado(sesion, cobro.hoy_en_santiago())
    recupera = await _plan_que_recupera(sesion) if ultimo_dia is None else None
    if recupera is not None:
        ultimo_dia = cobro.ultimo_dia_antes_de(recupera.termina_en)
        fila = await asignar_plan(
            sesion,
            empresa_id,
            recupera.codigo,
            "Canceló el plan nuevo sin pagarlo: vuelve al que tenía pagado",
            limites_propios=recupera.limites_propios,
            activado_por=usuario_id,
            precio_acordado_clp=recupera.precio_acordado_clp,
            forma_cobro=recupera.forma_cobro,
            solicitud_plan_pago_id=recupera.solicitud_plan_pago_id,
            termina_en=recupera.termina_en,
            termino_pedido_en=recupera.termino_pedido_en,
        )
        await registrar_auditoria(
            sesion,
            Accion.PLAN_ASIGNADO_CREADO,
            FILA_PLAN_ASIGNADO,
            fila,
            {"id": vigente.id, "plan_codigo": vigente.codigo},
            {"id": fila, "plan_codigo": recupera.codigo},
            {"motivo": "Vuelve al plan que tenía pagado", "ultimo_dia": ultimo_dia.isoformat()},
        )
    elif ultimo_dia is None:
        fila = await asignar_plan(sesion, empresa_id, PLAN_POR_DEFECTO, "Cancelación del cliente", activado_por=usuario_id)
        await registrar_auditoria(
            sesion,
            Accion.PLAN_ASIGNADO_CREADO,
            FILA_PLAN_ASIGNADO,
            fila,
            {"id": vigente.id, "plan_codigo": vigente.codigo},
            {"id": fila, "plan_codigo": PLAN_POR_DEFECTO},
            {"motivo": "Cancelación del cliente"},
        )
    else:
        fila = vigente.id
        await programar_termino(sesion, vigente.id, cobro.termino_despues_de(ultimo_dia))
    vuelve_a = None if recupera is None else recupera.codigo
    contratacion = (await sesion.execute(_CONTRATACION_ACTIVA)).first()
    if contratacion is not None:
        await sesion.execute(
            text(
                "UPDATE abasto.solicitud_plan_pago SET estado = 'cancelada', cancelada_en = now(), cancelada_por = :u, "
                "motivo_cancelacion = :m, estado_cambiado_en = now(), "
                # Recupera sus días: el descuento que se le hizo por ellos queda sin efecto (el original está en la auditoría).
                "condiciones = CASE WHEN :recupera AND condiciones ? 'cambio_de_plan' THEN jsonb_set(condiciones, "
                "'{cambio_de_plan}', (condiciones -> 'cambio_de_plan') || '{\"descuento_clp\": 0, \"saldo_a_favor_clp\": 0}') "
                "ELSE condiciones END WHERE id = :id"
            ),
            {"u": usuario_id, "m": texto_motivo, "id": contratacion.id, "recupera": recupera is not None},
        )
        await registrar_auditoria(
            sesion,
            Accion.SOLICITUD_PLAN_ESTADO_CAMBIADO,
            "solicitud_plan_pago",
            contratacion.id,
            {"id": contratacion.id, "estado": "activo"},
            {"id": contratacion.id, "estado": "cancelada"},
        )
    await registrar_auditoria(
        sesion,
        Accion.PLAN_CANCELADO,
        FILA_PLAN_ASIGNADO,
        fila,
        {"plan_codigo": vigente.codigo},
        {"plan_codigo": PLAN_POR_DEFECTO},
        {
            # La auditoría no guarda correos (06 RF-SEG-023.CA4) y rechazaría el motivo con un 500: el motivo completo queda en
            # la contratación, y aquí solo se anota que había uno (revisión 12-12-2026 #31).
            "motivo": "(el motivo trae un correo: está en la contratación)"
            if texto_motivo is not None and contiene_correo(texto_motivo)
            else texto_motivo,
            "solicitud_plan_pago_id": None if contratacion is None else str(contratacion.id),
            "ultimo_dia": None if ultimo_dia is None else ultimo_dia.isoformat(),
        },
    )
    # Un id por cancelación: si se arrepiente y cancela de nuevo, el aviso sale otra vez.
    await emitir_evento(
        sesion,
        "empresa.plan_cambiado",
        ContenidoEvento(proceso_id=f"plan-cancelado:{uuid4()}", texto=texto_cancelado(ultimo_dia, vuelve_a)),
    )
    return {
        "plan_codigo": vuelve_a or (PLAN_POR_DEFECTO if ultimo_dia is None else vigente.codigo),
        "vuelve_a": vuelve_a,
        "plan_anterior": vigente.codigo,
        "solicitud_plan_pago_id": None if contratacion is None else contratacion.id,
        "ultimo_dia": ultimo_dia,
    }


TEXTO_SIGUE: Final = "La cancelación quedó sin efecto: la empresa sigue con su plan y su contratación como antes."


async def seguir_con_el_plan(sesion: AsyncSession) -> dict[str, Any]:
    """El Administrador se arrepiente de cancelar antes del último día pagado: el plan y la contratación quedan como estaban.

    Después del término ya está en Gratis y se contrata de nuevo: 409 `TRANSICION_NO_PERMITIDA`.
    """
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- evita el ciclo planes ↔ avisos
    from abasto_api.planes import PLANES_ELEGIBLES, asignado_vigente_para_cancelar, programar_termino  # noqa: PLC0415

    vigente = await asignado_vigente_para_cancelar(sesion)
    if vigente is None or vigente.codigo not in PLANES_ELEGIBLES or vigente.termina_en is None:
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA,
            mensaje="No hay una cancelación que deshacer. Si tu plan ya terminó, puedes contratarlo de nuevo.",
        )
    await sesion.execute(text("SELECT id FROM abasto.empresa WHERE id = app.empresa_actual() FOR UPDATE"))
    pedida = (
        await sesion.execute(text("SELECT estado FROM abasto.solicitud_plan_pago WHERE estado = ANY(:a)"), {"a": list(ABIERTAS)})
    ).scalar()
    if pedida is not None:
        raise ErrorAbasto(
            CodigoError.SOLICITUD_ABIERTA,
            mensaje="Ya pediste cambiarte a otro plan. Para seguir con el que tienes, "
            + ("escríbenos: ya lo estamos configurando." if pedida == "integrando" else "primero retira esa solicitud."),
        )
    await programar_termino(sesion, vigente.id, None)
    # La misma transacción marcó las dos filas, así que la contratación es la cancelada en ese instante.
    contratacion = (
        await sesion.execute(
            text(
                "UPDATE abasto.solicitud_plan_pago SET estado = 'activo', cancelada_en = NULL, cancelada_por = NULL, "
                "motivo_cancelacion = NULL, estado_cambiado_en = now() WHERE empresa_id = app.empresa_actual() "
                "AND estado = 'cancelada' AND cancelada_en = :pedido RETURNING id"
            ),
            {"pedido": vigente.termino_pedido_en},
        )
    ).scalar()
    if contratacion is not None:
        await registrar_auditoria(
            sesion,
            Accion.SOLICITUD_PLAN_ESTADO_CAMBIADO,
            "solicitud_plan_pago",
            contratacion,
            {"id": contratacion, "estado": "cancelada"},
            {"id": contratacion, "estado": "activo"},
        )
    await registrar_auditoria(
        sesion,
        Accion.PLAN_CANCELACION_DESHECHA,
        FILA_PLAN_ASIGNADO,
        vigente.id,
        {"plan_codigo": vigente.codigo, "ultimo_dia": cobro.ultimo_dia_antes_de(vigente.termina_en).isoformat()},
        {"plan_codigo": vigente.codigo, "ultimo_dia": None},
    )
    await emitir_evento(sesion, "empresa.plan_cambiado", ContenidoEvento(proceso_id=f"plan-sigue:{uuid4()}", texto=TEXTO_SIGUE))
    return {"plan_codigo": vigente.codigo, "solicitud_plan_pago_id": contratacion}


async def cancelacion_del_plan(sesion: AsyncSession) -> dict[str, Any]:
    """Para «Plan y soporte»: si puede cancelar, hasta qué día seguiría el plan y, si ya canceló, su último día."""
    from abasto_api.planes import PLANES_ELEGIBLES, cobro_vigente  # noqa: PLC0415

    vigente = await cobro_vigente(sesion)
    if vigente is None or vigente.codigo not in PLANES_ELEGIBLES:
        return {"puede_cancelar": False, "si_cancela_hasta": None, "si_cancela_vuelve_a": None, "cancelado_hasta": None}
    if vigente.termina_en is not None:
        return {
            "puede_cancelar": False,
            "si_cancela_hasta": None,
            "si_cancela_vuelve_a": None,
            "cancelado_hasta": cobro.ultimo_dia_antes_de(vigente.termina_en),
        }
    hasta = await cobro.ultimo_dia_pagado(sesion, cobro.hoy_en_santiago())
    recupera = await _plan_que_recupera(sesion) if hasta is None else None
    if recupera is not None:
        hasta = cobro.ultimo_dia_antes_de(recupera.termina_en)
    return {
        "puede_cancelar": True,
        "si_cancela_hasta": hasta,
        "si_cancela_vuelve_a": None if recupera is None else recupera.codigo,
        "cancelado_hasta": None,
    }
