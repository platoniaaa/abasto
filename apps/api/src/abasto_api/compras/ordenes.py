"""El ciclo de la orden de compra de 00 §6.1: editar el borrador, aprobar, enviar, recibir y cerrar (04 RF-COM-002 a RF-COM-018).

Cada función corre en la transacción de la ruta y bloquea la OC con `FOR UPDATE`: dos personas que actúan a la vez sobre la misma
OC se ordenan y la segunda ve el estado que dejó la primera (RF-COM-007.CA6). El disparador `app.validar_transicion` vuelve a
comprobar cada cambio de estado contra `transicion_permitida`; aquí se valida antes para responder con un texto claro.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import rebotes_oc
from abasto_api.compras.servicio import hoy, sobre_el_doble
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.revision_fila import comprobar_revision

TOLERANCIA_CIERRE: Final = Decimal("0.05")
"""`oc_tolerancia_cierre_fraccion` de 00 §8.4. TODO(definitiva): leer el valor de la empresa o del proveedor (nivel E, Pv)."""

ESTADOS_EDITABLES: Final = frozenset({"borrador", "aprobada"})
ESTADOS_ABIERTOS_A_RECEPCION: Final = frozenset({"enviada", "recepcion_parcial"})
MEDIOS_MANUALES: Final = frozenset({"pdf", "excel", "externo"})

_TEXTO_NO_EDITABLE: Final = {
    "por_aprobar": "Esta OC espera aprobación y no se puede cambiar. Retírala primero.",
    "enviada": "Una OC enviada no se edita.",
    "recepcion_parcial": "Una OC enviada no se edita.",
    "cerrada": "Esta OC está cerrada.",
    "cerrada_con_faltante": "Esta OC está cerrada.",
    "anulada": "Esta OC está anulada.",
}


@dataclass(frozen=True)
class LineaRecibida:
    linea_id: UUID
    cantidad: Decimal


async def _bloquear(sesion: AsyncSession, orden_id: UUID) -> Any:
    fila = (
        await sesion.execute(
            text(
                "SELECT id, numero, estado, origen, fecha_envio, creado_por, revision, correo_estado FROM abasto.orden_compra "
                "WHERE id = :id FOR UPDATE"
            ),
            {"id": orden_id},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


def _transicion(mensaje: str) -> ErrorAbasto:
    return ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=mensaje)


async def _cambiar_estado(sesion: AsyncSession, orden_id: UUID, desde: str, hacia: str, extra: str = "", **datos: Any) -> None:
    await sesion.execute(
        text(f"UPDATE abasto.orden_compra SET estado = :hacia{extra} WHERE id = :id"), {"id": orden_id, "hacia": hacia, **datos}
    )
    accion = _ACCION_DE_TRANSICION.get((desde, hacia))
    if accion is not None:
        await registrar_auditoria(sesion, accion, "orden_compra", orden_id, {"estado": desde}, {"estado": hacia})


_ACCION_DE_TRANSICION: Final = {
    ("borrador", "por_aprobar"): AccionAuditada.ORDEN_COMPRA_APROBACION_PEDIDA,
    ("por_aprobar", "aprobada"): AccionAuditada.ORDEN_COMPRA_APROBADA,
    ("borrador", "aprobada"): AccionAuditada.ORDEN_COMPRA_APROBADA,
    ("aprobada", "enviada"): AccionAuditada.ORDEN_COMPRA_ENVIADA,
    ("enviada", "cerrada_con_faltante"): AccionAuditada.ORDEN_COMPRA_CERRADA_CON_FALTANTE,
    ("recepcion_parcial", "cerrada_con_faltante"): AccionAuditada.ORDEN_COMPRA_CERRADA_CON_FALTANTE,
}


async def recalcular_total(sesion: AsyncSession, orden_id: UUID) -> None:
    """`monto_total_clp` como la suma de sus líneas. TODO(definitiva): disparador de 07 RF-BD-014.CA7."""
    await sesion.execute(
        text(
            "UPDATE abasto.orden_compra SET monto_total_clp = "
            "(SELECT coalesce(sum(monto_linea_clp), 0) FROM abasto.orden_compra_linea WHERE orden_compra_id = :o) WHERE id = :o"
        ),
        {"o": orden_id},
    )


async def _volver_a_borrador_si_aprobada(sesion: AsyncSession, orden: Any) -> None:
    """RF-COM-008: cambiar una OC aprobada la devuelve a borrador; la aprobación anterior queda en la auditoría."""
    if orden.estado != "aprobada":
        return
    await sesion.execute(
        text("UPDATE abasto.orden_compra SET estado = 'borrador', aprobada_por = NULL, aprobada_en = NULL WHERE id = :id"),
        {"id": orden.id},
    )


async def anular_enlace_aprobacion(sesion: AsyncSession, orden_id: UUID) -> None:
    """Si la propuesta cambia, el enlace que ya salió por el canal muestra otro monto: se anula (05 §3.15.2).

    La persona aprueba desde la app, que lee el monto vigente.
    """
    await sesion.execute(
        text(
            "UPDATE abasto.orden_compra SET aprobacion_token_hash = NULL, aprobacion_token_vence_en = NULL "
            "WHERE id = :id AND aprobacion_token_hash IS NOT NULL"
        ),
        {"id": orden_id},
    )


TEXTO_PEDIDOS_SIN_REVISAR: Final = "Esta orden tiene pedidos de sucursal sin revisar. Acéptalos o recházalos antes de seguir."


async def soltar_pedidos(sesion: AsyncSession, *, linea_ids: Sequence[UUID] = (), orden_id: UUID | None = None) -> None:
    """Antes de borrar líneas o anular la orden: la compra calzada y el pedido de sucursal vuelven a esperar (bloque 4).

    La calzada en orden vuelve a «Por agregar» y el pedido aceptado vuelve a «Esperando al comprador» (con aviso a la sucursal);
    ninguno se pierde: el pedido entra al próximo borrador cuando el Comprador arma las órdenes.
    La entregada conserva su línea: ya es historia de una orden enviada.
    """
    filtro = "orden_compra_linea_id = ANY(CAST(:ids AS uuid[]))"
    datos: dict[str, Any] = {"ids": [str(x) for x in linea_ids]}
    if orden_id is not None:
        filtro = "orden_compra_linea_id IN (SELECT id FROM abasto.orden_compra_linea WHERE orden_compra_id = :o)"
        datos = {"o": orden_id}
    elif not linea_ids:
        return
    await sesion.execute(
        text(
            "UPDATE abasto.compra_calzada SET orden_compra_linea_id = NULL, "
            f"estado = CASE WHEN estado = 'en_orden' THEN 'pendiente' ELSE estado END WHERE {filtro} AND estado <> 'entregada'"
        ),
        datos,
    )
    # Los pedidos aceptados que salen de la orden vuelven a esperar; la sucursal recibe el aviso (`avisar_devueltos`). Los que
    # esperan sin orden entran al próximo borrador (`solicitudes.enganchar_pendientes`).
    devueltos = (
        await sesion.execute(
            text(
                "SELECT ss.id, ss.revision, ss.sucursal_id, ss.cantidad, ss.producto_id, p.codigo, p.descripcion, "
                "ss.texto_producto FROM abasto.solicitud_sucursal ss LEFT JOIN abasto.producto p ON p.id = ss.producto_id "
                f"WHERE ss.{filtro} AND ss.estado = 'aceptada'"
            ),
            datos,
        )
    ).all()
    await sesion.execute(
        text(
            "UPDATE abasto.solicitud_sucursal SET orden_compra_linea_id = NULL, "
            f"estado = CASE WHEN estado = 'aceptada' THEN 'pendiente' ELSE estado END WHERE {filtro}"
        ),
        datos,
    )
    if devueltos:
        from abasto_api.compras import solicitudes  # noqa: PLC0415 -- solicitudes importa lineas_especiales, que importa este

        await solicitudes.avisar_devueltos(sesion, list(devueltos))


async def _exigir_pedidos_revisados(sesion: AsyncSession, orden_id: UUID) -> None:
    pendiente = (
        await sesion.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM abasto.solicitud_sucursal s JOIN abasto.orden_compra_linea l "
                "ON l.id = s.orden_compra_linea_id WHERE l.orden_compra_id = :o AND s.estado = 'pendiente')"
            ),
            {"o": orden_id},
        )
    ).scalar()
    if pendiente:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_PEDIDOS_SIN_REVISAR)


def _exigir_editable(orden: Any) -> None:
    if orden.estado not in ESTADOS_EDITABLES:
        raise _transicion(_TEXTO_NO_EDITABLE.get(orden.estado, "Esta OC ya no se puede cambiar."))
    # Como al anular: el trabajador manda el correo de la OC aprobada fuera de su transacción, así que cambiarla ahora dejaría
    # al proveedor con las cantidades viejas (revisión 12-12-2026 #41).
    if orden.estado == "aprobada" and orden.correo_estado == "pendiente":
        raise _transicion(TEXTO_ENVIANDOSE)


async def cambiar_linea(
    sesion: AsyncSession, orden_id: UUID, linea_id: UUID, revision: int, cantidad: Decimal, motivo: str | None
) -> bool:
    """Cambia la cantidad de una línea del borrador (RF-COM-002). El motivo de apartarse de lo sugerido es opcional (RF-COM-005).

    Devuelve si la cantidad pasa del doble de lo sugerido, para el aviso suave de la pantalla.
    """
    orden = await _bloquear(sesion, orden_id)
    _exigir_editable(orden)
    linea = (
        await sesion.execute(
            text(
                "SELECT cantidad, cantidad_sugerida, motivo_cambio, revision FROM abasto.orden_compra_linea "
                "WHERE id = :l AND orden_compra_id = :o"
            ),
            {"l": linea_id, "o": orden_id},
        )
    ).first()
    if linea is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(linea.revision, revision)
    se_aparta = linea.cantidad_sugerida is not None and cantidad != linea.cantidad_sugerida
    nuevo_motivo = ((motivo or "").strip() or None) if se_aparta else None
    await _volver_a_borrador_si_aprobada(sesion, orden)
    await sesion.execute(
        text("UPDATE abasto.orden_compra_linea SET cantidad = :c, motivo_cambio = :m WHERE id = :l"),
        {"c": cantidad, "m": nuevo_motivo, "l": linea_id},
    )
    await recalcular_total(sesion, orden_id)
    await anular_enlace_aprobacion(sesion, orden_id)
    await registrar_auditoria(
        sesion,
        AccionAuditada.ORDEN_COMPRA_LINEA_CAMBIADA,
        "orden_compra_linea",
        linea_id,
        {"cantidad": linea.cantidad, "motivo_cambio": linea.motivo_cambio},
        {"cantidad": cantidad, "motivo_cambio": nuevo_motivo},
    )
    return sobre_el_doble(cantidad, linea.cantidad_sugerida)


async def quitar_linea(sesion: AsyncSession, orden_id: UUID, linea_id: UUID, revision: int) -> None:
    orden = await _bloquear(sesion, orden_id)
    _exigir_editable(orden)
    actual = (
        await sesion.execute(
            text("SELECT revision FROM abasto.orden_compra_linea WHERE id = :l AND orden_compra_id = :o"),
            {"l": linea_id, "o": orden_id},
        )
    ).scalar()
    if actual is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(actual, revision)
    await soltar_pedidos(sesion, linea_ids=[linea_id])
    borrada = (
        await sesion.execute(
            text("DELETE FROM abasto.orden_compra_linea WHERE id = :l AND orden_compra_id = :o RETURNING cantidad, producto_id"),
            {"l": linea_id, "o": orden_id},
        )
    ).first()
    if borrada is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    await _volver_a_borrador_si_aprobada(sesion, orden)
    await recalcular_total(sesion, orden_id)
    await anular_enlace_aprobacion(sesion, orden_id)
    await registrar_auditoria(
        sesion,
        AccionAuditada.ORDEN_COMPRA_LINEA_QUITADA,
        "orden_compra_linea",
        linea_id,
        {"cantidad": borrada.cantidad, "producto_id": borrada.producto_id},
    )


async def _quitar_lineas_en_cero(sesion: AsyncSession, orden_id: UUID) -> None:
    """RF-COM-006.CA1 y CA2: las líneas en 0 salen; sin ninguna línea con cantidad > 0 no se puede seguir."""
    en_cero = [
        f.id
        for f in await sesion.execute(
            text("SELECT id FROM abasto.orden_compra_linea WHERE orden_compra_id = :o AND cantidad = 0"), {"o": orden_id}
        )
    ]
    if en_cero:
        await soltar_pedidos(sesion, linea_ids=en_cero)
        await sesion.execute(
            text("DELETE FROM abasto.orden_compra_linea WHERE id = ANY(CAST(:ids AS uuid[]))"), {"ids": [str(x) for x in en_cero]}
        )
    hay = (
        await sesion.execute(
            text("SELECT EXISTS (SELECT 1 FROM abasto.orden_compra_linea WHERE orden_compra_id = :o)"), {"o": orden_id}
        )
    ).scalar()
    if not hay:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="La OC no tiene ninguna línea con cantidad mayor que 0.")
    await recalcular_total(sesion, orden_id)


async def pedir_aprobacion(sesion: AsyncSession, orden_id: UUID) -> None:
    orden = await _bloquear(sesion, orden_id)
    if orden.estado != "borrador":
        raise _transicion("Solo un borrador se manda a aprobación.")
    await _exigir_pedidos_revisados(sesion, orden_id)
    await _quitar_lineas_en_cero(sesion, orden_id)
    await _cambiar_estado(sesion, orden_id, "borrador", "por_aprobar", ", motivo_rechazo = NULL")
    # Aviso «orden lista para aprobar» a quienes aprueban (00 §10.3: los Administradores), con push a quien lo activó (proto/pwa).
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- evita el ciclo ordenes ↔ avisos

    await emitir_evento(
        sesion,
        "oc.por_aprobar",
        ContenidoEvento(
            proceso_id=f"oc.por_aprobar:{orden_id}",
            texto=f"La OC N° {orden.numero} espera tu aprobación.",
            entidad="orden_compra",
            entidad_id=orden_id,
        ),
    )


async def retirar(sesion: AsyncSession, orden_id: UUID, usuario_id: UUID, es_administrador: bool) -> None:
    """RF-COM-006.CA4: la retira quien la creó o un Administrador."""
    orden = await _bloquear(sesion, orden_id)
    if orden.estado != "por_aprobar":
        raise _transicion("Esta OC no está esperando aprobación.")
    if not es_administrador and orden.creado_por != usuario_id:
        raise ErrorAbasto(CodigoError.SIN_PERMISO, mensaje="Solo quien creó la OC o un Administrador puede retirarla.")
    await _cambiar_estado(sesion, orden_id, "por_aprobar", "borrador")
    await registrar_auditoria(sesion, AccionAuditada.ORDEN_COMPRA_RETIRADA, "orden_compra", orden_id)


async def aprobar(sesion: AsyncSession, orden_id: UUID, usuario_id: UUID, revision: int | None = None) -> None:
    """RF-COM-007.CA3 desde `por_aprobar`, o directa desde `borrador` (RF-COM-006.CA5).

    Una propuesta de Abasto (`origen = 'abastin'`) respeta el monto máximo del dueño y deja sin efecto su enlace de aprobación
    por cualquier camino (pantalla de OC, canal o Abasto), no solo desde el comprador digital (05 §3.15.2).

    Con `revision` (la que vio quien aprueba en la pantalla de la OC), 412 si la OC cambió desde entonces: así no se aprueba un
    monto que nadie vio (revisión 12-12-2026 #20). Cambiar o quitar una línea recalcula el total y sube la revisión de la OC.
    """
    orden = await _bloquear(sesion, orden_id)
    if revision is not None:
        comprobar_revision(orden.revision, revision)
    if orden.estado not in ("borrador", "por_aprobar"):
        raise _transicion("Esta OC ya fue aprobada." if orden.estado == "aprobada" else "Esta OC ya no se puede aprobar.")
    de_abastin = orden.origen == "abastin"
    if de_abastin:
        from abasto_api.compras import aprobacion  # evita el ciclo ordenes ↔ aprobacion

        await aprobacion.exigir_bajo_maximo(sesion, orden_id)
    await _exigir_pedidos_revisados(sesion, orden_id)
    await _quitar_lineas_en_cero(sesion, orden_id)
    await _cambiar_estado(
        sesion,
        orden_id,
        orden.estado,
        "aprobada",
        ", aprobada_por = :u, aprobada_en = now(), motivo_rechazo = NULL",
        u=usuario_id,
    )
    if de_abastin:
        from abasto_api.compras import comprador  # evita el ciclo ordenes ↔ comprador

        await comprador.quemar_enlace(sesion, orden_id)


async def rechazar(sesion: AsyncSession, orden_id: UUID, motivo: str) -> None:
    """RF-COM-007.CA4: vuelve a borrador con el motivo."""
    orden = await _bloquear(sesion, orden_id)
    if orden.estado != "por_aprobar":
        raise _transicion("Esta OC no está esperando aprobación.")
    await _cambiar_estado(sesion, orden_id, "por_aprobar", "borrador", ", motivo_rechazo = :m", m=motivo)
    await registrar_auditoria(sesion, AccionAuditada.ORDEN_COMPRA_RECHAZADA, "orden_compra", orden_id, detalle={"motivo": motivo})


async def fijar_fechas_esperadas(sesion: AsyncSession, orden_id: UUID, fecha_envio: date) -> None:
    """La fecha esperada de cada línea: el envío más el plazo vigente L del proveedor para la sucursal de destino, en días
    hábiles del calendario de esa sucursal (04 RF-COM-020.CA1)."""
    from abasto_api.compras.plazo_oc import leer_plazos  # noqa: PLC0415 -- lee el motor solo al enviar

    orden = (
        await sesion.execute(
            text("SELECT proveedor_id, sucursal_destino_id FROM abasto.orden_compra WHERE id = :o"), {"o": orden_id}
        )
    ).first()
    if orden is None:
        return
    plazos = await leer_plazos(sesion, fecha_envio)
    esperada = plazos.fecha_esperada(orden.proveedor_id, orden.sucursal_destino_id, fecha_envio)
    await sesion.execute(
        text("UPDATE abasto.orden_compra_linea SET fecha_esperada = :f WHERE orden_compra_id = :o"),
        {"o": orden_id, "f": esperada},
    )


async def marcar_enviada(sesion: AsyncSession, orden_id: UUID, usuario_id: UUID, medio: str) -> None:
    """RF-COM-012: solo una OC aprobada; desde aquí su saldo es tránsito."""
    orden = await _bloquear(sesion, orden_id)
    if orden.estado != "aprobada":
        raise _transicion(
            "Esta OC ya fue enviada." if orden.estado in ESTADOS_ABIERTOS_A_RECEPCION else "Aprueba la OC antes de enviarla."
        )
    await _exigir_pedidos_revisados(sesion, orden_id)
    await _cambiar_estado(
        sesion,
        orden_id,
        "aprobada",
        "enviada",
        ", fecha_envio = :hoy, enviada_por = :u, enviada_en = now(), medio_envio = :medio",
        hoy=hoy(),
        u=usuario_id,
        medio=medio,
    )
    await fijar_fechas_esperadas(sesion, orden_id, hoy())


async def registrar_recepcion(
    sesion: AsyncSession,
    orden_id: UUID,
    revision: int,
    fecha: date,
    numero_documento: str | None,
    lineas: Sequence[LineaRecibida],
    usuario_id: UUID,
    origen: Literal["marcada", "inferida_confirmada"] = "marcada",
) -> str:
    """RF-COM-014 y RF-COM-015: guarda la recepción, cierra por tolerancia y deja la OC parcial o cerrada. Devuelve el estado.

    `origen` es `marcada` cuando la persona anota lo que llegó (también al responder la pregunta de recepción, RF-COM-035) e
    `inferida_confirmada` cuando confirma una recepción inferida (RF-COM-017; TODO(RF-COM-017): todavía no hay inferidas)."""
    orden = await _bloquear(sesion, orden_id)
    comprobar_revision(orden.revision, revision)  # 07: Rev de la OC
    if orden.estado not in ESTADOS_ABIERTOS_A_RECEPCION:
        raise _transicion("Solo se reciben OC enviadas que siguen abiertas.")
    if fecha > hoy() or (orden.fecha_envio is not None and fecha < orden.fecha_envio):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="La fecha de recepción no puede ser futura ni anterior al envío.")
    con_cantidad = [x for x in lineas if x.cantidad > 0]
    if not con_cantidad:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Anota cuánto llegó de al menos una línea.")
    propias = {
        f.id: f.producto_id
        for f in await sesion.execute(
            text("SELECT id, producto_id FROM abasto.orden_compra_linea WHERE orden_compra_id = :o"), {"o": orden_id}
        )
    }
    ajenas = [x for x in con_cantidad if x.linea_id not in propias]
    if ajenas or len({x.linea_id for x in con_cantidad}) != len(con_cantidad):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Hay líneas que no son de esta OC o vienen repetidas.")
    recepcion_id = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.recepcion "
                "(orden_compra_id, sucursal_id, fecha_recepcion, registrada_por, numero_documento, origen) "
                "SELECT id, sucursal_destino_id, :f, :u, :doc, :origen FROM abasto.orden_compra WHERE id = :o RETURNING id"
            ),
            {"o": orden_id, "f": fecha, "u": usuario_id, "doc": numero_documento, "origen": origen},
        )
    ).scalar_one()
    await sesion.execute(
        text(
            "INSERT INTO abasto.recepcion_linea (recepcion_id, orden_compra_linea_id, producto_id, cantidad) "
            "VALUES (:r, :l, :p, :c)"
        ),
        [{"r": recepcion_id, "l": x.linea_id, "p": propias[x.linea_id], "c": x.cantidad} for x in con_cantidad],
    )
    # RF-COM-015.CA1: lo que queda dentro de la tolerancia se da por recibido y deja de ser tránsito.
    await sesion.execute(
        text(
            "UPDATE abasto.orden_compra_linea SET cantidad_cancelada = cantidad_cancelada + saldo "
            "WHERE orden_compra_id = :o AND id = ANY(CAST(:ids AS uuid[])) AND saldo > 0 "
            "AND cantidad_recibida >= (1 - :tol) * cantidad"
        ),
        {"o": orden_id, "ids": [x.linea_id for x in con_cantidad], "tol": TOLERANCIA_CIERRE},
    )
    abierta = (
        await sesion.execute(
            text("SELECT EXISTS (SELECT 1 FROM abasto.orden_compra_linea WHERE orden_compra_id = :o AND saldo > 0)"),
            {"o": orden_id},
        )
    ).scalar()
    estado = "recepcion_parcial" if abierta else "cerrada"
    extra = "" if abierta else ", cerrada_en = now()"
    if estado != orden.estado:
        await sesion.execute(
            text(f"UPDATE abasto.orden_compra SET estado = :e{extra} WHERE id = :o"), {"e": estado, "o": orden_id}
        )
    else:
        # 07 RF-API-006.CA4: la recepción cambió las líneas aunque la OC siga parcial; tocar la cabecera sube su revisión y otra
        # pantalla que anote la misma entrega con la revisión vieja recibe 412 en vez de contarla dos veces.
        await sesion.execute(text("UPDATE abasto.orden_compra SET revision = revision WHERE id = :o"), {"o": orden_id})
    await registrar_auditoria(
        sesion,
        AccionAuditada.RECEPCION_REGISTRADA,
        "recepcion",
        recepcion_id,
        despues={
            "orden_compra_id": orden_id,
            "fecha_recepcion": fecha,
            "lineas": {str(x.linea_id): x.cantidad for x in con_cantidad},
        },
        detalle={"estado_orden": estado},
    )
    # RF-COM-035: registrar lo que llegó es responder «¿Llegó el pedido?», venga de la pregunta o del formulario de siempre.
    from abasto_api.compras.recepcion_insistente import reiniciar_tras_recepcion  # noqa: PLC0415 -- evita el ciclo

    await reiniciar_tras_recepcion(sesion, orden_id, estado)
    return estado


async def cerrar_con_faltante(sesion: AsyncSession, orden_id: UUID, motivo: str) -> None:
    """RF-COM-018: deja de esperar el saldo; pasa a `cantidad_cancelada` y deja de ser tránsito."""
    orden = await _bloquear(sesion, orden_id)
    if orden.estado not in ESTADOS_ABIERTOS_A_RECEPCION:
        raise _transicion("Solo se cierra con faltante una OC enviada que sigue abierta.")
    await sesion.execute(
        text(
            "UPDATE abasto.orden_compra_linea SET cantidad_cancelada = cantidad_cancelada + saldo "
            "WHERE orden_compra_id = :o AND saldo > 0"
        ),
        {"o": orden_id},
    )
    await _cambiar_estado(
        sesion, orden_id, orden.estado, "cerrada_con_faltante", ", cerrada_en = now(), motivo_cierre_texto = :m", m=motivo
    )


async def anular(sesion: AsyncSession, orden_id: UUID, motivo: str) -> None:
    """Un borrador o una OC que espera aprobación deja de existir para la compra (00 §6.1); el motivo queda en la OC."""
    orden = await _bloquear(sesion, orden_id)
    if orden.estado not in ("borrador", "por_aprobar"):
        raise _transicion("Solo se descarta un borrador o una OC que espera aprobación.")
    await soltar_pedidos(sesion, orden_id=orden_id)
    await sesion.execute(
        text("UPDATE abasto.orden_compra SET estado = 'anulada', motivo_rechazo = :m WHERE id = :id"),
        {"id": orden_id, "m": motivo},
    )
    await registrar_auditoria(
        sesion,
        AccionAuditada.ORDEN_COMPRA_ANULADA,
        "orden_compra",
        orden_id,
        {"estado": orden.estado},
        {"estado": "anulada"},
        detalle={"motivo": motivo},
    )


MOTIVOS_ANULACION: Final = {
    "PROVEEDOR_SIN_STOCK": "El proveedor no tiene stock",
    "PROVEEDOR_NO_ENTREGARA": "El proveedor no lo va a entregar",
    "PROVEEDOR_NO_LA_TOMARA": "El proveedor no tomará esta OC",
    "PRODUCTO_DESCONTINUADO": "El producto se descontinuó",
    "YA_NO_SE_NECESITA": "Ya no lo necesito",
    "ERROR_DE_DIGITACION": "La OC tenía un error",
    "OTRO": "Otro",
}
"""El catálogo de motivos de anulación de 04 §3.0, sin `TOLERANCIA` (solo lo usa el sistema). `OTRO` exige texto."""

ESTADOS_ANULABLES: Final = frozenset({"borrador", "por_aprobar", "aprobada", "enviada"})
TEXTO_ENVIANDOSE: Final = "La OC se está enviando al proveedor: espera y vuelve a intentarlo."
TEXTO_SIN_PERMISO: Final = "No tienes permiso para esto. Pídeselo a un administrador."
TEXTO_OC_EXTERNA: Final = "Esta OC viene de tu sistema: actualízala allá y vuelve a cargar tus OC."
TEXTO_SIN_CORREO: Final = "Este proveedor no tiene correo de pedidos: avísale tú o completa su correo."


@dataclass(frozen=True)
class Anulacion:
    """Lo que pidió la persona: el motivo del catálogo, su texto (exigido con `OTRO`) y si aprueba avisar al proveedor."""

    motivo: str
    motivo_texto: str | None
    avisar_proveedor: bool = False


async def _datos_para_anular(sesion: AsyncSession, orden_id: UUID) -> Any:
    return (
        await sesion.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM abasto.recepcion r WHERE r.orden_compra_id = o.id) AS con_recepciones, "
                "o.proveedor_despachada_en IS NOT NULL AS despachada, o.correo_estado, pv.correo_pedidos "
                "FROM abasto.orden_compra o JOIN abasto.proveedor pv ON pv.id = o.proveedor_id WHERE o.id = :o"
            ),
            {"o": orden_id},
        )
    ).one()


def _exigir_anulable(orden: Any, datos: Any, usuario_id: UUID, es_administrador: bool) -> None:
    if orden.origen == "externa":
        raise _transicion(TEXTO_OC_EXTERNA)
    if orden.estado == "anulada":
        raise _transicion("Esta OC ya está anulada.")
    if orden.estado in ("cerrada", "cerrada_con_faltante"):
        raise _transicion("Esta OC está cerrada.")
    if orden.estado not in ESTADOS_ANULABLES or datos.con_recepciones:
        raise _transicion("Esta OC ya tiene recepciones: ciérrala con faltante.")
    # 04 RF-COM-019.CA4: ya enviada, solo un Administrador; antes, quien la creó o un Administrador.
    if not es_administrador and (orden.estado == "enviada" or orden.creado_por != usuario_id):
        raise ErrorAbasto(CodigoError.SIN_PERMISO, mensaje=TEXTO_SIN_PERMISO)
    if orden.estado == "enviada" and datos.despachada:
        raise _transicion("El proveedor ya marcó esta OC como despachada: si no va a llegar, ciérrala con faltante.")
    # El correo de la OC aprobada está en la cola o ya saliendo: el trabajador lo manda fuera de su transacción, así que anularla
    # ahora dejaría al proveedor con una OC anulada en su correo y sin aviso. Se espera a que quede `enviada` (y se anula con
    # aviso) o `fallido` (y nadie la recibió).
    if orden.estado == "aprobada" and datos.correo_estado == "pendiente":
        raise _transicion(TEXTO_ENVIANDOSE)


async def anular_por_persona(
    sesion: AsyncSession, orden_id: UUID, revision: int, anulacion: Anulacion, usuario_id: UUID, es_administrador: bool
) -> bool:
    """Una persona anula una OC (04 RF-COM-019). Devuelve si hay que encolar el aviso al proveedor.

    Antes del envío la anula quien la creó o un Administrador; ya enviada, solo un Administrador y solo si no llegó nada ni
    el proveedor la marcó despachada (mini-especificación 2026-11-27-anular). Deja de contar como tránsito porque
    `transito.ORDENES_ABIERTAS` solo cuenta las OC `enviada` y `recepcion_parcial`. El aviso al proveedor sale solo si
    `avisar_proveedor` viene en `True`: la OC queda con `correo_estado = 'pendiente'` y el `correo_para` del maestro, que el
    trabajador exige para mandarlo (nadie escribe el destinatario, RF-COM-024).
    """
    orden = await _bloquear(sesion, orden_id)
    comprobar_revision(orden.revision, revision)
    datos = await _datos_para_anular(sesion, orden_id)
    _exigir_anulable(orden, datos, usuario_id, es_administrador)
    if anulacion.motivo not in MOTIVOS_ANULACION:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Elige un motivo de la lista.")
    texto_libre = (anulacion.motivo_texto or "").strip() or None
    if anulacion.motivo == "OTRO" and texto_libre is None:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Cuéntanos el motivo para anular la OC.")
    correo = None
    if anulacion.avisar_proveedor:
        if orden.estado != "enviada":
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El proveedor todavía no la recibió: no hace falta avisarle.")
        if datos.correo_pedidos is None:
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_SIN_CORREO)
        correo = str(datos.correo_pedidos)
        # Un aviso que la cola no va a mandar (correo de OC pausado o dirección rebotada) se rechaza aquí, antes de anular:
        # la persona decide con la OC intacta en vez de creer que el proveedor quedó avisado (RF-COM-024.CA5).
        await rebotes_oc.exigir_correo_disponible(sesion, correo, "anular")
    texto = texto_libre if anulacion.motivo == "OTRO" else MOTIVOS_ANULACION[anulacion.motivo]
    # `_exigir_anulable` ya rechazó la OC cuyo correo sigue `pendiente`: aquí `pendiente` solo lo deja el aviso aprobado.
    aviso = ", correo_estado = 'pendiente', correo_para = :correo" if correo is not None else ""
    await soltar_pedidos(sesion, orden_id=orden_id)
    await sesion.execute(
        text(
            "UPDATE abasto.orden_compra SET estado = 'anulada', motivo_cierre_texto = :m, "
            f"aprobacion_token_hash = NULL, aprobacion_token_vence_en = NULL{aviso} WHERE id = :id"
        ),
        {"id": orden_id, "m": texto, "correo": correo},
    )
    await registrar_auditoria(
        sesion,
        AccionAuditada.ORDEN_COMPRA_ANULADA,
        "orden_compra",
        orden_id,
        {"estado": orden.estado},
        {"estado": "anulada"},
        detalle={
            "motivo": anulacion.motivo,
            "motivo_texto": texto_libre,
            "desde": orden.estado,
            "aviso_proveedor": correo is not None,
        },
    )
    return correo is not None


async def recepciones(sesion: AsyncSession, orden_id: UUID) -> Sequence[Any]:
    return (
        await sesion.execute(
            text(
                """
                SELECT r.id, r.fecha_recepcion, r.numero_documento, u.nombre AS registrada_por,
                       (SELECT coalesce(sum(x.cantidad), 0) FROM abasto.recepcion_linea x WHERE x.recepcion_id = r.id) AS unidades
                  FROM abasto.recepcion r LEFT JOIN abasto.usuario u ON u.id = r.registrada_por
                 WHERE r.orden_compra_id = :o ORDER BY r.fecha_recepcion, r.creado_en
                """
            ),
            {"o": orden_id},
        )
    ).all()
