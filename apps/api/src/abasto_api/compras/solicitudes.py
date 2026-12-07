"""Pedidos de sucursal (decisión del fundador del bloque 4): la ida y vuelta entre el Encargado y el Comprador.

El Encargado pide un producto para su sucursal (del catálogo o descrito con sus palabras). Si el producto tiene proveedor
principal y ya hay un borrador de ese proveedor × sucursal, el pedido entra ahí como línea «Pedido de sucursal». Si no, espera
en Pedidos y entra solo al próximo borrador: cuando el Comprador arma las órdenes, elige el proveedor principal o lo acepta
(`enganchar_pendientes`). Lo mismo pasa con un pedido que salió de una orden (se quitó la línea, quedó en 0 o se anuló la orden):
vuelve a esperar y la sucursal recibe el aviso. El Comprador lo acepta (puede ajustar la cantidad, en Pedidos o en la línea de
la orden) o lo rechaza con una respuesta, y la sucursal recibe el aviso. Una orden con pedidos sin revisar no se manda a
aprobar ni se envía. La IA no decide nada aquí.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import lineas_especiales
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.revision_fila import comprobar_revision
from abasto_motor.explicacion import n as numero_es

TEXTO_ESTADO: Final = {"pendiente": "Esperando al comprador", "aceptada": "Aceptado", "rechazada": "Rechazado"}
TEXTO_OTRA_SUCURSAL: Final = "Solo puedes pedir productos para tu sucursal."
TEXTO_FALTA_RESPUESTA: Final = "Cuéntale a la sucursal por qué no se compra."
TEXTO_FALTA_PRODUCTO: Final = "Elige un producto del catálogo o descríbelo."


class SolicitudSucursalSalida(BaseModel):
    id: UUID
    revision: int
    sucursal_id: UUID
    sucursal: str
    producto_id: UUID | None
    codigo: str | None
    descripcion: str | None
    texto_producto: str | None
    cantidad: float
    motivo: str
    estado: str
    estado_texto: str
    respuesta: str | None
    resuelta_en: datetime | None
    creado_en: datetime
    orden_compra_id: UUID | None
    orden_numero: int | None
    linea_id: UUID | None
    linea_revision: int | None


_LISTA: Final = """
    SELECT ss.id, ss.revision, ss.sucursal_id, s.nombre AS sucursal, ss.producto_id, p.codigo, p.descripcion,
           ss.texto_producto, ss.cantidad, ss.motivo, ss.estado, ss.respuesta, ss.resuelta_en, ss.creado_en,
           o.id AS orden_compra_id, o.numero AS orden_numero, l.id AS linea_id, l.revision AS linea_revision
      FROM abasto.solicitud_sucursal ss
      JOIN abasto.sucursal s ON s.id = ss.sucursal_id
      LEFT JOIN abasto.producto p ON p.id = ss.producto_id
      LEFT JOIN abasto.orden_compra_linea l ON l.id = ss.orden_compra_linea_id
      LEFT JOIN abasto.orden_compra o ON o.id = l.orden_compra_id
