"""Datos: máximo de días con que el fundador extiende la prueba de una vez.

Revision ID: b8d2f4a61c37
Revises: e3b7d0a92f15
Create Date: 2026-11-17 11:00

Siembra `prueba_extension_max_dias` (90) desde `apps/api/migraciones/datos/20261117_prueba_extension/`, la clave que lee
`POST /api/v1/plataforma/empresas/{id}/prueba/extender` en vez del tope fijo del código (00 §0, regla 3), y deja la fila
`mantencion.migracion_datos` en `auditoria`. Aplicarla dos veces da lo mismo que una.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import (
    CARPETA_PRUEBA_EXTENSION,
    ROL_DUENO,
    VIGENTE_DESDE_PRUEBA,
    registrar_migracion_datos,
    sembrar_configuracion,
)

revision: str = "b8d2f4a61c37"
down_revision: str | Sequence[str] | None = "e3b7d0a92f15"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): con abasto_owner la RLS forzada rechazaría el INSERT
    try:
        insertadas = sembrar_configuracion(op.get_bind(), CARPETA_PRUEBA_EXTENSION, VIGENTE_DESDE_PRUEBA)
        registrar_migracion_datos(op.get_bind(), revision, "configuracion_plataforma", insertadas)
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.configuracion_plataforma DISABLE TRIGGER configuracion_plataforma_prohibir_cambio")
    op.execute("RESET ROLE")
    try:
        op.execute(
            "DELETE FROM abasto.configuracion_plataforma "
            f"WHERE clave = 'prueba_extension_max_dias' AND vigente_desde = '{VIGENTE_DESDE_PRUEBA}'"
        )
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.configuracion_plataforma ENABLE TRIGGER configuracion_plataforma_prohibir_cambio")
