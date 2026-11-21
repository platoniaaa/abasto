# ruff: noqa: E501 -- cada sentencia SQL va completa
"""sesión con la segunda clave activa: `app.sesion_vigente` dice si la persona tiene la 2FA encendida (revisión de seguridad A7)

Revision ID: c0e2f4a6b8d1
Revises: b9d1f3a5c7e0
Create Date: 2026-11-20 18:00:00

Quien activó la segunda clave por su cuenta (sin ser Administrador ni estar obligada) confirma las acciones delicadas con el
código de su app, no con la contraseña ni con un ingreso con Google. La API lo sabe por `segundo_factor_activo`
(`better_auth."user"."twoFactorEnabled"`), que `app.sesion_vigente` devuelve como séptima columna. `abasto_puerta` ya puede
leer esa columna (revisión `d5f7b9c1e3a4`).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c0e2f4a6b8d1"
down_revision: str | Sequence[str] | None = "b9d1f3a5c7e0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ANTERIOR = """
        CREATE FUNCTION app.sesion_vigente(p_sid text) RETURNS TABLE (
            auth_user_id text, organizacion_activa_id text, expira_en timestamptz, reautenticado_en timestamptz, usuario_id uuid,
            segundo_factor_verificado_en timestamptz
        ) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT s."userId", s."activeOrganizationId", s."expiresAt", s.reautenticado_en, u.id, s.segundo_factor_verificado_en
              FROM better_auth.session s
              LEFT JOIN abasto.usuario u ON u.auth_user_id = s."userId" AND u.eliminado_en IS NULL
             WHERE s.id = p_sid AND s."expiresAt" > now()
        $cuerpo$
"""

_NUEVA = """
        CREATE FUNCTION app.sesion_vigente(p_sid text) RETURNS TABLE (
            auth_user_id text, organizacion_activa_id text, expira_en timestamptz, reautenticado_en timestamptz, usuario_id uuid,
            segundo_factor_verificado_en timestamptz, segundo_factor_activo boolean
        ) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT s."userId", s."activeOrganizationId", s."expiresAt", s.reautenticado_en, u.id, s.segundo_factor_verificado_en,
                   coalesce(ba."twoFactorEnabled", false)
              FROM better_auth.session s
              LEFT JOIN better_auth."user" ba ON ba.id = s."userId"
              LEFT JOIN abasto.usuario u ON u.auth_user_id = s."userId" AND u.eliminado_en IS NULL
             WHERE s.id = p_sid AND s."expiresAt" > now()
        $cuerpo$
"""


def _reemplazar(cuerpo: str) -> None:
    op.execute("RESET ROLE")
    op.execute("GRANT CREATE ON SCHEMA app TO abasto_puerta")
    op.execute("SET ROLE abasto_puerta")
    op.execute("DROP FUNCTION app.sesion_vigente(text)")
    op.execute(cuerpo)
    op.execute("REVOKE EXECUTE ON FUNCTION app.sesion_vigente(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.sesion_vigente(text) TO abasto_api")
    op.execute("RESET ROLE")
    op.execute("REVOKE CREATE ON SCHEMA app FROM abasto_puerta")
    op.execute("SET ROLE abasto_owner")


def upgrade() -> None:
    _reemplazar(_NUEVA)


def downgrade() -> None:
    _reemplazar(_ANTERIOR)