"""


def _salida(fila: Any) -> SolicitudSucursalSalida:
    datos = dict(fila._mapping)
    datos["cantidad"] = float(datos["cantidad"])
    return SolicitudSucursalSalida(**datos, estado_texto=TEXTO_ESTADO[fila.estado])


async def listar(sesion: AsyncSession, estado: str | None = None) -> list[SolicitudSucursalSalida]:
    """Los pedidos de sucursal; el Encargado ve solo los de sus sucursales (lo garantiza la RLS)."""
    filas = await sesion.execute(
        text(
            _LISTA + " WHERE CAST(:estado AS text) IS NULL OR ss.estado = :estado "
            "ORDER BY ss.estado = 'pendiente' DESC, ss.creado_en DESC"
        ),
        {"estado": estado},
    )
    return [_salida(f) for f in filas]


async def ver(sesion: AsyncSession, pedido_id: UUID) -> SolicitudSucursalSalida:
    fila = (await sesion.execute(text(_LISTA + " WHERE ss.id = :id"), {"id": pedido_id})).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return _salida(fila)


def exigir_sucursal_permitida(sucursal_id: UUID, permitidas: Literal["todas"] | tuple[UUID, ...]) -> None:
    """El Encargado pide solo para sus sucursales (la RLS lo vuelve a exigir)."""
    if permitidas != "todas" and sucursal_id not in permitidas:
        raise ErrorAbasto(CodigoError.SIN_PERMISO, mensaje=TEXTO_OTRA_SUCURSAL)


def _nombre(producto: Any, texto_producto: str | None) -> str:
    if producto is not None:
        return f"{producto.codigo} {producto.descripcion or ''}".strip()
    return texto_producto or ""


async def enganchar_pendientes(sesion: AsyncSession, producto_id: UUID | None = None) -> int:
    """Pone en el borrador de su proveedor principal × sucursal los pedidos del catálogo que esperan sin orden.

    Lo llaman los pasos del Comprador (armar órdenes, elegir el proveedor principal); con `producto_id`, solo los de ese
    producto. Un pedido cuyo producto sigue sin proveedor principal se queda esperando. Devuelve cuántos entraron.
    También espera sin orden un pedido ya aceptado cuyo producto no tenía proveedor principal al aceptarlo.
    """
    filas = (
        await sesion.execute(
            text(
                "SELECT id, producto_id, sucursal_id, cantidad, estado FROM abasto.solicitud_sucursal "
                "WHERE estado IN ('pendiente', 'aceptada') AND producto_id IS NOT NULL AND orden_compra_linea_id IS NULL "
                "AND (CAST(:p AS uuid) IS NULL OR producto_id = :p) ORDER BY creado_en FOR UPDATE"
            ),
            {"p": producto_id},
        )
    ).all()
    enganchados = 0
    for fila in filas:
        linea = await lineas_especiales.agregar_al_borrador(
            sesion, fila.producto_id, fila.sucursal_id, Decimal(fila.cantidad), "pedido_sucursal"
        )
        if linea is None:
            continue
        await sesion.execute(
            text("UPDATE abasto.solicitud_sucursal SET orden_compra_linea_id = :l WHERE id = :id"), {"l": linea, "id": fila.id}
        )
        enganchados += 1
    return enganchados


async def _linea_del_pedido(sesion: AsyncSession, linea_id: UUID) -> Any:
    """La línea del pedido con cuántos pedidos suma: si es solo este, la cantidad de la línea es la del pedido."""
    return (
        await sesion.execute(
            text(
                "SELECT l.orden_compra_id, l.revision, l.cantidad, (SELECT count(*) FROM abasto.solicitud_sucursal x "
                "WHERE x.orden_compra_linea_id = l.id) AS pedidos FROM abasto.orden_compra_linea l WHERE l.id = :l"
            ),
            {"l": linea_id},
        )
    ).first()


async def crear(
    sesion: AsyncSession,
    sucursal_id: UUID,
    permitidas: Literal["todas"] | tuple[UUID, ...],
    producto_id: UUID | None,
    texto_producto: str | None,
    cantidad: Decimal,
    motivo: str,
) -> SolicitudSucursalSalida:
    exigir_sucursal_permitida(sucursal_id, permitidas)
    texto = (texto_producto or "").strip() or None
    if producto_id is None and texto is None:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_FALTA_PRODUCTO)
    sucursal = (await sesion.execute(text("SELECT nombre FROM abasto.sucursal WHERE id = :s"), {"s": sucursal_id})).first()
    if sucursal is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    producto = None
    if producto_id is not None:
        producto = (
            await sesion.execute(
                text("SELECT codigo, descripcion FROM abasto.producto WHERE id = :p AND eliminado_en IS NULL"), {"p": producto_id}
            )
        ).first()
        if producto is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        texto = None
    linea = None
    if producto_id is not None:
        linea = await lineas_especiales.agregar_al_borrador(sesion, producto_id, sucursal_id, cantidad, "pedido_sucursal")
    pedido_id = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.solicitud_sucursal (sucursal_id, producto_id, texto_producto, cantidad, motivo, "
                "orden_compra_linea_id) VALUES (:s, :p, :t, :c, :m, :l) RETURNING id"
            ),
            {"s": sucursal_id, "p": producto_id, "t": texto, "c": cantidad, "m": motivo.strip(), "l": linea},
        )
    ).scalar_one()
    await registrar_auditoria(
        sesion,
        AccionAuditada.SOLICITUD_SUCURSAL_CREADA,
        "solicitud_sucursal",
        pedido_id,
        None,
        {"sucursal_id": sucursal_id, "producto_id": producto_id, "cantidad": str(cantidad), "en_orden": linea is not None},
    )
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- evita el ciclo con avisos

    await emitir_evento(
        sesion,
        "solicitud.creada",
        ContenidoEvento(
            proceso_id=f"solicitud.creada:{pedido_id}",
            texto=f"{sucursal.nombre} pide {numero_es(float(cantidad))} de {_nombre(producto, texto)}. Revísalo en Pedidos.",
            entidad="solicitud_sucursal",
            entidad_id=pedido_id,
        ),
    )
    return await ver(sesion, pedido_id)


async def avisar_devueltos(sesion: AsyncSession, devueltos: list[Any]) -> None:
    """Un pedido ya aceptado salió de su orden y vuelve a «Esperando al comprador»: la sucursal lo sabe y queda en la auditoría.

    `devueltos`: filas con `id`, `revision`, `sucursal_id`, `cantidad`, `producto_id`, `codigo`, `descripcion` y `texto_producto`.
    """
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- evita el ciclo con avisos

    for fila in devueltos:
        await registrar_auditoria(
            sesion,
            AccionAuditada.SOLICITUD_SUCURSAL_RESUELTA,
            "solicitud_sucursal",
            fila.id,
            {"estado": "aceptada"},
            {"estado": "pendiente"},
            {"motivo": "salio_de_la_orden"},
        )
        nombre = _nombre(fila if fila.producto_id is not None else None, fila.texto_producto)
        await emitir_evento(
            sesion,
            "solicitud.resuelta",
            ContenidoEvento(
                proceso_id=f"solicitud.devuelta:{fila.id}:{fila.revision}",
                texto=(
                    f"Tu pedido de {numero_es(float(fila.cantidad))} de {nombre} salió de la orden y vuelve a esperar al"
                    " comprador. Entra al próximo borrador o el comprador te avisa si no se compra."
                )[:500],
                entidad="solicitud_sucursal",
                entidad_id=fila.id,
                sucursal_ids=(UUID(str(fila.sucursal_id)),),
            ),
        )


async def resolver(
    sesion: AsyncSession,
    pedido_id: UUID,
    revision: int,
    decision: Literal["aceptar", "rechazar"],
    usuario_id: UUID,
    cantidad: Decimal | None = None,
    respuesta: str | None = None,
) -> SolicitudSucursalSalida:
    """Aceptar (con otra cantidad si hace falta) o rechazar con respuesta; la sucursal recibe el aviso."""
    from abasto_api.compras import ordenes  # noqa: PLC0415 -- evita el ciclo al importar

    fila = (
        await sesion.execute(
            text(
                "SELECT ss.id, ss.revision, ss.estado, ss.sucursal_id, ss.producto_id, ss.texto_producto, ss.cantidad, "
                "ss.orden_compra_linea_id, p.codigo, p.descripcion FROM abasto.solicitud_sucursal ss "
                "LEFT JOIN abasto.producto p ON p.id = ss.producto_id WHERE ss.id = :id FOR UPDATE OF ss"
            ),
            {"id": pedido_id},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(int(fila.revision), revision)
    if fila.estado != "pendiente":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Este pedido ya fue revisado.")
    texto_respuesta = (respuesta or "").strip() or None
    linea = fila.orden_compra_linea_id
    nueva_cantidad = fila.cantidad
    actual = None if linea is None else await _linea_del_pedido(sesion, linea)
    solo_este = actual is not None and actual.pedidos == 1
    if decision == "rechazar":
        if texto_respuesta is None:
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_FALTA_RESPUESTA)
        await sesion.execute(
            text(
                "UPDATE abasto.solicitud_sucursal SET estado = 'rechazada', respuesta = :r, resuelta_por = :u, "
                "resuelta_en = now(), orden_compra_linea_id = NULL WHERE id = :id"
            ),
            {"r": texto_respuesta, "u": usuario_id, "id": pedido_id},
        )
        if actual is not None:
            # Si la línea es solo de este pedido sale entera, aunque el Comprador ya le haya cambiado la cantidad.
            restar = actual.cantidad if solo_este else min(Decimal(fila.cantidad), actual.cantidad)
            await lineas_especiales.restar_de_la_linea(sesion, linea, restar)
    else:
        if cantidad is None:
            if actual is not None and solo_este:
                # Sin otra cantidad, lo aceptado es lo que dice la línea (el Comprador pudo ajustarla en la orden).
                nueva_cantidad = actual.cantidad
        else:
            nueva_cantidad = cantidad
            if actual is not None:
                # El Comprador pudo bajar la línea antes: lo de los otros pedidos nunca es negativo y la línea queda con al
                # menos lo que se acepta ahora.
                objetivo = (
                    cantidad if solo_este else max(actual.cantidad - min(Decimal(fila.cantidad), actual.cantidad), 0) + cantidad
                )
                if objetivo != actual.cantidad:
                    await ordenes.cambiar_linea(sesion, actual.orden_compra_id, linea, int(actual.revision), objetivo, None)
        if linea is None and fila.producto_id is not None:
            # Un pedido del catálogo que esperaba sin orden entra ahora al borrador de su proveedor principal.
            linea = await lineas_especiales.agregar_al_borrador(
                sesion, fila.producto_id, fila.sucursal_id, Decimal(nueva_cantidad), "pedido_sucursal"
            )
        await sesion.execute(
            text(
                "UPDATE abasto.solicitud_sucursal SET estado = 'aceptada', cantidad = :c, respuesta = :r, resuelta_por = :u, "
                "resuelta_en = now(), orden_compra_linea_id = :l WHERE id = :id"
            ),
            {"c": nueva_cantidad, "r": texto_respuesta, "u": usuario_id, "id": pedido_id, "l": linea},
        )
    hacia = "rechazada" if decision == "rechazar" else "aceptada"
    await registrar_auditoria(
        sesion,
        AccionAuditada.SOLICITUD_SUCURSAL_RESUELTA,
        "solicitud_sucursal",
        pedido_id,
        {"estado": fila.estado, "cantidad": str(fila.cantidad)},
        {"estado": hacia, "cantidad": str(nueva_cantidad)},
    )
    nombre = _nombre(fila if fila.producto_id is not None else None, fila.texto_producto)
    if decision == "rechazar":
        texto = f"El comprador no va a comprar {nombre}: {texto_respuesta}"
    else:
        texto = f"El comprador aceptó tu pedido de {numero_es(float(nueva_cantidad))} de {nombre}."
        if linea is None:
            texto += (
                " Lo va a gestionar aparte."
                if fila.producto_id is None
                else " Entra a una orden apenas el producto tenga proveedor principal."
            )
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- evita el ciclo con avisos

    await emitir_evento(
        sesion,
        "solicitud.resuelta",
        ContenidoEvento(
            proceso_id=f"solicitud.resuelta:{pedido_id}:{fila.revision}",
            texto=texto[:500],
            entidad="solicitud_sucursal",
            entidad_id=pedido_id,
            sucursal_ids=(UUID(str(fila.sucursal_id)),),
        ),
    )
    return await ver(sesion, pedido_id)
