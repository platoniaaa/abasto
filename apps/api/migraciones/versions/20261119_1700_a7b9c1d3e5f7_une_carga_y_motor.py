"""une las ramas de carga en dos pasos y motor completo

Revision ID: a7b9c1d3e5f7
Revises: d1a3c5e7f9b2, d9c1e5a7b3f2
Create Date: 2026-11-19 17:00:00

Migración de unión: no cambia el esquema; deja a Alembic con una sola cabeza.
"""

from collections.abc import Sequence

revision: str = "a7b9c1d3e5f7"
down_revision: str | Sequence[str] | None = ("d1a3c5e7f9b2", "d9c1e5a7b3f2")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
