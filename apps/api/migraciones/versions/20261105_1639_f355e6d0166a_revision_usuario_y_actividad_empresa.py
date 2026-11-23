"""Revisión del usuario y última actividad de la empresa sin subir su revisión.

Revision ID: f355e6d0166a
Revises: fd6930c26f26
Create Date: 2026-11-05 16:39

Tarea 10 del bloque B1 (01 RF-PLAT-006.CA2, RF-PLAT-008.CA1, RF-PLAT-013.CA1; 07 RF-API-006, RF-API-008).
Corre como `abasto_owner` (`SET ROLE` de env.py).

1. `abasto.usuario.revision` y el disparador `app.subir_revision_usuario()` (`BEFORE UPDATE`, no `SECURITY DEFINER`):
   suma 1 solo si cambia `nombre` o `correo`. La lee el `If-Match` de `PATCH /api/v1/usuarios/yo`.
2. `app.marcar_actualizacion_empresa()` reemplaza a `app.marcar_actualizacion()` en `abasto.empresa`: si la única columna
   que cambia es `ultima_actividad_en`, no toca `actualizado_en`, `actualizado_por` ni `revision`. Sin esto, cada acción
   auditada y cada ingreso subirían la revisión de la empresa y el siguiente `PATCH /api/v1/empresa` del Administrador
   fallaría con 412 sin que nadie editara.
3. `app.borrar_cuenta_usuario` (función de puerta de la Tarea 5) escribe además la fila de plataforma `usuario.eliminado`
   (`empresa_id` nulo) antes de borrar la cuenta; el resto del cuerpo, el dueño, el `search_path` y el `EXECUTE` quedan igual.
   `app.espejo_usuario` ya copia `terminos_version` y `terminos_aceptados_en` solo cuando cambian en `better_auth."user"`, así que
   no se toca.

La cabeza de la que cuelga es la que daba `alembic heads` al escribirla; si cambia al rebasar, se vuelve a apuntar (D43).
Cada sentencia va escrita completa en su `op.execute` (07 RF-BD-027.CA3 y CA7).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "f355e6d0166a"
down_revision: str | Sequence[str] | None = "fd6930c26f26"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE abasto.usuario ADD COLUMN revision integer NOT NULL DEFAULT 1")
    op.execute(
        """
        CREATE FUNCTION app.subir_revision_usuario() RETURNS trigger LANGUAGE plpgsql SET search_path = ''
        AS $cuerpo$
        BEGIN
            IF NEW.nombre IS DISTINCT FROM OLD.nombre OR NEW.correo IS DISTINCT FROM OLD.correo THEN
                NEW.revision := OLD.revision + 1;
            END IF;
            RETURN NEW;
        END
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.subir_revision_usuario() FROM PUBLIC")
    op.execute(
        "CREATE TRIGGER usuario_subir_revision BEFORE UPDATE ON abasto.usuario "
        "FOR EACH ROW EXECUTE FUNCTION app.subir_revision_usuario()"
    )

    op.execute(
        """
        CREATE FUNCTION app.marcar_actualizacion_empresa() RETURNS trigger LANGUAGE plpgsql SET search_path = ''
        AS $cuerpo$
        BEGIN
            IF (to_jsonb(NEW) - 'ultima_actividad_en') = (to_jsonb(OLD) - 'ultima_actividad_en') THEN
                RETURN NEW;
            END IF;
            NEW.actualizado_en := now();
            NEW.actualizado_por := app.usuario_actual();
            NEW.revision := OLD.revision + 1;
            RETURN NEW;
        END
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.marcar_actualizacion_empresa() FROM PUBLIC")
    op.execute("DROP TRIGGER empresa_marcar_actualizacion ON abasto.empresa")
    op.execute(
        "CREATE TRIGGER empresa_marcar_actualizacion BEFORE UPDATE ON abasto.empresa "
        "FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion_empresa()"
    )

    _redefinir_borrar_cuenta_usuario(con_auditoria=True)


def downgrade() -> None:
    _redefinir_borrar_cuenta_usuario(con_auditoria=False)

    op.execute("DROP TRIGGER empresa_marcar_actualizacion ON abasto.empresa")
    op.execute(
        "CREATE TRIGGER empresa_marcar_actualizacion BEFORE UPDATE ON abasto.empresa "
        "FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute("DROP FUNCTION app.marcar_actualizacion_empresa()")

    op.execute("DROP TRIGGER usuario_subir_revision ON abasto.usuario")
    op.execute("DROP FUNCTION app.subir_revision_usuario()")
    op.execute("ALTER TABLE abasto.usuario DROP COLUMN revision")


def _redefinir_borrar_cuenta_usuario(*, con_auditoria: bool) -> None:
    """`CREATE OR REPLACE` de `app.borrar_cuenta_usuario` como `abasto_puerta`, su dueña; con o sin la fila `usuario.eliminado`.

    Reemplazar una función exige ser su dueño y tener `CREATE` en el esquema: se le da a `abasto_puerta` solo mientras dura el
    cambio y se le quita enseguida, como hace `dar_a_la_puerta` (decisión 5.8). Los privilegios `EXECUTE` no cambian.
    """
    op.execute("RESET ROLE")
    op.execute("GRANT CREATE ON SCHEMA app TO abasto_puerta")
    op.execute("SET ROLE abasto_puerta")
    if con_auditoria:
        op.execute(
            """
            CREATE OR REPLACE FUNCTION app.borrar_cuenta_usuario(p_usuario_id uuid) RETURNS boolean
              LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            DECLARE
                v_auth_user_id text;
                v_correo text;
            BEGIN
                IF p_usuario_id IS DISTINCT FROM app.usuario_actual()
                   AND NOT app.es_plataforma() AND app.rol_actual() <> 'sistema' THEN
                    RAISE EXCEPTION 'CONTEXTO_INVALIDO' USING ERRCODE = 'P0001';
                END IF;
                SELECT u.auth_user_id, u.correo INTO v_auth_user_id, v_correo
                  FROM abasto.usuario u WHERE u.id = p_usuario_id AND u.eliminado_en IS NULL;
                IF NOT FOUND THEN
                    RETURN false;
                END IF;
                INSERT INTO abasto.auditoria
                    (empresa_id, actor_usuario_id, actor_tipo, accion, entidad, entidad_id, despues, canal)
                VALUES (NULL, p_usuario_id, 'usuario', 'usuario.eliminado', 'usuario', p_usuario_id,
                        jsonb_build_object('id', p_usuario_id), 'web');
                DELETE FROM better_auth.verification
                 WHERE lower(identifier) = v_correo
                    OR right(lower(identifier), length(v_correo) + 1) = ':' || v_correo
                    OR value = v_auth_user_id;
                DELETE FROM better_auth.session WHERE "userId" = v_auth_user_id;
                DELETE FROM better_auth.account WHERE "userId" = v_auth_user_id;
                DELETE FROM better_auth."user" WHERE id = v_auth_user_id;
                DELETE FROM abasto.preferencia_aviso WHERE usuario_id = p_usuario_id;
                UPDATE abasto.usuario
                   SET nombre = 'Usuario eliminado', correo = 'eliminado-' || p_usuario_id::text || '@anonimo.abasto.invalid'
                 WHERE id = p_usuario_id;
                -- La comprobación de "último Administrador" de las membresías desactivadas es diferida y, al confirmar,
                -- correría con el rol de quien llama, que no ve la empresa. Se resuelve aquí, con el rol de la puerta,
                -- que sí la ve.
                SET CONSTRAINTS abasto.membresia_exigir_administrador IMMEDIATE;
                SET CONSTRAINTS abasto.membresia_exigir_administrador DEFERRED;
                RETURN true;
            END $cuerpo$
            """
        )
    else:
        op.execute(
            """
            CREATE OR REPLACE FUNCTION app.borrar_cuenta_usuario(p_usuario_id uuid) RETURNS boolean
              LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            DECLARE
                v_auth_user_id text;
                v_correo text;
            BEGIN
                IF p_usuario_id IS DISTINCT FROM app.usuario_actual()
                   AND NOT app.es_plataforma() AND app.rol_actual() <> 'sistema' THEN
                    RAISE EXCEPTION 'CONTEXTO_INVALIDO' USING ERRCODE = 'P0001';
                END IF;
                SELECT u.auth_user_id, u.correo INTO v_auth_user_id, v_correo
                  FROM abasto.usuario u WHERE u.id = p_usuario_id AND u.eliminado_en IS NULL;
                IF NOT FOUND THEN
                    RETURN false;
                END IF;
                DELETE FROM better_auth.verification
                 WHERE lower(identifier) = v_correo
                    OR right(lower(identifier), length(v_correo) + 1) = ':' || v_correo
                    OR value = v_auth_user_id;
                DELETE FROM better_auth.session WHERE "userId" = v_auth_user_id;
                DELETE FROM better_auth.account WHERE "userId" = v_auth_user_id;
                DELETE FROM better_auth."user" WHERE id = v_auth_user_id;
                DELETE FROM abasto.preferencia_aviso WHERE usuario_id = p_usuario_id;
                UPDATE abasto.usuario
                   SET nombre = 'Usuario eliminado', correo = 'eliminado-' || p_usuario_id::text || '@anonimo.abasto.invalid'
                 WHERE id = p_usuario_id;
                -- La comprobación de "último Administrador" de las membresías desactivadas es diferida y, al confirmar,
                -- correría con el rol de quien llama, que no ve la empresa. Se resuelve aquí, con el rol de la puerta,
                -- que sí la ve.
                SET CONSTRAINTS abasto.membresia_exigir_administrador IMMEDIATE;
                SET CONSTRAINTS abasto.membresia_exigir_administrador DEFERRED;
                RETURN true;
            END $cuerpo$
            """
        )
    op.execute("RESET ROLE")
    op.execute("REVOKE CREATE ON SCHEMA app FROM abasto_puerta")
    op.execute("SET ROLE abasto_owner")
