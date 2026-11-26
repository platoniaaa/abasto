# ruff: noqa: E501 -- cada sentencia SQL va completa
"""gratis para siempre y límites que no bloquean (confianza, T2)

Revision ID: d3f5b7c9e1a2
Revises: b5c7e9a1d3f4
Create Date: 2026-11-25 11:00:00

Decisión del fundador del 25-11-2026: la prueba de 30 días deja de existir. Toda empresa queda en un plan Gratis que no vence,
con límites suaves (al llegar a uno no se borra nada y lo esencial sigue funcionando). Premium agrega que Abastín envíe los
pedidos al proveedor y los avisos por correo y WhatsApp.

- `plan`: cuatro límites nuevos (`limite_proveedores`, `limite_cargas_mes`, `limite_mensajes_abastin_mes`, `historial_meses`;
  NULL = sin límite) y dos funciones nuevas (`envio_pedidos_proveedor`, `avisos_externos`; `false` por defecto). La tabla es de
  solo inserción: ADD COLUMN con un valor constante no reescribe filas ni dispara `plan_prohibir_cambio`.
- `app.limites_validos`: admite las cuatro claves nuevas en `plan_asignado.limites_propios` (mismas reglas: número, >= 0, entero).
- Una versión nueva de Gratis, sembrada desde `datos/20261125_gratis_para_siempre/` con `vigente_desde` fijo (o `now()` si
  el fundador ya guardó una versión de Gratis igual o más nueva, que si no la taparía). Premium (`pago`)
  y Corporativo reciben una copia de su versión vigente en la base que se migra (con el tope de IA o los límites que haya fijado
  el fundador, como la revisión de conectores) con las dos funciones nuevas encendidas y los límites nuevos en NULL. Esta copia
  va en la misma revisión que las columnas: entre una y otra, Premium quedaría sin avisos externos. La prueba (`prueba`)
  recibe la misma copia: hasta que el fundador corra el comando, sus empresas siguen con todo lo que tenían.
- `resumen_empresa.limite_alcanzado_mes`: el mes (`AAAA-MM`) en que la empresa tocó algún límite suave; el resumen diario del
  fundador cuenta esas empresas en vez de las pruebas por vencer. Nula = no ha tocado ninguno.
- No mueve empresas: el paso de la prueba a Gratis es el comando `abasto-admin pasar-prueba-a-gratis`. `prueba` sigue en el
  CHECK de códigos (main aún da de alta en ella).
"""

import json
from collections.abc import Sequence

from alembic import op
from migraciones.utiles import (
    CARPETA_GRATIS_PARA_SIEMPRE,
    ROL_DUENO,
    VIGENTE_DESDE_GRATIS_PARA_SIEMPRE,
    insertar_si_no_existe,
    registrar_migracion_datos,
    sembrar_configuracion,
)
from sqlalchemy import text

revision: str = "d3f5b7c9e1a2"
down_revision: str | Sequence[str] | None = "b5c7e9a1d3f4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_MOTIVO_GRATIS = "Gratis para siempre: límites suaves; Premium agrega envío al proveedor"
_MOTIVO_COPIA = (
    "Gratis para siempre: Premium, Corporativo y la prueba con envío al proveedor y avisos externos (fundador, 25-11-2026)"
)
_LIMITES_NUEVOS = ("limite_proveedores", "limite_cargas_mes", "limite_mensajes_abastin_mes", "historial_meses")
_COLUMNAS_COPIADAS = (
    "codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, ia_tope_mensual_usd, red_multisucursal, "
    "abastin_permanente, conectores, canales_mensajeria, cobro_en_linea, onboarding_conversacional, portal_b2b, precio_mensual_clp"
)
_COPIA_CON_FUNCIONES = f"""
    INSERT INTO abasto.plan ({_COLUMNAS_COPIADAS}, envio_pedidos_proveedor, avisos_externos, vigente_desde, motivo)
    SELECT {_COLUMNAS_COPIADAS}, true, true, now(), :motivo
    FROM (
      SELECT p.* FROM abasto.plan p
      WHERE p.codigo = :codigo AND p.vigente_desde <= now() ORDER BY p.vigente_desde DESC LIMIT 1
    ) vigente
    WHERE NOT (vigente.envio_pedidos_proveedor AND vigente.avisos_externos)
"""
"""La versión vigente del plan (la misma consulta de `app.plan_vigente`) copiada con las dos funciones nuevas encendidas."""

_DESDE_SIN_TAPAR = """
    SELECT CASE WHEN EXISTS (
      SELECT 1 FROM abasto.plan p
      WHERE p.codigo = :codigo AND p.motivo IS DISTINCT FROM :motivo
        AND p.vigente_desde >= CAST(:vigente_desde AS timestamptz) AND p.vigente_desde <= now()
    ) THEN now() ELSE CAST(:vigente_desde AS timestamptz) END
"""
"""Cuándo rige la versión sembrada: la fecha fija, o `now()` si ya hay una versión de ese plan igual o más nueva."""

