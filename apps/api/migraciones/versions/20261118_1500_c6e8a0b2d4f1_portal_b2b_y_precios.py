"""función portal_b2b del plan y precios aprobados por el fundador (18-11-2026)

Revision ID: c6e8a0b2d4f1
Revises: a3c8e5f1b207
Create Date: 2026-11-18 15:00:00

- `plan.portal_b2b`: el canal de pedido por portal B2B es una función del plan, no del código. Nace en `false` y Corporativo
  recibe una versión nueva con la función encendida.
- `precios_planes`: los valores que aprobó el fundador el 18-11-2026 («dale, parte con esos valores»): Premium 4 UF/mes + IVA,
  puesta en marcha 5 UF (0 con contrato anual), sucursal adicional sin definir (vacío no se muestra); Corporativo a conversar.
  Son valores iniciales: el fundador los edita en /plataforma/precios.
Siembra `datos/20261118_portal_b2b_y_precios/`.
"""

import json
from collections.abc import Sequence

from alembic import op
from migraciones.utiles import (
    CARPETA_PORTAL_B2B_Y_PRECIOS,
    ROL_DUENO,
    VIGENTE_DESDE_PORTAL_B2B,
    insertar_si_no_existe,
    registrar_migracion_datos,
    sembrar_configuracion,
)

revision: str = "c6e8a0b2d4f1"
down_revision: str | Sequence[str] | None = "a3c8e5f1b207"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_MOTIVO = "Corporativo con la función portal_b2b (decisión del fundador, 18-11-2026)"


def upgrade() -> None:
    op.execute("ALTER TABLE abasto.plan ADD COLUMN portal_b2b boolean NOT NULL DEFAULT false")
    op.execute("RESET ROLE")
    try:
        planes = json.loads((CARPETA_PORTAL_B2B_Y_PRECIOS / "planes.json").read_text(encoding="utf-8"))
        insertadas = insertar_si_no_existe(op.get_bind(), "plan", planes)
        insertadas += sembrar_configuracion(op.get_bind(), CARPETA_PORTAL_B2B_Y_PRECIOS, VIGENTE_DESDE_PORTAL_B2B)
        registrar_migracion_datos(op.get_bind(), revision, "plan", insertadas)
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.plan DISABLE TRIGGER plan_prohibir_cambio")
    op.execute("ALTER TABLE abasto.configuracion_plataforma DISABLE TRIGGER configuracion_plataforma_prohibir_cambio")
    op.execute("RESET ROLE")
    try:
        op.execute(f"DELETE FROM abasto.plan WHERE motivo = '{_MOTIVO}'")
        op.execute(f"DELETE FROM abasto.configuracion_plataforma WHERE vigente_desde = '{VIGENTE_DESDE_PORTAL_B2B}'")
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.configuracion_plataforma ENABLE TRIGGER configuracion_plataforma_prohibir_cambio")
    op.execute("ALTER TABLE abasto.plan ENABLE TRIGGER plan_prohibir_cambio")
    op.execute("ALTER TABLE abasto.plan DROP COLUMN portal_b2b")
