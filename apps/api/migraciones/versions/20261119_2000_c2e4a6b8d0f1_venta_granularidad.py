"""granularidad de la venta: día o mes resumido (02 §3.4.1)

Revision ID: c2e4a6b8d0f1
Revises: b8c0d2e4f6a8
Create Date: 2026-11-19 20:00:00

Una venta mensual se guarda repartida en los días del mes con `granularidad = 'mes'`: la serie mensual queda igual y el motor
no busca quiebres diarios dentro de un mes resumido. Columna de expansión con valor por defecto `'dia'`.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c2e4a6b8d0f1"
down_revision: str | Sequence[str] | None = "b8c0d2e4f6a8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE abasto.venta
            ADD COLUMN granularidad text NOT NULL DEFAULT 'dia',
            ADD CONSTRAINT ck_venta_granularidad CHECK (granularidad IN ('dia', 'mes'))
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.venta DROP COLUMN granularidad")
