"""Las líneas de la OC que no salen del motor: la compra calzada y el pedido de sucursal (bloque 4).

Van al borrador de una persona (`origen = 'abasto'`) del proveedor principal × sucursal, nunca a una OC aprobada ni a un
borrador que propone Abasto, y llevan su `tipo_linea` (la UNIQUE es por orden × producto × tipo). Rehacer el borrador con
«Armar órdenes» no las toca. Nada se envía al proveedor sin que una persona apruebe la orden.

Solo quien ve todas las sucursales crea un borrador nuevo: el número de la OC es correlativo en la empresa y un Encargado, que por
la RLS solo ve las órdenes de su sucursal, calcularía un número ya usado en otra. El pedido del Encargado entra al borrador que ya
existe para su sucursal; si no hay, espera y entra cuando el Comprador arma las órdenes o lo acepta.
Cada cambio de cantidad de una línea queda en la auditoría, y también la aprobación que se pierde al tocar una orden aprobada.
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

    Devuelve el id de la línea, o `None` si el producto no tiene proveedor principal (queda esperando en la lista) o si falta
    el borrador y quien llama no ve todas las sucursales (ver el docstring del módulo). El costo es el del producto, como en
    `armar_ordenes`.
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
        if not (await sesion.execute(text("SELECT app.todas_las_sucursales()"))).scalar():
            return None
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
    linea = (
        await sesion.execute(
            text(
                """
                INSERT INTO abasto.orden_compra_linea (orden_compra_id, producto_id, cantidad, costo_unitario_clp, tipo_linea)
                SELECT :o, p.id, :c, coalesce(p.costo_unitario_clp, 0), :tipo FROM abasto.producto p WHERE p.id = :p
                ON CONFLICT (orden_compra_id, producto_id, tipo_linea) DO UPDATE SET
                    cantidad = abasto.orden_compra_linea.cantidad + EXCLUDED.cantidad
                RETURNING id, cantidad, (xmax <> 0) AS sumada
                """
            ),
            {"o": orden_id, "p": producto_id, "c": cantidad, "tipo": tipo_linea},
        )
    ).one()
    await ordenes.recalcular_total(sesion, orden_id)
    await registrar_auditoria(
        sesion,
        AccionAuditada.ORDEN_COMPRA_LINEA_CAMBIADA,
        "orden_compra_linea",
        linea.id,
        {"cantidad": linea.cantidad - cantidad} if linea.sumada else None,
        {"cantidad": linea.cantidad, "tipo_linea": tipo_linea},
    )
    return UUID(str(linea.id))


async def _linea_y_orden(sesion: AsyncSession, linea_id: UUID) -> Any:
    fila = (
        await sesion.execute(
            text(
                "SELECT l.id, l.cantidad, l.revision, l.tipo_linea, o.id AS orden_id, o.estado, o.numero, o.aprobada_por, "
                "o.correo_estado "
                "FROM abasto.orden_compra_linea l "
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
    if fila.estado == "aprobada" and fila.correo_estado == "pendiente":
        # El correo con las cantidades de antes ya va saliendo: cambiarla ahora terminaría en dos pedidos distintos.
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=ordenes.TEXTO_ENVIANDOSE)
    queda = fila.cantidad - cantidad
    if queda > 0:
        await sesion.execute(
            text("UPDATE abasto.orden_compra_linea SET cantidad = :q WHERE id = :l"), {"q": queda, "l": linea_id}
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
    # La auditoría guarda el cambio de la línea y, si la orden estaba aprobada, quién la había aprobado: esa aprobación se pierde.
    antes: dict[str, object] = {"cantidad": fila.cantidad, "tipo_linea": fila.tipo_linea, "estado_orden": fila.estado}
    despues: dict[str, object] = {"cantidad": max(queda, Decimal(0)), "estado_orden": "borrador"}
    if fila.estado == "aprobada":
        antes["aprobada_por"] = fila.aprobada_por
    accion = AccionAuditada.ORDEN_COMPRA_LINEA_CAMBIADA if queda > 0 else AccionAuditada.ORDEN_COMPRA_LINEA_QUITADA
    await registrar_auditoria(sesion, accion, "orden_compra_linea", linea_id, antes, despues, {"orden_compra_id": fila.orden_id})
    return True
