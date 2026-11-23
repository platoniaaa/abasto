# ruff: noqa: E501 -- cada sentencia SQL va completa
"""prototipo_flujo_compra

Revision ID: 3e7a9b1c5d20
Revises: 8d063a36833b
Create Date: 2026-11-05 19:00:00

Prototipo del flujo de compra: maestros, ventas, stock, resultado del cálculo, ajustes y órdenes de compra. Usa los nombres de 07 y
solo las columnas que el flujo necesita, con [T], RLS forzada y las políticas E, Sp, S y H de RF-BD-005. Dos diferencias con 07: el
plazo va en días corridos (el cálculo del prototipo no usa el calendario hábil) y el mínimo y el múltiplo tienen un valor por
proveedor (`moq_defecto`, `multiplo_defecto`) que `producto_proveedor` puede pisar.

Corre como `abasto_owner` (`SET ROLE` de env.py). Cada sentencia va escrita completa en su `op.execute` (07 RF-BD-027.CA3 y CA7).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "3e7a9b1c5d20"
down_revision: str | Sequence[str] | None = "8d063a36833b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE abasto.proveedor (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            codigo text NOT NULL,
            nombre text NOT NULL,
            plazo_declarado_dias_corridos integer NOT NULL,
            moq_defecto abasto.cantidad NOT NULL DEFAULT 0,
            multiplo_defecto abasto.cantidad NOT NULL DEFAULT 1,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            eliminado_en timestamptz,
            CONSTRAINT pk_proveedor PRIMARY KEY (id),
            CONSTRAINT fk_proveedor_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_proveedor_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_proveedor_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_proveedor_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_proveedor_plazo_positivo CHECK (plazo_declarado_dias_corridos >= 0),
            CONSTRAINT ck_proveedor_moq_no_negativo CHECK (moq_defecto >= 0),
            CONSTRAINT ck_proveedor_multiplo_positivo CHECK (multiplo_defecto > 0)
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_proveedor_codigo ON abasto.proveedor (empresa_id, codigo) WHERE eliminado_en IS NULL
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.producto (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            codigo text NOT NULL,
            codigo_normalizado text GENERATED ALWAYS AS (upper(btrim(codigo))) STORED NOT NULL,
            descripcion text,
            unidad_base text NOT NULL DEFAULT 'unidad',
            costo_unitario_clp abasto.monto_clp,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            eliminado_en timestamptz,
            CONSTRAINT pk_producto PRIMARY KEY (id),
            CONSTRAINT fk_producto_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_producto_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_producto_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_producto_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_producto_costo_no_negativo CHECK (costo_unitario_clp >= 0)
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_producto_codigo ON abasto.producto (empresa_id, codigo) WHERE eliminado_en IS NULL
        """
    )
    op.execute(
        """
        CREATE INDEX ix_producto_empresa_id_codigo_normalizado ON abasto.producto (empresa_id, codigo_normalizado)
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.producto_proveedor (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            producto_id uuid NOT NULL,
            proveedor_id uuid NOT NULL,
            moq abasto.cantidad,
            multiplo abasto.cantidad,
            es_principal boolean NOT NULL DEFAULT true,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            eliminado_en timestamptz,
            CONSTRAINT pk_producto_proveedor PRIMARY KEY (id),
            CONSTRAINT fk_producto_proveedor_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_producto_proveedor_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_producto_proveedor_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_producto_proveedor_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_producto_proveedor_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT fk_producto_proveedor_empresa_id_proveedor_id_proveedor FOREIGN KEY (empresa_id, proveedor_id) REFERENCES abasto.proveedor (empresa_id, id),
            CONSTRAINT ck_producto_proveedor_moq_no_negativo CHECK (moq >= 0),
            CONSTRAINT ck_producto_proveedor_multiplo_positivo CHECK (multiplo > 0)
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_producto_proveedor_principal ON abasto.producto_proveedor (empresa_id, producto_id) WHERE es_principal AND eliminado_en IS NULL
        """
    )
    op.execute(
        """
        CREATE INDEX ix_producto_proveedor_empresa_id_proveedor_id ON abasto.producto_proveedor (empresa_id, proveedor_id)
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.venta (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            sucursal_id uuid NOT NULL,
            producto_id uuid NOT NULL,
            fecha date NOT NULL,
            cantidad abasto.cantidad NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_venta PRIMARY KEY (id),
            CONSTRAINT fk_venta_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_venta_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_venta_empresa_id_sucursal_id_sucursal FOREIGN KEY (empresa_id, sucursal_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_venta_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id)
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_venta_empresa_id_sucursal_id_producto_id_fecha ON abasto.venta (empresa_id, sucursal_id, producto_id, fecha)
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.foto_stock (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            sucursal_id uuid NOT NULL,
            producto_id uuid NOT NULL,
            fecha_datos date NOT NULL,
            stock_fisico abasto.cantidad NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_foto_stock PRIMARY KEY (id),
            CONSTRAINT fk_foto_stock_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_foto_stock_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_foto_stock_empresa_id_sucursal_id_sucursal FOREIGN KEY (empresa_id, sucursal_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_foto_stock_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT uq_foto_stock_empresa_id_sucursal_id_producto_id_fecha_datos UNIQUE (empresa_id, sucursal_id, producto_id, fecha_datos)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.corrida_motor (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            fecha_corte date NOT NULL,
            dias_ventana integer NOT NULL,
            nivel_servicio abasto.fraccion NOT NULL,
            dias_recientes integer NOT NULL,
            dias_cobertura integer NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_corrida_motor PRIMARY KEY (id),
            CONSTRAINT fk_corrida_motor_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_corrida_motor_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_corrida_motor_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id)
        )
        """
    )
    op.execute("CREATE INDEX ix_corrida_motor_empresa_id_creado_en ON abasto.corrida_motor (empresa_id, creado_en)")
    op.execute(
        """
        CREATE TABLE abasto.resultado_motor (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            corrida_id uuid NOT NULL,
            producto_id uuid NOT NULL,
            sucursal_id uuid NOT NULL,
            proveedor_id uuid,
            dd numeric(14,4) NOT NULL,
            sigma numeric(14,4) NOT NULL,
            plazo_dias_corridos integer,
            stock_fisico abasto.cantidad,
            transito abasto.cantidad NOT NULL,
            posicion_inventario abasto.cantidad NOT NULL,
            stock_seguridad abasto.cantidad NOT NULL,
            punto_pedido abasto.cantidad NOT NULL,
            nivel_objetivo abasto.cantidad NOT NULL,
            q_bruta abasto.cantidad NOT NULL,
            sugerido abasto.cantidad NOT NULL,
            moq abasto.cantidad NOT NULL,
            multiplo abasto.cantidad NOT NULL,
            costo_unitario_clp abasto.monto_clp,
            es_riesgo_quiebre boolean NOT NULL,
            dias_para_agotar numeric(14,2),
            exceso abasto.cantidad NOT NULL,
            motivo text NOT NULL,
            explicacion text[] NOT NULL,
            CONSTRAINT pk_resultado_motor PRIMARY KEY (id),
            CONSTRAINT fk_resultado_motor_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_resultado_motor_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_resultado_motor_empresa_id_corrida_id_corrida_motor FOREIGN KEY (empresa_id, corrida_id) REFERENCES abasto.corrida_motor (empresa_id, id),
            CONSTRAINT fk_resultado_motor_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT fk_resultado_motor_empresa_id_sucursal_id_sucursal FOREIGN KEY (empresa_id, sucursal_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_resultado_motor_empresa_id_proveedor_id_proveedor FOREIGN KEY (empresa_id, proveedor_id) REFERENCES abasto.proveedor (empresa_id, id),
            CONSTRAINT uq_resultado_motor_corrida_id_producto_id_sucursal_id UNIQUE (corrida_id, producto_id, sucursal_id)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.ajuste_manual (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            resultado_motor_id uuid NOT NULL,
            cantidad abasto.cantidad NOT NULL,
            motivo text NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_ajuste_manual PRIMARY KEY (id),
            CONSTRAINT fk_ajuste_manual_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_ajuste_manual_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_ajuste_manual_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_ajuste_manual_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_ajuste_manual_empresa_id_resultado_motor_id_resultado_motor FOREIGN KEY (empresa_id, resultado_motor_id) REFERENCES abasto.resultado_motor (empresa_id, id),
            CONSTRAINT uq_ajuste_manual_resultado_motor_id UNIQUE (resultado_motor_id),
            CONSTRAINT ck_ajuste_manual_cantidad_no_negativa CHECK (cantidad >= 0),
            CONSTRAINT ck_ajuste_manual_motivo_con_texto CHECK (btrim(motivo) <> '')
        )
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.orden_compra (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            numero integer NOT NULL,
            proveedor_id uuid NOT NULL,
            sucursal_destino_id uuid NOT NULL,
            estado text NOT NULL DEFAULT 'borrador',
            corrida_id uuid,
            monto_total_clp abasto.monto_clp NOT NULL DEFAULT 0,
            fecha_envio date,
            enviada_por uuid,
            enviada_en timestamptz,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_orden_compra PRIMARY KEY (id),
            CONSTRAINT fk_orden_compra_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_orden_compra_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_orden_compra_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_orden_compra_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_orden_compra_empresa_id_proveedor_id_proveedor FOREIGN KEY (empresa_id, proveedor_id) REFERENCES abasto.proveedor (empresa_id, id),
            CONSTRAINT fk_orden_compra_empresa_id_sucursal_destino_id_sucursal FOREIGN KEY (empresa_id, sucursal_destino_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_orden_compra_empresa_id_corrida_id_corrida_motor FOREIGN KEY (empresa_id, corrida_id) REFERENCES abasto.corrida_motor (empresa_id, id),
            CONSTRAINT fk_orden_compra_enviada_por_usuario FOREIGN KEY (enviada_por) REFERENCES abasto.usuario (id),
            CONSTRAINT uq_orden_compra_empresa_id_numero UNIQUE (empresa_id, numero),
            CONSTRAINT ck_orden_compra_estado_valido CHECK (estado IN ('borrador', 'aprobada', 'enviada'))
        )
        """
    )
    op.execute("CREATE INDEX ix_orden_compra_empresa_id_estado ON abasto.orden_compra (empresa_id, estado)")
    op.execute(
        """
        CREATE INDEX ix_orden_compra_empresa_id_proveedor_id_estado ON abasto.orden_compra (empresa_id, proveedor_id, estado)
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.orden_compra_linea (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            orden_compra_id uuid NOT NULL,
            producto_id uuid NOT NULL,
            cantidad abasto.cantidad NOT NULL,
            costo_unitario_clp abasto.monto_clp NOT NULL,
            monto_linea_clp abasto.monto_clp GENERATED ALWAYS AS (round(cantidad * costo_unitario_clp, 4)) STORED NOT NULL,
            cantidad_sugerida abasto.cantidad,
            resultado_motor_id uuid,
            motivo_cambio text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_orden_compra_linea PRIMARY KEY (id),
            CONSTRAINT fk_orden_compra_linea_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_orden_compra_linea_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_orden_compra_linea_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_orden_compra_linea_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_orden_compra_linea_empresa_id_orden_compra_id_orden_compra FOREIGN KEY (empresa_id, orden_compra_id) REFERENCES abasto.orden_compra (empresa_id, id),
            CONSTRAINT fk_orden_compra_linea_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT fk_orden_compra_linea_empresa_id_resultado_motor_id_resultado_motor FOREIGN KEY (empresa_id, resultado_motor_id) REFERENCES abasto.resultado_motor (empresa_id, id),
            CONSTRAINT uq_orden_compra_linea_orden_compra_id_producto_id UNIQUE (orden_compra_id, producto_id),
            CONSTRAINT ck_orden_compra_linea_cantidad_no_negativa CHECK (cantidad >= 0),
            CONSTRAINT ck_orden_compra_linea_costo_no_negativo CHECK (costo_unitario_clp >= 0)
        )
        """
    )
    op.execute("ALTER TABLE abasto.proveedor ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.proveedor FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY proveedor_empresa ON abasto.proveedor
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY proveedor_soporte ON abasto.proveedor AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY proveedor_soporte_borra ON abasto.proveedor AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.proveedor TO abasto_api")
    op.execute("GRANT SELECT ON abasto.proveedor TO abasto_worker")
    op.execute(
        """
        CREATE TRIGGER proveedor_marcar_actualizacion BEFORE UPDATE ON abasto.proveedor FOR EACH ROW EXECUTE FUNCTION
            app.marcar_actualizacion()
        """
    )
    op.execute("ALTER TABLE abasto.producto ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.producto FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY producto_empresa ON abasto.producto
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY producto_soporte ON abasto.producto AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY producto_soporte_borra ON abasto.producto AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.producto TO abasto_api")
    op.execute("GRANT SELECT ON abasto.producto TO abasto_worker")
    op.execute(
        """
        CREATE TRIGGER producto_marcar_actualizacion BEFORE UPDATE ON abasto.producto FOR EACH ROW EXECUTE FUNCTION
            app.marcar_actualizacion()
        """
    )
    op.execute("ALTER TABLE abasto.producto_proveedor ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.producto_proveedor FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY producto_proveedor_empresa ON abasto.producto_proveedor
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY producto_proveedor_soporte ON abasto.producto_proveedor AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY producto_proveedor_soporte_borra ON abasto.producto_proveedor AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.producto_proveedor TO abasto_api")
    op.execute("GRANT SELECT ON abasto.producto_proveedor TO abasto_worker")
    op.execute(
        """
        CREATE TRIGGER producto_proveedor_marcar_actualizacion BEFORE UPDATE ON abasto.producto_proveedor FOR EACH ROW EXECUTE FUNCTION
            app.marcar_actualizacion()
        """
    )
    op.execute("ALTER TABLE abasto.venta ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.venta FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY venta_empresa ON abasto.venta
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY venta_soporte ON abasto.venta AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY venta_soporte_borra ON abasto.venta AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY venta_sucursal ON abasto.venta AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (app.sucursal_permitida(sucursal_id))
          WITH CHECK (app.sucursal_permitida(sucursal_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, DELETE ON abasto.venta TO abasto_api")
    op.execute("GRANT SELECT ON abasto.venta TO abasto_worker")
    op.execute("ALTER TABLE abasto.foto_stock ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.foto_stock FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY foto_stock_empresa ON abasto.foto_stock
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY foto_stock_soporte ON abasto.foto_stock AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY foto_stock_soporte_borra ON abasto.foto_stock AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY foto_stock_sucursal ON abasto.foto_stock AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (app.sucursal_permitida(sucursal_id))
          WITH CHECK (app.sucursal_permitida(sucursal_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.foto_stock TO abasto_api")
    op.execute("GRANT SELECT ON abasto.foto_stock TO abasto_worker")
    op.execute("ALTER TABLE abasto.corrida_motor ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.corrida_motor FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY corrida_motor_empresa ON abasto.corrida_motor
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY corrida_motor_soporte ON abasto.corrida_motor AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY corrida_motor_soporte_borra ON abasto.corrida_motor AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("GRANT SELECT, INSERT ON abasto.corrida_motor TO abasto_api")
    op.execute("GRANT SELECT ON abasto.corrida_motor TO abasto_worker")
    op.execute("ALTER TABLE abasto.resultado_motor ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.resultado_motor FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY resultado_motor_empresa ON abasto.resultado_motor
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY resultado_motor_soporte ON abasto.resultado_motor AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY resultado_motor_soporte_borra ON abasto.resultado_motor AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY resultado_motor_sucursal ON abasto.resultado_motor AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (app.sucursal_permitida(sucursal_id))
          WITH CHECK (app.sucursal_permitida(sucursal_id))
        """
    )
    op.execute("GRANT SELECT, INSERT ON abasto.resultado_motor TO abasto_api")
    op.execute("GRANT SELECT ON abasto.resultado_motor TO abasto_worker")
    op.execute("ALTER TABLE abasto.ajuste_manual ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.ajuste_manual FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY ajuste_manual_empresa ON abasto.ajuste_manual
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY ajuste_manual_soporte ON abasto.ajuste_manual AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY ajuste_manual_soporte_borra ON abasto.ajuste_manual AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY ajuste_manual_padre ON abasto.ajuste_manual AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (EXISTS (SELECT 1 FROM abasto.resultado_motor r WHERE r.id = resultado_motor_id))
          WITH CHECK (EXISTS (SELECT 1 FROM abasto.resultado_motor r WHERE r.id = resultado_motor_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.ajuste_manual TO abasto_api")
    op.execute("GRANT SELECT ON abasto.ajuste_manual TO abasto_worker")
    op.execute(
        """
        CREATE TRIGGER ajuste_manual_marcar_actualizacion BEFORE UPDATE ON abasto.ajuste_manual FOR EACH ROW EXECUTE FUNCTION
            app.marcar_actualizacion()
        """
    )
    op.execute("ALTER TABLE abasto.orden_compra ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.orden_compra FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY orden_compra_empresa ON abasto.orden_compra
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY orden_compra_soporte ON abasto.orden_compra AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY orden_compra_soporte_borra ON abasto.orden_compra AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY orden_compra_sucursal ON abasto.orden_compra AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (app.sucursal_permitida(sucursal_destino_id))
          WITH CHECK (app.sucursal_permitida(sucursal_destino_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.orden_compra TO abasto_api")
    op.execute("GRANT SELECT ON abasto.orden_compra TO abasto_worker")
    op.execute(
        """
        CREATE TRIGGER orden_compra_marcar_actualizacion BEFORE UPDATE ON abasto.orden_compra FOR EACH ROW EXECUTE FUNCTION
            app.marcar_actualizacion()
        """
    )
    op.execute("ALTER TABLE abasto.orden_compra_linea ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.orden_compra_linea FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY orden_compra_linea_empresa ON abasto.orden_compra_linea
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY orden_compra_linea_soporte ON abasto.orden_compra_linea AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY orden_compra_linea_soporte_borra ON abasto.orden_compra_linea AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY orden_compra_linea_padre ON abasto.orden_compra_linea AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (EXISTS (SELECT 1 FROM abasto.orden_compra o WHERE o.id = orden_compra_id))
          WITH CHECK (EXISTS (SELECT 1 FROM abasto.orden_compra o WHERE o.id = orden_compra_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.orden_compra_linea TO abasto_api")
    op.execute("GRANT SELECT ON abasto.orden_compra_linea TO abasto_worker")
    op.execute(
        """
        CREATE TRIGGER orden_compra_linea_marcar_actualizacion BEFORE UPDATE ON abasto.orden_compra_linea FOR EACH ROW EXECUTE FUNCTION
            app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER orden_compra_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.orden_compra FOR EACH ROW
            EXECUTE FUNCTION app.validar_transicion()
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE abasto.orden_compra_linea")
    op.execute("DROP TABLE abasto.orden_compra")
    op.execute("DROP TABLE abasto.ajuste_manual")
    op.execute("DROP TABLE abasto.resultado_motor")
    op.execute("DROP TABLE abasto.corrida_motor")
    op.execute("DROP TABLE abasto.foto_stock")
    op.execute("DROP TABLE abasto.venta")
    op.execute("DROP TABLE abasto.producto_proveedor")
    op.execute("DROP TABLE abasto.producto")
    op.execute("DROP TABLE abasto.proveedor")
