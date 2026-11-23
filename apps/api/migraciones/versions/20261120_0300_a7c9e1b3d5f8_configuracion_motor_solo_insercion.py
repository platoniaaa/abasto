"""configuracion_motor de solo inserción: ninguna versión se modifica ni se borra (03 RF-MOT-140.CA2)

Revision ID: a7c9e1b3d5f8
Revises: f3a5c7e9b1d4
Create Date: 2026-11-20 03:00:00

Los mismos disparadores de `app.prohibir_cambio` que `plan` y `configuracion_plataforma` (07 RF-BD-020.CA1).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a7c9e1b3d5f8"
down_revision: str | Sequence[str] | None = "f3a5c7e9b1d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TRIGGER configuracion_motor_prohibir_cambio BEFORE UPDATE OR DELETE ON abasto.configuracion_motor FOR EACH ROW
          EXECUTE FUNCTION app.prohibir_cambio()
        """
    )
    op.execute(
        """
        CREATE TRIGGER configuracion_motor_prohibir_vaciado BEFORE TRUNCATE ON abasto.configuracion_motor FOR EACH STATEMENT
          EXECUTE FUNCTION app.prohibir_cambio()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER configuracion_motor_prohibir_vaciado ON abasto.configuracion_motor")
    op.execute("DROP TRIGGER configuracion_motor_prohibir_cambio ON abasto.configuracion_motor")
