# ruff: noqa: E501 -- cada sentencia SQL va completa
"""cobro rechaza filas de una empresa eliminada (borrado de empresa, `a1c4e7b0d3f6`)

Revision ID: e2b4d6f8a1c3
Revises: d9f1b3c5e7a2
Create Date: 2026-11-28 10:00:00

- `cobro` (`d9f1b3c5e7a2`) tiene `empresa_id` y no llevaba el disparador `<tabla>_empresa_eliminada` que tienen todas las tablas
  con `empresa_id`: el trabajo diario podía emitir un cobro a una empresa ya eliminada. Se agrega, igual que en
  `a1c4e7b0d3f6` (por sentencia, después de la clave foránea).
- Bajada: borra el disparador.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "e2b4d6f8a1c3"
down_revision: str | Sequence[str] | None = "d9f1b3c5e7a2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE TRIGGER cobro_empresa_eliminada AFTER INSERT ON abasto.cobro REFERENCING NEW TABLE AS nuevas "
        "FOR EACH STATEMENT EXECUTE FUNCTION app.rechazar_empresa_eliminada()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER cobro_empresa_eliminada ON abasto.cobro")
