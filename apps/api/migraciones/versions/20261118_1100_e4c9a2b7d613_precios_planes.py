"""Datos: precios visibles de los planes, datos de transferencia y plazo de confirmación.

Revision ID: e4c9a2b7d613
Revises: d1a7c3e95b42
Create Date: 2026-11-18 11:00

Decisión del fundador del 18-11-2026 (01 §6.4, 00 §7.2): los precios se muestran en UF + IVA en la portada, en /plan y al
vencer la prueba, y el fundador los edita en el panel (una fila nueva de `configuracion_plataforma`, no código). Siembra
`precios_planes`, `transferencia_datos` (nulo hasta que el fundador lo cargue) y `transferencia_plazo_confirmacion_dias` desde
`apps/api/migraciones/datos/20261118_precios_planes/`. Aplicarla dos veces da lo mismo que una.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import (
    CARPETA_PRECIOS_PLANES,
    ROL_DUENO,
    VIGENTE_DESDE_PRECIOS,
    registrar_migracion_datos,
    sembrar_configuracion,
)

revision: str = "e4c9a2b7d613"
down_revision: str | Sequence[str] | None = "d1a7c3e95b42"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CLAVES = "('precios_planes', 'transferencia_datos', 'transferencia_plazo_confirmacion_dias')"


def upgrade() -> None:
    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): con abasto_owner la RLS forzada rechazaría el INSERT
    try:
        insertadas = sembrar_configuracion(op.get_bind(), CARPETA_PRECIOS_PLANES, VIGENTE_DESDE_PRECIOS)
        registrar_migracion_datos(op.get_bind(), revision, "configuracion_plataforma", insertadas)
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.configuracion_plataforma DISABLE TRIGGER configuracion_plataforma_prohibir_cambio")
    op.execute("RESET ROLE")
    try:
        op.execute(f"DELETE FROM abasto.configuracion_plataforma WHERE clave IN {_CLAVES}")  # noqa: S608 -- texto fijo
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.configuracion_plataforma ENABLE TRIGGER configuracion_plataforma_prohibir_cambio")
