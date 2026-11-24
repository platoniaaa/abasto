"""Datos: versión 2 de los términos y la política de privacidad (contacto, proveedores y piloto gratuito)

Revision ID: c8e0a2b4d6f9
Revises: b7d9f1a3c5e8
Create Date: 2026-11-24 09:10

01 RF-PLAT-007.CA3: quien aceptó la versión 1 acepta la 2 en su siguiente ingreso. La fila de la versión 1 se conserva (la tabla
es de solo inserción) y el texto de cada versión queda en `apps/web/src/legal/versiones/` con su huella.

Siembra `apps/api/migraciones/datos/20261124_terminos_v2/`. Aplicarla dos veces da lo mismo que una.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import (
    CARPETA_TERMINOS_V2,
    ROL_DUENO,
    VIGENTE_DESDE_TERMINOS_V2,
    registrar_migracion_datos,
    sembrar_configuracion,
)

revision: str = "c8e0a2b4d6f9"
down_revision: str | Sequence[str] | None = "b7d9f1a3c5e8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): con abasto_owner la RLS forzada rechazaría el INSERT
    try:
        insertadas = sembrar_configuracion(op.get_bind(), CARPETA_TERMINOS_V2, VIGENTE_DESDE_TERMINOS_V2)
        registrar_migracion_datos(op.get_bind(), revision, "configuracion_plataforma", insertadas)
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.configuracion_plataforma DISABLE TRIGGER configuracion_plataforma_prohibir_cambio")
    op.execute("RESET ROLE")
    try:
        op.execute(
            "DELETE FROM abasto.configuracion_plataforma "
            f"WHERE clave = 'terminos_version_vigente' AND vigente_desde = '{VIGENTE_DESDE_TERMINOS_V2}'"  # noqa: S608 -- texto fijo
        )
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.configuracion_plataforma ENABLE TRIGGER configuracion_plataforma_prohibir_cambio")
