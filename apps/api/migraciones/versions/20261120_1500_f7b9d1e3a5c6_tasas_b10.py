"""Datos: claves `tasa_*` del enlace público del proveedor y de los códigos de verificación de canal (B10).

Revision ID: f7b9d1e3a5c6
Revises: e6a8c0d2f4b5
Create Date: 2026-11-20 15:00

Los topes de `rutas/proveedor_publico.py` (60 por IP y 20 por enlace, por minuto) pasan a `tasa_enlace_proveedor_por_minuto` y
`tasa_enlace_proveedor_token_por_minuto` de `configuracion_plataforma` (06 RF-SEG-017.CA4: el fundador los cambia sin código), con
los mismos valores. `tasa_codigos_canal_por_hora` limita los códigos de verificación de WhatsApp o Teams que pide una persona.
Siembra `apps/api/migraciones/datos/20261120_tasas_b10/`. Aplicarla dos veces da lo mismo que una.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import (
    CARPETA_TASAS_B10,
    ROL_DUENO,
    VIGENTE_DESDE_TASAS_B10,
    registrar_migracion_datos,
    sembrar_configuracion,
)

revision: str = "f7b9d1e3a5c6"
down_revision: str | Sequence[str] | None = "e6a8c0d2f4b5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CLAVES = "('tasa_enlace_proveedor_por_minuto', 'tasa_enlace_proveedor_token_por_minuto', 'tasa_codigos_canal_por_hora')"


def upgrade() -> None:
    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): con abasto_owner la RLS forzada rechazaría el INSERT
    try:
        insertadas = sembrar_configuracion(op.get_bind(), CARPETA_TASAS_B10, VIGENTE_DESDE_TASAS_B10)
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
