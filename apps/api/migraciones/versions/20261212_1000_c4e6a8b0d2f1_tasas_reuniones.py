"""Datos: claves `tasa_*` propias de la reunión de puesta en marcha y de la consulta pública de invitaciones

Revision ID: c4e6a8b0d2f1
Revises: a7c3e9f1b5d2
Create Date: 2026-12-12 10:00

- `tasa_reuniones_por_dia`: agendar, reprogramar o cancelar la reunión, por empresa y día (6). Antes contaba en
  `tasa_invitaciones_por_dia` (20), que es del equipo (tercera vuelta de seguridad, #17).
- `tasa_consulta_invitacion_por_minuto`: consultas de la página pública de una invitación por IP y minuto (20). Antes compartía
  `tasa_enlace_proveedor_por_minuto` (60), que es del enlace del proveedor (tercera vuelta, N12).

Siembra `apps/api/migraciones/datos/20261212_tasas_reuniones/`. Aplicarla dos veces da lo mismo que una.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import (
    CARPETA_TASAS_REUNIONES,
    ROL_DUENO,
    VIGENTE_DESDE_TASAS_REUNIONES,
    registrar_migracion_datos,
    sembrar_configuracion,
)

revision: str = "c4e6a8b0d2f1"
down_revision: str | Sequence[str] | None = "a7c3e9f1b5d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CLAVES = "('tasa_reuniones_por_dia', 'tasa_consulta_invitacion_por_minuto')"


def upgrade() -> None:
    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): con abasto_owner la RLS forzada rechazaría el INSERT
    try:
        insertadas = sembrar_configuracion(op.get_bind(), CARPETA_TASAS_REUNIONES, VIGENTE_DESDE_TASAS_REUNIONES)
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
