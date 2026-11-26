# ruff: noqa: E501 -- cada sentencia SQL va completa
"""historia mínima por producto y topes de seguridad (confianza, T1)

Revision ID: b5c7e9a1d3f4
Revises: a1c4e7b0d3f6
Create Date: 2026-11-25 10:00:00

- `resultado_motor` guarda la banda de historia del producto × sucursal (`sin_datos`, `rojo`, `amarillo`, `verde`), los meses
  y días corridos de historia (`historia_dias_corridos`), los motivos del semáforo y el tope de seguridad que se aplicó (`mes_mayor` o `cobertura`) con su
  cantidad. Todas nulas: las corridas viejas (y las de main) las dejan vacías y la pantalla no muestra etiqueta.
- `orden_compra_linea.provisional_entendida`: la persona marcó «Entiendo que es provisional» para una sugerencia referencial.
  La regla («una sugerencia referencial no entra a la orden sin la marca») se cumple en la aplicación, no en la base, para
  que el código de main siga funcionando contra este esquema.
- Sin cambios de RLS: son columnas de tablas que ya la tienen.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b5c7e9a1d3f4"
down_revision: str | Sequence[str] | None = "a1c4e7b0d3f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE abasto.resultado_motor "
        "ADD COLUMN banda_historia text, ADD COLUMN historia_meses smallint, ADD COLUMN historia_dias_corridos integer, "
        "ADD COLUMN semaforo_motivos text[], ADD COLUMN tope_aplicado text, ADD COLUMN tope_unidades abasto.cantidad"
    )
    op.execute(
        "ALTER TABLE abasto.resultado_motor ADD CONSTRAINT ck_resultado_motor_banda_historia "
        "CHECK (banda_historia IN ('sin_datos', 'rojo', 'amarillo', 'verde'))"
    )
    op.execute(
        "ALTER TABLE abasto.resultado_motor ADD CONSTRAINT ck_resultado_motor_tope_aplicado "
        "CHECK (tope_aplicado IN ('mes_mayor', 'cobertura'))"
    )
    op.execute("ALTER TABLE abasto.orden_compra_linea ADD COLUMN provisional_entendida boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.orden_compra_linea DROP COLUMN provisional_entendida")
    op.execute(
        "ALTER TABLE abasto.resultado_motor DROP CONSTRAINT ck_resultado_motor_tope_aplicado, "
        "DROP CONSTRAINT ck_resultado_motor_banda_historia, DROP COLUMN tope_unidades, DROP COLUMN tope_aplicado, "
        "DROP COLUMN semaforo_motivos, DROP COLUMN historia_dias_corridos, DROP COLUMN historia_meses, DROP COLUMN banda_historia"
    )
