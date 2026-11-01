"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

El autogenerado de Alembic es solo un borrador (07 RF-BD-027.CA7): las funciones, triggers, políticas, vistas y dominios se
escriben a mano con `op.execute`, y la revisión que crea una tabla con `empresa_id` incluye en ella su RLS, políticas, grants,
índices y triggers (RF-BD-027.CA3). Toda revisión tiene `downgrade` (RF-BD-028.CA1).
"""

from collections.abc import Sequence

from alembic import op
% if imports:
${imports}
% endif

## Los identificadores van con comillas dobles, como los deja `ruff format`: la revisión generada no necesita reformatearse.
revision: str = "${up_revision}"
down_revision: str | Sequence[str] | None = ${repr(down_revision).replace("'", '"')}
branch_labels: str | Sequence[str] | None = ${repr(branch_labels).replace("'", '"')}
depends_on: str | Sequence[str] | None = ${repr(depends_on).replace("'", '"')}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
