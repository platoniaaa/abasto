# ruff: noqa: E501 -- cada sentencia SQL va completa
"""comprador digital: Abastin arma órdenes y las envía con aprobación (etapa 2)

Revision ID: b6d2f8a4c931
Revises: e3b7d0a92f15
Create Date: 2026-11-17 11:00:00

Decisión del fundador del 13-11-2026 (05 §3.15): Abastin pasa de asesor a comprador con aprobación. Cada día revisa los datos
vigentes, corre el motor y deja borradores de OC por proveedor; una persona con permiso los aprueba con "Dale" y la OC sale por
correo al proveedor. Las cantidades y los montos siguen saliendo del motor; aquí solo hay columnas donde guardarlos.

- `proveedor.correo_pedidos` (00 §5.3): el único destinatario del correo de la OC (04 RF-COM-011.CA1).
- `orden_compra.origen`: `abasto` (la armó una persona), `abastin` (la propuso la revisión diaria) o `externa` (02). 00 traía
  `abasto` y `externa`; `abastin` es nuevo (05 RF-ABA-140).
- `orden_compra.correo_para`, `correo_estado` (04 RF-COM-011.CA3) y `es_atrasada` (04 RF-COM-020); `seguimiento_nota` y
  `seguimiento_enviado_en`: el correo de seguimiento de una OC atrasada que la persona revisa y envía (05 RF-ABA-143).
- `orden_compra_linea.fecha_esperada` y `es_atrasada` (04 RF-COM-020). En el prototipo la fecha esperada es `fecha_envio` más el
  plazo declarado en días corridos. TODO(definitiva): días hábiles y gracia de 04 RF-COM-020.CA2.
- `empresa.abastin_revision_hora` (hora de Santiago, nula = sin revisión automática) y `abastin_revision_ultima_en`.
- El trabajador (`abasto_worker`) corre la revisión diaria: guarda la corrida y sus resultados, rehace los borradores
  de Abastin y manda el correo de la OC (que la deja `enviada`). Recibe solo esos privilegios.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b6d2f8a4c931"
down_revision: str | Sequence[str] | None = "e3b7d0a92f15"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE abasto.proveedor ADD COLUMN correo_pedidos abasto.correo")
    op.execute(
        """
        ALTER TABLE abasto.orden_compra
            ADD COLUMN origen text NOT NULL DEFAULT 'abasto',
            ADD COLUMN correo_para abasto.correo,
            ADD COLUMN correo_estado text,
            ADD COLUMN es_atrasada boolean NOT NULL DEFAULT false,
            ADD COLUMN seguimiento_nota text,
            ADD COLUMN seguimiento_enviado_en timestamptz,
            ADD CONSTRAINT ck_orden_compra_origen_valido CHECK (origen IN ('abasto', 'abastin', 'externa')),
            ADD CONSTRAINT ck_orden_compra_correo_estado_valido CHECK (correo_estado IN ('pendiente', 'enviado', 'fallido', 'rebotado')),
            ADD CONSTRAINT ck_orden_compra_seguimiento_nota_largo CHECK (char_length(seguimiento_nota) <= 500)
        """
    )
    op.execute("CREATE INDEX ix_orden_compra_empresa_id_origen_estado ON abasto.orden_compra (empresa_id, origen, estado)")
    op.execute(
        """
        ALTER TABLE abasto.orden_compra_linea
            ADD COLUMN fecha_esperada date,
            ADD COLUMN es_atrasada boolean NOT NULL DEFAULT false
        """
    )
    op.execute(
        """
        ALTER TABLE abasto.empresa
            ADD COLUMN abastin_revision_hora smallint DEFAULT 7,
            ADD COLUMN abastin_revision_ultima_en timestamptz,
            ADD CONSTRAINT ck_empresa_abastin_revision_hora_valida CHECK (abastin_revision_hora BETWEEN 0 AND 23)
        """
    )
    op.execute("GRANT INSERT ON abasto.corrida_motor, abasto.resultado_motor TO abasto_worker")
    op.execute("GRANT INSERT, UPDATE ON abasto.orden_compra TO abasto_worker")
    op.execute("GRANT INSERT, UPDATE, DELETE ON abasto.orden_compra_linea TO abasto_worker")
    op.execute("GRANT UPDATE (abastin_revision_ultima_en) ON abasto.empresa TO abasto_worker")


def downgrade() -> None:
    op.execute("REVOKE UPDATE (abastin_revision_ultima_en) ON abasto.empresa FROM abasto_worker")
    op.execute("REVOKE INSERT, UPDATE, DELETE ON abasto.orden_compra_linea FROM abasto_worker")
    op.execute("REVOKE INSERT, UPDATE ON abasto.orden_compra FROM abasto_worker")
    op.execute("REVOKE INSERT ON abasto.corrida_motor, abasto.resultado_motor FROM abasto_worker")
    op.execute(
        """
        ALTER TABLE abasto.empresa
            DROP CONSTRAINT ck_empresa_abastin_revision_hora_valida,
            DROP COLUMN abastin_revision_ultima_en,
            DROP COLUMN abastin_revision_hora
        """
    )
    op.execute("ALTER TABLE abasto.orden_compra_linea DROP COLUMN es_atrasada, DROP COLUMN fecha_esperada")
    op.execute("DROP INDEX abasto.ix_orden_compra_empresa_id_origen_estado")
    op.execute(
        """
        ALTER TABLE abasto.orden_compra
            DROP CONSTRAINT ck_orden_compra_seguimiento_nota_largo,
            DROP CONSTRAINT ck_orden_compra_correo_estado_valido,
            DROP CONSTRAINT ck_orden_compra_origen_valido,
            DROP COLUMN seguimiento_enviado_en,
            DROP COLUMN seguimiento_nota,
            DROP COLUMN es_atrasada,
            DROP COLUMN correo_estado,
            DROP COLUMN correo_para,
            DROP COLUMN origen
        """
    )
    op.execute("ALTER TABLE abasto.proveedor DROP COLUMN correo_pedidos")
