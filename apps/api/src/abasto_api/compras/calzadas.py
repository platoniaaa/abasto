"""Compras calzadas (decisión del fundador del bloque 4): comprar para el pedido confirmado de un cliente.

La calzada va como línea «Calzada» al borrador del proveedor principal × sucursal. Para el motor no existe mientras la orden no
se envía; desde el envío y hasta que se marca entregada, su cantidad queda comprometida para el cliente (y se compensa con el
tránsito de su línea). Al entregarla, la venta de ese día se separa como venta especial (`motor_entrada`).
`referencia_cliente` es un número de cotización o similar: nunca va al documento que recibe el proveedor.
"""

from datetime import date
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import lineas_especiales
from abasto_api.compras.servicio import hoy
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.revision_fila import comprobar_revision

TEXTO_SIN_PROVEEDOR: Final = (
    "Guardé el pedido, pero este producto no tiene proveedor principal. "
    "Elige uno en la ficha del producto y lo agrego a la orden."
)
TEXTO_ESTADO: Final = {"pendiente": "Por agregar", "en_orden": "En orden", "entregada": "Entregada", "anulada": "Anulada"}


class CompraCalzadaSalida(BaseModel):
    id: UUID
    revision: int
    producto_id: UUID
    codigo: str
    descripcion: str | None
    sucursal_id: UUID
    sucursal: str
    cantidad: float
    referencia_cliente: str
    necesita_para: date
    estado: str
    estado_texto: str
    nota: str | None
    fecha_entrega: date | None
    orden_compra_id: UUID | None
    orden_numero: int | None
    orden_estado: str | None
    aviso: str | None = None


_LISTA: Final = """
    SELECT cc.id, cc.revision, cc.producto_id, p.codigo, p.descripcion, cc.sucursal_id, s.nombre AS sucursal, cc.cantidad,
           cc.referencia_cliente, cc.necesita_para, cc.estado, cc.nota, cc.fecha_entrega,
           o.id AS orden_compra_id, o.numero AS orden_numero, o.estado AS orden_estado
      FROM abasto.compra_calzada cc
      JOIN abasto.producto p ON p.id = cc.producto_id
      JOIN abasto.sucursal s ON s.id = cc.sucursal_id
      LEFT JOIN abasto.orden_compra_linea l ON l.id = cc.orden_compra_linea_id
      LEFT JOIN abasto.orden_compra o ON o.id = l.orden_compra_id
"""


def _salida(fila: Any, aviso: str | None = None) -> CompraCalzadaSalida:
    datos = dict(fila._mapping)
    datos["cantidad"] = float(datos["cantidad"])
    return CompraCalzadaSalida(**datos, estado_texto=TEXTO_ESTADO[fila.estado], aviso=aviso)


async def listar(sesion: AsyncSession, estado: str | None = None) -> list[CompraCalzadaSalida]:
    filas = await sesion.execute(
        text(
            _LISTA + " WHERE CAST(:estado AS text) IS NULL OR cc.estado = :estado "
            "ORDER BY cc.estado = 'pendiente' DESC, cc.necesita_para, p.codigo"
        ),
        {"estado": estado},
    )
    return [_salida(f) for f in filas]


async def ver(sesion: AsyncSession, calzada_id: UUID, aviso: str | None = None) -> CompraCalzadaSalida:
    fila = (await sesion.execute(text(_LISTA + " WHERE cc.id = :id"), {"id": calzada_id})).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return _salida(fila, aviso)


async def _ir_a_la_orden(sesion: AsyncSession, fila: Any) -> str | None:
    """Agrega la calzada al borrador; sin proveedor principal la deja «Por agregar» y devuelve el aviso."""
    linea = await lineas_especiales.agregar_al_borrador(
        sesion, fila.producto_id, fila.sucursal_id, Decimal(fila.cantidad), "calzada"
    )
    if linea is None:
        return TEXTO_SIN_PROVEEDOR
    await sesion.execute(
        text("UPDATE abasto.compra_calzada SET estado = 'en_orden', orden_compra_linea_id = :l WHERE id = :id"),
        {"l": linea, "id": fila.id},
    )
    return None


async def crear(
    sesion: AsyncSession,
    producto_id: UUID,
    sucursal_id: UUID,
    cantidad: Decimal,
    referencia_cliente: str,
    necesita_para: date,
    nota: str | None = None,
) -> CompraCalzadaSalida:
    """«Guardar y agregar a la orden»: guarda la calzada y la suma a la línea calzada del borrador del proveedor principal."""
    for tabla, id_ in (("producto", producto_id), ("sucursal", sucursal_id)):
        filtro = " AND eliminado_en IS NULL" if tabla == "producto" else ""
        if (await sesion.execute(text(f"SELECT 1 FROM abasto.{tabla} WHERE id = :id{filtro}"), {"id": id_})).first() is None:  # noqa: S608
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    fila = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.compra_calzada (producto_id, sucursal_id, cantidad, referencia_cliente, necesita_para, nota) "
                "VALUES (:p, :s, :c, :r, :n, :nota) RETURNING id, producto_id, sucursal_id, cantidad"
            ),
            {
                "p": producto_id,
                "s": sucursal_id,
                "c": cantidad,
                "r": referencia_cliente.strip(),
                "n": necesita_para,
                "nota": (nota or "").strip() or None,
            },
        )
    ).one()
    aviso = await _ir_a_la_orden(sesion, fila)
    await registrar_auditoria(
        sesion,
        AccionAuditada.COMPRA_CALZADA_CREADA,
        "compra_calzada",
        fila.id,
        None,
        {"producto_id": producto_id, "sucursal_id": sucursal_id, "cantidad": str(cantidad), "necesita_para": necesita_para},
    )
    return await ver(sesion, fila.id, aviso)


