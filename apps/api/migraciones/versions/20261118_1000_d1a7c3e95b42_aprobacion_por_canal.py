# ruff: noqa: E501 -- cada sentencia SQL va completa
"""aprobación por canal: el dueño elige cómo aprueba las propuestas de Abastin (app, correo o WhatsApp)

Revision ID: d1a7c3e95b42
Revises: b6d2f8a4c931
Create Date: 2026-11-18 10:00:00

Decisión del fundador del 18-11-2026 (05 §3.15.2). Abastin contacta al proveedor y hace el pedido solo después de la
aprobación de una persona, que puede llegar por la app, por un enlace en un correo o por una respuesta de WhatsApp.

- `empresa.abastin_canal_aprobacion`: `app` (solo la bandeja), `correo` o `whatsapp` (además de la bandeja).
- `empresa.abastin_aprobadores`: las personas que reciben el aviso y pueden aprobar por enlace; nula = todas las que tienen
  `ordenes_compra.aprobar`. Cada aprobación vuelve a exigir el permiso.
- `empresa.abastin_monto_maximo_clp`: el monto máximo de una OC que Abastin puede proponer; nula = sin tope.
- `empresa.abastin_dias_revision`: días ISO (1 = lunes) en que corre la revisión diaria.
- `orden_compra.aprobacion_token_hash` y `aprobacion_token_vence_en`: el enlace firmado de un solo uso de la propuesta. Se
  guarda el SHA-256 del token, nunca el token; aprobar o rechazar lo borra. La RLS de `orden_compra` aísla la empresa.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "d1a7c3e95b42"
down_revision: str | Sequence[str] | None = "b6d2f8a4c931"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE abasto.empresa
            ADD COLUMN abastin_canal_aprobacion text NOT NULL DEFAULT 'app',
            ADD COLUMN abastin_aprobadores uuid[],
            ADD COLUMN abastin_monto_maximo_clp abasto.monto_clp,
            ADD COLUMN abastin_dias_revision smallint[] NOT NULL DEFAULT '{1,2,3,4,5,6,7}',
            ADD CONSTRAINT ck_empresa_abastin_canal_aprobacion_valido CHECK (abastin_canal_aprobacion IN ('app', 'correo', 'whatsapp')),
            ADD CONSTRAINT ck_empresa_abastin_monto_maximo_positivo CHECK (abastin_monto_maximo_clp > 0),
            ADD CONSTRAINT ck_empresa_abastin_dias_revision_validos CHECK (abastin_dias_revision <@ '{1,2,3,4,5,6,7}'::smallint[])
        """
    )
    op.execute(
        """
        ALTER TABLE abasto.orden_compra
            ADD COLUMN aprobacion_token_hash text,
            ADD COLUMN aprobacion_token_vence_en timestamptz,
            ADD CONSTRAINT ck_orden_compra_aprobacion_token_completo CHECK ((aprobacion_token_hash IS NULL) = (aprobacion_token_vence_en IS NULL))
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX ux_orden_compra_aprobacion_token_hash ON abasto.orden_compra (aprobacion_token_hash) "
        "WHERE aprobacion_token_hash IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX abasto.ux_orden_compra_aprobacion_token_hash")
    op.execute(
        """
        ALTER TABLE abasto.orden_compra
            DROP CONSTRAINT ck_orden_compra_aprobacion_token_completo,
            DROP COLUMN aprobacion_token_vence_en,
            DROP COLUMN aprobacion_token_hash
        """
    )
    op.execute(
        """
        ALTER TABLE abasto.empresa
            DROP CONSTRAINT ck_empresa_abastin_dias_revision_validos,
            DROP CONSTRAINT ck_empresa_abastin_monto_maximo_positivo,
            DROP CONSTRAINT ck_empresa_abastin_canal_aprobacion_valido,
            DROP COLUMN abastin_dias_revision,
            DROP COLUMN abastin_monto_maximo_clp,
            DROP COLUMN abastin_aprobadores,
            DROP COLUMN abastin_canal_aprobacion
        """
    )