_LIMITES_VALIDOS = """
    CREATE OR REPLACE FUNCTION app.limites_validos(p jsonb) RETURNS boolean
      LANGUAGE sql IMMUTABLE SET search_path = '' AS $cuerpo$
      SELECT jsonb_typeof(p) = 'object' AND NOT EXISTS (
        SELECT 1 FROM jsonb_each(p) AS e(clave, valor)
        WHERE e.clave NOT IN ({claves})
           OR jsonb_typeof(e.valor) <> 'number'
           OR (e.valor)::numeric < 0
           OR (e.clave <> 'ia_tope_mensual_usd' AND (e.valor)::numeric <> trunc((e.valor)::numeric)))
    $cuerpo$
"""
_CLAVES_VIEJAS = ("limite_sucursales", "limite_usuarios", "limite_productos", "ia_tope_mensual_usd")
_SIN_LIMITES_PROPIOS_NUEVOS = f"""
    DO $bloque$ BEGIN
      IF EXISTS (
        SELECT 1 FROM abasto.plan_asignado pa, jsonb_object_keys(pa.limites_propios) AS k(clave)
        WHERE k.clave IN ({", ".join(f"'{c}'" for c in _LIMITES_NUEVOS)})
      ) THEN
        RAISE EXCEPTION 'Hay empresas con límites propios del plan Gratis para siempre: reasígnalas a mano antes de bajar';
      END IF;
    END $bloque$
"""


def _limites_validos(claves: Sequence[str]) -> str:
    return _LIMITES_VALIDOS.format(claves=", ".join(f"'{c}'" for c in claves))


def upgrade() -> None:
    for columna in _LIMITES_NUEVOS:
        op.execute(f"ALTER TABLE abasto.plan ADD COLUMN {columna} integer")
        op.execute(
            f"ALTER TABLE abasto.plan ADD CONSTRAINT ck_plan_{columna}_no_negativo CHECK ({columna} IS NULL OR {columna} >= 0)"
        )
    op.execute("ALTER TABLE abasto.plan ADD COLUMN envio_pedidos_proveedor boolean NOT NULL DEFAULT false")
    op.execute("ALTER TABLE abasto.plan ADD COLUMN avisos_externos boolean NOT NULL DEFAULT false")
    op.execute(_limites_validos((*_CLAVES_VIEJAS, *_LIMITES_NUEVOS)))
    # El resumen del fundador cuenta las empresas que tocaron un límite en el mes (en vez de las pruebas por vencer).
    op.execute("ALTER TABLE abasto.resumen_empresa ADD COLUMN limite_alcanzado_mes text")
    op.execute(
        "ALTER TABLE abasto.resumen_empresa ADD CONSTRAINT ck_resumen_empresa_limite_alcanzado_mes_formato "
        "CHECK (limite_alcanzado_mes ~ '^[0-9]{4}-[0-9]{2}$')"
    )

    # Los datos van con `abasto_migraciones` (BYPASSRLS), como las demás siembras de `plan`.
    op.execute("RESET ROLE")
    try:
        planes = json.loads((CARPETA_GRATIS_PARA_SIEMPRE / "planes.json").read_text(encoding="utf-8"))
        # Si el fundador guardó una versión de Gratis después de la fecha fija (p. ej. otro tope de IA), esa taparía a la
        # sembrada (`app.plan_vigente` toma la más nueva): entonces la sembrada rige desde ahora.
        for plan in planes:
            parametros = {"codigo": plan["codigo"], "vigente_desde": plan["vigente_desde"], "motivo": _MOTIVO_GRATIS}
            plan["vigente_desde"] = op.get_bind().execute(text(_DESDE_SIN_TAPAR), parametros).scalar_one()
        insertadas = insertar_si_no_existe(op.get_bind(), "plan", planes)
        for codigo in ("pago", "corporativo", "prueba"):
            insertadas += op.get_bind().execute(text(_COPIA_CON_FUNCIONES), {"codigo": codigo, "motivo": _MOTIVO_COPIA}).rowcount
        insertadas += sembrar_configuracion(op.get_bind(), CARPETA_GRATIS_PARA_SIEMPRE, VIGENTE_DESDE_GRATIS_PARA_SIEMPRE)
        registrar_migracion_datos(op.get_bind(), revision, "plan", insertadas)
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    # Borra las filas sembradas aquí (con el disparador de solo inserción apagado un momento) y luego las columnas. Falla si
    # alguna empresa ya tiene asignada una fila nueva (llave foránea de `plan_asignado`) o límites propios con claves nuevas
    # (el CHECK de `plan_asignado` usa `app.limites_validos`), y así debe ser: no se bajan datos de clientes en silencio.
    op.execute("ALTER TABLE abasto.plan DISABLE TRIGGER plan_prohibir_cambio")
    op.execute("RESET ROLE")
    try:
        # Reemplazar la función no vuelve a revisar el CHECK de las filas ya guardadas: se revisa aquí, antes de borrar nada.
        op.execute(_SIN_LIMITES_PROPIOS_NUEVOS)
        op.execute(f"DELETE FROM abasto.plan WHERE motivo IN ('{_MOTIVO_GRATIS}', '{_MOTIVO_COPIA}')")
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.plan ENABLE TRIGGER plan_prohibir_cambio")
    op.execute(_limites_validos(_CLAVES_VIEJAS))
    op.execute("ALTER TABLE abasto.resumen_empresa DROP COLUMN limite_alcanzado_mes")
    op.execute("ALTER TABLE abasto.plan DROP COLUMN avisos_externos, DROP COLUMN envio_pedidos_proveedor")
    for columna in _LIMITES_NUEVOS:
        op.execute(f"ALTER TABLE abasto.plan DROP COLUMN {columna}")
