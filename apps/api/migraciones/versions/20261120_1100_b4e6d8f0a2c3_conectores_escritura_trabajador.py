"""conectores: el trabajador también escribe la ubicación de la sucursal y el comprometido de la planilla de stock

Revision ID: b4e6d8f0a2c3
Revises: a9d4c2e7f1b3
Create Date: 2026-11-20 11:00:00

La sincronización programada guarda con el mismo `compras.servicio.cargar` que la carga manual. La planilla de stock puede
traer Región y Comuna (02 RF-DAT-022.CA5, `UPDATE` de `sucursal.region_codigo` y `sucursal.comuna`) y la columna de
comprometido (02 RF-DAT-110, `abasto.comprometido`; también `DELETE`: subir de nuevo la foto de un día sin el comprometido de un
par borra el de la foto anterior, RF-DAT-110.CA3). Sin estos privilegios, un archivo de stock con esas columnas fallaba
siempre en el trabajador (`InsufficientPrivilege`) y funcionaba por la ruta manual. Solo esas dos columnas de `sucursal`:
el trabajador no renombra ni desactiva sucursales.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b4e6d8f0a2c3"
down_revision: str | Sequence[str] | None = "a9d4c2e7f1b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("GRANT UPDATE (region_codigo, comuna) ON abasto.sucursal TO abasto_worker")
    op.execute("GRANT INSERT, UPDATE, DELETE ON abasto.comprometido TO abasto_worker")


def downgrade() -> None:
    op.execute("REVOKE INSERT, UPDATE, DELETE ON abasto.comprometido FROM abasto_worker")
    op.execute("REVOKE UPDATE (region_codigo, comuna) ON abasto.sucursal FROM abasto_worker")
