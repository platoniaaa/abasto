# ruff: noqa: E501 -- cada sentencia SQL va completa
"""ficha del proveedor: contacto, días de despacho y forma de envío (confianza, T3)

Revision ID: e4a6c8e0f2b3
Revises: d3f5b7c9e1a2
Create Date: 2026-11-25 12:00:00

- `proveedor` agrega `contacto_nombre` (≤ 120), `contacto_telefono` (≤ 30), `dias_despacho` (días ISO 1 a 7) y `forma_envio`
  (`despacho` o `retiro`). Todas nulas: main no las lee y sigue igual.
- `costo_flete_clp` no cambia: se reusa como «Costo de pedir» (flete o lo que cuesta ir a buscarlo, por pedido). Main ya lo
  usa así en el Paso 13; solo se documenta con un comentario.
- Sin cambios de RLS: son columnas de una tabla que ya la tiene. Las acciones de auditoría nuevas no tocan la base
  (`ck_auditoria_accion_valida` es una expresión regular).
- Bajada: borra las cuatro columnas; el contacto y los días de despacho que se hayan ingresado se pierden.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "e4a6c8e0f2b3"
down_revision: str | Sequence[str] | None = "d3f5b7c9e1a2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COMENTARIO = "Costo de pedir: flete o costo de ir a buscar, por pedido. Lo ingresa la persona."


def upgrade() -> None:
    op.execute(
        "ALTER TABLE abasto.proveedor "
        "ADD COLUMN contacto_nombre text, ADD COLUMN contacto_telefono text, ADD COLUMN dias_despacho smallint[], "
        "ADD COLUMN forma_envio text"
    )
    op.execute(
        "ALTER TABLE abasto.proveedor "
        "ADD CONSTRAINT ck_proveedor_contacto_nombre_largo CHECK (char_length(contacto_nombre) <= 120), "
        "ADD CONSTRAINT ck_proveedor_contacto_telefono_largo CHECK (char_length(contacto_telefono) <= 30), "
        "ADD CONSTRAINT ck_proveedor_dias_despacho_validos CHECK (dias_despacho <@ '{1,2,3,4,5,6,7}'::smallint[]), "
        "ADD CONSTRAINT ck_proveedor_forma_envio_valida CHECK (forma_envio IN ('despacho', 'retiro'))"
    )
    op.execute(f"COMMENT ON COLUMN abasto.proveedor.costo_flete_clp IS '{_COMENTARIO}'")


def downgrade() -> None:
    op.execute("COMMENT ON COLUMN abasto.proveedor.costo_flete_clp IS NULL")
    op.execute(
        "ALTER TABLE abasto.proveedor "
        "DROP CONSTRAINT ck_proveedor_forma_envio_valida, DROP CONSTRAINT ck_proveedor_dias_despacho_validos, "
        "DROP CONSTRAINT ck_proveedor_contacto_telefono_largo, DROP CONSTRAINT ck_proveedor_contacto_nombre_largo, "
        "DROP COLUMN forma_envio, DROP COLUMN dias_despacho, DROP COLUMN contacto_telefono, DROP COLUMN contacto_nombre"
    )
