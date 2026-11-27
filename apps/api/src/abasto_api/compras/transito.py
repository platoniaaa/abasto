"""Los fragmentos de SQL del tránsito y de lo que sale en traslado, por producto y sucursal (04 RF-COM-023; 00 §6.2).

Los usan la foto de entrada del cálculo (`servicio._ITEMS`) y la vista de Stock (`ver`), para que no discrepen. Todos son
subconsultas de una consulta de afuera que nombra `par` a la fila del producto (`par.producto_id`, `par.sucursal_id`). `desde`
es la expresión de SQL con la fecha desde la que cuenta un movimiento (solo lo posterior), en general la de la última foto de
stock: nunca un dato de la persona.
"""

from typing import Final

SALDO_DE_ORDENES: Final = """coalesce((SELECT sum(l.saldo)
                       FROM abasto.orden_compra o JOIN abasto.orden_compra_linea l ON l.orden_compra_id = o.id
                      WHERE o.estado IN ('enviada', 'recepcion_parcial') AND l.producto_id = par.producto_id
                        AND o.sucursal_destino_id = par.sucursal_id), 0)"""
"""Lo que falta por llegar de las órdenes enviadas y abiertas."""

TRASLADOS_EN_CAMINO: Final = """coalesce((SELECT sum(CASE WHEN t.estado IN ('aprobado', 'en_preparacion') THEN tl.cantidad_enviada
                                       ELSE greatest(0, tl.cantidad_enviada - tl.cantidad_recibida) END)
                         FROM abasto.traslado t JOIN abasto.traslado_linea tl ON tl.traslado_id = t.id
                        WHERE t.estado IN ('aprobado', 'en_preparacion', 'enviado', 'recibido_parcial')
                          AND tl.producto_id = par.producto_id AND t.sucursal_destino_id = par.sucursal_id), 0)"""
"""Lo aprobado o en preparación hacia la sucursal y el saldo de lo ya enviado."""


def recibido_de_ordenes(desde: str) -> str:
    """Lo recibido de órdenes después de `desde`."""
    return f"""coalesce((SELECT sum(rl.cantidad)
                         FROM abasto.recepcion r JOIN abasto.recepcion_linea rl ON rl.recepcion_id = r.id
                        WHERE rl.producto_id = par.producto_id AND r.sucursal_id = par.sucursal_id
                          AND r.fecha_recepcion > {desde}), 0)"""  # noqa: S608 -- `desde` es SQL fijo del código


def recibido_de_traslados(desde: str) -> str:
    """Lo recibido de traslados después de `desde`."""
    return f"""coalesce((SELECT sum(tr.cantidad)
                         FROM abasto.traslado_recepcion tr JOIN abasto.traslado t ON t.id = tr.traslado_id
                        WHERE tr.producto_id = par.producto_id AND t.sucursal_destino_id = par.sucursal_id
                          AND tr.fecha_recepcion > {desde}), 0)"""  # noqa: S608 -- `desde` es SQL fijo del código


def saliente(desde: str) -> str:
    """Lo que sale de la sucursal: lo aprobado o en preparación, más lo despachado después de `desde`."""
    return f"""coalesce((SELECT sum(tl.cantidad_enviada)
                       FROM abasto.traslado t JOIN abasto.traslado_linea tl ON tl.traslado_id = t.id
                      WHERE tl.producto_id = par.producto_id AND t.sucursal_origen_id = par.sucursal_id
                        AND (t.estado IN ('aprobado', 'en_preparacion')
                             OR (t.estado IN ('enviado', 'recibido_parcial', 'recibido')
                                 AND t.fecha_envio > {desde}))), 0)"""  # noqa: S608 -- `desde` es SQL fijo del código
