"""vida útil del producto en días corridos (07 §producto, 02 T3)

Revision ID: b8c0d2e4f6a8
Revises: d1a3c5e7f9b2
Create Date: 2026-11-19 18:00:00

La planilla de productos ya la recibe y el motor la usa para acotar la cobertura de un perecible. Columna nula, de expansión.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b8c0d2e4f6a8"
down_revision: str | Sequence[str] | None = "d1a3c5e7f9b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE abasto.producto
            ADD COLUMN vida_util_dias_corridos integer,
            ADD CONSTRAINT ck_producto_vida_util_positiva CHECK (vida_util_dias_corridos > 0)
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.producto DROP COLUMN vida_util_dias_corridos")
