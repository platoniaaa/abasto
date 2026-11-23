# ruff: noqa: E501 -- cada sentencia SQL va completa
"""onboarding

Revision ID: 7b2c4d9e1f30
Revises: 3e7a9b1c5d20
Create Date: 2026-11-06 09:00:00

El arranque guiado de la empresa (05 RF-ABA-012): una fila por empresa, con [T], RLS forzada y las políticas E, Sp y S de RF-BD-005.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "7b2c4d9e1f30"
down_revision: str | Sequence[str] | None = "3e7a9b1c5d20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE abasto.onboarding (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            estado text NOT NULL DEFAULT 'no_iniciado',
            respuestas jsonb NOT NULL DEFAULT '{}',
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_onboarding PRIMARY KEY (id),
            CONSTRAINT fk_onboarding_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_onboarding_empresa_id UNIQUE (empresa_id),
            CONSTRAINT uq_onboarding_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_onboarding_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_onboarding_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_onboarding_estado_valido CHECK (estado IN ('no_iniciado', 'en_curso', 'completado', 'omitido', 'no_aplica'))
        )
        """
    )
    op.execute("ALTER TABLE abasto.onboarding ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.onboarding FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY onboarding_empresa ON abasto.onboarding
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY onboarding_soporte ON abasto.onboarding AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY onboarding_soporte_borra ON abasto.onboarding AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.onboarding TO abasto_api")
    op.execute("GRANT SELECT ON abasto.onboarding TO abasto_worker")
    op.execute(
        """
        CREATE TRIGGER onboarding_marcar_actualizacion BEFORE UPDATE ON abasto.onboarding FOR EACH ROW EXECUTE FUNCTION
            app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER onboarding_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.onboarding FOR EACH ROW
            EXECUTE FUNCTION app.validar_transicion()
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE abasto.onboarding")
