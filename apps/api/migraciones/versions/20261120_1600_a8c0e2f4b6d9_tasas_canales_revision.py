"""Datos: claves `tasa_*` de la revisión de seguridad de los canales de B10 (vínculo de Teams, códigos de WhatsApp, webhooks).

Revision ID: a8c0e2f4b6d9
Revises: f7b9d1e3a5c6
Create Date: 2026-11-20 16:00

- `tasa_vinculos_teams_por_hora`: intentos de vincular Teams por persona de Teams (`from.aadObjectId`), no por IP (A1).
- `tasa_codigos_whatsapp_empresa_por_dia`, `tasa_codigos_whatsapp_destino_por_dia` y `tasa_codigos_whatsapp_plataforma_por_dia`:
  topes de los códigos de verificación de WhatsApp por empresa, por número de destino (su SHA-256) y de toda la plataforma (A8).
- `tasa_webhooks_remitente_por_minuto`: mensajes con firma o JWT válidos de un mismo remitente (A9); `tasa_webhooks_por_minuto`
  queda solo para el tráfico sin firma válida, por IP.

Siembra `apps/api/migraciones/datos/20261120_tasas_canales_revision/`. Aplicarla dos veces da lo mismo que una.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import (
    CARPETA_TASAS_CANALES_REVISION,
    ROL_DUENO,
    VIGENTE_DESDE_TASAS_CANALES_REVISION,
    registrar_migracion_datos,
    sembrar_configuracion,
)

revision: str = "a8c0e2f4b6d9"
down_revision: str | Sequence[str] | None = "f7b9d1e3a5c6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CLAVES = (
    "('tasa_vinculos_teams_por_hora', 'tasa_codigos_whatsapp_empresa_por_dia', 'tasa_codigos_whatsapp_destino_por_dia', "
    "'tasa_codigos_whatsapp_plataforma_por_dia', 'tasa_webhooks_remitente_por_minuto')"
)


def upgrade() -> None:
    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): con abasto_owner la RLS forzada rechazaría el INSERT
    try:
        insertadas = sembrar_configuracion(op.get_bind(), CARPETA_TASAS_CANALES_REVISION, VIGENTE_DESDE_TASAS_CANALES_REVISION)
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
