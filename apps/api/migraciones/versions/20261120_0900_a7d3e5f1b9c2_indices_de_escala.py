"""índices de la prueba de escala: fechas de venta y stock por empresa, y líneas de OC por resultado del motor

Revision ID: a7d3e5f1b9c2
Revises: c2e4a6b8d0f1
Create Date: 2026-11-20 09:00:00

Con 300 empresas sintéticas (docs/operacion/prueba-de-escala.md), `min(fecha)`/`max(fecha)` de una empresa (el cálculo,
Inicio y el resumen de datos) recorrían todas sus ventas: el índice que había empieza por sucursal y producto, no por fecha.
`(empresa_id, fecha)` y `(empresa_id, fecha_datos)` los vuelven una lectura de una hoja del índice, y también sirven a la venta
de los últimos días de Inicio. `orden_compra_linea (empresa_id, resultado_motor_id)` es una llave foránea sin índice: Inicio la
consulta por cada fila de la corrida y borrar corridas viejas la revisaría fila por fila.

Solo agrega índices: no cambia datos ni resultados. Con pocas filas se crean al instante; en una base grande conviene crearlos
con CONCURRENTLY fuera de esta migración (ver el informe).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a7d3e5f1b9c2"
down_revision: str | Sequence[str] | None = "c2e4a6b8d0f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_INDICES = (
    ("ix_venta_empresa_id_fecha", "abasto.venta (empresa_id, fecha)"),
    ("ix_foto_stock_empresa_id_fecha_datos", "abasto.foto_stock (empresa_id, fecha_datos)"),
    ("ix_orden_compra_linea_empresa_id_resultado_motor_id", "abasto.orden_compra_linea (empresa_id, resultado_motor_id)"),
)


def upgrade() -> None:
    for nombre, definicion in _INDICES:
        op.execute(f"CREATE INDEX {nombre} ON {definicion}")


def downgrade() -> None:
    for nombre, _ in reversed(_INDICES):
        op.execute(f"DROP INDEX abasto.{nombre}")
