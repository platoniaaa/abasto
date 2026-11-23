# ruff: noqa: E501 -- cada sentencia SQL va completa
"""ciclo_oc_recepciones_y_conversaciones

Revision ID: a41e7c2b9d03
Revises: 7b2c4d9e1f30
Create Date: 2026-11-13 10:00:00

El ciclo completo de la orden de compra de 00 §6.1 (aprobación, envío, recepción total o parcial y cierre), las tablas `recepcion` y
`recepcion_linea` de 07 RF-BD-014, y las conversaciones de Abastin con su consumo de IA (07 RF-BD-016: `conversacion`, `mensaje` y
`consumo_ia`, este último de solo inserción). Las transiciones ya están sembradas en `transicion_permitida`.

Diferencia con 07 que queda marcada: la línea guarda `cantidad` en unidades base (el prototipo no tiene unidades de compra ni
`factor`), así que `saldo` se calcula sobre `cantidad`. TODO(definitiva): `cantidad_unidades_compra × factor` (RF-BD-014.CA2).

Corre como `abasto_owner` (`SET ROLE` de env.py). Cada sentencia va escrita completa en su `op.execute` (07 RF-BD-027.CA3 y CA7).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a41e7c2b9d03"
down_revision: str | Sequence[str] | None = "7b2c4d9e1f30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. `orden_compra`: los estados de 00 §6.1 y los datos de la aprobación, el envío y el cierre.
    op.execute("ALTER TABLE abasto.orden_compra DROP CONSTRAINT ck_orden_compra_estado_valido")
    op.execute(
        """
        ALTER TABLE abasto.orden_compra
            ADD CONSTRAINT ck_orden_compra_estado_valido CHECK (estado IN ('borrador', 'por_aprobar', 'aprobada', 'enviada', 'recepcion_parcial', 'cerrada', 'cerrada_con_faltante', 'anulada')) NOT VALID,
            ADD COLUMN medio_envio text,
            ADD COLUMN aprobada_por uuid,
            ADD COLUMN aprobada_en timestamptz,
            ADD COLUMN cerrada_en timestamptz,
            ADD COLUMN motivo_rechazo text,
            ADD COLUMN motivo_cierre_texto text,
            ADD CONSTRAINT ck_orden_compra_medio_envio_valido CHECK (medio_envio IN ('pdf', 'excel', 'correo', 'externo')),
            ADD CONSTRAINT fk_orden_compra_aprobada_por_usuario FOREIGN KEY (aprobada_por) REFERENCES abasto.usuario (id)
        """
    )
    op.execute("ALTER TABLE abasto.orden_compra VALIDATE CONSTRAINT ck_orden_compra_estado_valido")
    op.execute(
        """
        CREATE INDEX ix_orden_compra_empresa_id_sucursal_destino_id_estado ON abasto.orden_compra (empresa_id, sucursal_destino_id, estado)
        """
    )

    # 2. `orden_compra_linea`: lo recibido (lo suma el disparador de `recepcion_linea`), lo cancelado y el saldo calculado.
    op.execute(
        """
        ALTER TABLE abasto.orden_compra_linea
            ADD COLUMN cantidad_recibida abasto.cantidad NOT NULL DEFAULT 0,
            ADD COLUMN cantidad_cancelada abasto.cantidad NOT NULL DEFAULT 0,
            ADD COLUMN saldo abasto.cantidad GENERATED ALWAYS AS (greatest(0, cantidad - cantidad_recibida - cantidad_cancelada)) STORED NOT NULL,
            ADD CONSTRAINT ck_orden_compra_linea_recibida_no_negativa CHECK (cantidad_recibida >= 0),
            ADD CONSTRAINT ck_orden_compra_linea_cancelada_dentro_del_saldo CHECK (cantidad_cancelada >= 0 AND cantidad_cancelada <= greatest(0, cantidad - cantidad_recibida))
        """
    )

    # 3. `recepcion` y `recepcion_linea` (07 RF-BD-014), con RLS E, Sp y S (la recepción) y E, Sp y H (sus líneas).
    op.execute(
        """
        CREATE TABLE abasto.recepcion (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            orden_compra_id uuid NOT NULL,
            sucursal_id uuid NOT NULL,
            fecha_recepcion date NOT NULL,
            origen text NOT NULL DEFAULT 'marcada',
            registrada_por uuid,
            numero_documento text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_recepcion PRIMARY KEY (id),
            CONSTRAINT fk_recepcion_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_recepcion_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_recepcion_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_recepcion_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_recepcion_registrada_por_usuario FOREIGN KEY (registrada_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_recepcion_empresa_id_orden_compra_id_orden_compra FOREIGN KEY (empresa_id, orden_compra_id) REFERENCES abasto.orden_compra (empresa_id, id),
            CONSTRAINT fk_recepcion_empresa_id_sucursal_id_sucursal FOREIGN KEY (empresa_id, sucursal_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT ck_recepcion_origen_valido CHECK (origen IN ('marcada', 'inferida_confirmada', 'carga'))
        )
        """
    )
    op.execute("CREATE INDEX ix_recepcion_empresa_id_orden_compra_id ON abasto.recepcion (empresa_id, orden_compra_id)")
    op.execute(
        "CREATE INDEX ix_recepcion_empresa_id_sucursal_id_fecha_recepcion ON abasto.recepcion (empresa_id, sucursal_id, fecha_recepcion)"
    )
    op.execute(
        """
        CREATE TABLE abasto.recepcion_linea (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            recepcion_id uuid NOT NULL,
            orden_compra_linea_id uuid NOT NULL,
            producto_id uuid NOT NULL,
            cantidad abasto.cantidad NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_recepcion_linea PRIMARY KEY (id),
            CONSTRAINT fk_recepcion_linea_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_recepcion_linea_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_recepcion_linea_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_recepcion_linea_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_recepcion_linea_empresa_id_recepcion_id_recepcion FOREIGN KEY (empresa_id, recepcion_id) REFERENCES abasto.recepcion (empresa_id, id),
            CONSTRAINT fk_recepcion_linea_empresa_id_orden_compra_linea_id_orden_compra_linea FOREIGN KEY (empresa_id, orden_compra_linea_id) REFERENCES abasto.orden_compra_linea (empresa_id, id),
            CONSTRAINT fk_recepcion_linea_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT uq_recepcion_linea_recepcion_id_orden_compra_linea_id UNIQUE (recepcion_id, orden_compra_linea_id),
            CONSTRAINT ck_recepcion_linea_cantidad_positiva CHECK (cantidad > 0)
        )
        """
    )
    # CA6: la recepción va a la sucursal de destino de su OC; la línea, al producto de su línea de OC.
    op.execute(
        """
        CREATE FUNCTION app.validar_recepcion() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $cuerpo$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM abasto.orden_compra o WHERE o.id = NEW.orden_compra_id AND o.sucursal_destino_id = NEW.sucursal_id) THEN
                RAISE EXCEPTION 'RECEPCION_SUCURSAL_DISTINTA' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.validar_recepcion() FROM PUBLIC")
    op.execute(
        """
        CREATE TRIGGER recepcion_validar BEFORE INSERT OR UPDATE OF orden_compra_id, sucursal_id ON abasto.recepcion FOR EACH ROW
            EXECUTE FUNCTION app.validar_recepcion()
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.validar_recepcion_linea() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $cuerpo$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM abasto.orden_compra_linea l JOIN abasto.recepcion r ON r.orden_compra_id = l.orden_compra_id
                            WHERE l.id = NEW.orden_compra_linea_id AND r.id = NEW.recepcion_id AND l.producto_id = NEW.producto_id) THEN
                RAISE EXCEPTION 'RECEPCION_LINEA_DISTINTA' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.validar_recepcion_linea() FROM PUBLIC")
    op.execute(
        """
        CREATE TRIGGER recepcion_linea_validar BEFORE INSERT OR UPDATE ON abasto.recepcion_linea FOR EACH ROW
            EXECUTE FUNCTION app.validar_recepcion_linea()
        """
    )
    # CA3: `cantidad_recibida` es siempre la suma de sus recepciones, en la misma transacción.
    op.execute(
        """
        CREATE FUNCTION app.sumar_recibido() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $cuerpo$
        DECLARE
            v_linea uuid := CASE WHEN TG_OP = 'DELETE' THEN OLD.orden_compra_linea_id ELSE NEW.orden_compra_linea_id END;
        BEGIN
            UPDATE abasto.orden_compra_linea l
               SET cantidad_recibida = coalesce((SELECT sum(x.cantidad) FROM abasto.recepcion_linea x WHERE x.orden_compra_linea_id = v_linea), 0)
             WHERE l.id = v_linea;
            IF TG_OP = 'UPDATE' AND OLD.orden_compra_linea_id <> NEW.orden_compra_linea_id THEN
                UPDATE abasto.orden_compra_linea l
                   SET cantidad_recibida = coalesce((SELECT sum(x.cantidad) FROM abasto.recepcion_linea x WHERE x.orden_compra_linea_id = OLD.orden_compra_linea_id), 0)
                 WHERE l.id = OLD.orden_compra_linea_id;
            END IF;
            RETURN NULL;
        END $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.sumar_recibido() FROM PUBLIC")
    op.execute(
        """
        CREATE TRIGGER recepcion_linea_sumar_recibido AFTER INSERT OR UPDATE OR DELETE ON abasto.recepcion_linea FOR EACH ROW
            EXECUTE FUNCTION app.sumar_recibido()
        """
    )
    op.execute("ALTER TABLE abasto.recepcion ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.recepcion FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY recepcion_empresa ON abasto.recepcion
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY recepcion_soporte ON abasto.recepcion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY recepcion_soporte_borra ON abasto.recepcion AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE TRIGGER recepcion_marcar_actualizacion BEFORE UPDATE ON abasto.recepcion FOR EACH ROW EXECUTE FUNCTION
            app.marcar_actualizacion()
        """
    )
    op.execute("ALTER TABLE abasto.recepcion_linea ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.recepcion_linea FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY recepcion_linea_empresa ON abasto.recepcion_linea
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY recepcion_linea_soporte ON abasto.recepcion_linea AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY recepcion_linea_soporte_borra ON abasto.recepcion_linea AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE TRIGGER recepcion_linea_marcar_actualizacion BEFORE UPDATE ON abasto.recepcion_linea FOR EACH ROW EXECUTE FUNCTION
            app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE POLICY recepcion_sucursal ON abasto.recepcion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (app.sucursal_permitida(sucursal_id))
          WITH CHECK (app.sucursal_permitida(sucursal_id))
        """
    )
    op.execute(
        """
        CREATE POLICY recepcion_linea_padre ON abasto.recepcion_linea AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (EXISTS (SELECT 1 FROM abasto.recepcion r WHERE r.id = recepcion_id))
          WITH CHECK (EXISTS (SELECT 1 FROM abasto.recepcion r WHERE r.id = recepcion_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.recepcion TO abasto_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.recepcion_linea TO abasto_api")
    op.execute("GRANT SELECT ON abasto.recepcion, abasto.recepcion_linea TO abasto_worker")

    # 4. Abastin: `conversacion` (E, Sp, Uc, Ns), `mensaje` (E, Sp, H, Ns) y `consumo_ia` (E, Sp; solo inserción).
    op.execute(
        """
        CREATE TABLE abasto.conversacion (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            usuario_id uuid NOT NULL DEFAULT app.usuario_actual(),
            canal text NOT NULL DEFAULT 'web',
            tipo text NOT NULL DEFAULT 'asesor',
            estado text NOT NULL DEFAULT 'abierta',
            titulo text,
            contexto_pagina jsonb,
            instrucciones_version text NOT NULL,
            herramientas_version text NOT NULL,
            ultima_actividad_en timestamptz NOT NULL DEFAULT now(),
            cerrada_en timestamptz,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_conversacion PRIMARY KEY (id),
            CONSTRAINT fk_conversacion_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_conversacion_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_conversacion_usuario_id_usuario FOREIGN KEY (usuario_id) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_conversacion_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_conversacion_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_conversacion_canal_valido CHECK (canal IN ('web')),
            CONSTRAINT ck_conversacion_tipo_valido CHECK (tipo IN ('onboarding', 'asesor', 'carga')),
            CONSTRAINT ck_conversacion_estado_valido CHECK (estado IN ('abierta', 'cerrada'))
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_conversacion_empresa_id_usuario_id_ultima_actividad_en ON abasto.conversacion (empresa_id, usuario_id, ultima_actividad_en DESC)
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.consumo_ia (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            usuario_id uuid,
            conversacion_id uuid,
            funcion text NOT NULL,
            modelo text NOT NULL,
            tokens_entrada integer NOT NULL,
            tokens_salida integer NOT NULL,
            tokens_cache_lectura integer NOT NULL DEFAULT 0,
            tokens_cache_escritura integer NOT NULL DEFAULT 0,
            intento smallint NOT NULL DEFAULT 1,
            stop_reason text,
            costo_usd_estimado numeric(12, 6) NOT NULL,
            id_solicitud_proveedor text,
            instante timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_consumo_ia PRIMARY KEY (id),
            CONSTRAINT fk_consumo_ia_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_consumo_ia_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_consumo_ia_usuario_id_usuario FOREIGN KEY (usuario_id) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_consumo_ia_empresa_id_conversacion_id_conversacion FOREIGN KEY (empresa_id, conversacion_id) REFERENCES abasto.conversacion (empresa_id, id),
            CONSTRAINT ck_consumo_ia_funcion_valida CHECK (funcion IN ('onboarding', 'asesor', 'mapeo', 'carga')),
            CONSTRAINT ck_consumo_ia_tokens_no_negativos CHECK (tokens_entrada >= 0 AND tokens_salida >= 0 AND tokens_cache_lectura >= 0 AND tokens_cache_escritura >= 0),
            CONSTRAINT ck_consumo_ia_intento_positivo CHECK (intento >= 1),
            CONSTRAINT ck_consumo_ia_costo_no_negativo CHECK (costo_usd_estimado >= 0)
        )
        """
    )
    op.execute("CREATE INDEX ix_consumo_ia_empresa_id_instante ON abasto.consumo_ia (empresa_id, instante)")
    op.execute(
        """
        CREATE TABLE abasto.mensaje (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            conversacion_id uuid NOT NULL,
            rol text NOT NULL,
            contenido text,
            herramienta text,
            datos jsonb,
            es_error boolean NOT NULL DEFAULT false,
            contenido_borrado_en timestamptz,
            consumo_ia_id uuid,
            mensaje_cliente_id uuid,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_mensaje PRIMARY KEY (id),
            CONSTRAINT fk_mensaje_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_mensaje_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_mensaje_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_mensaje_empresa_id_conversacion_id_conversacion FOREIGN KEY (empresa_id, conversacion_id) REFERENCES abasto.conversacion (empresa_id, id),
            CONSTRAINT fk_mensaje_empresa_id_consumo_ia_id_consumo_ia FOREIGN KEY (empresa_id, consumo_ia_id) REFERENCES abasto.consumo_ia (empresa_id, id),
            CONSTRAINT ck_mensaje_rol_valido CHECK (rol IN ('usuario', 'abastin', 'herramienta', 'sistema')),
            CONSTRAINT ck_mensaje_herramienta_con_nombre CHECK (rol <> 'herramienta' OR herramienta IS NOT NULL)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_mensaje_empresa_id_conversacion_id_creado_en ON abasto.mensaje (empresa_id, conversacion_id, creado_en)"
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_mensaje_conversacion_id_mensaje_cliente_id ON abasto.mensaje (conversacion_id, mensaje_cliente_id) WHERE mensaje_cliente_id IS NOT NULL
        """
    )
    op.execute("ALTER TABLE abasto.conversacion ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.conversacion FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY conversacion_empresa ON abasto.conversacion
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY conversacion_soporte ON abasto.conversacion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY conversacion_soporte_borra ON abasto.conversacion AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("ALTER TABLE abasto.mensaje ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.mensaje FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY mensaje_empresa ON abasto.mensaje
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY mensaje_soporte ON abasto.mensaje AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY mensaje_soporte_borra ON abasto.mensaje AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("ALTER TABLE abasto.consumo_ia ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.consumo_ia FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY consumo_ia_empresa ON abasto.consumo_ia
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY consumo_ia_soporte ON abasto.consumo_ia AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY consumo_ia_soporte_borra ON abasto.consumo_ia AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY conversacion_ns_inserta ON abasto.conversacion AS RESTRICTIVE
          FOR INSERT TO abasto_api, abasto_worker
          WITH CHECK ((SELECT app.rol_actual()) NOT IN ('soporte_lectura', 'soporte_escritura'))
        """
    )
    op.execute(
        """
        CREATE POLICY conversacion_ns_cambia ON abasto.conversacion AS RESTRICTIVE
          FOR UPDATE TO abasto_api, abasto_worker
          USING ((SELECT app.rol_actual()) NOT IN ('soporte_lectura', 'soporte_escritura'))
        """
    )
    op.execute(
        """
        CREATE POLICY conversacion_ns_borra ON abasto.conversacion AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.rol_actual()) NOT IN ('soporte_lectura', 'soporte_escritura'))
        """
    )
    op.execute(
        """
        CREATE POLICY mensaje_ns_inserta ON abasto.mensaje AS RESTRICTIVE
          FOR INSERT TO abasto_api, abasto_worker
          WITH CHECK ((SELECT app.rol_actual()) NOT IN ('soporte_lectura', 'soporte_escritura'))
        """
    )
    op.execute(
        """
        CREATE POLICY mensaje_ns_cambia ON abasto.mensaje AS RESTRICTIVE
          FOR UPDATE TO abasto_api, abasto_worker
          USING ((SELECT app.rol_actual()) NOT IN ('soporte_lectura', 'soporte_escritura'))
        """
    )
    op.execute(
        """
        CREATE POLICY mensaje_ns_borra ON abasto.mensaje AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.rol_actual()) NOT IN ('soporte_lectura', 'soporte_escritura'))
        """
    )
    op.execute(
        """
        CREATE POLICY conversacion_usuario ON abasto.conversacion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (usuario_id = (SELECT app.usuario_actual())
                 OR (SELECT app.rol_actual()) IN ('sistema', 'soporte_lectura', 'soporte_escritura'))
          WITH CHECK (usuario_id = (SELECT app.usuario_actual()) OR (SELECT app.rol_actual()) = 'sistema')
        """
    )
    op.execute(
        """
        CREATE POLICY mensaje_padre ON abasto.mensaje AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (EXISTS (SELECT 1 FROM abasto.conversacion c WHERE c.id = conversacion_id))
          WITH CHECK (EXISTS (SELECT 1 FROM abasto.conversacion c WHERE c.id = conversacion_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.conversacion TO abasto_api")
    op.execute("GRANT SELECT, INSERT ON abasto.mensaje TO abasto_api")
    op.execute("GRANT UPDATE (contenido, datos, contenido_borrado_en) ON abasto.mensaje TO abasto_api")
    op.execute("GRANT SELECT, INSERT ON abasto.consumo_ia TO abasto_api")
    op.execute("GRANT SELECT ON abasto.conversacion, abasto.mensaje, abasto.consumo_ia TO abasto_worker")
    op.execute(
        """
        CREATE TRIGGER conversacion_marcar_actualizacion BEFORE UPDATE ON abasto.conversacion FOR EACH ROW EXECUTE FUNCTION
            app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER conversacion_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.conversacion FOR EACH ROW
            EXECUTE FUNCTION app.validar_transicion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER consumo_ia_prohibir_cambio BEFORE UPDATE OR DELETE ON abasto.consumo_ia FOR EACH ROW
          EXECUTE FUNCTION app.prohibir_cambio()
        """
    )
    op.execute(
        """
        CREATE TRIGGER consumo_ia_prohibir_vaciado BEFORE TRUNCATE ON abasto.consumo_ia FOR EACH STATEMENT
          EXECUTE FUNCTION app.prohibir_cambio()
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE abasto.mensaje")
    op.execute("DROP TABLE abasto.consumo_ia")
    op.execute("DROP TABLE abasto.conversacion")
    op.execute("DROP TABLE abasto.recepcion_linea")
    op.execute("DROP TABLE abasto.recepcion")
    op.execute("DROP FUNCTION app.sumar_recibido()")
    op.execute("DROP FUNCTION app.validar_recepcion_linea()")
    op.execute("DROP FUNCTION app.validar_recepcion()")
    op.execute("DROP INDEX abasto.ix_orden_compra_empresa_id_sucursal_destino_id_estado")
    op.execute(
        """
        ALTER TABLE abasto.orden_compra_linea
            DROP CONSTRAINT ck_orden_compra_linea_cancelada_dentro_del_saldo,
            DROP CONSTRAINT ck_orden_compra_linea_recibida_no_negativa,
            DROP COLUMN saldo,
            DROP COLUMN cantidad_cancelada,
            DROP COLUMN cantidad_recibida
        """
    )
    op.execute(
        "UPDATE abasto.orden_compra SET estado = 'enviada' WHERE estado IN ('recepcion_parcial', 'cerrada', 'cerrada_con_faltante')"
    )
    op.execute(
        """
        ALTER TABLE abasto.orden_compra
            DROP CONSTRAINT fk_orden_compra_aprobada_por_usuario,
            DROP CONSTRAINT ck_orden_compra_medio_envio_valido,
            DROP CONSTRAINT ck_orden_compra_estado_valido,
            DROP COLUMN motivo_cierre_texto,
            DROP COLUMN motivo_rechazo,
            DROP COLUMN cerrada_en,
            DROP COLUMN aprobada_en,
            DROP COLUMN aprobada_por,
            DROP COLUMN medio_envio,
            ADD CONSTRAINT ck_orden_compra_estado_valido CHECK (estado IN ('borrador', 'aprobada', 'enviada'))
        """
    )
