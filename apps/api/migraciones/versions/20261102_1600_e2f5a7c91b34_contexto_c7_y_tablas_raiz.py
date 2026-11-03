"""Contexto C7 en la base, tablas raíz `usuario` y `empresa`, y máquinas de estado.

Revision ID: e2f5a7c91b34
Revises: c8d41f6a0e92
Create Date: 2026-11-02 16:00

Tarea 2 del bloque B1 (07 RF-BD-004, RF-BD-002, RF-BD-006.CA2 y CA5, RF-BD-010; 06 RF-SEG-003, RF-SEG-004). Corre como
`abasto_owner` (`SET ROLE` de env.py). Crea, en este orden: `app.sucursal_permitida` y `app.puede_escribir`; las tablas `usuario`
(sin `empresa_id`, sin `tiene_2fa`: T2-1) y `empresa` con sus CHECK, índices, FK, RLS, políticas y grants; la función de puerta
`app.es_super_admin` (T2-11, a nombre de `abasto_puerta`); `app.fijar_contexto` y `app.validar_transicion`; y los disparadores de
`empresa`. `empresa.corrida_vigente_id` nace sin su FK (T2-2); la política `usuario_de_mi_empresa` la crea la Tarea 3 (T2-3).

Cada sentencia va escrita completa en su `op.execute` (07 RF-BD-027.CA3 y CA7). Los nombres de restricciones e índices siguen
`CONVENCION_DE_NOMBRES` de `modelos/base.py`.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "e2f5a7c91b34"
down_revision: str | Sequence[str] | None = "c8d41f6a0e92"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Funciones de contexto que faltaban (07 RF-BD-004, "Especificación de las funciones de contexto").
    op.execute(
        """
        CREATE FUNCTION app.sucursal_permitida(p uuid) RETURNS boolean LANGUAGE sql STABLE SET search_path = ''
        AS $cuerpo$ SELECT CASE
            WHEN current_setting('app.sucursal_ids', true) = 'todas' THEN true
            WHEN p IS NULL THEN false
            ELSE coalesce(p = ANY (nullif(current_setting('app.sucursal_ids', true), '')::uuid[]), false)
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.puede_escribir() RETURNS boolean LANGUAGE sql STABLE SET search_path = ''
        AS $cuerpo$ SELECT app.rol_actual() <> 'soporte_lectura' $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.sucursal_permitida(uuid) FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION app.puede_escribir() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.sucursal_permitida(uuid) TO abasto_api, abasto_worker")
    op.execute("GRANT EXECUTE ON FUNCTION app.puede_escribir() TO abasto_api, abasto_worker")

    # 2. `usuario`: la persona que entra a Abasto; no lleva empresa_id (07 §3.4.1). Sin disparador de autoría (T2-15).
    op.execute(
        """
        CREATE TABLE abasto.usuario (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            auth_user_id text NOT NULL,
            correo abasto.correo NOT NULL,
            nombre text,
            es_super_admin boolean NOT NULL DEFAULT false,
            ultimo_acceso_en timestamptz,
            terminos_version text,
            terminos_aceptados_en timestamptz,
            ultima_empresa_id uuid,
            creado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            eliminado_en timestamptz,
            correo_cambiado_en timestamptz,
            CONSTRAINT pk_usuario PRIMARY KEY (id),
            CONSTRAINT uq_usuario_auth_user_id UNIQUE (auth_user_id),
            CONSTRAINT uq_usuario_correo UNIQUE (correo)
        )
        """
    )

    # 3. `empresa`: la raíz del aislamiento; su `id` es el `empresa_id` de las demás tablas (07 RF-BD-010).
    op.execute(
        """
        CREATE TABLE abasto.empresa (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            razon_social text,
            nombre_fantasia text NOT NULL,
            rut abasto.rut,
            rubro text,
            estado text NOT NULL DEFAULT 'activa',
            motivo_suspension text,
            motivo_suspension_texto text,
            sistema_ventas text,
            sistema_ventas_detalle text,
            dolor_principal text,
            corrida_vigente_id uuid,
            ultima_actividad_en timestamptz,
            origen_alta text NOT NULL DEFAULT 'autoservicio',
            suspendida_en timestamptz,
            estado_antes_de_eliminar text,
            eliminacion_pedida_en timestamptz,
            eliminacion_pedida_por uuid,
            correo_oc_pausado_en timestamptz,
            eliminacion_pedida_por_tipo text,
            eliminacion_programada_en timestamptz,
            eliminada_en timestamptz,
            contrato_encargo_version text,
            contrato_encargo_aceptado_en timestamptz,
            contrato_encargo_aceptado_por uuid,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_empresa PRIMARY KEY (id),
            CONSTRAINT fk_empresa_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_empresa_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_empresa_eliminacion_pedida_por_usuario
                FOREIGN KEY (eliminacion_pedida_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_empresa_contrato_encargo_aceptado_por_usuario
                FOREIGN KEY (contrato_encargo_aceptado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_empresa_rubro_valido CHECK (rubro IN ('distribuidora', 'ferreteria', 'repuestos', 'otro')),
            CONSTRAINT ck_empresa_estado_valido CHECK (estado IN ('activa', 'suspendida', 'por_eliminar', 'eliminada')),
            CONSTRAINT ck_empresa_motivo_suspension_valido
                CHECK (motivo_suspension IN ('falta_de_pago', 'pedido_del_cliente', 'uso_indebido', 'otro')),
            CONSTRAINT ck_empresa_sistema_ventas_valido
                CHECK (sistema_ventas IN (
                    'bsale', 'defontana', 'nubox', 'laudus', 'softland', 'random', 'manager', 'odoo', 'otro', 'solo_excel')),
            CONSTRAINT ck_empresa_dolor_principal_valido CHECK (dolor_principal IN ('quiebres', 'sobrestock', 'tiempo_pedidos')),
            CONSTRAINT ck_empresa_origen_alta_valido CHECK (origen_alta IN ('autoservicio', 'asistida')),
            CONSTRAINT ck_empresa_estado_antes_de_eliminar_valido CHECK (estado_antes_de_eliminar IN ('activa', 'suspendida')),
            CONSTRAINT ck_empresa_eliminacion_pedida_por_tipo_valido
                CHECK (eliminacion_pedida_por_tipo IN ('administrador', 'super_admin')),
            CONSTRAINT ck_empresa_razon_social_largo CHECK (char_length(razon_social) BETWEEN 2 AND 120),
            CONSTRAINT ck_empresa_nombre_fantasia_largo CHECK (char_length(nombre_fantasia) BETWEEN 2 AND 80),
            CONSTRAINT ck_empresa_sistema_ventas_detalle_largo CHECK (char_length(sistema_ventas_detalle) <= 80),
            CONSTRAINT ck_empresa_por_eliminar_completa
                CHECK (estado <> 'por_eliminar'
                OR (eliminacion_programada_en IS NOT NULL AND estado_antes_de_eliminar IS NOT NULL)),
            CONSTRAINT ck_empresa_programada_solo_por_eliminar
                CHECK (eliminacion_programada_en IS NULL OR estado IN ('por_eliminar', 'eliminada')),
            CONSTRAINT ck_empresa_suspendida_con_motivo CHECK (estado <> 'suspendida' OR motivo_suspension IS NOT NULL),
            CONSTRAINT ck_empresa_motivo_otro_con_texto
                CHECK (motivo_suspension IS DISTINCT FROM 'otro' OR motivo_suspension_texto IS NOT NULL),
            CONSTRAINT ck_empresa_detalle_solo_con_otro CHECK (sistema_ventas_detalle IS NULL OR sistema_ventas = 'otro')
        )
        """
    )
    op.execute("CREATE INDEX ix_empresa_estado ON abasto.empresa (estado)")
    op.execute("CREATE INDEX ix_empresa_ultima_actividad_en ON abasto.empresa (ultima_actividad_en)")
    op.execute("CREATE INDEX ix_empresa_rut ON abasto.empresa (rut) WHERE estado <> 'eliminada'")

    # 4. FK que cierran el ciclo con `empresa` y las que la decisión 2 de B0 dejó para B1 (T2-16).
    op.execute(
        "ALTER TABLE abasto.usuario ADD CONSTRAINT fk_usuario_ultima_empresa_id_empresa "
        "FOREIGN KEY (ultima_empresa_id) REFERENCES abasto.empresa (id)"
    )
    op.execute(
        "ALTER TABLE abasto.plan ADD CONSTRAINT fk_plan_creado_por_usuario "
        "FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id)"
    )
    op.execute(
        "ALTER TABLE abasto.configuracion_plataforma ADD CONSTRAINT fk_configuracion_plataforma_creado_por_usuario "
        "FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id)"
    )
    op.execute(
        "ALTER TABLE abasto.feriado ADD CONSTRAINT fk_feriado_creado_por_usuario "
        "FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id)"
    )
    op.execute(
        "ALTER TABLE abasto.feriado ADD CONSTRAINT fk_feriado_actualizado_por_usuario "
        "FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id)"
    )

    # 5. RLS y políticas Esp (07 RF-BD-006, RF-BD-006.CA2 y CA5). `usuario_de_mi_empresa` la crea la Tarea 3 (T2-3).
    op.execute("ALTER TABLE abasto.empresa ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.empresa FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.usuario ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.usuario FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY empresa_empresa ON abasto.empresa FOR ALL TO abasto_api, abasto_worker
          USING (id = (SELECT app.empresa_actual())) WITH CHECK (id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY empresa_plataforma ON abasto.empresa FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY empresa_soporte_inserta ON abasto.empresa AS RESTRICTIVE FOR INSERT TO abasto_api, abasto_worker
          WITH CHECK ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY empresa_soporte_cambia ON abasto.empresa AS RESTRICTIVE FOR UPDATE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir())) WITH CHECK ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY usuario_propio ON abasto.usuario FOR SELECT TO abasto_api, abasto_worker
          USING (id = (SELECT app.usuario_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY usuario_plataforma ON abasto.usuario FOR SELECT TO abasto_api, abasto_worker
          USING ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY usuario_actualiza_propio ON abasto.usuario FOR UPDATE TO abasto_api
          USING (id = (SELECT app.usuario_actual())) WITH CHECK (id = (SELECT app.usuario_actual()))
        """
    )

    # 6. Grants (RF-BD-006.CA2 y CA5; T2-15): ningún DELETE; la API solo actualiza cuatro columnas de `usuario`.
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.empresa TO abasto_api")
    op.execute("GRANT SELECT ON abasto.empresa TO abasto_worker")
    op.execute("GRANT SELECT ON abasto.usuario TO abasto_api, abasto_worker")
    op.execute(
        "GRANT UPDATE (ultimo_acceso_en, ultima_empresa_id, terminos_version, terminos_aceptados_en) "
        "ON abasto.usuario TO abasto_api"
    )

    # 7. Función de puerta `app.es_super_admin` (07 §3.3.4; T2-11). PostgreSQL exige CREATE en `app` para ser dueño de una
    # función nueva: `abasto_puerta` lo recibe solo mientras se crea, y se le quita al terminar.
    op.execute("GRANT USAGE ON SCHEMA abasto TO abasto_puerta")
    op.execute("GRANT SELECT (id, es_super_admin, eliminado_en) ON abasto.usuario TO abasto_puerta")
    op.execute("GRANT USAGE, CREATE ON SCHEMA app TO abasto_puerta")
    op.execute("RESET ROLE")
    op.execute("SET ROLE abasto_puerta")
    op.execute("ALTER DEFAULT PRIVILEGES FOR ROLE abasto_puerta REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC")
    op.execute(
        """
        CREATE FUNCTION app.es_super_admin(p_usuario_id uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = ''
        AS $cuerpo$ SELECT coalesce((SELECT u.es_super_admin FROM abasto.usuario u
                                      WHERE u.id = p_usuario_id AND u.eliminado_en IS NULL), false) $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.es_super_admin(uuid) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.es_super_admin(uuid) TO abasto_api, abasto_worker")
    op.execute("SET ROLE abasto_owner")
    op.execute("REVOKE USAGE, CREATE ON SCHEMA app FROM abasto_puerta")

    # 8. `app.fijar_contexto` (07 RF-BD-004.CA1 a CA5; T2-5). Ante la primera falla aborta con P0001 y CONTEXTO_INVALIDO; el
    # DETAIL nombra la regla, nunca un valor.
    op.execute(
        """
        CREATE FUNCTION app.fijar_contexto(
            p_empresa_id uuid, p_usuario_id uuid, p_rol text, p_sucursal_ids text,
            p_acceso_soporte_id uuid, p_es_plataforma boolean, p_actor_tipo text, p_solicitud_id text
        ) RETURNS void LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path = ''
        AS $cuerpo$
        DECLARE
            v_lista uuid[];
            v_sucursales text;
        BEGIN
            IF p_rol IS NULL OR p_rol NOT IN ('administrador', 'comprador', 'encargado_sucursal', 'soporte_lectura',
                                               'soporte_escritura', 'sistema', 'plataforma', 'usuario') THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'rol nulo o desconocido';
            END IF;
            IF p_es_plataforma IS NULL THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'es_plataforma nulo';
            END IF;
            IF p_es_plataforma AND p_empresa_id IS NOT NULL THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'plataforma con empresa';
            END IF;
            IF p_rol = 'plataforma' AND NOT p_es_plataforma THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'rol plataforma sin es_plataforma';
            END IF;
            IF p_es_plataforma AND p_rol NOT IN ('plataforma', 'sistema') THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'es_plataforma con un rol que no es de plataforma';
            END IF;
            IF p_rol IN ('soporte_lectura', 'soporte_escritura') AND p_acceso_soporte_id IS NULL THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'rol de soporte sin acceso de soporte';
            END IF;
            IF p_acceso_soporte_id IS NOT NULL AND p_rol NOT IN ('soporte_lectura', 'soporte_escritura') THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'acceso de soporte con un rol que no es de soporte';
            END IF;
            IF p_rol = 'usuario' AND p_empresa_id IS NOT NULL THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'rol usuario con empresa';
            END IF;
            IF p_rol IN ('administrador', 'comprador', 'encargado_sucursal', 'soporte_lectura', 'soporte_escritura')
               AND p_empresa_id IS NULL THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'rol de empresa sin empresa';
            END IF;
            IF p_rol = 'sistema' AND p_empresa_id IS NULL AND NOT p_es_plataforma THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'rol sistema sin empresa ni plataforma';
            END IF;
            IF p_empresa_id IS NOT NULL AND p_rol NOT IN ('soporte_lectura', 'soporte_escritura', 'sistema')
               AND app.es_super_admin(p_usuario_id) THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'super-admin con un rol de empresa';
            END IF;
            IF p_actor_tipo IS NULL OR p_actor_tipo NOT IN ('usuario', 'super_admin', 'sistema', 'abastin') THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'actor_tipo nulo o desconocido';
            END IF;
            IF p_solicitud_id IS NULL OR p_solicitud_id = '' THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'solicitud_id nulo o vacío';
            END IF;
            IF p_sucursal_ids IS NULL THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                    DETAIL = 'sucursal_ids nulo';
            END IF;
            IF p_sucursal_ids = 'todas' THEN
                IF p_rol = 'encargado_sucursal' THEN
                    RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                        DETAIL = 'encargado con todas las sucursales';
                END IF;
                v_sucursales := 'todas';
            ELSE
                IF p_rol <> 'encargado_sucursal' THEN
                    RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                        DETAIL = 'lista de sucursales con un rol que no es encargado';
                END IF;
                BEGIN
                    v_lista := p_sucursal_ids::uuid[];
                EXCEPTION WHEN invalid_text_representation THEN
                    RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                        DETAIL = 'lista de sucursales mal formada';
                END;
                IF coalesce(array_ndims(v_lista), 1) > 1 OR array_position(v_lista, NULL) IS NOT NULL THEN
                    RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'CONTEXTO_INVALIDO',
                        DETAIL = 'lista de sucursales mal formada';
                END IF;
                v_sucursales := v_lista::text;
            END IF;
            PERFORM set_config('app.empresa_id', coalesce(p_empresa_id::text, ''), true);
            PERFORM set_config('app.usuario_id', coalesce(p_usuario_id::text, ''), true);
            PERFORM set_config('app.rol', p_rol, true);
            PERFORM set_config('app.sucursal_ids', v_sucursales, true);
            PERFORM set_config('app.acceso_soporte_id', coalesce(p_acceso_soporte_id::text, ''), true);
            PERFORM set_config('app.es_plataforma', CASE WHEN p_es_plataforma THEN 'si' ELSE '' END, true);
            PERFORM set_config('app.actor_tipo', p_actor_tipo, true);
            PERFORM set_config('app.solicitud_id', p_solicitud_id, true);
        END
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.fijar_contexto(uuid, uuid, text, text, uuid, boolean, text, text) FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION app.fijar_contexto(uuid, uuid, text, text, uuid, boolean, text, text) "
        "TO abasto_api, abasto_worker"
    )

    # 9. `app.validar_transicion()` (07 RF-BD-002; T2-8): disparador genérico; la entidad es el nombre de la tabla.
    op.execute(
        """
        CREATE FUNCTION app.validar_transicion() RETURNS trigger LANGUAGE plpgsql SET search_path = ''
        AS $cuerpo$
        DECLARE
            v_desde text := CASE WHEN TG_OP = 'INSERT' THEN '_nueva' ELSE OLD.estado END;
        BEGIN
            IF TG_OP = 'UPDATE' AND OLD.estado IS NOT DISTINCT FROM NEW.estado THEN
                RETURN NEW;  -- 07 RF-BD-002.CA5
            END IF;
            IF NOT EXISTS (SELECT 1 FROM abasto.transicion_permitida t
                            WHERE t.entidad = TG_TABLE_NAME AND t.desde = v_desde AND t.hacia = NEW.estado) THEN
                RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'TRANSICION_NO_PERMITIDA',
                    DETAIL = format('%s: %s → %s', TG_TABLE_NAME, v_desde, NEW.estado);
            END IF;
            RETURN NEW;
        END
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.validar_transicion() FROM PUBLIC")

    # 10. Disparadores de `empresa`.
    op.execute(
        "CREATE TRIGGER empresa_marcar_actualizacion BEFORE UPDATE ON abasto.empresa "
        "FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute(
        "CREATE TRIGGER empresa_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.empresa "
        "FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER empresa_validar_transicion ON abasto.empresa")
    op.execute("DROP TRIGGER empresa_marcar_actualizacion ON abasto.empresa")
    op.execute("DROP FUNCTION app.validar_transicion()")
    op.execute("DROP FUNCTION app.fijar_contexto(uuid, uuid, text, text, uuid, boolean, text, text)")

    # `app.es_super_admin` es de `abasto_puerta`: se borra con ese rol (`abasto_migraciones` es miembro, decisión 10 de B0).
    op.execute("GRANT USAGE ON SCHEMA app TO abasto_puerta")
    op.execute("RESET ROLE")
    op.execute("SET ROLE abasto_puerta")
    op.execute("DROP FUNCTION app.es_super_admin(uuid)")
    op.execute("ALTER DEFAULT PRIVILEGES FOR ROLE abasto_puerta GRANT EXECUTE ON FUNCTIONS TO PUBLIC")
    op.execute("SET ROLE abasto_owner")
    op.execute("REVOKE USAGE ON SCHEMA app FROM abasto_puerta")
    op.execute("REVOKE SELECT (id, es_super_admin, eliminado_en) ON abasto.usuario FROM abasto_puerta")
    op.execute("REVOKE USAGE ON SCHEMA abasto FROM abasto_puerta")

    op.execute("ALTER TABLE abasto.feriado DROP CONSTRAINT fk_feriado_actualizado_por_usuario")
    op.execute("ALTER TABLE abasto.feriado DROP CONSTRAINT fk_feriado_creado_por_usuario")
    op.execute("ALTER TABLE abasto.configuracion_plataforma DROP CONSTRAINT fk_configuracion_plataforma_creado_por_usuario")
    op.execute("ALTER TABLE abasto.plan DROP CONSTRAINT fk_plan_creado_por_usuario")
    op.execute("ALTER TABLE abasto.usuario DROP CONSTRAINT fk_usuario_ultima_empresa_id_empresa")

    # Las tablas se llevan sus políticas, grants, índices y restricciones.
    op.execute("DROP TABLE abasto.empresa")
    op.execute("DROP TABLE abasto.usuario")

    op.execute("DROP FUNCTION app.puede_escribir()")
    op.execute("DROP FUNCTION app.sucursal_permitida(uuid)")
