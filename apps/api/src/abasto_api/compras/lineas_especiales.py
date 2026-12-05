"""Las líneas de la OC que no salen del motor: la compra calzada y el pedido de sucursal (bloque 4).

Van al borrador de una persona (`origen = 'abasto'`) del proveedor principal × sucursal, nunca a una OC aprobada ni a un
borrador que propone Abasto, y llevan su `tipo_linea` (la UNIQUE es por orden × producto × tipo). Rehacer el borrador con
«Armar órdenes» no las toca. Nada se envía al proveedor sin que una persona apruebe la orden.
"""

from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CodigoError, ErrorAbasto

TipoLineaEspecial = Literal["calzada", "pedido_sucursal"]
ESTADOS_EDITABLES: Final = ("borrador", "aprobada")
TEXTO_ORDEN_EN_APROBACION: Final = "Esa orden espera aprobación y no se puede cambiar. Retírala primero."


async def proveedor_principal(sesion: AsyncSession, producto_id: UUID) -> UUID | None:
    return (
        await sesion.execute(
            text(
                "SELECT pp.proveedor_id FROM abasto.producto_proveedor pp JOIN abasto.proveedor pv ON pv.id = pp.proveedor_id "
                "WHERE pp.producto_id = :p AND pp.es_principal AND pp.eliminado_en IS NULL AND pv.eliminado_en IS NULL"
            ),
            {"p": producto_id},
        )
    ).scalar()


async def agregar_al_borrador(
    sesion: AsyncSession, producto_id: UUID, sucursal_id: UUID, cantidad: Decimal, tipo_linea: TipoLineaEspecial
) -> UUID | None:
    """Suma `cantidad` a la línea especial del borrador del proveedor principal × sucursal; crea el borrador si falta.

    Devuelve el id de la línea, o `None` si el producto no tiene proveedor principal (queda esperando en la lista).
    El costo es el del producto, como en `armar_ordenes`.
    """
    from abasto_api.compras import ordenes  # noqa: PLC0415 -- ordenes importa servicio; evita el ciclo al importar

    proveedor = await proveedor_principal(sesion, producto_id)
    if proveedor is None:
        return None
    # El candado de empresa de `armar_ordenes`: dos altas a la vez no crean dos borradores del mismo par.
    await sesion.execute(text("SELECT pg_advisory_xact_lock(hashtext(CAST(app.empresa_actual() AS text)))"))
    orden_id = (
        await sesion.execute(
            text(
                "SELECT id FROM abasto.orden_compra WHERE proveedor_id = :p AND sucursal_destino_id = :s "
                "AND estado = 'borrador' AND origen = 'abasto' ORDER BY numero LIMIT 1 FOR UPDATE"
            ),
            {"p": proveedor, "s": sucursal_id},
        )
    ).scalar()
    if orden_id is None:
        orden_id = (
            await sesion.execute(
                text(
                    """
                    INSERT INTO abasto.orden_compra (numero, proveedor_id, sucursal_destino_id, origen)
                    SELECT coalesce(max(numero), 0) + 1, :p, :s, 'abasto' FROM abasto.orden_compra RETURNING id
                    """
                ),
                {"p": proveedor, "s": sucursal_id},
            )
        ).scalar_one()
        await registrar_auditoria(sesion, AccionAuditada.ORDEN_COMPRA_CREADA, "orden_compra", orden_id)
    linea_id = (
        await sesion.execute(
            text(
                """
                INSERT INTO abasto.orden_compra_linea (orden_compra_id, producto_id, cantidad, costo_unitario_clp, tipo_linea)
                SELECT :o, p.id, :c, coalesce(p.costo_unitario_clp, 0), :tipo FROM abasto.producto p WHERE p.id = :p
                ON CONFLICT (orden_compra_id, producto_id, tipo_linea) DO UPDATE SET
                    cantidad = abasto.orden_compra_linea.cantidad + EXCLUDED.cantidad
                RETURNING id
                """
            ),
            {"o": orden_id, "p": producto_id, "c": cantidad, "tipo": tipo_linea},
        )
    ).scalar_one()
    await ordenes.recalcular_total(sesion, orden_id)
    return UUID(str(linea_id))


async def _linea_y_orden(sesion: AsyncSession, linea_id: UUID) -> Any:
    fila = (
        await sesion.execute(
            text(
                "SELECT l.id, l.cantidad, l.revision, o.id AS orden_id, o.estado, o.numero FROM abasto.orden_compra_linea l "
                "JOIN abasto.orden_compra o ON o.id = l.orden_compra_id WHERE l.id = :l FOR UPDATE OF o"
            ),
            {"l": linea_id},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


async def restar_de_la_linea(sesion: AsyncSession, linea_id: UUID, cantidad: Decimal) -> bool:
    """Resta `cantidad` de la línea si su orden aún se puede editar; si queda en 0 la borra. Devuelve si la tocó.

    Quien llama ya soltó la calzada o el pedido de la línea. Una orden que espera aprobación responde con su texto; una ya
    enviada no se toca (lo que llega sigue siendo stock de la sucursal).
    """
    from abasto_api.compras import ordenes  # noqa: PLC0415 -- evita el ciclo al importar

    fila = await _linea_y_orden(sesion, linea_id)
    if fila.estado == "por_aprobar":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=TEXTO_ORDEN_EN_APROBACION)
    if fila.estado not in ESTADOS_EDITABLES:
        return False
    if fila.cantidad - cantidad > 0:
        await sesion.execute(
            text("UPDATE abasto.orden_compra_linea SET cantidad = cantidad - :c WHERE id = :l"), {"c": cantidad, "l": linea_id}
        )
    else:
        # Otra calzada sumada a la misma línea vuelve a esperar: la línea ya no la cubre.
        await ordenes.soltar_pedidos(sesion, linea_ids=[linea_id])
        await sesion.execute(text("DELETE FROM abasto.orden_compra_linea WHERE id = :l"), {"l": linea_id})
    if fila.estado == "aprobada":
        await sesion.execute(
            text("UPDATE abasto.orden_compra SET estado = 'borrador', aprobada_por = NULL, aprobada_en = NULL WHERE id = :o"),
            {"o": fila.orden_id},
        )
    await ordenes.recalcular_total(sesion, fila.orden_id)
    await ordenes.anular_enlace_aprobacion(sesion, fila.orden_id)
    return True
