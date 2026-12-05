# ruff: noqa: E501 -- cada sentencia SQL va completa
"""OC en formato para tu sistema: formato de la empresa, RUT del proveedor y código del producto en el proveedor

Revision ID: d5f7a9c1e3b6
Revises: a7c9e1f3b5d8
Create Date: 2026-12-05 12:00:00

Decisión del fundador (bloque 5, «órdenes de compra integrables con el sistema del cliente»):

- `empresa.formato_oc_sistema` (jsonb, objeto): cómo salen las columnas, fechas y decimales al descargar las OC «para tu
  sistema». Nulo = los valores por defecto de Chile. `empresa.formato_oc_sistema_revision` es su revisión propia (If-Match),
  para no chocar con otros cambios de la empresa.
- `proveedor.rut` (dominio `abasto.rut`, opcional): sale en la descarga; si falta, la fila sale igual con aviso.
- `producto_proveedor.codigo_proveedor` (opcional, 02 RF-DAT-014): el código del producto en el proveedor.
- Sin cambios de RLS ni de permisos: son columnas de tablas que ya los tienen.
- Bajada: borra las cuatro columnas; el formato guardado, los RUT y los códigos del proveedor se pierden.

Al unir con las otras ramas del bloque 4 hay que reencadenar `down_revision`.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "d5f7a9c1e3b6"
down_revision: str | Sequence[str] | None = "a7c9e1f3b5d8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE abasto.empresa ADD COLUMN formato_oc_sistema jsonb, "
        "ADD COLUMN formato_oc_sistema_revision integer NOT NULL DEFAULT 0, "
        "ADD CONSTRAINT ck_empresa_formato_oc_sistema_objeto CHECK (jsonb_typeof(formato_oc_sistema) = 'object')"
    )
    op.execute("ALTER TABLE abasto.proveedor ADD COLUMN rut abasto.rut")
    op.execute(
        "ALTER TABLE abasto.producto_proveedor ADD COLUMN codigo_proveedor text, "
        "ADD CONSTRAINT ck_producto_proveedor_codigo_proveedor_formato "
        "CHECK (length(codigo_proveedor) BETWEEN 1 AND 60 AND codigo_proveedor = btrim(codigo_proveedor))"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE abasto.producto_proveedor DROP CONSTRAINT ck_producto_proveedor_codigo_proveedor_formato, "
        "DROP COLUMN codigo_proveedor"
    )
    op.execute("ALTER TABLE abasto.proveedor DROP COLUMN rut")
    op.execute(
        "ALTER TABLE abasto.empresa DROP CONSTRAINT ck_empresa_formato_oc_sistema_objeto, "
        "DROP COLUMN formato_oc_sistema_revision, DROP COLUMN formato_oc_sistema"
    )
