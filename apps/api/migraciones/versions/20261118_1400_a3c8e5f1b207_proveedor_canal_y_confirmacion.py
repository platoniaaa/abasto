# ruff: noqa: E501 -- cada sentencia SQL va completa
"""canal de pedido del proveedor y confirmación del proveedor por enlace público

Revision ID: a3c8e5f1b207
Revises: a3e5c7d9b1f2
Create Date: 2026-11-18 14:00:00

Decisión del fundador del 18-11-2026 (04 RF-COM-011, 05 §3.15).

- `proveedor.canal_pedido`: por dónde se le manda la OC aprobada: `correo` (el envío de siempre), `whatsapp` (simulado en local,
  TODO(definitiva) WhatsApp Business) o `portal` (Abastin deja el archivo listo y la persona lo carga en el portal B2B del
  proveedor; no se automatiza ningún portal). `proveedor.whatsapp_pedidos` y `proveedor.portal_url` completan el canal.
- `orden_compra.medio_envio` admite además `whatsapp` y `portal`.
- `orden_compra.proveedor_enlace_hash`: SHA-256 del nonce del último enlace firmado que se le mandó al proveedor; nunca el enlace.
  Un enlace solo sirve si su nonce es el vigente, así que reenviar la OC deja sin efecto el anterior.
- `orden_compra.proveedor_confirmada_en`, `proveedor_fecha_entrega` y `proveedor_despachada_en`: lo que el proveedor marcó en la
  página pública. Cada acción se puede hacer una sola vez.
- `orden_compra.portal_cargada_en`: la persona dijo «Ya lo cargué» en el portal del proveedor.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a3c8e5f1b207"
down_revision: str | Sequence[str] | None = "a3e5c7d9b1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE abasto.proveedor
            ADD COLUMN canal_pedido text NOT NULL DEFAULT 'correo',
            ADD COLUMN whatsapp_pedidos text,
            ADD COLUMN portal_url text,
            ADD CONSTRAINT ck_proveedor_canal_pedido_valido CHECK (canal_pedido IN ('correo', 'whatsapp', 'portal')),
            ADD CONSTRAINT ck_proveedor_whatsapp_pedidos_formato CHECK (whatsapp_pedidos ~ '^\\+[1-9][0-9]{7,14}$'),
            ADD CONSTRAINT ck_proveedor_portal_url_formato CHECK (portal_url ~ '^https?://' AND char_length(portal_url) <= 500)
        """
    )
    op.execute(
        """
        ALTER TABLE abasto.orden_compra
            DROP CONSTRAINT ck_orden_compra_medio_envio_valido,
            ADD CONSTRAINT ck_orden_compra_medio_envio_valido CHECK (medio_envio IN ('pdf', 'excel', 'correo', 'externo', 'whatsapp', 'portal')) NOT VALID,
            ADD COLUMN proveedor_enlace_hash text,
            ADD COLUMN proveedor_confirmada_en timestamptz,
            ADD COLUMN proveedor_fecha_entrega date,
            ADD COLUMN proveedor_despachada_en timestamptz,
            ADD COLUMN portal_cargada_en timestamptz,
            ADD CONSTRAINT ck_orden_compra_proveedor_confirmacion_completa CHECK ((proveedor_confirmada_en IS NULL) = (proveedor_fecha_entrega IS NULL)),
            ADD CONSTRAINT ck_orden_compra_despacho_tras_confirmar CHECK (proveedor_despachada_en IS NULL OR proveedor_confirmada_en IS NOT NULL)
        """
    )
    op.execute("ALTER TABLE abasto.orden_compra VALIDATE CONSTRAINT ck_orden_compra_medio_envio_valido")


def downgrade() -> None:
    op.execute("UPDATE abasto.orden_compra SET medio_envio = 'externo' WHERE medio_envio IN ('whatsapp', 'portal')")
    op.execute(
        """
        ALTER TABLE abasto.orden_compra
            DROP CONSTRAINT ck_orden_compra_despacho_tras_confirmar,
            DROP CONSTRAINT ck_orden_compra_proveedor_confirmacion_completa,
            DROP COLUMN portal_cargada_en,
            DROP COLUMN proveedor_despachada_en,
            DROP COLUMN proveedor_fecha_entrega,
            DROP COLUMN proveedor_confirmada_en,
            DROP COLUMN proveedor_enlace_hash,
            DROP CONSTRAINT ck_orden_compra_medio_envio_valido,
            ADD CONSTRAINT ck_orden_compra_medio_envio_valido CHECK (medio_envio IN ('pdf', 'excel', 'correo', 'externo'))
        """
    )
    op.execute(
        """
        ALTER TABLE abasto.proveedor
            DROP CONSTRAINT ck_proveedor_portal_url_formato,
            DROP CONSTRAINT ck_proveedor_whatsapp_pedidos_formato,
            DROP CONSTRAINT ck_proveedor_canal_pedido_valido,
            DROP COLUMN portal_url,
            DROP COLUMN whatsapp_pedidos,
            DROP COLUMN canal_pedido
        """
    )
