"""El documento de traslado de 00 §6.2: borrador, aprobación, preparación, despacho y recepción (04 RF-TRA-002 a 007).

Decisión del fundador del 18-11-2026: nada se traslada sin la aprobación de un Administrador; el Encargado del origen prepara y
despacha con el documento en PDF, y el del destino recibe, total o parcial. Cada función corre en la transacción de la ruta y
bloquea el traslado con `FOR UPDATE`; `app.validar_transicion` vuelve a comprobar cada cambio de estado. La matriz de permisos
dice qué rol hace qué; aquí se revisa además que el Encargado actúe sobre su sucursal (07 RF-API-013.CA4): la RLS le deja ver
los traslados de origen o destino suyo, pero despachar es del origen y recibir es del destino.

TODO(definitiva): `ruta_traslado` y la fecha esperada con atraso (RF-TRA-006), los avisos `traslado.enviado` y
`traslado.con_diferencia`, el correlativo de `abasto.correlativo` (07 RF-BD-014.CA5) y crear un traslado a mano (RF-TRA-002.CA2).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import servicio
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.revision_fila import comprobar_revision
from abasto_api.sucursales.comprobaciones import registrar_comprobacion_de_datos, registrar_comprobacion_de_pendientes

TEXTO_ESTADO: Final = {
    "borrador": "Borrador",
    "aprobado": "Aprobado",
    "en_preparacion": "En preparación",
    "enviado": "En camino",
    "recibido_parcial": "Recibido en parte",
    "recibido": "Recibido",
    "anulado": "Anulado",
}
ABIERTOS: Final = frozenset({"borrador", "aprobado", "en_preparacion"})
"""Los que todavía no salen: sus productos quedan marcados en la vista de sugeridos (RF-TRA-001.CA4)."""
A_DESPACHAR: Final = frozenset({"aprobado", "en_preparacion"})
EN_CAMINO: Final = frozenset({"enviado", "recibido_parcial"})


async def _tiene_traslados(sesion: AsyncSession, sucursal_id: UUID) -> bool:
    consulta = "SELECT EXISTS (SELECT 1 FROM abasto.traslado WHERE :s IN (sucursal_origen_id, sucursal_destino_id))"
    return bool((await sesion.execute(text(consulta), {"s": sucursal_id})).scalar())


async def _traslados_pendientes(sesion: AsyncSession, sucursal_id: UUID) -> dict[str, list[str]]:
    """Los traslados que todavía no terminan impiden desactivar la sucursal (07 `SUCURSAL_CON_PENDIENTES`)."""
    filas = await sesion.execute(
        text(
            "SELECT numero FROM abasto.traslado WHERE :s IN (sucursal_origen_id, sucursal_destino_id) "
            "AND estado NOT IN ('recibido', 'anulado') ORDER BY numero"
        ),
        {"s": sucursal_id},
    )
    numeros = [f"TR N° {f.numero}" for f in filas]
    return {"traslados": numeros} if numeros else {}


registrar_comprobacion_de_datos("traslado", _tiene_traslados)
registrar_comprobacion_de_pendientes("traslados", _traslados_pendientes)


@dataclass(frozen=True)
class Cantidad:
    linea_id: UUID
    cantidad: Decimal


def _transicion(mensaje: str) -> ErrorAbasto:
    return ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=mensaje)


_BLOQUEAR = text(
    """
    SELECT t.id, t.numero, t.estado, t.revision, t.fecha_envio, t.sucursal_origen_id, t.sucursal_destino_id,
           o.nombre AS origen, d.nombre AS destino,
           app.sucursal_permitida(t.sucursal_origen_id) AS origen_mio,
           app.sucursal_permitida(t.sucursal_destino_id) AS destino_mio
      FROM abasto.traslado t
      JOIN abasto.sucursal o ON o.id = t.sucursal_origen_id
      JOIN abasto.sucursal d ON d.id = t.sucursal_destino_id
     WHERE t.id = :id
       FOR UPDATE OF t
    """
)


async def _bloquear(sesion: AsyncSession, traslado_id: UUID) -> Any:
    fila = (await sesion.execute(_BLOQUEAR, {"id": traslado_id})).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


def _exigir_origen(traslado: Any) -> None:
    if not traslado.origen_mio:
        raise ErrorAbasto(
            CodigoError.SUCURSAL_NO_PERMITIDA,
            mensaje=f"Este traslado lo prepara y lo despacha {traslado.origen}: no es una de tus sucursales.",
        )


def _exigir_destino(traslado: Any) -> None:
    if not traslado.destino_mio:
        raise ErrorAbasto(
            CodigoError.SUCURSAL_NO_PERMITIDA,
            mensaje=f"Este traslado lo recibe {traslado.destino}: no es una de tus sucursales.",
        )


async def _cambiar_estado(
    sesion: AsyncSession, traslado: Any, hacia: str, accion: AccionAuditada, extra: str = "", **datos: Any
) -> None:
    await sesion.execute(
        text(f"UPDATE abasto.traslado SET estado = :hacia{extra} WHERE id = :id"),  # noqa: S608 -- `extra` es fijo
        {"id": traslado.id, "hacia": hacia, **datos},
    )
    detalle = {k: str(v) for k, v in datos.items() if k not in ("u",)}
    await registrar_auditoria(
        sesion, accion, "traslado", traslado.id, {"estado": traslado.estado}, {"estado": hacia}, detalle=detalle or None
    )


# ---------------------------------------------------------------- borradores desde lo sugerido

_SUGERIDOS = text(
    """
    SELECT r.id, r.producto_id, r.sucursal_origen_id, r.sucursal_destino_id, r.tipo, r.cantidad, p.costo_unitario_clp AS costo
      FROM abasto.resultado_traslado r
      JOIN abasto.producto p ON p.id = r.producto_id
     WHERE r.corrida_id = :corrida
       AND (CAST(:ids AS uuid[]) IS NULL OR r.id = ANY(CAST(:ids AS uuid[])))
       AND NOT EXISTS (
            SELECT 1 FROM abasto.traslado t JOIN abasto.traslado_linea l ON l.traslado_id = t.id
             WHERE t.estado IN ('borrador', 'aprobado', 'en_preparacion') AND l.producto_id = r.producto_id
               AND t.sucursal_origen_id = r.sucursal_origen_id AND t.sucursal_destino_id = r.sucursal_destino_id)
     ORDER BY r.sucursal_origen_id, r.sucursal_destino_id
    """
)


async def crear_desde_sugeridos(sesion: AsyncSession, seleccion: Sequence[UUID] | None) -> list[UUID]:
    """Un borrador por origen × destino × tipo con las filas elegidas de la corrida vigente (RF-TRA-002.CA1).

    Las filas que ya están en un traslado que no ha salido se omiten (RF-TRA-001.CA4). Las cantidades son las del motor.
    """
    corrida = await servicio.corrida_vigente(sesion)
    if corrida is None:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Calcula las sugerencias antes de armar traslados.")
    # El candado antes de leer: dos armados a la vez (dos personas o dos pestañas) no pasan los dos el filtro de «ya está en
    # un traslado que no sale» antes de que exista el borrador del otro (revisión 12-12-2026 #40).
    await sesion.execute(text("SELECT pg_advisory_xact_lock(hashtext('traslado' || CAST(app.empresa_actual() AS text)))"))
    ids = None if seleccion is None else [str(x) for x in seleccion]
    filas = (await sesion.execute(_SUGERIDOS, {"corrida": corrida.id, "ids": ids})).all()
    if not filas:
        raise ErrorAbasto(
            CodigoError.VALIDACION,
            mensaje="No hay traslados sugeridos para armar: o no hay, o ya están en un traslado que todavía no sale.",
        )
    grupos: dict[tuple[UUID, UUID, str], list[Any]] = {}
    for fila in filas:
        grupos.setdefault((fila.sucursal_origen_id, fila.sucursal_destino_id, fila.tipo), []).append(fila)
    creados = []
    for (origen, destino, tipo), lineas in grupos.items():
        traslado_id = (
            await sesion.execute(
                text(
                    """
                    INSERT INTO abasto.traslado (numero, sucursal_origen_id, sucursal_destino_id, tipo, corrida_id)
                    SELECT coalesce(max(numero), 0) + 1, :o, :d, :t, :c FROM abasto.traslado RETURNING id
                    """
                ),
                {"o": origen, "d": destino, "t": tipo, "c": corrida.id},
            )
        ).scalar_one()
        await sesion.execute(
            text(
                "INSERT INTO abasto.traslado_linea (traslado_id, producto_id, cantidad_sugerida, cantidad_enviada, "
                "costo_unitario_clp) VALUES (:t, :p, :c, :c, :costo)"
            ),
            [{"t": traslado_id, "p": x.producto_id, "c": x.cantidad, "costo": x.costo} for x in lineas],
        )
        await registrar_auditoria(
            sesion,
            AccionAuditada.TRASLADO_CREADO,
            "traslado",
            traslado_id,
            despues={"estado": "borrador", "lineas": len(lineas)},
            detalle={"corrida_id": corrida.id},
        )
        creados.append(traslado_id)
    return creados


async def cambiar_linea(
    sesion: AsyncSession, traslado_id: UUID, linea_id: UUID, revision: int, cantidad: Decimal, motivo: str | None
) -> None:
    """Cambia una línea del borrador; si se aparta de lo sugerido pide motivo (RF-TRA-002.CA4)."""
    traslado = await _bloquear(sesion, traslado_id)
    comprobar_revision(traslado.revision, revision)
    if traslado.estado != "borrador":
        raise _transicion("Solo se cambia un traslado en borrador: uno aprobado ya no se toca.")
    linea = (
        await sesion.execute(
            text("SELECT cantidad_sugerida, cantidad_enviada FROM abasto.traslado_linea WHERE id = :l AND traslado_id = :t"),
            {"l": linea_id, "t": traslado_id},
        )
    ).first()
    if linea is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    distinta = linea.cantidad_sugerida is not None and cantidad != linea.cantidad_sugerida
    if distinta and not motivo:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Te apartas de lo sugerido: escribe el motivo.")
    await sesion.execute(
        text("UPDATE abasto.traslado_linea SET cantidad_enviada = :c, motivo_cambio = :m WHERE id = :l"),
        {"c": cantidad, "m": motivo if distinta else None, "l": linea_id},
    )
    await sesion.execute(text("UPDATE abasto.traslado SET revision = revision WHERE id = :t"), {"t": traslado_id})
    await registrar_auditoria(
        sesion,
        AccionAuditada.TRASLADO_LINEA_CAMBIADA,
        "traslado_linea",
        linea_id,
        {"cantidad_enviada": linea.cantidad_enviada},
        {"cantidad_enviada": cantidad},
        detalle={"traslado_id": traslado_id, "motivo": motivo} if distinta else {"traslado_id": traslado_id},
    )


# ---------------------------------------------------------------- transiciones


async def aprobar(sesion: AsyncSession, traslado_id: UUID, revision: int, usuario_id: UUID) -> None:
    """`borrador` → `aprobado`: desde aquí lo aprobado está comprometido en el origen y es tránsito para el destino."""
    traslado = await _bloquear(sesion, traslado_id)
    comprobar_revision(traslado.revision, revision)
    if traslado.estado != "borrador":
        raise _transicion("Solo se aprueba un traslado en borrador.")
    con_cantidad = (
        await sesion.execute(
            text("SELECT count(*) FROM abasto.traslado_linea WHERE traslado_id = :t AND cantidad_enviada > 0"),
            {"t": traslado_id},
        )
    ).scalar_one()
    if not con_cantidad:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El traslado no tiene ninguna línea con cantidad.")
    await _cambiar_estado(
        sesion, traslado, "aprobado", AccionAuditada.TRASLADO_APROBADO, ", aprobado_por = :u, aprobado_en = now()", u=usuario_id
    )


async def preparar(sesion: AsyncSession, traslado_id: UUID, revision: int, usuario_id: UUID) -> None:
    """`aprobado` → `en_preparacion`, por el origen."""
    traslado = await _bloquear(sesion, traslado_id)
    comprobar_revision(traslado.revision, revision)
    _exigir_origen(traslado)
    if traslado.estado != "aprobado":
        raise _transicion("Solo se prepara un traslado aprobado: nada se traslada sin aprobación.")
    await _cambiar_estado(
        sesion,
        traslado,
        "en_preparacion",
        AccionAuditada.TRASLADO_PREPARADO,
        ", preparado_por = :u, preparado_en = now()",
        u=usuario_id,
    )


async def _lineas(sesion: AsyncSession, traslado_id: UUID) -> dict[UUID, Any]:
    filas = await sesion.execute(
        text("SELECT id, producto_id, cantidad_enviada, cantidad_recibida FROM abasto.traslado_linea WHERE traslado_id = :t"),
        {"t": traslado_id},
    )
    return {f.id: f for f in filas}


def _exigir_propias(cantidades: Sequence[Cantidad], propias: dict[UUID, Any]) -> None:
    if any(x.linea_id not in propias for x in cantidades) or len({x.linea_id for x in cantidades}) != len(cantidades):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Hay líneas que no son de este traslado o vienen repetidas.")


async def enviar(
    sesion: AsyncSession, traslado_id: UUID, revision: int, fecha: date, cantidades: Sequence[Cantidad], usuario_id: UUID
) -> None:
    """`aprobado` o `en_preparacion` → `enviado` con lo que realmente salió (RF-TRA-003), nunca más de lo aprobado."""
    traslado = await _bloquear(sesion, traslado_id)
    comprobar_revision(traslado.revision, revision)
    _exigir_origen(traslado)
    if traslado.estado not in A_DESPACHAR:
        raise _transicion("Solo se despacha un traslado aprobado: nada se traslada sin aprobación.")
    if fecha > servicio.hoy():
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="La fecha de envío no puede ser futura.")
    propias = await _lineas(sesion, traslado_id)
    _exigir_propias(cantidades, propias)
    enviadas = {linea_id: fila.cantidad_enviada for linea_id, fila in propias.items()}
    for x in cantidades:
        if x.cantidad > propias[x.linea_id].cantidad_enviada:
            raise ErrorAbasto(
                CodigoError.VALIDACION,
                mensaje="No puedes despachar más de lo aprobado. Si hace falta más, pide otro traslado.",
            )
        enviadas[x.linea_id] = x.cantidad
    if not any(c > 0 for c in enviadas.values()):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Anota cuánto salió de al menos una línea.")
    ceros = [linea_id for linea_id, c in enviadas.items() if c <= 0]
    if ceros:
        await sesion.execute(
            text("DELETE FROM abasto.traslado_linea WHERE id = ANY(CAST(:ids AS uuid[]))"), {"ids": [str(x) for x in ceros]}
        )
    await sesion.execute(
        text("UPDATE abasto.traslado_linea SET cantidad_enviada = :c WHERE id = :l"),
        [{"c": c, "l": linea_id} for linea_id, c in enviadas.items() if c > 0],
    )
    await _cambiar_estado(
        sesion,
        traslado,
        "enviado",
        AccionAuditada.TRASLADO_ENVIADO,
        ", fecha_envio = :f, enviado_por = :u, enviado_en = now()",
        f=fecha,
        u=usuario_id,
    )


async def recibir(
    sesion: AsyncSession,
    traslado_id: UUID,
    revision: int,
    fecha: date,
    cantidades: Sequence[Cantidad],
    terminar: bool,
    usuario_id: UUID,
) -> str:
    """Anota lo que llegó (RF-TRA-004). Queda `recibido` si llegó todo o si se da por terminado; si no, `recibido_parcial`.

    Lo que falta de un traslado `recibido_parcial` sigue en camino hasta que llega o se da por terminado. Devuelve el estado.
    """
    traslado = await _bloquear(sesion, traslado_id)
    comprobar_revision(traslado.revision, revision)
    _exigir_destino(traslado)
    if traslado.estado not in EN_CAMINO:
        raise _transicion("Solo se recibe un traslado que ya salió del origen.")
    if fecha > servicio.hoy() or (traslado.fecha_envio is not None and fecha < traslado.fecha_envio):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="La fecha de recepción no puede ser futura ni anterior al envío.")
    propias = await _lineas(sesion, traslado_id)
    _exigir_propias(cantidades, propias)
    con_cantidad = [x for x in cantidades if x.cantidad > 0]
    if not con_cantidad and not terminar:
        raise ErrorAbasto(
            CodigoError.VALIDACION,
            mensaje="Anota cuánto llegó de al menos una línea, o dalo por terminado si no va a llegar más.",
        )
    for x in con_cantidad:
        fila = propias[x.linea_id]
        if fila.cantidad_recibida + x.cantidad > fila.cantidad_enviada:
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Estás anotando más de lo que salió del origen.")
    if con_cantidad:
        await sesion.execute(
            text(
                "INSERT INTO abasto.traslado_recepcion (traslado_id, traslado_linea_id, producto_id, fecha_recepcion, cantidad) "
                "VALUES (:t, :l, :p, :f, :c)"
            ),
            [
                {"t": traslado_id, "l": x.linea_id, "p": propias[x.linea_id].producto_id, "f": fecha, "c": x.cantidad}
                for x in con_cantidad
            ],
        )
        await sesion.execute(
            text("UPDATE abasto.traslado_linea SET cantidad_recibida = cantidad_recibida + :c WHERE id = :l"),
            [{"c": x.cantidad, "l": x.linea_id} for x in con_cantidad],
        )
    falta = (
        await sesion.execute(
            text("SELECT count(*) FROM abasto.traslado_linea WHERE traslado_id = :t AND cantidad_recibida < cantidad_enviada"),
            {"t": traslado_id},
        )
    ).scalar_one()
    estado = "recibido" if terminar or not falta else "recibido_parcial"
    extra = ", fecha_recepcion = :f"
    if estado == "recibido":
        extra += ", recibido_en = now(), tiene_diferencia = :dif"
    datos: dict[str, Any] = {"f": fecha}
    if estado == "recibido":
        datos["dif"] = bool(falta)
    if estado != traslado.estado:
        await _cambiar_estado(sesion, traslado, estado, AccionAuditada.TRASLADO_RECIBIDO, extra, **datos)
    else:
        await sesion.execute(
            text("UPDATE abasto.traslado SET fecha_recepcion = :f WHERE id = :id"), {"f": fecha, "id": traslado.id}
        )
        await registrar_auditoria(
            sesion,
            AccionAuditada.TRASLADO_RECIBIDO,
            "traslado",
            traslado.id,
            detalle={"lineas": {str(x.linea_id): str(x.cantidad) for x in con_cantidad}},
        )
    return estado


async def anular(sesion: AsyncSession, traslado_id: UUID, revision: int, motivo: str, es_administrador: bool) -> None:
    """Anula un traslado que no ha salido (RF-TRA-005). Uno ya aprobado solo lo anula un Administrador."""
    traslado = await _bloquear(sesion, traslado_id)
    comprobar_revision(traslado.revision, revision)
    if traslado.estado in EN_CAMINO or traslado.estado == "recibido":
        raise _transicion("Un traslado enviado no se anula: si no llegó, recíbelo con cantidad 0.")
    if traslado.estado not in ABIERTOS:
        raise _transicion("Este traslado ya está anulado.")
    if traslado.estado != "borrador" and not es_administrador:
        raise ErrorAbasto(
            CodigoError.SIN_PERMISO,
            mensaje="Un traslado aprobado solo lo anula un Administrador.",
            detalle={"accion": "traslados.aprobar"},
        )
    await _cambiar_estado(sesion, traslado, "anulado", AccionAuditada.TRASLADO_ANULADO, ", motivo_anulacion = :m", m=motivo)


# ---------------------------------------------------------------- lectura

_LISTA = """
    SELECT t.id, t.revision, t.numero, t.estado, t.tipo, o.nombre AS origen, d.nombre AS destino,
           t.sucursal_origen_id, t.sucursal_destino_id, t.fecha_envio, t.fecha_recepcion, t.tiene_diferencia,
           t.motivo_anulacion, t.creado_en, t.aprobado_en, t.preparado_en, t.enviado_en, t.recibido_en,
           ua.nombre AS aprobado_por, up.nombre AS preparado_por, ue.nombre AS enviado_por, uc.nombre AS creado_por,
           app.sucursal_permitida(t.sucursal_origen_id) AS origen_mio,
           app.sucursal_permitida(t.sucursal_destino_id) AS destino_mio,
           (SELECT count(*) FROM abasto.traslado_linea l WHERE l.traslado_id = t.id) AS lineas,
           (SELECT coalesce(sum(l.cantidad_enviada * l.costo_unitario_clp), 0) FROM abasto.traslado_linea l
             WHERE l.traslado_id = t.id) AS valor_clp
      FROM abasto.traslado t
      JOIN abasto.sucursal o ON o.id = t.sucursal_origen_id
      JOIN abasto.sucursal d ON d.id = t.sucursal_destino_id
      LEFT JOIN abasto.usuario ua ON ua.id = t.aprobado_por
      LEFT JOIN abasto.usuario up ON up.id = t.preparado_por
      LEFT JOIN abasto.usuario ue ON ue.id = t.enviado_por
      LEFT JOIN abasto.usuario uc ON uc.id = t.creado_por
