"""Datos: frecuencia de refresco de la campana de avisos.

Revision ID: f6a2c9e50d18
Revises: d4b8f1a63c75
Create Date: 2026-11-05 10:10

Revisión de datos de la Tarea 4 del bloque B1 (07 RF-BD-028.CA3 y RF-BD-029.CA3; D26 del plan): siembra `avisos_refresco_segundos`
(60 segundos, 01 RF-PLAT-110.CA1) desde `apps/api/migraciones/datos/20261102_b1_avisos/`, por lotes de `purga_lote_filas`, y deja
en `auditoria` la fila `mantencion.migracion_datos` que prueba que corrió, aunque haya insertado 0 filas. Aplicarla dos veces da
lo mismo que una.

La siembra escribe con `abasto_migraciones` (BYPASSRLS): con `SET ROLE abasto_owner` la RLS forzada de la tabla, que solo permite
leer, rechazaría el INSERT. La revisión termina volviendo a `abasto_owner`.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import (
    CARPETA_B1_AVISOS,
    ROL_DUENO,
    VIGENTE_DESDE_B1,
    registrar_migracion_datos,
    sembrar_configuracion,
)

revision: str = "f6a2c9e50d18"
down_revision: str | Sequence[str] | None = "d4b8f1a63c75"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): con abasto_owner la RLS forzada rechazaría el INSERT
    try:
        insertadas = sembrar_configuracion(op.get_bind(), CARPETA_B1_AVISOS, VIGENTE_DESDE_B1)
        registrar_migracion_datos(op.get_bind(), revision, "configuracion_plataforma", insertadas)
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    # La fila de auditoría de la subida se queda: es de solo inserción y se va con la tabla al bajar la revisión anterior.
    op.execute("ALTER TABLE abasto.configuracion_plataforma DISABLE TRIGGER configuracion_plataforma_prohibir_cambio")
    op.execute("RESET ROLE")
    try:
        op.execute(
            "DELETE FROM abasto.configuracion_plataforma "
            f"WHERE clave = 'avisos_refresco_segundos' AND vigente_desde = '{VIGENTE_DESDE_B1}'"
        )
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.configuracion_plataforma ENABLE TRIGGER configuracion_plataforma_prohibir_cambio")
