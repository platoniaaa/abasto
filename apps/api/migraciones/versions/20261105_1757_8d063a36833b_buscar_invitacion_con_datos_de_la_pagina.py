"""buscar_invitacion_con_datos_de_la_pagina

Revision ID: 8d063a36833b
Revises: f355e6d0166a
Create Date: 2026-11-05 17:57:52.522605

Tarea 12 del bloque B1 (01 RF-PLAT-031.CA1; 07 §3.3.4, RF-BD-007; decisión T12-1).
Corre como `abasto_owner` (`SET ROLE` de env.py) y cambia a `abasto_puerta`, la dueña de la función, solo mientras la redefine.

`app.buscar_invitacion(p_token_hash text)` devuelve además `empresa_nombre`, `invitada_por_nombre` y `vence_en`: la página de la
invitación los muestra a quien aún no tiene cuenta. El filtro es el mismo (`estado = 'pendiente' AND vence_en > now()`), y siguen
igual el dueño (`abasto_puerta`), el `search_path` vacío y el `EXECUTE`, solo para `abasto_api`. Una función no cambia su tipo de
retorno con `CREATE OR REPLACE`, así que se borra y se vuelve a crear; `abasto_puerta` ya lee `empresa`, `usuario` e `invitacion`
(`infra/sql/matriz_grants.csv`).

La cabeza de la que cuelga es la que daba `alembic heads` al escribirla; si cambia al rebasar, se vuelve a apuntar (D43).
Cada sentencia va escrita completa en su `op.execute` (07 RF-BD-027.CA3 y CA7).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "8d063a36833b"
down_revision: str | Sequence[str] | None = "f355e6d0166a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _como_la_puerta() -> None:
    """Pasa a `abasto_puerta`, que necesita `CREATE` en `app` solo mientras dura el cambio (como `dar_a_la_puerta`)."""
    op.execute("RESET ROLE")
    op.execute("GRANT CREATE ON SCHEMA app TO abasto_puerta")
    op.execute("SET ROLE abasto_puerta")


def _como_el_dueno() -> None:
    op.execute("RESET ROLE")
    op.execute("REVOKE CREATE ON SCHEMA app FROM abasto_puerta")
    op.execute("SET ROLE abasto_owner")


def upgrade() -> None:
    _como_la_puerta()
    op.execute("DROP FUNCTION app.buscar_invitacion(text)")
    op.execute(
        """
        CREATE FUNCTION app.buscar_invitacion(p_token_hash text) RETURNS TABLE (
            invitacion_id uuid, empresa_id uuid, correo abasto.correo, rol text,
            empresa_nombre text, invitada_por_nombre text, vence_en timestamptz
        ) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT i.id, i.empresa_id, i.correo, i.rol, e.nombre_fantasia, u.nombre, i.vence_en
              FROM abasto.invitacion i
              JOIN abasto.empresa e ON e.id = i.empresa_id
              LEFT JOIN abasto.usuario u ON u.id = i.invitada_por
             WHERE i.token_hash = p_token_hash AND i.estado = 'pendiente' AND i.vence_en > now()
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.buscar_invitacion(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.buscar_invitacion(text) TO abasto_api")
    _como_el_dueno()


def downgrade() -> None:
    _como_la_puerta()
    op.execute("DROP FUNCTION app.buscar_invitacion(text)")
    op.execute(
        """
        CREATE FUNCTION app.buscar_invitacion(p_token_hash text) RETURNS TABLE (
            invitacion_id uuid, empresa_id uuid, correo abasto.correo, rol text
        ) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT i.id, i.empresa_id, i.correo, i.rol
              FROM abasto.invitacion i
             WHERE i.token_hash = p_token_hash AND i.estado = 'pendiente' AND i.vence_en > now()
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.buscar_invitacion(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.buscar_invitacion(text) TO abasto_api")
    _como_el_dueno()
