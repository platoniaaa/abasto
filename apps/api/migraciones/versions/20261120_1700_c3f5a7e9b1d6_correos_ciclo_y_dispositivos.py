"""correos del ciclo de vida: idempotencia en `envio_correo` y dispositivos conocidos (proto/correos, parte 2)

Revision ID: c3f5a7e9b1d6
Revises: c3e5a7b9d1f4
Create Date: 2026-11-20 17:00:00

- `envio_correo.clave_idempotencia` (`tipo:empresa:sujeto:etapa`), única cuando no es nula: el trabajo diario y los disparadores
  por evento no mandan dos veces la misma etapa aunque corran de nuevo.
- El trabajador puede escribir, en contexto de plataforma, las filas de `envio_correo` sin empresa (el resumen del fundador). Las
  filas de empresa siguen con la política de su empresa: nada se relaja.
- `dispositivo_conocido`: la huella HMAC (con clave) de los navegadores con que entró cada persona; ni IP ni user agent en claro
  (Ley 21.719, minimización). Es de la persona, no de una empresa: solo la ve y la cambia ella (`app.usuario_actual()`).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c3f5a7e9b1d6"
down_revision: str | Sequence[str] | None = "c3e5a7b9d1f4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE abasto.envio_correo ADD COLUMN clave_idempotencia text")
    op.execute(
        "CREATE UNIQUE INDEX uq_envio_correo_clave_idempotencia ON abasto.envio_correo (clave_idempotencia) "
        "WHERE clave_idempotencia IS NOT NULL"
    )
    op.execute(
        """
        CREATE POLICY envio_correo_plataforma_inserta ON abasto.envio_correo FOR INSERT TO abasto_worker
          WITH CHECK (empresa_id IS NULL AND (SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY envio_correo_plataforma_actualiza ON abasto.envio_correo FOR UPDATE TO abasto_worker
          USING (empresa_id IS NULL AND (SELECT app.es_plataforma()))
          WITH CHECK (empresa_id IS NULL AND (SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.dispositivo_conocido (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            usuario_id uuid NOT NULL,
            huella text NOT NULL,
            visto_en timestamptz NOT NULL DEFAULT now(),
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_dispositivo_conocido PRIMARY KEY (id),
            CONSTRAINT fk_dispositivo_conocido_usuario_id_usuario FOREIGN KEY (usuario_id) REFERENCES abasto.usuario (id)
                ON DELETE CASCADE,
            CONSTRAINT fk_dispositivo_conocido_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_dispositivo_conocido_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES
                abasto.usuario (id),
            CONSTRAINT ck_dispositivo_conocido_huella_formato CHECK (huella ~ '^[0-9a-f]{64}$'),
            CONSTRAINT uq_dispositivo_conocido_usuario_id_huella UNIQUE (usuario_id, huella)
        )
        """
    )
    op.execute("CREATE INDEX ix_dispositivo_conocido_visto_en ON abasto.dispositivo_conocido (visto_en)")
    op.execute("ALTER TABLE abasto.dispositivo_conocido ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.dispositivo_conocido FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY dispositivo_conocido_usuario ON abasto.dispositivo_conocido FOR ALL TO abasto_api
          USING (usuario_id = (SELECT app.usuario_actual())) WITH CHECK (usuario_id = (SELECT app.usuario_actual()))
        """
    )
    op.execute(
        """
        CREATE TRIGGER dispositivo_conocido_marcar_actualizacion BEFORE UPDATE ON abasto.dispositivo_conocido FOR EACH ROW
          EXECUTE FUNCTION app.marcar_actualizacion()
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.dispositivo_conocido TO abasto_api")


def downgrade() -> None:
    op.execute("DROP TABLE abasto.dispositivo_conocido")
    op.execute("DROP POLICY envio_correo_plataforma_actualiza ON abasto.envio_correo")
    op.execute("DROP POLICY envio_correo_plataforma_inserta ON abasto.envio_correo")
    op.execute("DROP INDEX abasto.uq_envio_correo_clave_idempotencia")
    op.execute("ALTER TABLE abasto.envio_correo DROP COLUMN clave_idempotencia")
