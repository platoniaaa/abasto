"""Espejos de Better Auth, funciones de puerta y disparadores de ingreso.

Revision ID: b9e3d7a41c60
Revises: f6a2c9e50d18
Create Date: 2026-11-05 11:00

Tarea 5 del bloque B1 (07 RF-BD-026.CA2 a CA4 y CA6, RF-BD-007.CA1 a CA5, §3.3.4; 06 RF-SEG-004.CA4, RF-SEG-009.CA3, CA5 y CA6,
RF-SEG-033.CA5; 01 RF-PLAT-004.CA8, RF-PLAT-007.CA2, RF-ADM-001.CA5). Corre como `abasto_owner` (`SET ROLE` de env.py).

Crea los cinco disparadores de puerta (`app.espejo_usuario`, `app.espejo_organizacion`, `app.espejo_miembro`,
`app.registrar_ingreso` y `app.registrar_bloqueo_ingreso`) y las ocho funciones de puerta (`app.sesion_vigente`,
`app.empresas_del_usuario`, `app.buscar_invitacion`, `app.resolver_acceso_soporte`, `app.preferencias_correo`,
`app.cambiar_nombre_usuario`, `app.revocar_sesiones_usuario` y `app.borrar_cuenta_usuario`). Todas se crean como `abasto_owner` y
pasan a `abasto_puerta` con `dar_a_la_puerta` (decisión 5.8): `CREATE TRIGGER` exige `EXECUTE` a quien lo crea y
`ALTER FUNCTION ... OWNER TO` exige que el dueño nuevo tenga `CREATE` en `app`, que solo recibe mientras dura el cambio. Los
disparadores no tienen `EXECUTE` para nadie; cada función de puerta, solo los roles de 07 §3.3.4. Por último, los
privilegios de `abasto_puerta`, solo los que esas funciones usan (07 RF-BD-003.CA2), cada uno con su fila en
`infra/sql/matriz_grants.csv`.

Cada sentencia va escrita completa en su `op.execute` (07 RF-BD-027.CA3 y CA7).
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import dar_a_la_puerta

revision: str = "b9e3d7a41c60"
down_revision: str | Sequence[str] | None = "f6a2c9e50d18"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DISPARADORES = (
    "app.espejo_usuario()",
    "app.espejo_organizacion()",
    "app.espejo_miembro()",
    "app.registrar_ingreso()",
    "app.registrar_bloqueo_ingreso()",
)
FUNCIONES = (
    "app.sesion_vigente(text)",
    "app.empresas_del_usuario(uuid)",
    "app.buscar_invitacion(text)",
    "app.resolver_acceso_soporte(uuid, uuid)",
    "app.preferencias_correo(text, uuid[])",
    "app.cambiar_nombre_usuario(uuid, text)",
    "app.revocar_sesiones_usuario(uuid)",
    "app.borrar_cuenta_usuario(uuid)",
)


def upgrade() -> None:
    # 1. Disparadores de puerta (decisiones 5.1 a 5.5). Se crean como `abasto_owner`, con su `CREATE TRIGGER`, y pasan después a
    # `abasto_puerta`. Una web comprometida no puede fijar la marca de super-admin: la guarda la pone la base (decisión 5.2).
    op.execute(
        """
        CREATE FUNCTION app.espejo_usuario() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $cuerpo$
        DECLARE
            v_usuario_id uuid;
            v_copiar boolean;
        BEGIN
            IF session_user <> 'abasto_migraciones' THEN
                IF TG_OP = 'INSERT' THEN
                    IF NEW.role = 'admin' THEN
                        RAISE EXCEPTION 'SUPER_ADMIN_SOLO_POR_COMANDO' USING ERRCODE = 'P0001';
                    END IF;
                ELSIF TG_OP = 'UPDATE' THEN
                    IF NEW.role IS DISTINCT FROM OLD.role AND (NEW.role = 'admin' OR OLD.role = 'admin') THEN
                        RAISE EXCEPTION 'SUPER_ADMIN_SOLO_POR_COMANDO' USING ERRCODE = 'P0001';
                    END IF;
                END IF;
            END IF;
            IF TG_OP = 'DELETE' THEN
                UPDATE abasto.usuario SET eliminado_en = now() WHERE auth_user_id = OLD.id AND eliminado_en IS NULL
                    RETURNING id INTO v_usuario_id;
                IF FOUND THEN
                    UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now()
                     WHERE usuario_id = v_usuario_id AND estado = 'activa';
                END IF;
                RETURN NULL;
            END IF;
            IF TG_OP = 'INSERT' THEN
                v_copiar := true;
            ELSE
                v_copiar := NEW.terminos_version IS DISTINCT FROM OLD.terminos_version
                         OR NEW.terminos_aceptados_en IS DISTINCT FROM OLD.terminos_aceptados_en;
            END IF;
            INSERT INTO abasto.usuario AS u
                (auth_user_id, correo, nombre, es_super_admin, terminos_version, terminos_aceptados_en)
            VALUES (NEW.id, lower(NEW.email), NEW.name, coalesce(NEW.role = 'admin', false), NEW.terminos_version,
                    NEW.terminos_aceptados_en)
            ON CONFLICT (auth_user_id) DO UPDATE SET
                correo = EXCLUDED.correo,
                nombre = EXCLUDED.nombre,
                es_super_admin = EXCLUDED.es_super_admin,
                terminos_version = CASE WHEN v_copiar THEN EXCLUDED.terminos_version ELSE u.terminos_version END,
                terminos_aceptados_en = CASE WHEN v_copiar THEN EXCLUDED.terminos_aceptados_en ELSE u.terminos_aceptados_en END
            RETURNING u.id INTO v_usuario_id;
            IF v_copiar AND NEW.terminos_aceptados_en IS NOT NULL THEN
                INSERT INTO abasto.auditoria
                    (empresa_id, actor_usuario_id, actor_tipo, accion, entidad, entidad_id, despues, canal)
                VALUES (NULL, v_usuario_id, 'usuario', 'usuario.terminos_aceptados', 'usuario', v_usuario_id,
                        jsonb_build_object('id', v_usuario_id, 'terminos_version', NEW.terminos_version,
                                           'terminos_aceptados_en', NEW.terminos_aceptados_en), 'web');
            END IF;
            RETURN NULL;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE TRIGGER user_espejo_usuario AFTER INSERT OR UPDATE OR DELETE ON better_auth."user" FOR EACH ROW
          EXECUTE FUNCTION app.espejo_usuario()
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.espejo_organizacion() RETURNS trigger
          LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $cuerpo$
        BEGIN
            IF NEW.estado = 'eliminada' THEN
                DELETE FROM better_auth.member WHERE "organizationId" = NEW.id::text;
                DELETE FROM better_auth.organization WHERE id = NEW.id::text;
            ELSE
                INSERT INTO better_auth.organization (id, name, slug, "createdAt")
                VALUES (NEW.id::text, NEW.nombre_fantasia, NEW.id::text, NEW.creado_en)
                ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name;
            END IF;
            RETURN NULL;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE TRIGGER empresa_espejo_organizacion AFTER INSERT OR UPDATE OF nombre_fantasia, estado ON abasto.empresa
          FOR EACH ROW EXECUTE FUNCTION app.espejo_organizacion()
        """
    )
    # Solo se copia el miembro si la cuenta existe en Better Auth: sin ella no hay a quién dejar entrar (y la clave foránea
    # de `member` lo rechazaría). Nunca toca `empresa_id` (06 RF-SEG-004.CA5).
    op.execute(
        """
        CREATE FUNCTION app.espejo_miembro() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $cuerpo$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                DELETE FROM better_auth.member WHERE id = OLD.id::text;
                RETURN NULL;
            END IF;
            IF NEW.estado = 'activa' THEN
                INSERT INTO better_auth.member (id, "organizationId", "userId", role, "createdAt")
                SELECT NEW.id::text, NEW.empresa_id::text, u.auth_user_id, NEW.rol, NEW.creado_en
                  FROM abasto.usuario u JOIN better_auth."user" b ON b.id = u.auth_user_id
                 WHERE u.id = NEW.usuario_id
                ON CONFLICT (id) DO UPDATE SET role = EXCLUDED.role;
            ELSE
                DELETE FROM better_auth.member WHERE id = NEW.id::text;
            END IF;
            RETURN NULL;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE TRIGGER membresia_espejo_miembro AFTER INSERT OR UPDATE OF rol, estado OR DELETE ON abasto.membresia
          FOR EACH ROW EXECUTE FUNCTION app.espejo_miembro()
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.registrar_ingreso() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $cuerpo$
        DECLARE
            v_usuario_id uuid;
            v_super boolean;
            v_minutos integer;
        BEGIN
            SELECT u.id, u.es_super_admin INTO v_usuario_id, v_super
              FROM abasto.usuario u WHERE u.auth_user_id = NEW."userId" AND u.eliminado_en IS NULL;
            IF NOT FOUND THEN
                RETURN NULL;
            END IF;
            IF TG_OP = 'INSERT' THEN
                UPDATE abasto.usuario SET ultimo_acceso_en = now() WHERE id = v_usuario_id;
                IF v_super THEN
                    INSERT INTO abasto.auditoria
                        (empresa_id, actor_usuario_id, actor_tipo, accion, entidad, entidad_id, detalle, canal)
                    VALUES (NULL, v_usuario_id, 'super_admin', 'super_admin.inicio_sesion', 'usuario', v_usuario_id,
                            jsonb_build_object('resultado', 'exitoso'), 'web');
                ELSIF NEW."activeOrganizationId" IS NOT NULL THEN
                    UPDATE abasto.empresa AS e SET ultima_actividad_en = now()
                      FROM abasto.membresia AS m
                     WHERE m.usuario_id = v_usuario_id AND m.estado = 'activa' AND m.empresa_id::text = NEW."activeOrganizationId"
                       AND e.id = m.empresa_id;
                END IF;
            ELSIF NEW."activeOrganizationId" IS NOT NULL AND NOT v_super
                  AND NEW."activeOrganizationId" IS DISTINCT FROM OLD."activeOrganizationId" THEN
                SELECT (c.valor #>> '{}')::integer INTO v_minutos FROM abasto.configuracion_plataforma c
                 WHERE c.clave = 'actividad_resolucion_minutos' AND c.vigente_desde <= now()
                 ORDER BY c.vigente_desde DESC LIMIT 1;
                UPDATE abasto.empresa AS e SET ultima_actividad_en = now()
                  FROM abasto.membresia AS m
                 WHERE m.usuario_id = v_usuario_id AND m.estado = 'activa' AND m.empresa_id::text = NEW."activeOrganizationId"
                   AND e.id = m.empresa_id
                   AND (e.ultima_actividad_en IS NULL OR e.ultima_actividad_en < now() - make_interval(mins => v_minutos));
            END IF;
            RETURN NULL;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE TRIGGER session_registrar_ingreso AFTER INSERT OR UPDATE OF "activeOrganizationId" ON better_auth.session
          FOR EACH ROW EXECUTE FUNCTION app.registrar_ingreso()
        """
    )
    # El bloqueo se atribuye al sistema: una fila por empresa en que la persona es Administradora y, si es super-admin, una sin
    # empresa. Un intento fallido del super-admin tampoco es una acción suya (decisión 5.5).
    op.execute(
        """
        CREATE FUNCTION app.registrar_bloqueo_ingreso() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
        AS $cuerpo$
        DECLARE
            v_usuario_id uuid;
            v_super boolean;
            v_bloquea boolean;
            v_sube boolean;
        BEGIN
            SELECT u.id, u.es_super_admin INTO v_usuario_id, v_super
              FROM abasto.usuario u WHERE u.auth_user_id = NEW.auth_user_id AND u.eliminado_en IS NULL;
            IF NOT FOUND THEN
                RETURN NULL;
            END IF;
            IF TG_OP = 'INSERT' THEN
                v_bloquea := coalesce(NEW.bloqueado_hasta > now(), false);
                v_sube := NEW.intentos > 0;
            ELSE
                v_bloquea := coalesce(NEW.bloqueado_hasta > now(), false)
                             AND NEW.bloqueado_hasta IS DISTINCT FROM OLD.bloqueado_hasta;
                v_sube := NEW.intentos > OLD.intentos;
            END IF;
            IF v_bloquea THEN
                INSERT INTO abasto.auditoria
                    (empresa_id, actor_usuario_id, actor_tipo, accion, entidad, entidad_id, detalle, canal)
                SELECT d.empresa_id, NULL, 'sistema', 'sesion.bloqueo_por_intentos', 'usuario', v_usuario_id,
                       jsonb_build_object('intentos', NEW.intentos), 'web'
                  FROM (SELECT NULL::uuid AS empresa_id WHERE v_super
                        UNION ALL
                        SELECT m.empresa_id FROM abasto.membresia m
                         WHERE m.usuario_id = v_usuario_id AND m.estado = 'activa' AND m.rol = 'administrador') d;
            END IF;
            IF v_super AND v_sube THEN
                INSERT INTO abasto.auditoria
                    (empresa_id, actor_usuario_id, actor_tipo, accion, entidad, entidad_id, detalle, canal)
                VALUES (NULL, NULL, 'sistema', 'super_admin.inicio_sesion', 'usuario', v_usuario_id,
                        jsonb_build_object('resultado', 'fallido', 'intentos', NEW.intentos), 'web');
            END IF;
            RETURN NULL;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE TRIGGER bloqueo_ingreso_registrar AFTER INSERT OR UPDATE OF intentos, bloqueado_hasta
          ON better_auth.bloqueo_ingreso FOR EACH ROW EXECUTE FUNCTION app.registrar_bloqueo_ingreso()
        """
    )
    for disparador in DISPARADORES:
        op.execute(f"REVOKE EXECUTE ON FUNCTION {disparador} FROM PUBLIC")
    dar_a_la_puerta(op.get_bind(), DISPARADORES)

    # 2. Funciones de puerta (07 §3.3.4). Los GRANT van antes del cambio de dueño: PostgreSQL los conserva al cambiarlo.
    op.execute(
        """
        CREATE FUNCTION app.sesion_vigente(p_sid text) RETURNS TABLE (
            auth_user_id text, organizacion_activa_id text, expira_en timestamptz, reautenticado_en timestamptz, usuario_id uuid
        ) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT s."userId", s."activeOrganizationId", s."expiresAt", s.reautenticado_en, u.id
              FROM better_auth.session s
              LEFT JOIN abasto.usuario u ON u.auth_user_id = s."userId" AND u.eliminado_en IS NULL
             WHERE s.id = p_sid AND s."expiresAt" > now()
        $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.empresas_del_usuario(p_usuario_id uuid) RETURNS TABLE (
            empresa_id uuid, nombre_fantasia text, estado text, rol text
        ) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT e.id, e.nombre_fantasia, e.estado, m.rol
              FROM abasto.membresia m JOIN abasto.empresa e ON e.id = m.empresa_id
             WHERE m.usuario_id = p_usuario_id AND m.estado = 'activa' AND e.estado <> 'eliminada'
             ORDER BY e.nombre_fantasia, e.id
        $cuerpo$
        """
    )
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
    op.execute(
        """
        CREATE FUNCTION app.resolver_acceso_soporte(p_acceso_id uuid, p_usuario_id uuid) RETURNS TABLE (
            empresa_id uuid, alcance text, vence_en timestamptz
        ) LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT a.empresa_id, a.alcance, a.vence_en
              FROM abasto.acceso_soporte a
             WHERE a.id = p_acceso_id AND a.estado = 'autorizado' AND a.vence_en > clock_timestamp()
               AND coalesce((SELECT u.es_super_admin FROM abasto.usuario u
                              WHERE u.id = p_usuario_id AND u.eliminado_en IS NULL), false)
               AND (a.solicitado_por IS NULL OR a.solicitado_por = p_usuario_id)
               AND EXISTS (SELECT 1 FROM abasto.membresia m
                            WHERE m.empresa_id = a.empresa_id AND m.usuario_id = a.autorizado_por
                              AND m.estado = 'activa' AND m.rol = 'administrador')
        $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.preferencias_correo(p_evento text, p_usuario_ids uuid[]) RETURNS TABLE (
            usuario_id uuid, por_correo boolean
        ) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT p.usuario_id, p.por_correo
              FROM abasto.preferencia_aviso p JOIN abasto.usuario u ON u.id = p.usuario_id
             WHERE p.evento = p_evento AND p.usuario_id = ANY (p_usuario_ids) AND u.eliminado_en IS NULL
               AND ((app.empresa_actual() IS NOT NULL
                     AND EXISTS (SELECT 1 FROM abasto.membresia m
                                  WHERE m.usuario_id = p.usuario_id AND m.empresa_id = app.empresa_actual()
                                    AND m.estado = 'activa'))
                    OR (app.es_plataforma() AND u.es_super_admin))
        $cuerpo$
        """
    )
    # Una función SECURITY DEFINER salta la RLS: un error de la API no debe poder renombrar, cerrar ni borrar a otra persona
    # (decisión 5.6). La plataforma (B2) y el borrado de una empresa (trabajador, rol sistema) sí las necesitan sobre otros.
    op.execute(
        """
        CREATE FUNCTION app.cambiar_nombre_usuario(p_usuario_id uuid, p_nombre text) RETURNS void
          LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
        DECLARE
            v_nombre text := btrim(p_nombre);
            v_auth_user_id text;
        BEGIN
            IF p_usuario_id IS DISTINCT FROM app.usuario_actual() THEN
                RAISE EXCEPTION 'CONTEXTO_INVALIDO' USING ERRCODE = 'P0001';
            END IF;
            IF v_nombre IS NULL OR char_length(v_nombre) < 2 OR char_length(v_nombre) > 80 THEN
                RAISE EXCEPTION 'NOMBRE_FUERA_DE_LARGO' USING ERRCODE = '23514';
            END IF;
            SELECT u.auth_user_id INTO v_auth_user_id FROM abasto.usuario u WHERE u.id = p_usuario_id AND u.eliminado_en IS NULL;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'CONTEXTO_INVALIDO' USING ERRCODE = 'P0001';
            END IF;
            UPDATE better_auth."user" SET name = v_nombre, "updatedAt" = now() WHERE id = v_auth_user_id;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.revocar_sesiones_usuario(p_usuario_id uuid) RETURNS integer
          LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
        DECLARE
            v_borradas integer;
        BEGIN
            IF p_usuario_id IS DISTINCT FROM app.usuario_actual()
               AND NOT app.es_plataforma() AND app.rol_actual() <> 'sistema' THEN
                RAISE EXCEPTION 'CONTEXTO_INVALIDO' USING ERRCODE = 'P0001';
            END IF;
            DELETE FROM better_auth.session s USING abasto.usuario u WHERE u.id = p_usuario_id AND s."userId" = u.auth_user_id;
            GET DIAGNOSTICS v_borradas = ROW_COUNT;
            RETURN v_borradas;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.borrar_cuenta_usuario(p_usuario_id uuid) RETURNS boolean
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
            -- La comprobación de "último Administrador" de las membresías desactivadas es diferida y, al confirmar, correría con
            -- el rol de quien llama, que no ve la empresa. Se resuelve aquí, con el rol de la puerta, que sí la ve.
            SET CONSTRAINTS abasto.membresia_exigir_administrador IMMEDIATE;
            SET CONSTRAINTS abasto.membresia_exigir_administrador DEFERRED;
            RETURN true;
        END $cuerpo$
        """
    )
    for firma in FUNCIONES:
        op.execute(f"REVOKE EXECUTE ON FUNCTION {firma} FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.sesion_vigente(text) TO abasto_api")
    op.execute("GRANT EXECUTE ON FUNCTION app.empresas_del_usuario(uuid) TO abasto_api")
    op.execute("GRANT EXECUTE ON FUNCTION app.buscar_invitacion(text) TO abasto_api")
    op.execute("GRANT EXECUTE ON FUNCTION app.resolver_acceso_soporte(uuid, uuid) TO abasto_api")
    op.execute("GRANT EXECUTE ON FUNCTION app.preferencias_correo(text, uuid[]) TO abasto_api, abasto_worker")
    op.execute("GRANT EXECUTE ON FUNCTION app.cambiar_nombre_usuario(uuid, text) TO abasto_api")
    op.execute("GRANT EXECUTE ON FUNCTION app.revocar_sesiones_usuario(uuid) TO abasto_api")
    op.execute("GRANT EXECUTE ON FUNCTION app.borrar_cuenta_usuario(uuid) TO abasto_api, abasto_worker")
    dar_a_la_puerta(op.get_bind(), FUNCIONES)

    # 3. Privilegios de `abasto_puerta`: solo los que usan estas funciones (07 RF-BD-003.CA2). El `SELECT` de `usuario` pasa de
    # tres columnas a la tabla entera: la función de la Tarea 2 sigue leyendo lo mismo y estas leen `auth_user_id` y `correo`.
    op.execute("GRANT USAGE ON SCHEMA app, better_auth TO abasto_puerta")
    op.execute(
        "GRANT EXECUTE ON FUNCTION app.empresa_actual(), app.usuario_actual(), app.rol_actual(), app.es_plataforma() "
        "TO abasto_puerta"
    )
    op.execute("REVOKE SELECT (id, es_super_admin, eliminado_en) ON abasto.usuario FROM abasto_puerta")
    op.execute("GRANT SELECT, INSERT ON abasto.usuario TO abasto_puerta")
    op.execute(
        "GRANT UPDATE (correo, nombre, es_super_admin, terminos_version, terminos_aceptados_en, ultimo_acceso_en, eliminado_en) "
        "ON abasto.usuario TO abasto_puerta"
    )
    op.execute("GRANT SELECT ON abasto.empresa TO abasto_puerta")
    op.execute("GRANT UPDATE (ultima_actividad_en) ON abasto.empresa TO abasto_puerta")
    op.execute("GRANT UPDATE (estado, desactivada_en) ON abasto.membresia TO abasto_puerta")
    op.execute("GRANT SELECT ON abasto.invitacion, abasto.configuracion_plataforma, abasto.transicion_permitida TO abasto_puerta")
    op.execute("GRANT SELECT, DELETE ON abasto.preferencia_aviso TO abasto_puerta")
    op.execute("GRANT INSERT ON abasto.auditoria TO abasto_puerta")
    op.execute('GRANT SELECT, DELETE ON better_auth."user" TO abasto_puerta')
    op.execute('GRANT UPDATE (name, "updatedAt") ON better_auth."user" TO abasto_puerta')
    op.execute("GRANT SELECT, DELETE ON better_auth.session, better_auth.account, better_auth.verification TO abasto_puerta")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON better_auth.organization, better_auth.member TO abasto_puerta")
    op.execute("SET ROLE abasto_owner")


def downgrade() -> None:
    # Se borra como `abasto_migraciones`, miembro de `abasto_owner` y de `abasto_puerta` (decisión 10 de B0).
    op.execute("RESET ROLE")
    op.execute("REVOKE INSERT ON abasto.auditoria FROM abasto_puerta")
    op.execute("REVOKE SELECT, DELETE ON abasto.preferencia_aviso FROM abasto_puerta")
    op.execute(
        "REVOKE SELECT ON abasto.invitacion, abasto.configuracion_plataforma, abasto.transicion_permitida FROM abasto_puerta"
    )
    op.execute("REVOKE UPDATE (estado, desactivada_en) ON abasto.membresia FROM abasto_puerta")
    op.execute("REVOKE UPDATE (ultima_actividad_en) ON abasto.empresa FROM abasto_puerta")
    op.execute("REVOKE SELECT ON abasto.empresa FROM abasto_puerta")
    op.execute(
        "REVOKE UPDATE (correo, nombre, es_super_admin, terminos_version, terminos_aceptados_en, ultimo_acceso_en, eliminado_en) "
        "ON abasto.usuario FROM abasto_puerta"
    )
    op.execute("REVOKE SELECT, INSERT ON abasto.usuario FROM abasto_puerta")
    op.execute("GRANT SELECT (id, es_super_admin, eliminado_en) ON abasto.usuario TO abasto_puerta")
    op.execute('REVOKE SELECT, DELETE ON better_auth."user" FROM abasto_puerta')
    op.execute('REVOKE UPDATE (name, "updatedAt") ON better_auth."user" FROM abasto_puerta')
    op.execute("REVOKE SELECT, DELETE ON better_auth.session, better_auth.account, better_auth.verification FROM abasto_puerta")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON better_auth.organization, better_auth.member FROM abasto_puerta")
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.empresa_actual(), app.usuario_actual(), app.rol_actual(), app.es_plataforma() "
        "FROM abasto_puerta"
    )
    op.execute("REVOKE USAGE ON SCHEMA app, better_auth FROM abasto_puerta")
    op.execute("DROP TRIGGER bloqueo_ingreso_registrar ON better_auth.bloqueo_ingreso")
    op.execute("DROP TRIGGER session_registrar_ingreso ON better_auth.session")
    op.execute("DROP TRIGGER membresia_espejo_miembro ON abasto.membresia")
    op.execute("DROP TRIGGER empresa_espejo_organizacion ON abasto.empresa")
    op.execute('DROP TRIGGER user_espejo_usuario ON better_auth."user"')
    for firma in (*FUNCIONES, *DISPARADORES):
        op.execute(f"DROP FUNCTION {firma}")
    op.execute("SET ROLE abasto_owner")
