# ruff: noqa: E501 -- cada sentencia SQL va completa
"""reserva del tope de IA en la base, para varias instancias de la API (B10)

Revision ID: a7c9e1b3d5f0
Revises: c2e4a6b8d0f1
Create Date: 2026-11-20 10:00:00

`reserva_ia` reemplaza la reserva en memoria de `abastin/conversaciones.py`: cada pregunta en curso aparta un monto antes de
llamar al modelo y lo devuelve al terminar. Con dos o más copias de la API, todas ven las mismas reservas. Una reserva que no se
devolvió (la copia se cayó a mitad de la llamada) deja de contar en `vence_en`. RLS E y Sp, con las mismas políticas que
`consumo_ia`. Corre como `abasto_owner`.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a7c9e1b3d5f0"
down_revision: str | Sequence[str] | None = "c2e4a6b8d0f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE abasto.reserva_ia (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            monto_usd numeric(12,6) NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            vence_en timestamptz NOT NULL,
            CONSTRAINT pk_reserva_ia PRIMARY KEY (id),
            CONSTRAINT fk_reserva_ia_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_reserva_ia_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT ck_reserva_ia_monto_positivo CHECK (monto_usd > 0),
            CONSTRAINT ck_reserva_ia_vence_despues CHECK (vence_en > creado_en)
        )
        """
    )
    op.execute("CREATE INDEX ix_reserva_ia_empresa_id_vence_en ON abasto.reserva_ia (empresa_id, vence_en)")
    op.execute("ALTER TABLE abasto.reserva_ia ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.reserva_ia FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY reserva_ia_empresa ON abasto.reserva_ia
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY reserva_ia_soporte ON abasto.reserva_ia AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY reserva_ia_soporte_borra ON abasto.reserva_ia AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("GRANT SELECT, INSERT, DELETE ON abasto.reserva_ia TO abasto_api")


def downgrade() -> None:
    op.execute("DROP TABLE abasto.reserva_ia")
