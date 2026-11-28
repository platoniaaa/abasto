# ruff: noqa: E501 -- cada sentencia SQL va completa
"""fechas marcadas del producto: los meses fuertes por fecha especial siguen al calendario de la empresa

Revision ID: d4f6a8c0e2b4
Revises: f7b9d1e3a5c8
Create Date: 2026-11-27 20:00:00

Revisión del 27-11 (spec docs/superpowers/specs/2026-11-27-temporadas.md): un producto marcado con «Fiestas Patrias»
guardaba el número del mes, así que mover la fecha en el calendario de la empresa no movía la compra.

- `producto.fechas_alta text[]`: los nombres de las fechas especiales que la persona marcó (vacío de partida). El motor las
  busca en el calendario vigente de la empresa en cada cálculo. Main no la lee y sus INSERT toman el valor de partida.
- Hasta 30 nombres y sin nulos (el largo y que existan en el calendario los revisa la API).
- Sin cambios de RLS ni de permisos (columna de una tabla que ya los tiene).
- Bajada: borra la columna; las fechas marcadas se pierden (los meses marcados por número quedan).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "d4f6a8c0e2b4"
down_revision: str | Sequence[str] | None = "f7b9d1e3a5c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE abasto.producto ADD COLUMN fechas_alta text[] NOT NULL DEFAULT '{}', "
        "ADD CONSTRAINT ck_producto_fechas_alta_validas CHECK (cardinality(fechas_alta) <= 30 AND array_position(fechas_alta, NULL) IS NULL)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.producto DROP CONSTRAINT ck_producto_fechas_alta_validas, DROP COLUMN fechas_alta")
