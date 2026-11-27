"""Los movimientos del tránsito y de lo que sale en traslado, por producto y sucursal (04 RF-COM-023; 00 §6.2).

Cada movimiento se define una sola vez y se usa de dos formas, para que la foto de entrada del cálculo (`servicio._ITEMS`) y
la vista de Stock (`ver`) no discrepen:

- `del_par`: una subconsulta de una consulta de afuera que nombra `par` a la fila del producto (`par.producto_id`,
  `par.sucursal_id`).
- `por_par`: una sola agregación de las sucursales de `:sucursales`, por sucursal, producto y fecha, para juntarla con los
  pares. La usa la vista, porque la subconsulta repetida en cada par no aguanta el tamaño de diseño.

`desde` es la expresión de SQL con la fecha desde la que cuenta un movimiento (solo lo posterior), en general la de la última
foto de stock: nunca un dato de la persona.
"""

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class Movimiento:
    """Una suma de cantidades: de dónde sale, cuáles son su producto y su sucursal, y qué filas cuentan."""

    cantidad: str
    origen: str
    producto: str
    sucursal: str
    condicion: str
    """Puede nombrar `{desde}`."""
    fecha: str = "CAST(NULL AS date)"
    """La fecha desde la que se compara cada línea en `por_par`; nula si la línea cuenta siempre."""

    def del_par(self, desde: str = "") -> str:
        """La suma del par `par` de la consulta de afuera; 0 si no hay nada."""
        return f"""coalesce((SELECT sum({self.cantidad})
                       FROM {self.origen}
                      WHERE {self.producto} = par.producto_id AND {self.sucursal} = par.sucursal_id
                        AND ({self.condicion.format(desde=desde)})), 0)"""  # noqa: S608 -- solo fragmentos fijos del código

    def por_par(self, desde: str = "") -> str:
        """`SELECT sucursal_id, producto_id, fecha, cantidad` con la suma de cada par y fecha que tiene algo. `desde` no puede
        depender del par: es un piso común, y quien junta las sumas con los pares compara `fecha` con la de cada uno."""
        return f"""SELECT {self.sucursal} AS sucursal_id, {self.producto} AS producto_id, {self.fecha} AS fecha,
                          sum({self.cantidad}) AS cantidad
                     FROM {self.origen}
                    WHERE {self.sucursal} = ANY(CAST(:sucursales AS uuid[]))
                      AND ({self.condicion.format(desde=desde)})
                    GROUP BY 1, 2, 3"""  # noqa: S608 -- solo fragmentos fijos del código


ORDENES_ABIERTAS: Final = Movimiento(
    cantidad="l.saldo",
    origen="abasto.orden_compra o JOIN abasto.orden_compra_linea l ON l.orden_compra_id = o.id",
    producto="l.producto_id",
    sucursal="o.sucursal_destino_id",
    condicion="o.estado IN ('enviada', 'recepcion_parcial')",
)
"""Lo que falta por llegar de las órdenes enviadas y abiertas."""

TRASLADOS_HACIA: Final = Movimiento(
    cantidad="""CASE WHEN t.estado IN ('aprobado', 'en_preparacion') THEN tl.cantidad_enviada
                     ELSE greatest(0, tl.cantidad_enviada - tl.cantidad_recibida) END""",
    origen="abasto.traslado t JOIN abasto.traslado_linea tl ON tl.traslado_id = t.id",
    producto="tl.producto_id",
    sucursal="t.sucursal_destino_id",
    condicion="t.estado IN ('aprobado', 'en_preparacion', 'enviado', 'recibido_parcial')",
)
"""Lo aprobado o en preparación hacia la sucursal y el saldo de lo ya enviado."""

RECIBIDO_DE_ORDENES: Final = Movimiento(
    cantidad="rl.cantidad",
    origen="abasto.recepcion r JOIN abasto.recepcion_linea rl ON rl.recepcion_id = r.id",
    producto="rl.producto_id",
    sucursal="r.sucursal_id",
    condicion="r.fecha_recepcion > {desde}",
    fecha="r.fecha_recepcion",
)
"""Lo recibido de órdenes después de `desde`."""

RECIBIDO_DE_TRASLADOS: Final = Movimiento(
    cantidad="tr.cantidad",
    origen="abasto.traslado_recepcion tr JOIN abasto.traslado t ON t.id = tr.traslado_id",
    producto="tr.producto_id",
    sucursal="t.sucursal_destino_id",
    condicion="tr.fecha_recepcion > {desde}",
    fecha="tr.fecha_recepcion",
)
"""Lo recibido de traslados después de `desde`."""

SALIENTE: Final = Movimiento(
    cantidad="tl.cantidad_enviada",
    origen="abasto.traslado t JOIN abasto.traslado_linea tl ON tl.traslado_id = t.id",
    producto="tl.producto_id",
    sucursal="t.sucursal_origen_id",
    condicion="""t.estado IN ('aprobado', 'en_preparacion')
                 OR (t.estado IN ('enviado', 'recibido_parcial', 'recibido') AND t.fecha_envio > {desde})""",
    fecha="CASE WHEN t.estado NOT IN ('aprobado', 'en_preparacion') THEN t.fecha_envio END",
)
"""Lo que sale de la sucursal: lo aprobado o en preparación, más lo despachado después de `desde`."""
