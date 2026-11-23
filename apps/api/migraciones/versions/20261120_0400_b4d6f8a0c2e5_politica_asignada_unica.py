"""politica_asignada: una sola regla vigente por alcance (03 RF-MOT-075)

Revision ID: b4d6f8a0c2e5
Revises: a7c9e1b3d5f8
Create Date: 2026-11-20 04:00:00

Dos reglas vigentes con el mismo alcance (empresa, segmento, proveedor o producto, con o sin sucursal) dejaban al motor elegir la
primera que leía, y ese orden puede cambiar entre corridas. Con `NULLS NOT DISTINCT`, las columnas vacías del alcance cuentan
como iguales. Si ya hay duplicadas, la migración falla con el nombre del índice: hay que borrar una a mano antes de migrar.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b4d6f8a0c2e5"
down_revision: str | Sequence[str] | None = "a7c9e1b3d5f8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE UNIQUE INDEX uq_politica_asignada_alcance_vigente ON abasto.politica_asignada "
        "(empresa_id, alcance, segmento_codigo, proveedor_id, producto_id, sucursal_id) NULLS NOT DISTINCT "
        "WHERE eliminado_en IS NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX abasto.uq_politica_asignada_alcance_vigente")