async def _bloquear(sesion: AsyncSession, calzada_id: UUID, revision: int) -> Any:
    fila = (
        await sesion.execute(
            text(
                "SELECT id, producto_id, sucursal_id, cantidad, estado, orden_compra_linea_id, revision "
                "FROM abasto.compra_calzada WHERE id = :id FOR UPDATE"
            ),
            {"id": calzada_id},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(int(fila.revision), revision)
    return fila


async def _auditar(sesion: AsyncSession, fila: Any, hacia: str) -> None:
    await registrar_auditoria(
        sesion, AccionAuditada.COMPRA_CALZADA_CAMBIADA, "compra_calzada", fila.id, {"estado": fila.estado}, {"estado": hacia}
    )


async def agregar_a_orden(sesion: AsyncSession, calzada_id: UUID, revision: int) -> CompraCalzadaSalida:
    """Reintenta una calzada «Por agregar» (por ejemplo, después de elegir el proveedor principal)."""
    fila = await _bloquear(sesion, calzada_id, revision)
    if fila.estado != "pendiente":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Esta compra ya no está por agregar.")
    aviso = await _ir_a_la_orden(sesion, fila)
    if aviso is None:
        await _auditar(sesion, fila, "en_orden")
    return await ver(sesion, calzada_id, aviso)


async def _sacar_del_borrador(sesion: AsyncSession, fila: Any, hacia: str, fecha_entrega: date | None = None) -> None:
    """Pasa la calzada a `hacia`; si su línea está en una orden que aún se edita, la suelta y le resta su cantidad.

    En una orden ya enviada la línea es historia de la orden y se conserva el enlace.
    """
    linea = fila.orden_compra_linea_id
    estado_orden = None
    if linea is not None:
        estado_orden = (
            await sesion.execute(
                text(
                    "SELECT o.estado FROM abasto.orden_compra_linea l JOIN abasto.orden_compra o ON o.id = l.orden_compra_id "
                    "WHERE l.id = :l FOR UPDATE OF o"  # bloquea la orden: nadie la envía entre decidir y soltar
                ),
                {"l": linea},
            )
        ).scalar()
    if estado_orden == "por_aprobar":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=lineas_especiales.TEXTO_ORDEN_EN_APROBACION)
    soltar = estado_orden in lineas_especiales.ESTADOS_EDITABLES
    # Un solo UPDATE: el CHECK pide la fecha de entrega junto con el estado `entregada`.
    await sesion.execute(
        text(
            "UPDATE abasto.compra_calzada SET estado = :e, fecha_entrega = :f"
            + (", orden_compra_linea_id = NULL" if soltar else "")
            + " WHERE id = :id"
        ),
        {"e": hacia, "f": fecha_entrega, "id": fila.id},
    )
    if soltar:
        await lineas_especiales.restar_de_la_linea(sesion, linea, Decimal(fila.cantidad))
    await _auditar(sesion, fila, hacia)


async def marcar_entregada(
    sesion: AsyncSession, calzada_id: UUID, revision: int, fecha: date | None = None
) -> CompraCalzadaSalida:
    """El cliente se llevó su pedido: deja de estar comprometido y la venta de ese día se separa como especial."""
    fila = await _bloquear(sesion, calzada_id, revision)
    if fila.estado != "en_orden":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Solo se entrega una compra que está en una orden.")
    await _sacar_del_borrador(sesion, fila, "entregada", fecha_entrega=fecha or hoy())
    return await ver(sesion, calzada_id)


async def anular(sesion: AsyncSession, calzada_id: UUID, revision: int) -> CompraCalzadaSalida:
    fila = await _bloquear(sesion, calzada_id, revision)
    if fila.estado not in ("pendiente", "en_orden"):
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Esta compra ya está entregada o anulada.")
    await _sacar_del_borrador(sesion, fila, "anulada")
    return await ver(sesion, calzada_id)


async def reintentar_pendientes(sesion: AsyncSession, producto_id: UUID) -> int:
    """Al elegir el proveedor principal de un producto, sus calzadas «Por agregar» entran solas al borrador.

    Los pedidos de sucursal de ese producto que esperaban sin orden también entran (`solicitudes.enganchar_pendientes`).
    Devuelve cuántas calzadas quedaron en orden. Sin proveedor principal no hace nada.
    """
    if await lineas_especiales.proveedor_principal(sesion, producto_id) is None:
        return 0
    from abasto_api.compras import solicitudes  # noqa: PLC0415 -- mismo patrón de importación tardía del módulo

    await solicitudes.enganchar_pendientes(sesion, producto_id)
    filas = (
        await sesion.execute(
            text(
                "SELECT id, producto_id, sucursal_id, cantidad, estado FROM abasto.compra_calzada "
                "WHERE producto_id = :p AND estado = 'pendiente' ORDER BY necesita_para FOR UPDATE"
            ),
            {"p": producto_id},
        )
    ).all()
    agregadas = 0
    for fila in filas:
        if await _ir_a_la_orden(sesion, fila) is None:
            await _auditar(sesion, fila, "en_orden")
            agregadas += 1
    return agregadas
