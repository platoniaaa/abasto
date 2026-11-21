"""índices de la prueba de escala: fechas de venta y stock por empresa, y líneas de OC por resultado del motor

Revision ID: a7d3e5f1b9c2
Revises: b4e6d8f0a2c3
Create Date: 2026-11-20 09:00:00

Con 300 empresas sintéticas (docs/operacion/prueba-de-escala.md), `min(fecha)`/`max(fecha)` de una empresa (el cálculo,
Inicio y el resumen de datos) recorrían todas sus ventas: el índice que había empieza por sucursal y producto, no por fecha.
`(empresa_id, fecha)` y `(empresa_id, fecha_datos)` los vuelven una lectura de una hoja del índice, y también sirven a la venta
de los últimos días de Inicio. `orden_compra_linea (empresa_id, resultado_motor_id)` es una llave foránea sin índice: Inicio la
consulta por cada fila de la corrida y borrar corridas viejas la revisaría fila por fila.

Solo agrega índices: no cambia datos ni resultados. Se crean con CONCURRENTLY, fuera de la transacción de la migración, para
no bloquear las escrituras en una base grande; si uno quedó inválido por un intento anterior, se borra y se vuelve a crear.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a7d3e5f1b9c2"
down_revision: str | Sequence[str] | None = "b4e6d8f0a2c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_INDICES = (
    ("ix_venta_empresa_id_fecha", "abasto.venta (empresa_id, fecha)"),
    ("ix_foto_stock_empresa_id_fecha_datos", "abasto.foto_stock (empresa_id, fecha_datos)"),
    ("ix_orden_compra_linea_empresa_id_resultado_motor_id", "abasto.orden_compra_linea (empresa_id, resultado_motor_id)"),
)


def _invalido(nombre: str) -> bool:
    """Un CREATE INDEX CONCURRENTLY que falló deja el índice marcado como inválido: hay que borrarlo antes de reintentar."""
    fila = (
        op.get_bind()
        .exec_driver_sql(
            "SELECT NOT i.indisvalid FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
            "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'abasto' AND c.relname = %(nombre)s",
            {"nombre": nombre},
        )
        .first()
    )
    return bool(fila and fila[0])


def upgrade() -> None:
    # CONCURRENTLY no bloquea las escrituras en `venta` mientras se crea (2,5 min con 72 millones de filas), pero no puede ir
    # dentro de una transacción: cada índice va en su propio bloque con autocommit.
    with op.get_context().autocommit_block():
        for nombre, definicion in _INDICES:
            if _invalido(nombre):
                op.execute(f"DROP INDEX CONCURRENTLY abasto.{nombre}")
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {nombre} ON {definicion}")


def downgrade() -> None:
    with op.get_context().autocommit_block():
        for nombre, _ in reversed(_INDICES):
            op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS abasto.{nombre}")
