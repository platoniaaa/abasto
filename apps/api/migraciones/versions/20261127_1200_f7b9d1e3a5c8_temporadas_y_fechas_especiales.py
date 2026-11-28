# ruff: noqa: E501 -- cada sentencia SQL va completa
"""temporadas y fechas especiales: meses fuertes del producto, calendario de la empresa y su uso en el resultado

Revision ID: f7b9d1e3a5c8
Revises: c8e1a3f5b7d9
Create Date: 2026-11-27 12:00:00

Decisión del fundador del 26-11-2026 (spec docs/superpowers/specs/2026-11-27-temporadas.md):

- `producto.meses_alta` (meses fuertes 1 a 12 de un producto que se vende todo el año; vacío de partida) y
  `producto.factor_alta_declarado` (cuántas veces más vende en un mes fuerte; 1,1 a 10; nulo = no lo dijo). Main no las
  lee y sus INSERT toman el valor de partida.
- `empresa.fechas_especiales` (jsonb): la lista completa del calendario de fechas especiales de la empresa, `[{nombre, mes}]`
  con hasta 30 fechas. Nulo = el calendario de Chile que trae el motor.
- `resultado_motor.temporada_alta` (jsonb): los meses fuertes de la fila (aplicados, candidatos y preguntas para Abastín).
- Sin cambios de RLS ni de permisos: son columnas de tablas que ya los tienen. La acción de auditoría nueva no toca la base
  (`ck_auditoria_accion_valida` es una expresión regular).
- Bajada: borra las cuatro columnas; las marcas, el calendario editado y lo guardado en los resultados se pierden.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "f7b9d1e3a5c8"
down_revision: str | Sequence[str] | None = "c8e1a3f5b7d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE abasto.producto "
        "ADD COLUMN meses_alta smallint[] NOT NULL DEFAULT '{}', ADD COLUMN factor_alta_declarado numeric(4, 2), "
        "ADD CONSTRAINT ck_producto_meses_alta_validos CHECK (meses_alta <@ '{1,2,3,4,5,6,7,8,9,10,11,12}'::smallint[]), "
        "ADD CONSTRAINT ck_producto_factor_alta_declarado_rango CHECK (factor_alta_declarado BETWEEN 1.1 AND 10)"
    )
    op.execute(
        "ALTER TABLE abasto.empresa ADD COLUMN fechas_especiales jsonb, "
        "ADD CONSTRAINT ck_empresa_fechas_especiales_lista CHECK (jsonb_typeof(fechas_especiales) = 'array' AND jsonb_array_length(fechas_especiales) <= 30)"
    )
    op.execute("ALTER TABLE abasto.resultado_motor ADD COLUMN temporada_alta jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.resultado_motor DROP COLUMN temporada_alta")
    op.execute("ALTER TABLE abasto.empresa DROP CONSTRAINT ck_empresa_fechas_especiales_lista, DROP COLUMN fechas_especiales")
    op.execute(
        "ALTER TABLE abasto.producto "
        "DROP CONSTRAINT ck_producto_factor_alta_declarado_rango, DROP CONSTRAINT ck_producto_meses_alta_validos, "
        "DROP COLUMN factor_alta_declarado, DROP COLUMN meses_alta"
    )
