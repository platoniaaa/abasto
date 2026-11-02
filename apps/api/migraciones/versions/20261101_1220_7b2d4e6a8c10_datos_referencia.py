"""Datos de referencia: planes, configuración de plataforma, transiciones y feriados.

Revision ID: 7b2d4e6a8c10
Revises: 3f8a1c5d9e27
Create Date: 2026-11-01 12:20

Revisión de datos (07 RF-BD-029.CA1, CA3 y CA4): inserta por clave natural, con `ON CONFLICT DO NOTHING`, lo que está en
`apps/api/migraciones/datos/20261101_referencia/`. Aplicarla dos veces da lo mismo que una. Solo siembra datos de referencia;
los datos de prueba nunca van en una migración. Los feriados de 2027 que aún no se promulgan siguen la ley vigente (ver
`docs/operacion/feriados.md`).

La siembra escribe con `abasto_migraciones` (BYPASSRLS): con `SET ROLE abasto_owner` la RLS forzada de estas tablas, que solo
permite leer, rechazaría el INSERT. `RESET ROLE` vale para la sesión, así que la revisión termina volviendo a `abasto_owner`:
Alembic escribe `abasto.alembic_version` con ese rol.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO, sembrar_referencia

revision: str = "7b2d4e6a8c10"
down_revision: str | Sequence[str] | None = "3f8a1c5d9e27"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("RESET ROLE")
    try:
        sembrar_referencia(op.get_bind())
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    # TRUNCATE no pasa por la RLS y el dueño lo puede hacer: deja las tablas vacías, como antes de sembrarlas.
    op.execute("TRUNCATE abasto.feriado, abasto.configuracion_plataforma, abasto.plan, abasto.transicion_permitida")
