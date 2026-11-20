# ruff: noqa: E501 -- cada sentencia SQL va completa
"""canales por persona: WhatsApp verificado y conversación de Teams de cada membresía, y avisos con respuesta (B10)

Revision ID: c4e6a8b0d2f3
Revises: b3d5f7a9c1e4
Create Date: 2026-11-20 12:00:00

`canal_persona` guarda, por membresía y canal, el destino real de los avisos de Abastín: el número E.164 de WhatsApp, que se
verifica con un código que Abasto manda por el mismo canal y la persona escribe en la app, o la conversación de Teams
(`service_url|conversacion_id`), que se vincula cuando la persona escribe al bot el código que le muestra la app. Se guarda solo
el SHA-256 del código. `destino_hash` (SHA-256 de `canal:clave`) es lo que busca el webhook entrante, que no tiene empresa.

`aviso_canal` es cada aviso de aprobación que salió por WhatsApp o Teams con su referencia de un solo uso (en los botones de la
plantilla): la respuesta del webhook se aplica una sola vez (`respondido_en`), así que un mensaje reenviado no aprueba dos veces.

RLS E y Sp como `reserva_ia`; en `canal_persona`, además, solo la propia persona escribe su fila (restrictivas). El webhook busca
entre empresas solo con las funciones de puerta `app.canal_avisos_pendientes` y `app.canal_por_codigo` (de `abasto_puerta`, sin
`search_path`, `EXECUTE` solo para `abasto_api`); después abre el contexto de la empresa como esa persona. Corre como `abasto_owner`.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import dar_a_la_puerta

revision: str = "c4e6a8b0d2f3"
down_revision: str | Sequence[str] | None = "b3d5f7a9c1e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FUNCIONES = ("app.canal_avisos_pendientes(text, text)", "app.canal_por_codigo(text, text)")


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE abasto.canal_persona (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            usuario_id uuid NOT NULL DEFAULT app.usuario_actual(),
            canal text NOT NULL,
            destino text,
            destino_hash text,
            codigo_hash text,
            codigo_vence_en timestamptz,
            intentos smallint NOT NULL DEFAULT 0,
            verificado_en timestamptz,
            creado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_canal_persona PRIMARY KEY (id),
            CONSTRAINT fk_canal_persona_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT fk_canal_persona_empresa_id_usuario_id_membresia FOREIGN KEY (empresa_id, usuario_id) REFERENCES abasto.membresia (empresa_id, usuario_id),
            CONSTRAINT uq_canal_persona_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT uq_canal_persona_empresa_id_usuario_id_canal UNIQUE (empresa_id, usuario_id, canal),
            CONSTRAINT ck_canal_persona_canal_valido CHECK (canal IN ('whatsapp', 'teams')),
            CONSTRAINT ck_canal_persona_intentos_rango CHECK (intentos BETWEEN 0 AND 10),
            CONSTRAINT ck_canal_persona_codigo_con_vencimiento CHECK ((codigo_hash IS NULL) = (codigo_vence_en IS NULL)),
            CONSTRAINT ck_canal_persona_verificado_con_destino CHECK (verificado_en IS NULL OR (destino IS NOT NULL AND destino_hash IS NOT NULL))
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_canal_persona_canal_destino_hash ON abasto.canal_persona (canal, destino_hash) WHERE verificado_en IS NOT NULL"
    )
    op.execute(
        "CREATE INDEX ix_canal_persona_canal_codigo_hash ON abasto.canal_persona (canal, codigo_hash) WHERE codigo_hash IS NOT NULL"
    )
    op.execute(
        """
        CREATE TABLE abasto.aviso_canal (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            usuario_id uuid NOT NULL,
            orden_compra_id uuid NOT NULL,
            canal text NOT NULL,
            destino_hash text NOT NULL,
            referencia_hash text NOT NULL,
            vence_en timestamptz NOT NULL,
            respondido_en timestamptz,
            respuesta text,
            mensaje_externo text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_aviso_canal PRIMARY KEY (id),
            CONSTRAINT fk_aviso_canal_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT fk_aviso_canal_empresa_id_usuario_id_membresia FOREIGN KEY (empresa_id, usuario_id) REFERENCES abasto.membresia (empresa_id, usuario_id),
            CONSTRAINT fk_aviso_canal_empresa_id_orden_compra_id_orden_compra FOREIGN KEY (empresa_id, orden_compra_id) REFERENCES abasto.orden_compra (empresa_id, id),
            CONSTRAINT uq_aviso_canal_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT uq_aviso_canal_referencia_hash UNIQUE (referencia_hash),
            CONSTRAINT ck_aviso_canal_canal_valido CHECK (canal IN ('whatsapp', 'teams')),
            CONSTRAINT ck_aviso_canal_respuesta_valida CHECK (respuesta IN ('dale', 'no')),
            CONSTRAINT ck_aviso_canal_respondido_con_respuesta CHECK ((respondido_en IS NULL) = (respuesta IS NULL)),
            CONSTRAINT ck_aviso_canal_vence_despues CHECK (vence_en > creado_en)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_aviso_canal_canal_destino_hash ON abasto.aviso_canal (canal, destino_hash) WHERE respondido_en IS NULL"
    )
    op.execute("CREATE INDEX ix_aviso_canal_empresa_id_orden_compra_id ON abasto.aviso_canal (empresa_id, orden_compra_id)")
    op.execute("ALTER TABLE abasto.canal_persona ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.canal_persona FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY canal_persona_empresa ON abasto.canal_persona
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY canal_persona_soporte ON abasto.canal_persona AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY canal_persona_soporte_borra ON abasto.canal_persona AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("ALTER TABLE abasto.aviso_canal ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.aviso_canal FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY aviso_canal_empresa ON abasto.aviso_canal
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY aviso_canal_soporte ON abasto.aviso_canal AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY aviso_canal_soporte_borra ON abasto.aviso_canal AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    # Solo la propia persona escribe su canal: nadie más de la empresa cambia el número o la conversación de otra persona.
    op.execute(
        """
        CREATE POLICY canal_persona_propia_inserta ON abasto.canal_persona AS RESTRICTIVE
          FOR INSERT TO abasto_api, abasto_worker
          WITH CHECK (usuario_id = (SELECT app.usuario_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY canal_persona_propia_cambia ON abasto.canal_persona AS RESTRICTIVE
          FOR UPDATE TO abasto_api, abasto_worker
          USING (usuario_id = (SELECT app.usuario_actual()))
          WITH CHECK (usuario_id = (SELECT app.usuario_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY canal_persona_propia_borra ON abasto.canal_persona AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING (usuario_id = (SELECT app.usuario_actual()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.canal_persona TO abasto_api")
    op.execute("GRANT SELECT ON abasto.canal_persona TO abasto_worker")
    op.execute("GRANT SELECT, INSERT ON abasto.aviso_canal TO abasto_api, abasto_worker")
    op.execute("GRANT UPDATE (respondido_en, respuesta, mensaje_externo) ON abasto.aviso_canal TO abasto_api")

    # Funciones de puerta del webhook entrante (07 §3.3.4): solo leen y no dejan ver nada más que lo que piden.
    op.execute(
        """
        CREATE FUNCTION app.canal_avisos_pendientes(p_canal text, p_destino_hash text) RETURNS TABLE (
            aviso_id uuid, empresa_id uuid, usuario_id uuid, orden_compra_id uuid, referencia_hash text
        ) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT a.id, a.empresa_id, a.usuario_id, a.orden_compra_id, a.referencia_hash
              FROM abasto.aviso_canal a
              JOIN abasto.canal_persona c ON c.empresa_id = a.empresa_id AND c.usuario_id = a.usuario_id AND c.canal = a.canal
              JOIN abasto.membresia m ON m.empresa_id = a.empresa_id AND m.usuario_id = a.usuario_id
             WHERE a.canal = p_canal AND a.destino_hash = p_destino_hash AND a.respondido_en IS NULL AND a.vence_en > now()
               AND c.verificado_en IS NOT NULL AND c.destino_hash = p_destino_hash AND m.estado = 'activa'
             ORDER BY a.creado_en DESC
        $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.canal_por_codigo(p_canal text, p_codigo_hash text) RETURNS TABLE (
            empresa_id uuid, usuario_id uuid
        ) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT c.empresa_id, c.usuario_id
              FROM abasto.canal_persona c
              JOIN abasto.membresia m ON m.empresa_id = c.empresa_id AND m.usuario_id = c.usuario_id
             WHERE c.canal = p_canal AND c.codigo_hash = p_codigo_hash AND c.codigo_vence_en > now() AND c.intentos < 5
               AND m.estado = 'activa'
        $cuerpo$
        """
    )
    for firma in FUNCIONES:
        op.execute(f"REVOKE EXECUTE ON FUNCTION {firma} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {firma} TO abasto_api")
    op.execute("GRANT SELECT ON abasto.canal_persona, abasto.aviso_canal TO abasto_puerta")
    dar_a_la_puerta(op.get_bind(), FUNCIONES)


def downgrade() -> None:
    op.execute("RESET ROLE")  # `abasto_migraciones` es miembro de `abasto_puerta`, la dueña de las funciones
    for firma in FUNCIONES:
        op.execute(f"DROP FUNCTION {firma}")
    op.execute("SET ROLE abasto_owner")
    op.execute("REVOKE SELECT ON abasto.canal_persona, abasto.aviso_canal FROM abasto_puerta")
    op.execute("DROP TABLE abasto.aviso_canal")
    op.execute("DROP TABLE abasto.canal_persona")
