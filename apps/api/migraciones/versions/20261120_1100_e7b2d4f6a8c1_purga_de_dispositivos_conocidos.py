"""purga global de `dispositivo_conocido` desde el trabajador (proto/correos, parte 2, revisión)

Revision ID: e7b2d4f6a8c1
Revises: c3f5a7e9b1d6
Create Date: 2026-11-20 11:00:00

Ley 21.719 (minimización): las huellas de quien no vuelve a entrar no pueden quedar para siempre. El trabajo `correo.diario`
purga, en contexto de plataforma, las huellas vistas hace más de 180 días (salvo la más reciente de cada persona, que es la marca
de que la cuenta ya tuvo dispositivos) y todas las de cuentas eliminadas.

- `abasto_worker` puede leer solo `id`, `usuario_id` y `visto_en` (nunca la huella) y borrar filas, y solo en contexto de
  plataforma (`app.es_plataforma()`). No inserta ni cambia nada. La política de la persona (`abasto_api`) sigue igual: nada
  se relaja.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "e7b2d4f6a8c1"
down_revision: str | Sequence[str] | None = "c3f5a7e9b1d6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("GRANT SELECT (id, usuario_id, visto_en), DELETE ON abasto.dispositivo_conocido TO abasto_worker")
    op.execute(
        """
        CREATE POLICY dispositivo_conocido_plataforma_lee ON abasto.dispositivo_conocido FOR SELECT TO abasto_worker
          USING ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY dispositivo_conocido_plataforma_purga ON abasto.dispositivo_conocido FOR DELETE TO abasto_worker
          USING ((SELECT app.es_plataforma()))
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY dispositivo_conocido_plataforma_purga ON abasto.dispositivo_conocido")
    op.execute("DROP POLICY dispositivo_conocido_plataforma_lee ON abasto.dispositivo_conocido")
    op.execute("REVOKE SELECT (id, usuario_id, visto_en), DELETE ON abasto.dispositivo_conocido FROM abasto_worker")
