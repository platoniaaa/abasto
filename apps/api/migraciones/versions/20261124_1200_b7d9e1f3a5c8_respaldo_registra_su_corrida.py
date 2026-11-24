"""abasto_respaldo registra sus propias corridas: EXECUTE de app.registrar_respaldo y nada más (06 RF-OPS-007.CA6)

Revision ID: b7d9e1f3a5c8
Revises: f6a8c0e2b4d5
Create Date: 2026-11-24 12:00:00

Antes el respaldo registraba con la URL de `abasto_worker`, que escribe en toda la base. Con este permiso basta la URL de
`abasto_respaldo`, que sigue sin poder escribir ninguna tabla: la función es DEFINER de `abasto_puerta`, con `search_path`
vacío y sin SQL dinámico, y solo inserta en `respaldo_ejecucion` y abre, suma o cierra la alerta `respaldo_fallido` de plataforma.
Solo suma un permiso; `abasto_worker` conserva el suyo.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b7d9e1f3a5c8"
down_revision: str | Sequence[str] | None = "f6a8c0e2b4d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REGISTRAR = "app.registrar_respaldo(text, text, timestamptz, timestamptz, bigint, text, text, jsonb)"


def _como_miembro_de_la_puerta(sentencia: str) -> None:
    """La función es de `abasto_puerta`: el permiso lo da `abasto_migraciones`, que es miembro, y la sesión vuelve al dueño."""
    op.execute("RESET ROLE")
    op.execute(sentencia)
    op.execute("SET ROLE abasto_owner")


def upgrade() -> None:
    _como_miembro_de_la_puerta(f"GRANT EXECUTE ON FUNCTION {REGISTRAR} TO abasto_respaldo")


def downgrade() -> None:
    _como_miembro_de_la_puerta(f"REVOKE EXECUTE ON FUNCTION {REGISTRAR} FROM abasto_respaldo")
