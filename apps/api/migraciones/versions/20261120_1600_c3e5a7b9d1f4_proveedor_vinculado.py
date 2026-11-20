"""Auditoría de las cuentas de Google y Microsoft unidas a una persona.

Revision ID: c3e5a7b9d1f4
Revises: b4d6f8a0c2e5
Create Date: 2026-11-20 16:00

Entrar con Google y con Microsoft (decisión del fundador del 20-11-2026). Corre como `abasto_owner` (`SET ROLE` de env.py).

Crea el disparador de puerta `app.registrar_proveedor_vinculado()` sobre `better_auth.account` (`AFTER INSERT`): cada cuenta de un
proveedor (todo `providerId` distinto de `credential`) escribe `usuario.proveedor_vinculado` con `actor_tipo = 'usuario'`,
`canal = 'web'` y `detalle = {"proveedor": <id>, "cuenta": "existente" | "nueva"}`. «existente» es que la persona ya tenía otra
forma de entrar (su contraseña u otro proveedor): Better Auth solo la une si el proveedor dice que el correo está verificado
(`accountLinking` sin `trustedProviders`, lib/auth/servidor.ts). Como los otros disparadores de puerta (decisión 5.8 del plan B1):
`SECURITY DEFINER`, `search_path` vacío, dueño `abasto_puerta`, sin `EXECUTE` para nadie. Usa privilegios que `abasto_puerta` ya
tiene (`SELECT` en `abasto.usuario` y `better_auth.account`, `INSERT` en `abasto.auditoria`): la matriz no cambia.

Cada sentencia va escrita completa en su `op.execute` (07 RF-BD-027.CA3 y CA7).
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import dar_a_la_puerta

revision: str = "c3e5a7b9d1f4"
down_revision: str | Sequence[str] | None = "b4d6f8a0c2e5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION app.registrar_proveedor_vinculado() RETURNS trigger
          LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $cuerpo$
        DECLARE
            v_usuario_id uuid;
            v_existente boolean;
        BEGIN
            IF NEW."providerId" = 'credential' THEN
                RETURN NULL;
            END IF;
            SELECT u.id INTO v_usuario_id
              FROM abasto.usuario u WHERE u.auth_user_id = NEW."userId" AND u.eliminado_en IS NULL;
            IF NOT FOUND THEN
                -- Sin fila espejo vigente el vínculo no se pierde en silencio: queda como evento del sistema.
                INSERT INTO abasto.auditoria
                    (empresa_id, actor_usuario_id, actor_tipo, accion, entidad, entidad_id, detalle, canal)
                VALUES (NULL, NULL, 'sistema', 'usuario.proveedor_vinculado', 'usuario', NULL,
                        jsonb_build_object('proveedor', NEW."providerId", 'auth_user_id', NEW."userId",
                                           'sin_usuario', true), 'web');
                RETURN NULL;
            END IF;
            SELECT EXISTS (SELECT 1 FROM better_auth.account a WHERE a."userId" = NEW."userId" AND a.id <> NEW.id)
              INTO v_existente;
            INSERT INTO abasto.auditoria
                (empresa_id, actor_usuario_id, actor_tipo, accion, entidad, entidad_id, detalle, canal)
            VALUES (NULL, v_usuario_id, 'usuario', 'usuario.proveedor_vinculado', 'usuario', v_usuario_id,
                    jsonb_build_object('proveedor', NEW."providerId",
                                       'cuenta', CASE WHEN v_existente THEN 'existente' ELSE 'nueva' END), 'web');
            RETURN NULL;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE TRIGGER account_registrar_proveedor_vinculado AFTER INSERT ON better_auth.account FOR EACH ROW
          EXECUTE FUNCTION app.registrar_proveedor_vinculado()
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.registrar_proveedor_vinculado() FROM PUBLIC")
    dar_a_la_puerta(op.get_bind(), ("app.registrar_proveedor_vinculado()",))


def downgrade() -> None:
    op.execute("DROP TRIGGER account_registrar_proveedor_vinculado ON better_auth.account")
    op.execute("RESET ROLE")
    op.execute("DROP FUNCTION app.registrar_proveedor_vinculado()")
    op.execute("SET ROLE abasto_owner")
