# ruff: noqa: E501 -- cada sentencia SQL va completa
"""cargas interrumpidas por un reinicio y vigilancia de las tareas automáticas (docs/superpowers/specs/2026-11-27-robustez.md)

Revision ID: d9f2b4c6a8e1
Revises: c8e1a3f5b7d9
Create Date: 2026-11-27 18:00:00

- `carga_previa.intento` (≥ 0): sube cada vez que la carga entra a `analizando` o `confirmando`; la tarea de fondo solo trabaja
  si la carga sigue en su intento, así una tarea tardía no confirma encima de un reintento.
- `carga_previa.interrumpida_en`: cuándo se dio por interrumpida (el proceso murió a mitad); la limpia el siguiente paso.
- `alerta_plataforma.tipo` suma `tarea_detenida` (sin empresa): una tarea automática no corrió, quedó colgada o se interrumpió.
- `app.cargas_interrumpidas(p_minutos)`: función de puerta para `abasto_worker` que lista `empresa_id` e `id` de las cargas
  `analizando` o `confirmando` sin cambios en `p_minutos` minutos. No lee contenido ni bloquea: el trabajador marca cada una con
  la RLS de su empresa, y solo si nadie la tiene bloqueada.
- `abasto_api` lee `procrastinate.procrastinate_workers` (solo el latido, para el panel del fundador).
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import dar_a_la_puerta

revision: str = "d9f2b4c6a8e1"
down_revision: str | Sequence[str] | None = "c8e1a3f5b7d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FUNCION = "app.cargas_interrumpidas(integer)"
_COLUMNAS_PUERTA = "empresa_id, id, estado, actualizado_en"
_TIPOS_ALERTA = (
    "'sin_carga', 'corrida_fallida', 'tope_ia', 'limite_alcanzado', 'borrado_solicitado', 'borrado_fallido', "
    "'feriados_faltantes', 'precio_ia_faltante', 'cola_atrasada', 'respaldo_fallido', 'disco_alto', 'ia_sin_saldo', "
    "'gasto_ia_alto', 'correo_oc_pausado', 'conector_fallando'"
)


def upgrade() -> None:
    op.execute("ALTER TABLE abasto.carga_previa ADD COLUMN intento integer NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE abasto.carga_previa ADD CONSTRAINT ck_carga_previa_intento_no_negativo CHECK (intento >= 0)")
    op.execute("ALTER TABLE abasto.carga_previa ADD COLUMN interrumpida_en timestamptz")

    op.execute("ALTER TABLE abasto.alerta_plataforma DROP CONSTRAINT ck_alerta_plataforma_tipo_valido")
    op.execute(
        f"ALTER TABLE abasto.alerta_plataforma ADD CONSTRAINT ck_alerta_plataforma_tipo_valido CHECK (tipo IN ({_TIPOS_ALERTA}, 'tarea_detenida')) NOT VALID"
    )
    op.execute("ALTER TABLE abasto.alerta_plataforma VALIDATE CONSTRAINT ck_alerta_plataforma_tipo_valido")

    op.execute(f"GRANT SELECT ({_COLUMNAS_PUERTA}) ON abasto.carga_previa TO abasto_puerta")
    op.execute(
        """
        CREATE FUNCTION app.cargas_interrumpidas(p_minutos integer) RETURNS TABLE (empresa_id uuid, id uuid)
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT c.empresa_id, c.id
              FROM abasto.carga_previa c
             WHERE c.estado IN ('analizando', 'confirmando')
               AND c.actualizado_en < now() - make_interval(mins => greatest(p_minutos, 0))
             ORDER BY c.actualizado_en
             LIMIT 200
        $cuerpo$
        """
    )
    op.execute(f"REVOKE EXECUTE ON FUNCTION {FUNCION} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {FUNCION} TO abasto_worker")
    dar_a_la_puerta(op.get_bind(), (FUNCION,))

    op.execute("GRANT SELECT ON procrastinate.procrastinate_workers TO abasto_api")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON procrastinate.procrastinate_workers FROM abasto_api")
    op.execute("RESET ROLE")
    op.execute(f"DROP FUNCTION {FUNCION}")
    op.execute("SET ROLE abasto_owner")
    op.execute(f"REVOKE SELECT ({_COLUMNAS_PUERTA}) ON abasto.carga_previa FROM abasto_puerta")
    op.execute("RESET ROLE")
    try:
        op.execute("DELETE FROM abasto.alerta_plataforma WHERE tipo = 'tarea_detenida'")
    finally:
        op.execute("SET ROLE abasto_owner")
    op.execute("ALTER TABLE abasto.alerta_plataforma DROP CONSTRAINT ck_alerta_plataforma_tipo_valido")
    op.execute(
        f"ALTER TABLE abasto.alerta_plataforma ADD CONSTRAINT ck_alerta_plataforma_tipo_valido CHECK (tipo IN ({_TIPOS_ALERTA}))"
    )
    op.execute("ALTER TABLE abasto.carga_previa DROP COLUMN interrumpida_en")
    op.execute("ALTER TABLE abasto.carga_previa DROP CONSTRAINT ck_carga_previa_intento_no_negativo")
    op.execute("ALTER TABLE abasto.carga_previa DROP COLUMN intento")
