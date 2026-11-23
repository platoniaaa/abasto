"""Auditoría de solo inserción, avisos, idempotencia y envíos de correo.

Revision ID: d4b8f1a63c75
Revises: a7c3e91d5b26
Create Date: 2026-11-05 10:00

Tarea 4 del bloque B1 (07 RF-BD-020, RF-BD-021, RF-BD-006.CA6, RF-BD-010 `notificacion`, RF-BD-019 `clave_idempotencia`, RF-BD-031
`envio_correo`; 06 RF-SEG-023). Corre como `abasto_owner` (`SET ROLE` de env.py). Crea `app.prohibir_cambio` y sus disparadores en
`plan` y `configuracion_plataforma`, `app.configuracion_vigente` y `app.plan_vigente`, y las cuatro tablas nuevas con su RLS,
políticas, índices, disparadores y grants. Ninguna función es de puerta (todas `SECURITY INVOKER`). `app.soporte_vigente()` ya
es verdadera en contexto de plataforma desde la Tarea 3 (rama `c`), así que esta revisión no la reemplaza.

Cada sentencia va escrita completa en su `op.execute` (07 RF-BD-027.CA3 y CA7). Los nombres de restricciones e índices siguen
`CONVENCION_DE_NOMBRES` de `modelos/base.py`.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "d4b8f1a63c75"
down_revision: str | Sequence[str] | None = "a7c3e91d5b26"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. `app.prohibir_cambio()` y los disparadores de `plan` y `configuracion_plataforma` (07 RF-BD-020.CA1). Solo la usan
    # disparadores: nadie tiene EXECUTE. `TRUNCATE` no dispara los disparadores por fila y el dueño lo tiene: de ahí el segundo.
    op.execute(
        """
        CREATE FUNCTION app.prohibir_cambio() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $cuerpo$
        BEGIN
          IF TG_OP = 'DELETE' AND current_user = 'abasto_puerta' THEN
            RETURN OLD;
          END IF;
          RAISE EXCEPTION 'TABLA_SOLO_INSERCION' USING ERRCODE = 'P0001', DETAIL = TG_TABLE_NAME || ': ' || TG_OP;
        END $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.prohibir_cambio() FROM PUBLIC")
    op.execute(
        """
        CREATE TRIGGER plan_prohibir_cambio BEFORE UPDATE OR DELETE ON abasto.plan FOR EACH ROW
          EXECUTE FUNCTION app.prohibir_cambio()
        """
    )
    op.execute(
        """
        CREATE TRIGGER plan_prohibir_vaciado BEFORE TRUNCATE ON abasto.plan FOR EACH STATEMENT
          EXECUTE FUNCTION app.prohibir_cambio()
        """
    )
    op.execute(
        """
        CREATE TRIGGER configuracion_plataforma_prohibir_cambio BEFORE UPDATE OR DELETE ON abasto.configuracion_plataforma
          FOR EACH ROW EXECUTE FUNCTION app.prohibir_cambio()
        """
    )
    op.execute(
        """
        CREATE TRIGGER configuracion_plataforma_prohibir_vaciado BEFORE TRUNCATE ON abasto.configuracion_plataforma
          FOR EACH STATEMENT EXECUTE FUNCTION app.prohibir_cambio()
        """
    )

    # 2. Lo vigente se lee con una sola función por tabla versionada (07 RF-BD-020.CA3).
    op.execute(
        """
        CREATE FUNCTION app.configuracion_vigente(p_clave text) RETURNS jsonb
          LANGUAGE sql STABLE SET search_path = '' AS $cuerpo$
          SELECT c.valor FROM abasto.configuracion_plataforma c
          WHERE c.clave = p_clave AND c.vigente_desde <= now() ORDER BY c.vigente_desde DESC LIMIT 1
        $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.plan_vigente(p_codigo text) RETURNS SETOF abasto.plan ROWS 1
          LANGUAGE sql STABLE SET search_path = '' AS $cuerpo$
          SELECT p.* FROM abasto.plan p
          WHERE p.codigo = p_codigo AND p.vigente_desde <= now() ORDER BY p.vigente_desde DESC LIMIT 1
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.configuracion_vigente(text) FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION app.plan_vigente(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.configuracion_vigente(text) TO abasto_api, abasto_worker")
    op.execute("GRANT EXECUTE ON FUNCTION app.plan_vigente(text) TO abasto_api, abasto_worker")

    # 3. `auditoria` (07 RF-BD-021): solo inserción; la leen la empresa o, sin empresa, la plataforma (RF-BD-006.CA6).
    op.execute(
        """
        CREATE TABLE abasto.auditoria (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid DEFAULT app.empresa_actual(),
            instante timestamptz NOT NULL DEFAULT now(),
            actor_usuario_id uuid,
            actor_tipo text NOT NULL,
            acceso_soporte_id uuid,
            accion text NOT NULL,
            entidad text NOT NULL,
            entidad_id uuid,
            antes jsonb,
            despues jsonb,
            detalle jsonb,
            traza_id text,
            canal text NOT NULL,
            CONSTRAINT pk_auditoria PRIMARY KEY (id),
            CONSTRAINT fk_auditoria_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT fk_auditoria_actor_usuario_id_usuario FOREIGN KEY (actor_usuario_id) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_auditoria_empresa_id_acceso_soporte_id_acceso_soporte
                FOREIGN KEY (empresa_id, acceso_soporte_id) REFERENCES abasto.acceso_soporte (empresa_id, id) MATCH SIMPLE,
            CONSTRAINT ck_auditoria_actor_tipo_valido CHECK (actor_tipo IN ('usuario', 'super_admin', 'sistema', 'abastin')),
            CONSTRAINT ck_auditoria_canal_valido CHECK (canal IN ('web', 'trabajador', 'script')),
            CONSTRAINT ck_auditoria_accion_valida CHECK (accion ~ '^[a-z][a-z0-9_]*\\.[a-z0-9_]+$'),
            CONSTRAINT ck_auditoria_sistema_sin_usuario CHECK (actor_tipo <> 'sistema' OR actor_usuario_id IS NULL)
        )
        """
    )
    op.execute("CREATE INDEX ix_auditoria_empresa_id_instante ON abasto.auditoria (empresa_id, instante DESC)")
    op.execute("CREATE INDEX ix_auditoria_empresa_id_entidad_entidad_id ON abasto.auditoria (empresa_id, entidad, entidad_id)")
    op.execute("CREATE INDEX ix_auditoria_actor_usuario_id_instante ON abasto.auditoria (actor_usuario_id, instante DESC)")
    op.execute("ALTER TABLE abasto.auditoria ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.auditoria FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY auditoria_empresa ON abasto.auditoria FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual())) WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY auditoria_plataforma ON abasto.auditoria FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id IS NULL AND (SELECT app.es_plataforma()))
          WITH CHECK (empresa_id IS NULL AND (SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY auditoria_cuenta ON abasto.auditoria FOR INSERT TO abasto_api, abasto_worker
          WITH CHECK (empresa_id IS NULL AND entidad = 'usuario' AND entidad_id = (SELECT app.usuario_actual())
                      AND (SELECT app.acceso_soporte_actual()) IS NULL)
        """
    )
    op.execute(
        """
        CREATE POLICY auditoria_soporte ON abasto.auditoria AS RESTRICTIVE FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente())) WITH CHECK ((SELECT app.soporte_vigente()))
        """
    )
    op.execute(
        """
        CREATE TRIGGER auditoria_prohibir_cambio BEFORE UPDATE OR DELETE ON abasto.auditoria FOR EACH ROW
          EXECUTE FUNCTION app.prohibir_cambio()
        """
    )
    op.execute(
        """
        CREATE TRIGGER auditoria_prohibir_vaciado BEFORE TRUNCATE ON abasto.auditoria FOR EACH STATEMENT
          EXECUTE FUNCTION app.prohibir_cambio()
        """
    )
    op.execute("GRANT SELECT, INSERT ON abasto.auditoria TO abasto_api, abasto_worker")

    # 4. `notificacion` (07 RF-BD-010.CA1; [T] [AI]): la bandeja de avisos. Ni la API ni el trabajador la borran en B1.
    op.execute(
        """
        CREATE TABLE abasto.notificacion (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            usuario_id uuid NOT NULL,
            evento text NOT NULL,
            entidad text,
            entidad_id uuid,
            texto text NOT NULL,
            leida_en timestamptz,
            requiere_correo boolean NOT NULL,
            enviada_por_correo_en timestamptz,
            correo_intentos smallint NOT NULL DEFAULT 0,
            cantidad_agrupada integer NOT NULL DEFAULT 1,
            agrupacion_clave text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_notificacion PRIMARY KEY (id),
            CONSTRAINT fk_notificacion_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT fk_notificacion_usuario_id_usuario FOREIGN KEY (usuario_id) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_notificacion_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT uq_notificacion_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT ck_notificacion_cantidad_agrupada_positiva CHECK (cantidad_agrupada >= 1)
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_notificacion_agrupacion ON abasto.notificacion (empresa_id, usuario_id, evento, agrupacion_clave)
          WHERE agrupacion_clave IS NOT NULL
        """
    )
    op.execute(
        """
        CREATE INDEX ix_notificacion_empresa_id_usuario_id_leida_en_creado_en
          ON abasto.notificacion (empresa_id, usuario_id, leida_en, creado_en DESC)
        """
    )
    op.execute(
        """
        CREATE INDEX ix_notificacion_correo_pendiente ON abasto.notificacion (creado_en)
          WHERE requiere_correo AND enviada_por_correo_en IS NULL
        """
    )
    op.execute("ALTER TABLE abasto.notificacion ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.notificacion FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY notificacion_empresa ON abasto.notificacion
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY notificacion_soporte ON abasto.notificacion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY notificacion_soporte_borra ON abasto.notificacion AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY notificacion_usuario ON abasto.notificacion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (usuario_id = (SELECT app.usuario_actual()) OR (SELECT app.rol_actual()) = 'sistema')
          WITH CHECK (usuario_id = (SELECT app.usuario_actual()) OR (SELECT app.rol_actual()) = 'sistema')
        """
    )
    op.execute(
        """
        CREATE POLICY notificacion_plataforma ON abasto.notificacion FOR ALL TO abasto_api
          USING ((SELECT app.es_plataforma()) AND usuario_id = (SELECT app.usuario_actual()))
          WITH CHECK ((SELECT app.es_plataforma()) AND usuario_id = (SELECT app.usuario_actual()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE (leida_en, texto, cantidad_agrupada) ON abasto.notificacion TO abasto_api")
    op.execute(
        """
        GRANT SELECT, INSERT, UPDATE (leida_en, texto, cantidad_agrupada, enviada_por_correo_en, correo_intentos)
          ON abasto.notificacion TO abasto_worker
        """
    )

    # 5. `clave_idempotencia` (07 RF-BD-019.CA1 y CA2; Esp): la respuesta guardada de una petición repetida. Solo la API.
    op.execute(
        """
        CREATE TABLE abasto.clave_idempotencia (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid DEFAULT app.empresa_actual(),
            usuario_id uuid NOT NULL,
            clave text NOT NULL,
            metodo text NOT NULL,
            ruta text NOT NULL,
            hash_cuerpo text NOT NULL,
            estado text NOT NULL,
            codigo_http smallint,
            respuesta jsonb,
            creado_en timestamptz NOT NULL DEFAULT now(),
            vence_en timestamptz NOT NULL
                DEFAULT (now() + make_interval(hours => (app.configuracion_vigente('idempotencia_vigencia_horas'))::integer)),
            CONSTRAINT pk_clave_idempotencia PRIMARY KEY (id),
            CONSTRAINT fk_clave_idempotencia_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT fk_clave_idempotencia_usuario_id_usuario FOREIGN KEY (usuario_id) REFERENCES abasto.usuario (id),
            CONSTRAINT uq_clave_idempotencia_usuario_id_clave UNIQUE (usuario_id, clave),
            CONSTRAINT ck_clave_idempotencia_estado_valido CHECK (estado IN ('en_curso', 'completada'))
        )
        """
    )
    op.execute("CREATE INDEX ix_clave_idempotencia_vence_en ON abasto.clave_idempotencia (vence_en)")
    op.execute("ALTER TABLE abasto.clave_idempotencia ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.clave_idempotencia FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY clave_idempotencia_usuario ON abasto.clave_idempotencia FOR ALL TO abasto_api
          USING (usuario_id = (SELECT app.usuario_actual()))
          WITH CHECK (usuario_id = (SELECT app.usuario_actual())
                      AND empresa_id IS NOT DISTINCT FROM (SELECT app.empresa_actual()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.clave_idempotencia TO abasto_api")

    # 6. `envio_correo` (07 RF-BD-031.CA1 y CA3; [AE]): el registro de cada correo y su resultado. Lo escribe el trabajador.
    op.execute(
        """
        CREATE TABLE abasto.envio_correo (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid DEFAULT app.empresa_actual(),
            plantilla text NOT NULL,
            entidad text,
            entidad_id uuid,
            destinatario abasto.correo NOT NULL,
            estado text NOT NULL,
            proveedor_mensaje_id text,
            intentos smallint NOT NULL DEFAULT 0,
            ultimo_error text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_envio_correo PRIMARY KEY (id),
            CONSTRAINT fk_envio_correo_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT fk_envio_correo_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_envio_correo_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_envio_correo_estado_valido
                CHECK (estado IN ('en_cola', 'enviado', 'rebotado', 'fallido', 'suprimido_en_pruebas'))
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_envio_correo_empresa_id_entidad_entidad_id ON abasto.envio_correo (empresa_id, entidad, entidad_id)"
    )
    op.execute("CREATE INDEX ix_envio_correo_estado_creado_en ON abasto.envio_correo (estado, creado_en)")
    op.execute("CREATE INDEX ix_envio_correo_proveedor_mensaje_id ON abasto.envio_correo (proveedor_mensaje_id)")
    op.execute("ALTER TABLE abasto.envio_correo ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.envio_correo FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY envio_correo_empresa ON abasto.envio_correo
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY envio_correo_soporte ON abasto.envio_correo AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY envio_correo_soporte_borra ON abasto.envio_correo AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY envio_correo_plataforma ON abasto.envio_correo FOR SELECT TO abasto_api, abasto_worker
          USING (empresa_id IS NULL AND (SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE TRIGGER envio_correo_marcar_actualizacion BEFORE UPDATE ON abasto.envio_correo FOR EACH ROW
          EXECUTE FUNCTION app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER envio_correo_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.envio_correo FOR EACH ROW
          EXECUTE FUNCTION app.validar_transicion()
        """
    )
    op.execute("GRANT SELECT ON abasto.envio_correo TO abasto_api")
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.envio_correo TO abasto_worker")


def downgrade() -> None:
    # Las tablas se llevan sus políticas, grants, índices, restricciones y disparadores. `clave_idempotencia` va antes que
    # `app.configuracion_vigente`, que su valor por defecto nombra.
    op.execute("DROP TABLE abasto.envio_correo")
    op.execute("DROP TABLE abasto.clave_idempotencia")
    op.execute("DROP TABLE abasto.notificacion")
    op.execute("DROP TABLE abasto.auditoria")
    # Los disparadores salen antes de que la bajada de B0 vacíe `plan` y `configuracion_plataforma` con TRUNCATE.
    op.execute("DROP TRIGGER configuracion_plataforma_prohibir_vaciado ON abasto.configuracion_plataforma")
    op.execute("DROP TRIGGER configuracion_plataforma_prohibir_cambio ON abasto.configuracion_plataforma")
    op.execute("DROP TRIGGER plan_prohibir_vaciado ON abasto.plan")
    op.execute("DROP TRIGGER plan_prohibir_cambio ON abasto.plan")
    op.execute("DROP FUNCTION app.plan_vigente(text)")
    op.execute("DROP FUNCTION app.configuracion_vigente(text)")
    op.execute("DROP FUNCTION app.prohibir_cambio()")
