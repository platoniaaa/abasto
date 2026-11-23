"""contratación directa: periodicidad, condiciones y confirmación de la transferencia (01 RF-PLAT-073.CA4)

Revision ID: a3e5c7d9b1f2
Revises: f7b3d9e1a2c4
Create Date: 2026-11-18 13:00:00

Decisión del fundador del 18-11-2026: el cliente contrata directo desde /plan. La solicitud guarda si es mensual o anual, el
precio en UF que vio (las condiciones vigentes al contratar) y, en «1 sucursal», hasta cuándo tiene el fundador para confirmar
la transferencia y quién la confirmó.

Cambio del fundador del mismo día: los planes ofrecidos son Gratis (la prueba de 30 días, `prueba`), Premium (`pago`, el
Multisucursal de antes) y Corporativo (`corporativo`, nuevo: Premium más carga de pedidos en portales B2B de proveedores). «1
sucursal» queda en la base sin ofrecerse. Siembra `datos/20261118_premium_corporativo/`: versiones nuevas de los planes y
`precios_planes` con Corporativo «a conversar» (`mensual_uf` nulo).
"""

import json
from collections.abc import Sequence

from alembic import op
from migraciones.utiles import (
    CARPETA_PREMIUM_CORPORATIVO,
    ROL_DUENO,
    VIGENTE_DESDE_PREMIUM,
    insertar_si_no_existe,
    registrar_migracion_datos,
    sembrar_configuracion,
)

revision: str = "a3e5c7d9b1f2"
down_revision: str | Sequence[str] | None = "f7b3d9e1a2c4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_MOTIVO = "Gratis, Premium y Corporativo (decisión del fundador, 18-11-2026)"
_CODIGOS = "('gratis', 'prueba', 'una_sucursal', 'pago', 'corporativo')"
_SOLICITABLES = "('una_sucursal', 'pago', 'corporativo')"


def upgrade() -> None:
    op.execute("ALTER TABLE abasto.plan DROP CONSTRAINT ck_plan_codigo_valido")
    op.execute(f"ALTER TABLE abasto.plan ADD CONSTRAINT ck_plan_codigo_valido CHECK (codigo IN {_CODIGOS}) NOT VALID")
    op.execute("ALTER TABLE abasto.plan VALIDATE CONSTRAINT ck_plan_codigo_valido")
    op.execute("ALTER TABLE abasto.solicitud_plan_pago DROP CONSTRAINT ck_solicitud_plan_pago_plan_codigo_valido")
    op.execute(
        f"ALTER TABLE abasto.solicitud_plan_pago ADD CONSTRAINT ck_solicitud_plan_pago_plan_codigo_valido "
        f"CHECK (plan_codigo IN {_SOLICITABLES})"
    )
    op.execute(
        """
        ALTER TABLE abasto.solicitud_plan_pago
            ADD COLUMN periodicidad text NOT NULL DEFAULT 'mensual',
            ADD COLUMN condiciones jsonb,
            ADD COLUMN transferencia_confirmar_antes_de timestamptz,
            ADD COLUMN transferencia_confirmada_en timestamptz,
            ADD COLUMN transferencia_confirmada_por uuid,
            ADD CONSTRAINT fk_solicitud_plan_pago_transferencia_confirmada_por_usuario
                FOREIGN KEY (transferencia_confirmada_por) REFERENCES abasto.usuario (id),
            ADD CONSTRAINT ck_solicitud_plan_pago_periodicidad_valida CHECK (periodicidad IN ('mensual', 'anual'))
        """
    )
    op.execute("RESET ROLE")
    try:
        planes = json.loads((CARPETA_PREMIUM_CORPORATIVO / "planes.json").read_text(encoding="utf-8"))
        insertadas = insertar_si_no_existe(op.get_bind(), "plan", planes)
        insertadas += sembrar_configuracion(op.get_bind(), CARPETA_PREMIUM_CORPORATIVO, VIGENTE_DESDE_PREMIUM)
        op.execute(
            "INSERT INTO abasto.transicion_permitida (entidad, desde, hacia) VALUES ('solicitud_plan_pago', '_nueva', 'activo') "
            "ON CONFLICT DO NOTHING"
        )
        registrar_migracion_datos(op.get_bind(), revision, "plan", insertadas)
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.plan DISABLE TRIGGER plan_prohibir_cambio")
    op.execute("ALTER TABLE abasto.configuracion_plataforma DISABLE TRIGGER configuracion_plataforma_prohibir_cambio")
    op.execute("RESET ROLE")
    try:
        op.execute(f"DELETE FROM abasto.plan WHERE motivo = '{_MOTIVO}'")
        op.execute(
            "DELETE FROM abasto.transicion_permitida "
            "WHERE entidad = 'solicitud_plan_pago' AND desde = '_nueva' AND hacia = 'activo'"
        )
        op.execute("DELETE FROM abasto.configuracion_plataforma WHERE vigente_desde = '2026-11-18T13:00:00-03:00'")
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.configuracion_plataforma ENABLE TRIGGER configuracion_plataforma_prohibir_cambio")
    op.execute("ALTER TABLE abasto.plan ENABLE TRIGGER plan_prohibir_cambio")
    op.execute("ALTER TABLE abasto.solicitud_plan_pago DROP CONSTRAINT ck_solicitud_plan_pago_plan_codigo_valido")
    op.execute(
        "ALTER TABLE abasto.solicitud_plan_pago ADD CONSTRAINT ck_solicitud_plan_pago_plan_codigo_valido "
        "CHECK (plan_codigo IN ('una_sucursal', 'pago'))"
    )
    op.execute("ALTER TABLE abasto.plan DROP CONSTRAINT ck_plan_codigo_valido")
    op.execute(
        "ALTER TABLE abasto.plan ADD CONSTRAINT ck_plan_codigo_valido "
        "CHECK (codigo IN ('gratis', 'prueba', 'una_sucursal', 'pago'))"
    )
    op.execute(
        """
        ALTER TABLE abasto.solicitud_plan_pago
            DROP CONSTRAINT ck_solicitud_plan_pago_periodicidad_valida,
            DROP COLUMN transferencia_confirmada_por,
            DROP COLUMN transferencia_confirmada_en,
            DROP COLUMN transferencia_confirmar_antes_de,
            DROP COLUMN condiciones,
            DROP COLUMN periodicidad
        """
    )
