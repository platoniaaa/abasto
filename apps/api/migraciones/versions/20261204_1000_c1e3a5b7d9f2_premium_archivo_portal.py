"""Premium deja el archivo listo para cargar en el portal B2B del proveedor (decisión del fundador, 02-12-2026)

Revision ID: c1e3a5b7d9f2
Revises: b8d0f2a4c6e9
Create Date: 2026-12-04 10:00:00

Premium entrega el archivo listo para cargar en el portal del proveedor; Corporativo además lo carga en el portal (con revisión
humana antes del «enviar» final), portal por portal en la puesta en marcha. Hoy el canal `portal` de 04 RF-COM-011 solo deja el
Excel y el CSV listos y espera el «Ya lo cargué»: eso pasa a ser de Premium. Ningún portal se automatiza todavía.

Solo datos: Premium (`pago`) recibe una copia de su versión vigente en la base que se migra (con el tope de IA o los límites que
haya fijado el fundador) con `portal_b2b` encendido. La tabla es de solo inserción: no se toca ninguna fila existente.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO, registrar_migracion_datos
from sqlalchemy import text

revision: str = "c1e3a5b7d9f2"
down_revision: str | Sequence[str] | None = "b8d0f2a4c6e9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_MOTIVO = "Premium deja el archivo listo para el portal B2B del proveedor (fundador, 02-12-2026)"
_COLUMNAS_COPIADAS = (
    "codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, ia_tope_mensual_usd, red_multisucursal, "
    "abastin_permanente, conectores, canales_mensajeria, cobro_en_linea, onboarding_conversacional, precio_mensual_clp, "
    "limite_proveedores, limite_cargas_mes, limite_mensajes_abastin_mes, historial_meses, envio_pedidos_proveedor, "
    "avisos_externos"
)
_COPIA_CON_PORTAL = f"""
    INSERT INTO abasto.plan ({_COLUMNAS_COPIADAS}, portal_b2b, vigente_desde, motivo)
    SELECT {_COLUMNAS_COPIADAS}, true, now(), :motivo
    FROM (
      SELECT p.* FROM abasto.plan p
      WHERE p.codigo = 'pago' AND p.vigente_desde <= now() ORDER BY p.vigente_desde DESC LIMIT 1
    ) vigente
    WHERE NOT vigente.portal_b2b
"""
"""La versión vigente de Premium (la misma consulta de `app.plan_vigente`) copiada con `portal_b2b` encendido."""


def upgrade() -> None:
    # Los datos van con `abasto_migraciones` (BYPASSRLS), como las demás siembras de `plan`.
    op.execute("RESET ROLE")
    try:
        insertadas = op.get_bind().execute(text(_COPIA_CON_PORTAL), {"motivo": _MOTIVO}).rowcount
        registrar_migracion_datos(op.get_bind(), revision, "plan", insertadas)
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    # Falla si alguna empresa ya tiene asignada la fila nueva (llave foránea de `plan_asignado`), y así debe ser.
    op.execute("ALTER TABLE abasto.plan DISABLE TRIGGER plan_prohibir_cambio")
    op.execute("RESET ROLE")
    try:
        op.execute(text("DELETE FROM abasto.plan WHERE motivo = :motivo").bindparams(motivo=_MOTIVO))
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.plan ENABLE TRIGGER plan_prohibir_cambio")
