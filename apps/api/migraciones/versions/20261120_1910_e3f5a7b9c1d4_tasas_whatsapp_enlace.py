"""Datos: claves `tasa_*` de WhatsApp con un toque (enlace wa.me, vínculo por el webhook e invitaciones del equipo; B10)

Revision ID: e3f5a7b9c1d4
Revises: d2e4f6a8b0c3
Create Date: 2026-11-20 19:10

- `tasa_enlaces_whatsapp_por_hora`: enlaces wa.me de un solo uso que pide una persona por hora.
- `tasa_vinculos_whatsapp_por_hora`: intentos de vincular con el código del enlace por número remitente (su SHA-256), no por IP
  (la de Meta es de todos).
- `tasa_invitaciones_whatsapp_por_dia`: correos «Conecta tu WhatsApp» que manda el administrador de una empresa por día.

Siembra `apps/api/migraciones/datos/20261120_tasas_whatsapp_enlace/`. Aplicarla dos veces da lo mismo que una.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import (
    CARPETA_TASAS_WHATSAPP_ENLACE,
    ROL_DUENO,
    VIGENTE_DESDE_TASAS_WHATSAPP_ENLACE,
    registrar_migracion_datos,
    sembrar_configuracion,
)

revision: str = "e3f5a7b9c1d4"
down_revision: str | Sequence[str] | None = "d2e4f6a8b0c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CLAVES = "('tasa_enlaces_whatsapp_por_hora', 'tasa_vinculos_whatsapp_por_hora', 'tasa_invitaciones_whatsapp_por_dia')"


def upgrade() -> None:
    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): con abasto_owner la RLS forzada rechazaría el INSERT
    try:
        insertadas = sembrar_configuracion(op.get_bind(), CARPETA_TASAS_WHATSAPP_ENLACE, VIGENTE_DESDE_TASAS_WHATSAPP_ENLACE)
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
