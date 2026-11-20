"""código de Teams único entre los vigentes (revisión de seguridad A1 de B10)

Revision ID: b9d1f3a5c7e0
Revises: a8c0e2f4b6d9
Create Date: 2026-11-20 17:00:00

El código que la persona le escribe al bot de Teams pasa de 6 dígitos a 12 caracteres al azar (`canales/personas.py`), y su
SHA-256 queda único en `canal_persona` mientras exista: dos personas nunca comparten un código, así que `app.canal_por_codigo`
devuelve a lo más una fila (el webhook igual rechaza si devolviera más de una). Los códigos de WhatsApp siguen siendo de 6
dígitos y no entran en el índice: cada uno se compara solo con la fila de su persona. Los códigos de Teams de 6 dígitos que
pudieran quedar vigentes se borran: con el formato nuevo ya no se aceptan.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b9d1f3a5c7e0"
down_revision: str | Sequence[str] | None = "a8c0e2f4b6d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): la RLS forzada de canal_persona no deja ver las filas al dueño
    try:
        op.execute(
            "UPDATE abasto.canal_persona SET codigo_hash = NULL, codigo_vence_en = NULL, intentos = 0 "
            "WHERE canal = 'teams' AND codigo_hash IS NOT NULL"
        )
    finally:
        op.execute("SET ROLE abasto_owner")
    op.execute(
        "CREATE UNIQUE INDEX canal_persona_codigo_teams_unico ON abasto.canal_persona (codigo_hash) "
        "WHERE canal = 'teams' AND codigo_hash IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX abasto.canal_persona_codigo_teams_unico")
