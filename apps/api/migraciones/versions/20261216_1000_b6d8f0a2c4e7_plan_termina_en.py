# ruff: noqa: E501 -- cada sentencia SQL va completa
"""cancelar el plan lo deja activo hasta el fin del período pagado (docs/superpowers/specs/2026-12-16-cancelar-fin-de-periodo.md)

Revision ID: b6d8f0a2c4e7
Revises: a7c3e9f1b5d2
Create Date: 2026-12-16 10:00:00

Decisión del fundador del 16-12-2026:

- `plan_asignado.termina_en`: desde ese instante la empresa está en Gratis (lo responde C6; ningún trabajo corta el plan).
  `plan_asignado.termino_pedido_en`: cuándo canceló el cliente. Los dos nulos o los dos con valor. Columnas nuevas y anulables:
  las filas de hoy no tienen término.
- Transición `cancelada → activo` de `solicitud_plan_pago`: el cliente se arrepiente antes del término.
- Sin cambios de RLS ni de permisos: son columnas de una tabla que ya los tiene.
- Bajada: los planes que ya terminaron quedan en Gratis (la misma fila: se pierde que antes eran de pago) y los cancelados que
  siguen corriendo quedan de pago con precio acordado 0, para que el código anterior no les cobre. Después se borran las columnas.

Al unir con la rama de seguridad (`c4e6a8b0d2f1`) hay que reencadenar `down_revision`.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO

revision: str = "b6d8f0a2c4e7"
down_revision: str | Sequence[str] | None = "a7c3e9f1b5d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE abasto.plan_asignado ADD COLUMN termina_en timestamptz, ADD COLUMN termino_pedido_en timestamptz")
    op.execute("ALTER TABLE abasto.plan_asignado ADD CONSTRAINT ck_plan_asignado_termino_posterior CHECK (termina_en > desde)")
    op.execute(
        "ALTER TABLE abasto.plan_asignado ADD CONSTRAINT ck_plan_asignado_termino_coherente CHECK ((termina_en IS NULL) = (termino_pedido_en IS NULL))"
    )
    op.execute("RESET ROLE")
    try:
        op.execute(
            "INSERT INTO abasto.transicion_permitida (entidad, desde, hacia) VALUES ('solicitud_plan_pago', 'cancelada', 'activo') ON CONFLICT DO NOTHING"
        )
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    op.execute("RESET ROLE")
    try:
        op.execute(
            "UPDATE abasto.plan_asignado SET plan_id = (SELECT id FROM app.plan_vigente('gratis')), limites_propios = '{}', forma_cobro = NULL WHERE hasta IS NULL AND termina_en <= now()"
        )
        op.execute("UPDATE abasto.plan_asignado SET precio_acordado_clp = 0 WHERE hasta IS NULL AND termina_en IS NOT NULL")
        op.execute(
            "DELETE FROM abasto.transicion_permitida WHERE entidad = 'solicitud_plan_pago' AND desde = 'cancelada' AND hacia = 'activo'"
        )
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.plan_asignado DROP CONSTRAINT ck_plan_asignado_termino_coherente")
    op.execute("ALTER TABLE abasto.plan_asignado DROP CONSTRAINT ck_plan_asignado_termino_posterior")
    op.execute("ALTER TABLE abasto.plan_asignado DROP COLUMN termino_pedido_en, DROP COLUMN termina_en")
