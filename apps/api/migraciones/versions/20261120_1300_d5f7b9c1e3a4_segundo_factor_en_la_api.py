# ruff: noqa: E501 -- cada sentencia SQL va completa
"""segundo factor en la API: instante verificado en la sesión y restablecimiento asistido por el fundador (B10)

Revision ID: d5f7b9c1e3a4
Revises: c4e6a8b0d2f3
Create Date: 2026-11-20 13:00:00

06 RF-SEG-011.CA9: `better_auth.session.segundo_factor_verificado_en` guarda el instante del último código TOTP (o de respaldo)
verificado en esa sesión; lo escribe el gancho de la web al verificar el código, y viaja en el token como `mfa` y `mfa_en`. Lo
declara `apps/web/src/lib/auth/campos.ts` (DDL fijado `better_auth_1.7.10_esquema_mfa.sql`). `app.sesion_vigente` lo devuelve.

01 RF-ADM-043 y 06 RF-SEG-011.CA7: `app.restablecer_segundo_factor(usuario_id)` borra el secreto y los códigos de respaldo, apaga
`twoFactorEnabled`, cierra todas las sesiones y fija `usuario.segundo_factor_restablecido_en`. Solo en contexto de plataforma y
nunca sobre un super-admin (ese se restablece por comando de servidor). Es de `abasto_puerta`, con privilegios solo sobre lo que
toca. La API la llama después de la reautenticación con código del fundador y audita `usuario.2fa_restablecida`.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import dar_a_la_puerta

revision: str = "d5f7b9c1e3a4"
down_revision: str | Sequence[str] | None = "c4e6a8b0d2f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RESTABLECER = "app.restablecer_segundo_factor(uuid)"

_SESION_VIGENTE_ANTERIOR = """
        CREATE FUNCTION app.sesion_vigente(p_sid text) RETURNS TABLE (
            auth_user_id text, organizacion_activa_id text, expira_en timestamptz, reautenticado_en timestamptz, usuario_id uuid
        ) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT s."userId", s."activeOrganizationId", s."expiresAt", s.reautenticado_en, u.id
              FROM better_auth.session s
              LEFT JOIN abasto.usuario u ON u.auth_user_id = s."userId" AND u.eliminado_en IS NULL
             WHERE s.id = p_sid AND s."expiresAt" > now()
        $cuerpo$
"""

_SESION_VIGENTE = """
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


def _como_la_puerta() -> None:
    op.execute("RESET ROLE")
    op.execute("GRANT CREATE ON SCHEMA app TO abasto_puerta")
    op.execute("SET ROLE abasto_puerta")


def _como_el_dueno() -> None:
    op.execute("RESET ROLE")
    op.execute("REVOKE CREATE ON SCHEMA app FROM abasto_puerta")
    op.execute("SET ROLE abasto_owner")


def _reemplazar_sesion_vigente(cuerpo: str) -> None:
    _como_la_puerta()
    op.execute("DROP FUNCTION app.sesion_vigente(text)")
    op.execute(cuerpo)
    op.execute("REVOKE EXECUTE ON FUNCTION app.sesion_vigente(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.sesion_vigente(text) TO abasto_api")
    _como_el_dueno()


def upgrade() -> None:
    op.execute("ALTER TABLE better_auth.session ADD COLUMN segundo_factor_verificado_en timestamptz")
    op.execute("ALTER TABLE abasto.usuario ADD COLUMN segundo_factor_restablecido_en timestamptz")
    _reemplazar_sesion_vigente(_SESION_VIGENTE)
    op.execute(
        """
        CREATE FUNCTION app.restablecer_segundo_factor(p_usuario_id uuid) RETURNS boolean
          LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
        DECLARE
            v_auth_user_id text;
            v_super_admin boolean;
        BEGIN
            IF NOT app.es_plataforma() THEN
                RAISE EXCEPTION 'CONTEXTO_INVALIDO' USING ERRCODE = 'P0001';
            END IF;
            SELECT u.auth_user_id, u.es_super_admin INTO v_auth_user_id, v_super_admin
              FROM abasto.usuario u WHERE u.id = p_usuario_id AND u.eliminado_en IS NULL;
            IF NOT FOUND OR v_super_admin OR v_auth_user_id IS NULL THEN
                RETURN false;
            END IF;
            DELETE FROM better_auth."twoFactor" WHERE "userId" = v_auth_user_id;
            UPDATE better_auth."user" SET "twoFactorEnabled" = false, "updatedAt" = now() WHERE id = v_auth_user_id;
            DELETE FROM better_auth.session WHERE "userId" = v_auth_user_id;
            UPDATE abasto.usuario SET segundo_factor_restablecido_en = now() WHERE id = p_usuario_id;
            RETURN true;
        END $cuerpo$
        """
    )
    op.execute(f"REVOKE EXECUTE ON FUNCTION {RESTABLECER} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {RESTABLECER} TO abasto_api")
    op.execute('GRANT SELECT, DELETE ON better_auth."twoFactor" TO abasto_puerta')
    op.execute('GRANT UPDATE ("twoFactorEnabled") ON better_auth."user" TO abasto_puerta')
    op.execute("GRANT UPDATE (segundo_factor_restablecido_en) ON abasto.usuario TO abasto_puerta")
    dar_a_la_puerta(op.get_bind(), (RESTABLECER,))


def downgrade() -> None:
    op.execute("RESET ROLE")
    op.execute(f"DROP FUNCTION {RESTABLECER}")
    op.execute("SET ROLE abasto_owner")
    op.execute("REVOKE UPDATE (segundo_factor_restablecido_en) ON abasto.usuario FROM abasto_puerta")
    op.execute('REVOKE UPDATE ("twoFactorEnabled") ON better_auth."user" FROM abasto_puerta')
    op.execute('REVOKE SELECT, DELETE ON better_auth."twoFactor" FROM abasto_puerta')
    _reemplazar_sesion_vigente(_SESION_VIGENTE_ANTERIOR)
    op.execute("ALTER TABLE abasto.usuario DROP COLUMN segundo_factor_restablecido_en")
    op.execute("ALTER TABLE better_auth.session DROP COLUMN segundo_factor_verificado_en")
