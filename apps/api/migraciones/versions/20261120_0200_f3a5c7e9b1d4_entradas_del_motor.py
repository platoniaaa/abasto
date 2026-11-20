# ruff: noqa: E501 -- cada sentencia SQL va completa
"""entradas del motor: comprometido, equivalencias, políticas asignadas y configuración versionada (03, 02, 00 §5)

Revision ID: f3a5c7e9b1d4
Revises: c2e4a6b8d0f1
Create Date: 2026-11-20 02:00:00

Cuatro tablas de empresa que el motor ya sabía usar con sus valores por defecto:

- `comprometido` (02 RF-DAT-110): unidades vendidas por retirar o reservadas, por sucursal × producto × fecha de datos. RLS E,
  Sp y S (su sucursal).
- `producto_equivalencia` (02, uso en 03 RF-MOT-031): antiguo → nuevo con su factor. RLS E y Sp. Borrado lógico.
- `politica_asignada` (03 RF-MOT-075): política por alcance. RLS E, Sp y S cuando tiene sucursal. Borrado lógico.
- `configuracion_motor` (03 RF-MOT-140): versiones inmutables de los parámetros de nivel E; la API solo inserta.

`corrida_motor.configuracion_version` registra la versión que usó cada corrida (RF-MOT-140.CA5).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "f3a5c7e9b1d4"
down_revision: str | Sequence[str] | None = "c2e4a6b8d0f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE abasto.comprometido (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            sucursal_id uuid NOT NULL,
            producto_id uuid NOT NULL,
            fecha_datos date NOT NULL,
            cantidad abasto.cantidad NOT NULL,
            carga_id uuid,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_comprometido PRIMARY KEY (id),
            CONSTRAINT fk_comprometido_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_comprometido_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_comprometido_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_comprometido_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_comprometido_empresa_id_sucursal_id_sucursal FOREIGN KEY (empresa_id, sucursal_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_comprometido_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT uq_comprometido_empresa_id_sucursal_id_producto_id_fecha_datos UNIQUE (empresa_id, sucursal_id, producto_id, fecha_datos),
            CONSTRAINT ck_comprometido_cantidad_no_negativa CHECK (cantidad >= 0)
        )
        """
    )
    op.execute("ALTER TABLE abasto.comprometido ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.comprometido FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY comprometido_empresa ON abasto.comprometido
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY comprometido_soporte ON abasto.comprometido AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY comprometido_soporte_borra ON abasto.comprometido AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY comprometido_sucursal ON abasto.comprometido AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (app.sucursal_permitida(sucursal_id))
          WITH CHECK (app.sucursal_permitida(sucursal_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.comprometido TO abasto_api")
    op.execute("GRANT SELECT ON abasto.comprometido TO abasto_worker")
    op.execute(
        "CREATE TRIGGER comprometido_marcar_actualizacion BEFORE UPDATE ON abasto.comprometido FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute(
        """
        CREATE TABLE abasto.producto_equivalencia (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            producto_antiguo_id uuid NOT NULL,
            producto_nuevo_id uuid NOT NULL,
            factor numeric(14,6) NOT NULL DEFAULT 1,
            es_intercambiable boolean NOT NULL DEFAULT false,
            fecha_desde date,
            eliminado_en timestamptz,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_producto_equivalencia PRIMARY KEY (id),
            CONSTRAINT fk_producto_equivalencia_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_producto_equivalencia_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_producto_equivalencia_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_producto_equivalencia_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_producto_equivalencia_empresa_id_producto_antiguo_id_producto FOREIGN KEY (empresa_id, producto_antiguo_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT fk_producto_equivalencia_empresa_id_producto_nuevo_id_producto FOREIGN KEY (empresa_id, producto_nuevo_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT ck_producto_equivalencia_distintos CHECK (producto_antiguo_id <> producto_nuevo_id),
            CONSTRAINT ck_producto_equivalencia_factor_positivo CHECK (factor > 0)
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_producto_equivalencia_antiguo_vigente ON abasto.producto_equivalencia (empresa_id, producto_antiguo_id) WHERE eliminado_en IS NULL"
    )
    op.execute("ALTER TABLE abasto.producto_equivalencia ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.producto_equivalencia FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY producto_equivalencia_empresa ON abasto.producto_equivalencia
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY producto_equivalencia_soporte ON abasto.producto_equivalencia AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY producto_equivalencia_soporte_borra ON abasto.producto_equivalencia AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.producto_equivalencia TO abasto_api")
    op.execute("GRANT SELECT ON abasto.producto_equivalencia TO abasto_worker")
    op.execute(
        "CREATE TRIGGER producto_equivalencia_marcar_actualizacion BEFORE UPDATE ON abasto.producto_equivalencia FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute(
        """
        CREATE TABLE abasto.politica_asignada (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            alcance text NOT NULL,
            sucursal_id uuid,
            segmento_codigo text,
            proveedor_id uuid,
            producto_id uuid,
            modo text,
            csl_objetivo abasto.fraccion,
            minimo_fijo abasto.cantidad,
            piso abasto.cantidad,
            revisar_en timestamptz,
            motivo text NOT NULL,
            origen text NOT NULL DEFAULT 'usuario',
            eliminado_en timestamptz,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_politica_asignada PRIMARY KEY (id),
            CONSTRAINT fk_politica_asignada_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_politica_asignada_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_politica_asignada_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_politica_asignada_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_politica_asignada_empresa_id_sucursal_id_sucursal FOREIGN KEY (empresa_id, sucursal_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_politica_asignada_empresa_id_proveedor_id_proveedor FOREIGN KEY (empresa_id, proveedor_id) REFERENCES abasto.proveedor (empresa_id, id),
            CONSTRAINT fk_politica_asignada_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT ck_politica_asignada_alcance_valido CHECK (alcance IN ('empresa', 'segmento', 'proveedor', 'producto')),
            CONSTRAINT ck_politica_asignada_alcance_coherente CHECK (
                (alcance = 'empresa' AND segmento_codigo IS NULL AND proveedor_id IS NULL AND producto_id IS NULL AND sucursal_id IS NULL)
                OR (alcance = 'segmento' AND segmento_codigo IS NOT NULL AND proveedor_id IS NULL AND producto_id IS NULL AND sucursal_id IS NULL)
                OR (alcance = 'proveedor' AND proveedor_id IS NOT NULL AND segmento_codigo IS NULL AND producto_id IS NULL)
                OR (alcance = 'producto' AND producto_id IS NOT NULL AND segmento_codigo IS NULL AND proveedor_id IS NULL)),
            CONSTRAINT ck_politica_asignada_segmento_formato CHECK (segmento_codigo ~ '^(F[A-D]_V[A-C]|CRITICO)$'),
            CONSTRAINT ck_politica_asignada_modo_valido CHECK (modo IN ('periodico', 'minimo_maximo', 'minimo_fijo', 'contra_pedido', 'no_comprar')),
            CONSTRAINT ck_politica_asignada_algo_definido CHECK (modo IS NOT NULL OR csl_objetivo IS NOT NULL OR piso IS NOT NULL OR minimo_fijo IS NOT NULL),
            CONSTRAINT ck_politica_asignada_origen_valido CHECK (origen IN ('usuario', 'propuesta_confirmada')),
            CONSTRAINT ck_politica_asignada_motivo_largo CHECK (char_length(motivo) BETWEEN 1 AND 300),
            CONSTRAINT ck_politica_asignada_csl_rango CHECK (csl_objetivo BETWEEN 0.5 AND 0.995),
            CONSTRAINT ck_politica_asignada_minimo_fijo_no_negativo CHECK (minimo_fijo >= 0),
            CONSTRAINT ck_politica_asignada_piso_no_negativo CHECK (piso >= 0)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_politica_asignada_empresa_id_alcance ON abasto.politica_asignada (empresa_id, alcance) WHERE eliminado_en IS NULL"
    )
    op.execute("ALTER TABLE abasto.politica_asignada ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.politica_asignada FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY politica_asignada_empresa ON abasto.politica_asignada
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY politica_asignada_soporte ON abasto.politica_asignada AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY politica_asignada_soporte_borra ON abasto.politica_asignada AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY politica_asignada_sucursal ON abasto.politica_asignada AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (sucursal_id IS NULL OR app.sucursal_permitida(sucursal_id))
          WITH CHECK (sucursal_id IS NULL OR app.sucursal_permitida(sucursal_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.politica_asignada TO abasto_api")
    op.execute("GRANT SELECT ON abasto.politica_asignada TO abasto_worker")
    op.execute(
        "CREATE TRIGGER politica_asignada_marcar_actualizacion BEFORE UPDATE ON abasto.politica_asignada FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute(
        """
        CREATE TABLE abasto.configuracion_motor (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            version integer NOT NULL,
            vigente_desde timestamptz NOT NULL DEFAULT now(),
            parametros jsonb NOT NULL,
            motivo text NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_configuracion_motor PRIMARY KEY (id),
            CONSTRAINT fk_configuracion_motor_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_configuracion_motor_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT uq_configuracion_motor_empresa_id_version UNIQUE (empresa_id, version),
            CONSTRAINT fk_configuracion_motor_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_configuracion_motor_version_positiva CHECK (version > 0),
            CONSTRAINT ck_configuracion_motor_parametros_objeto CHECK (jsonb_typeof(parametros) = 'object'),
            CONSTRAINT ck_configuracion_motor_motivo_largo CHECK (char_length(motivo) BETWEEN 1 AND 300)
        )
        """
    )
    op.execute("ALTER TABLE abasto.configuracion_motor ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.configuracion_motor FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY configuracion_motor_empresa ON abasto.configuracion_motor
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY configuracion_motor_soporte ON abasto.configuracion_motor AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY configuracion_motor_soporte_borra ON abasto.configuracion_motor AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("GRANT SELECT, INSERT ON abasto.configuracion_motor TO abasto_api")
    op.execute("GRANT SELECT ON abasto.configuracion_motor TO abasto_worker")
    op.execute("ALTER TABLE abasto.corrida_motor ADD COLUMN configuracion_version integer")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.corrida_motor DROP COLUMN configuracion_version")
    op.execute("DROP TABLE abasto.configuracion_motor")
    op.execute("DROP TABLE abasto.politica_asignada")
    op.execute("DROP TABLE abasto.producto_equivalencia")
    op.execute("DROP TABLE abasto.comprometido")
