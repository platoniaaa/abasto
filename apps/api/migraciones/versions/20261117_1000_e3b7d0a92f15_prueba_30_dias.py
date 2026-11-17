# ruff: noqa: E501 -- cada sentencia SQL va completa
"""prueba de 30 días y dos planes de pago

Revision ID: e3b7d0a92f15
Revises: c5a8e2f71d43
Create Date: 2026-11-17 10:00:00

Decisión del fundador del 17-11-2026 (00 §7.2, 01 RF-PLAT-060): el plan Gratis deja de ofrecerse. Toda empresa nueva parte en
una prueba con todo completo y fecha de término; al vencer queda en solo lectura hasta elegir uno de dos planes de pago:
"1 sucursal" (`una_sucursal`) o "Multisucursal" (`pago`, el Pago de siempre con bodega central). El precio es "a conversar".

- `plan`: dos códigos nuevos (`prueba`, `una_sucursal`) y una versión nueva de `pago` llamada "Multisucursal". `gratis` sigue en
  el CHECK para el historial de `plan_asignado`, pero nadie lo asigna.
- `plan_asignado.vence_en`: el término de la prueba (solo la tiene el plan `prueba`). Extender la prueba cierra la fila y abre otra
  con el nuevo término, así queda la historia.
- `solicitud_plan_pago.plan_codigo`: cuál de los dos planes eligió la empresa.
- `resumen_empresa.prueba_vence_en`: lo que el panel del fundador muestra de la prueba, sin leer `plan_asignado` desde la lista.
- `configuracion_plataforma.prueba_dias`: los días de la prueba (30), configurable sin tocar el código.
- Las empresas que ya estaban en Gratis siguen en Gratis (sin vencimiento); las nuevas parten en la prueba.

TODO(definitiva): llevar los planes nuevos a `datos/…/planes.json` en una semilla versionada y a 07 §3.2.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO

revision: str = "e3b7d0a92f15"
down_revision: str | Sequence[str] | None = "c5a8e2f71d43"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNAS = (
    "limite_usuarios, limite_productos, ia_tope_mensual_usd, abastin_permanente, onboarding_conversacional, conectores, "
    "canales_mensajeria, cobro_en_linea, precio_mensual_clp"
)
# La prueba va con todo: también enciende el onboarding conversacional, que Pago no trae.
_SELECCION = ", ".join(
    f"(p.{c} OR v.codigo = 'prueba')" if c == "onboarding_conversacional" else f"p.{c}"
    for c in (x.strip() for x in _COLUMNAS.split(","))
)
_MOTIVO = "Prueba de 30 días y dos planes de pago (decisión del fundador, 17-11-2026)"


def upgrade() -> None:
    # Ampliar una enumeración: NOT VALID y luego VALIDATE, para no bloquear la tabla mientras se revisan las filas.
    op.execute("ALTER TABLE abasto.plan DROP CONSTRAINT ck_plan_codigo_valido")
    op.execute(
        "ALTER TABLE abasto.plan ADD CONSTRAINT ck_plan_codigo_valido CHECK (codigo IN ('gratis', 'prueba', 'una_sucursal', 'pago')) NOT VALID"
    )
    op.execute("ALTER TABLE abasto.plan VALIDATE CONSTRAINT ck_plan_codigo_valido")
    op.execute("ALTER TABLE abasto.plan_asignado ADD COLUMN vence_en timestamptz")
    op.execute("ALTER TABLE abasto.plan_asignado ADD CONSTRAINT ck_plan_asignado_vence_posterior CHECK (vence_en > desde)")
    op.execute("ALTER TABLE abasto.solicitud_plan_pago ADD COLUMN plan_codigo text NOT NULL DEFAULT 'pago'")
    op.execute(
        "ALTER TABLE abasto.solicitud_plan_pago ADD CONSTRAINT ck_solicitud_plan_pago_plan_codigo_valido CHECK (plan_codigo IN ('una_sucursal', 'pago'))"
    )
    op.execute("ALTER TABLE abasto.resumen_empresa ADD COLUMN prueba_vence_en timestamptz")

    # Los datos van con `abasto_migraciones` (BYPASSRLS), como la semilla de referencia: con `abasto_owner` la RLS los rechaza.
    # Solo se siembra referencia (`plan` y `configuracion_plataforma`): las empresas que ya estaban en Gratis siguen en Gratis.
    # TODO(definitiva): pasar esas empresas a la prueba con un comando de `abasto-admin`, no con una migración.
    op.execute("RESET ROLE")
    try:
        op.execute(
            f"""
            INSERT INTO abasto.plan (codigo, nombre, limite_sucursales, red_multisucursal, {_COLUMNAS}, vigente_desde, motivo)
            SELECT v.codigo, v.nombre, CASE WHEN v.codigo = 'una_sucursal' THEN 1 ELSE p.limite_sucursales END,
                   v.codigo <> 'una_sucursal', {_SELECCION}, now(), '{_MOTIVO}'
              FROM app.plan_vigente('pago') p
             CROSS JOIN (VALUES ('prueba', 'Prueba 30 días'), ('una_sucursal', '1 sucursal'), ('pago', 'Multisucursal')) AS v (codigo, nombre)
            """
        )
        op.execute(
            f"INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) VALUES ('prueba_dias', '30'::jsonb, now(), '{_MOTIVO}')"
        )
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    # Deja el esquema como antes: borra las filas sembradas aquí (con los disparadores de solo inserción apagados un momento) y
    # vuelve al CHECK de dos planes. Falla si alguna empresa ya tiene uno de los planes nuevos asignado, y así debe ser.
    op.execute("ALTER TABLE abasto.resumen_empresa DROP COLUMN prueba_vence_en")
    op.execute("ALTER TABLE abasto.solicitud_plan_pago DROP COLUMN plan_codigo")
    op.execute("ALTER TABLE abasto.plan_asignado DROP COLUMN vence_en")
    op.execute("ALTER TABLE abasto.plan DISABLE TRIGGER plan_prohibir_cambio")
    op.execute("ALTER TABLE abasto.configuracion_plataforma DISABLE TRIGGER configuracion_plataforma_prohibir_cambio")
    op.execute("RESET ROLE")
    try:
        op.execute(f"DELETE FROM abasto.plan WHERE motivo = '{_MOTIVO}'")
        op.execute(f"DELETE FROM abasto.configuracion_plataforma WHERE motivo = '{_MOTIVO}'")
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.configuracion_plataforma ENABLE TRIGGER configuracion_plataforma_prohibir_cambio")
    op.execute("ALTER TABLE abasto.plan ENABLE TRIGGER plan_prohibir_cambio")
    op.execute("ALTER TABLE abasto.plan DROP CONSTRAINT ck_plan_codigo_valido")
    op.execute("ALTER TABLE abasto.plan ADD CONSTRAINT ck_plan_codigo_valido CHECK (codigo IN ('gratis', 'pago'))")