"""


async def listar(sesion: AsyncSession) -> Sequence[Any]:
    return (await sesion.execute(text(_LISTA + " ORDER BY t.numero DESC"))).all()


async def detalle(sesion: AsyncSession, traslado_id: UUID) -> tuple[Any, Sequence[Any], Sequence[Any]]:
    traslado = (await sesion.execute(text(_LISTA + " WHERE t.id = :id"), {"id": traslado_id})).first()
    if traslado is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    lineas = (
        await sesion.execute(
            text(
                """
                SELECT l.id, l.revision, p.codigo, p.descripcion, p.unidad_base, l.cantidad_sugerida, l.cantidad_enviada,
                       l.cantidad_recibida, l.costo_unitario_clp, l.motivo_cambio
                  FROM abasto.traslado_linea l JOIN abasto.producto p ON p.id = l.producto_id
                 WHERE l.traslado_id = :t ORDER BY p.codigo
                """
            ),
            {"t": traslado_id},
        )
    ).all()
    recepciones = (
        await sesion.execute(
            text(
                """
                SELECT r.id, r.fecha_recepcion, p.codigo, r.cantidad, u.nombre AS registrada_por, r.creado_en
                  FROM abasto.traslado_recepcion r JOIN abasto.producto p ON p.id = r.producto_id
                  LEFT JOIN abasto.usuario u ON u.id = r.creado_por
                 WHERE r.traslado_id = :t ORDER BY r.creado_en, p.codigo
                """
            ),
            {"t": traslado_id},
        )
    ).all()
    return traslado, lineas, recepciones


async def en_traslado_abierto(sesion: AsyncSession) -> dict[tuple[UUID, UUID, UUID], int]:
    """(producto, origen, destino) → número del traslado que todavía no sale (RF-TRA-001.CA4)."""
    filas = await sesion.execute(
        text(
            """
            SELECT l.producto_id, t.sucursal_origen_id, t.sucursal_destino_id, t.numero
              FROM abasto.traslado t JOIN abasto.traslado_linea l ON l.traslado_id = t.id
             WHERE t.estado IN ('borrador', 'aprobado', 'en_preparacion')
            """
        )
    )
    return {(f.producto_id, f.sucursal_origen_id, f.sucursal_destino_id): f.numero for f in filas}


async def empresa(sesion: AsyncSession) -> str:
    nombre = (
        await sesion.execute(text("SELECT nombre_fantasia FROM abasto.empresa WHERE id = app.empresa_actual()"))
    ).scalar_one()
    return str(nombre)
