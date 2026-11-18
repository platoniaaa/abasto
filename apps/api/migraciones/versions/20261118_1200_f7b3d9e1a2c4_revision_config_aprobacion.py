"""revisión de la configuración de aprobación: `If-Match` en `PUT /abastin/aprobacion` (07 RF-API-006)

Revision ID: f7b3d9e1a2c4
Revises: e4c9a2b7d613
Create Date: 2026-11-18 12:00:00

`empresa.revision` sube con cualquier cambio de la empresa (incluida la marca de la revisión diaria que escribe el trabajador),
así que no sirve para saber si el dueño vio la configuración vigente. `empresa.abastin_aprobacion_revision` sube solo cuando
se guarda la configuración de aprobación.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "f7b3d9e1a2c4"
down_revision: str | Sequence[str] | None = "e4c9a2b7d613"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE abasto.empresa ADD COLUMN abastin_aprobacion_revision integer NOT NULL DEFAULT 1")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.empresa DROP COLUMN abastin_aprobacion_revision")
