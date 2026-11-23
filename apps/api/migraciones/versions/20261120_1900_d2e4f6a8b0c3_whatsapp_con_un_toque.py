# ruff: noqa: E501 -- cada sentencia SQL va completa
"""WhatsApp con un toque: enlace wa.me de un solo uso, «salir», plantillas aprobadas y conteo por empresa (B10)

Revision ID: d2e4f6a8b0c3
Revises: c0e2f4a6b8d1
Create Date: 2026-11-20 19:00:00

Modelo del fundador (20-11-2026): un solo número de WhatsApp Business de Abasto (Abastín) conversa con las personas de cada
empresa cliente; los clientes no necesitan su propia cuenta de Meta.

- `canal_persona.enlace_hash` y `enlace_vence_en`: el SHA-256 del código de un solo uso (unos 99 bits al azar) que va en el
  enlace `wa.me/<número de Abastín>?text=...` y en su QR. Cuando la persona manda ese mensaje, el webhook firmado de Meta trae su
  número real: ese número queda verificado. Vence en 15 minutos; dos códigos vigentes nunca son iguales
  (`canal_persona_enlace_unico`). Convive con el código de 6 dígitos (`codigo_hash`), que sigue sirviendo.
- `app.canal_por_enlace(text)`: la empresa y la persona dueñas de un código vigente (función de puerta, como `canal_por_codigo`).
- `app.canal_vinculos_de_destino(text, text)`: quién tiene verificado un número o una conversación, entre empresas (membresías
  activas). Sirve para no vincular un número que ya es de otra persona y para «salir», que lo desvincula en todas sus empresas.
- `plantilla_whatsapp_aprobada`: las plantillas que el fundador marcó como aprobadas por Meta en el panel. Solo plataforma.
- `resumen_empresa.whatsapp_conectados`: cuántas personas de la empresa tienen WhatsApp verificado; solo el conteo llega al panel.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import dar_a_la_puerta

revision: str = "d2e4f6a8b0c3"
down_revision: str | Sequence[str] | None = "c0e2f4a6b8d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FUNCIONES = ("app.canal_por_enlace(text)", "app.canal_vinculos_de_destino(text, text)")


def upgrade() -> None:
    op.execute("ALTER TABLE abasto.canal_persona ADD COLUMN enlace_hash text, ADD COLUMN enlace_vence_en timestamptz")
    op.execute(
        "ALTER TABLE abasto.canal_persona ADD CONSTRAINT ck_canal_persona_enlace_con_vencimiento CHECK ((enlace_hash IS NULL) = (enlace_vence_en IS NULL))"
    )
    op.execute(
        "ALTER TABLE abasto.canal_persona ADD CONSTRAINT ck_canal_persona_enlace_solo_whatsapp CHECK (enlace_hash IS NULL OR canal = 'whatsapp')"
    )
    op.execute(
        "CREATE UNIQUE INDEX canal_persona_enlace_unico ON abasto.canal_persona (enlace_hash) WHERE enlace_hash IS NOT NULL"
    )
    op.execute(
        """
        CREATE FUNCTION app.canal_por_enlace(p_enlace_hash text) RETURNS TABLE (empresa_id uuid, usuario_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT c.empresa_id, c.usuario_id
              FROM abasto.canal_persona c
              JOIN abasto.membresia m ON m.empresa_id = c.empresa_id AND m.usuario_id = c.usuario_id
             WHERE c.canal = 'whatsapp' AND c.enlace_hash = p_enlace_hash AND c.enlace_vence_en > now() AND m.estado = 'activa'
        $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.canal_vinculos_de_destino(p_canal text, p_destino_hash text) RETURNS TABLE (empresa_id uuid, usuario_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT c.empresa_id, c.usuario_id
              FROM abasto.canal_persona c
              JOIN abasto.membresia m ON m.empresa_id = c.empresa_id AND m.usuario_id = c.usuario_id
             WHERE c.canal = p_canal AND c.destino_hash = p_destino_hash AND c.verificado_en IS NOT NULL AND m.estado = 'activa'
             ORDER BY c.empresa_id
        $cuerpo$
        """
    )
    for firma in FUNCIONES:
        op.execute(f"REVOKE EXECUTE ON FUNCTION {firma} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {firma} TO abasto_api")
    dar_a_la_puerta(op.get_bind(), FUNCIONES)

    op.execute(
        """
        CREATE TABLE abasto.plantilla_whatsapp_aprobada (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            plantilla text NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_plantilla_whatsapp_aprobada PRIMARY KEY (id),
            CONSTRAINT fk_plantilla_whatsapp_aprobada_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT uq_plantilla_whatsapp_aprobada_plantilla UNIQUE (plantilla),
            CONSTRAINT ck_plantilla_whatsapp_aprobada_plantilla_formato CHECK (plantilla ~ '^[a-z0-9_]+$' AND char_length(plantilla) <= 512)
        )
        """
    )
    op.execute("ALTER TABLE abasto.plantilla_whatsapp_aprobada ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.plantilla_whatsapp_aprobada FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY plantilla_whatsapp_aprobada_plataforma ON abasto.plantilla_whatsapp_aprobada FOR ALL TO abasto_api "
        "USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))"
    )
    op.execute("GRANT SELECT, INSERT, DELETE ON abasto.plantilla_whatsapp_aprobada TO abasto_api")

    op.execute("ALTER TABLE abasto.resumen_empresa ADD COLUMN whatsapp_conectados integer NOT NULL DEFAULT 0")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.resumen_empresa DROP COLUMN whatsapp_conectados")
    op.execute("DROP TABLE abasto.plantilla_whatsapp_aprobada")
    op.execute("RESET ROLE")  # `abasto_migraciones` es miembro de `abasto_puerta`, la dueña de las funciones
    for firma in FUNCIONES:
        op.execute(f"DROP FUNCTION {firma}")
    op.execute("SET ROLE abasto_owner")
    op.execute("DROP INDEX abasto.canal_persona_enlace_unico")
    op.execute(
        "ALTER TABLE abasto.canal_persona DROP CONSTRAINT ck_canal_persona_enlace_solo_whatsapp, "
        "DROP CONSTRAINT ck_canal_persona_enlace_con_vencimiento, DROP COLUMN enlace_vence_en, DROP COLUMN enlace_hash"
    )
