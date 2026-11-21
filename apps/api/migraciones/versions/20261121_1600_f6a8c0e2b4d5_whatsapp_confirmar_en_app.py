# ruff: noqa: E501 -- cada sentencia SQL va completa
"""WhatsApp con un toque: el número que manda el código queda pendiente hasta que la persona lo confirme en la app (B10)

Revision ID: f6a8c0e2b4d5
Revises: f1a3c5e7b9d2
Create Date: 2026-11-21 16:00:00

Revisión de seguridad (decisión del fundador del 21-11-2026): en la primera vinculación, quien mandaba primero el código por
WhatsApp quedaba vinculado. Ahora el webhook solo deja el número pendiente (`enlace_numero`, `enlace_numero_hash`) y la misma
sesión que pidió el enlace (`enlace_sesion_hash`, el SHA-256 del `sid`) ve «¿Este es tu número?» y responde Sí o No. El
pendiente vence con el código (`enlace_vence_en`).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "f6a8c0e2b4d5"
down_revision: str | Sequence[str] | None = "f1a3c5e7b9d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE abasto.canal_persona ADD COLUMN enlace_sesion_hash text, ADD COLUMN enlace_numero text, "
        "ADD COLUMN enlace_numero_hash text"
    )
    op.execute(
        "ALTER TABLE abasto.canal_persona ADD CONSTRAINT ck_canal_persona_enlace_numero_con_hash "
        "CHECK ((enlace_numero IS NULL) = (enlace_numero_hash IS NULL))"
    )
    op.execute(
        "ALTER TABLE abasto.canal_persona ADD CONSTRAINT ck_canal_persona_enlace_pendiente_con_codigo "
        "CHECK ((enlace_numero IS NULL AND enlace_sesion_hash IS NULL) OR enlace_hash IS NOT NULL)"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE abasto.canal_persona DROP CONSTRAINT ck_canal_persona_enlace_pendiente_con_codigo, "
        "DROP CONSTRAINT ck_canal_persona_enlace_numero_con_hash, DROP COLUMN enlace_numero_hash, DROP COLUMN enlace_numero, "
        "DROP COLUMN enlace_sesion_hash"
    )
