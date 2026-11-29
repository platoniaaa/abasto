"""quitar el ejemplo de la empresa: `abasto_api` puede borrar lo que arma el ejemplo (paquete «Ejemplo y datos»)

Revision ID: b8d0f2a4c6e9
Revises: a4c6e8f0b2d7
Create Date: 2026-11-29 10:00:00

Solo agrega privilegios. `POST /api/v1/cargas/ejemplo/quitar` borra, con la RLS de la empresa de la sesión, las fotos de stock,
las corridas del motor (resultados, traslados sugeridos y ajustes manuales) y las órdenes y traslados que no salieron de los
productos y proveedores con código `EJEMPLO-`. Las ventas, los comprometidos y las líneas de orden y de traslado ya tenían
`DELETE`. Productos, proveedores y sus asociaciones siguen con borrado lógico (`eliminado_en`): no se les da `DELETE`.
Cada tabla ya tiene su política de empresa y la restrictiva `<tabla>_soporte_borra`.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b8d0f2a4c6e9"
down_revision: str | Sequence[str] | None = "a4c6e8f0b2d7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = (
    "ajuste_manual",
    "aviso_canal",
    "corrida_motor",
    "foto_stock",
    "orden_compra",
    "resultado_motor",
    "resultado_traslado",
    "traslado",
)


def upgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"GRANT DELETE ON abasto.{tabla} TO abasto_api")


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"REVOKE DELETE ON abasto.{tabla} FROM abasto_api")
