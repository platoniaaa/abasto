"""suscripciones de notificaciones push (Web Push con VAPID) de cada persona en cada empresa (proto/pwa)

Revision ID: f1a3c5e7b9d2
Revises: e7b2d4f6a8c1
Create Date: 2026-11-21 15:00:00

- `suscripcion_push`: el `endpoint` y las claves públicas que el navegador entrega al activar las notificaciones desde el perfil.
  Es de la persona en una empresa: quien pertenece a dos empresas activa las de cada una por separado, y un aviso de una empresa
  nunca sale por la suscripción de otra.
- `abasto_api` solo ve y cambia las suscripciones propias (`usuario_id = app.usuario_actual()`, política restrictiva) dentro de
  la empresa del contexto. Ni un Administrador ni el soporte ven las de otra persona.
- `abasto_worker` (trabajo `push.enviar`) lee las de la empresa del contexto, marca el último envío y borra las que el servicio
  de push da por vencidas (404/410) o cuyo `expira_en` pasó. No inserta.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "f1a3c5e7b9d2"
down_revision: str | Sequence[str] | None = "e7b2d4f6a8c1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE abasto.suscripcion_push (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            usuario_id uuid NOT NULL,
            endpoint text NOT NULL,
            clave_p256dh text NOT NULL,
            clave_auth text NOT NULL,
            navegador text,
            expira_en timestamptz,
            ultimo_envio_en timestamptz,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_suscripcion_push PRIMARY KEY (id),
            CONSTRAINT fk_suscripcion_push_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id)
                ON DELETE CASCADE,
            CONSTRAINT fk_suscripcion_push_usuario_id_usuario FOREIGN KEY (usuario_id) REFERENCES abasto.usuario (id)
                ON DELETE CASCADE,
            CONSTRAINT fk_suscripcion_push_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_suscripcion_push_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_suscripcion_push_endpoint_formato CHECK (endpoint ~ '^https://[^\\s]+$' AND length(endpoint) <= 1000),
            CONSTRAINT ck_suscripcion_push_clave_p256dh_formato CHECK (clave_p256dh ~ '^[A-Za-z0-9_-]{80,100}$'),
            CONSTRAINT ck_suscripcion_push_clave_auth_formato CHECK (clave_auth ~ '^[A-Za-z0-9_-]{16,32}$'),
            CONSTRAINT ck_suscripcion_push_navegador_largo CHECK (navegador IS NULL OR length(navegador) <= 80),
            CONSTRAINT uq_suscripcion_push_empresa_id_usuario_id_endpoint UNIQUE (empresa_id, usuario_id, endpoint)
        )
        """
    )
    op.execute("CREATE INDEX ix_suscripcion_push_usuario_id ON abasto.suscripcion_push (usuario_id)")
    op.execute("ALTER TABLE abasto.suscripcion_push ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.suscripcion_push FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY suscripcion_push_empresa ON abasto.suscripcion_push
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY suscripcion_push_soporte ON abasto.suscripcion_push AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY suscripcion_push_soporte_borra ON abasto.suscripcion_push AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY suscripcion_push_persona ON abasto.suscripcion_push AS RESTRICTIVE
          FOR ALL TO abasto_api
          USING (usuario_id = (SELECT app.usuario_actual()))
          WITH CHECK (usuario_id = (SELECT app.usuario_actual()))
        """
    )
    op.execute(
        "CREATE TRIGGER suscripcion_push_marcar_actualizacion BEFORE UPDATE ON abasto.suscripcion_push FOR EACH ROW "
        "EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.suscripcion_push TO abasto_api")
    op.execute("GRANT SELECT, DELETE ON abasto.suscripcion_push TO abasto_worker")
    op.execute("GRANT UPDATE (ultimo_envio_en) ON abasto.suscripcion_push TO abasto_worker")


def downgrade() -> None:
    op.execute("DROP TABLE abasto.suscripcion_push")
