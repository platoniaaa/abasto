# ruff: noqa: E501 -- cada sentencia SQL va completa
"""panel del fundador y red multisucursal

Revision ID: c5a8e2f71d43
Revises: a41e7c2b9d03
Create Date: 2026-11-13 10:00:00

Bloques B2 y B8 del prototipo. Tres tablas:

- `resumen_empresa` (07 §3.4, 06 RF-SEG-006): lo único que el panel lee de cada empresa, en conteos y fechas, sin datos comerciales.
  RLS E (la empresa y su trabajador la escriben) y Pl-L (la plataforma solo la lee). Lleva además `limite_sucursales`,
  `limite_usuarios` y `usuarios`, que 07 no trae y el panel necesita para mostrar uso frente a límite sin abrir C6 al contexto de
  plataforma. TODO(definitiva): pedir a 07 esas columnas; la escritura pasa a `abasto_worker` solo (`mantencion.resumen_empresas`).
- `resultado_traslado` (07 §3.4, 03 RF-MOT-115): traslados sugeridos de la corrida. RLS E, Sp y S (origen o destino).
  TODO(definitiva): solo `abasto_worker` escribe, cuando el motor corra en el trabajador.
- `integracion_plan_pago`: la integración a mano del sistema de ventas que hace el fundador mientras la solicitud está en
  `integrando` (decisión del fundador, 13-11-2026). Solo la ve y la cambia la plataforma. TODO(definitiva): llevarla a 07 y 01;
  el conector de la etapa 2 (07 RF-BD-040) la reemplaza. Su columna es `avance` y no `estado`: es una marca de seguimiento del
  fundador, no una máquina de 00 §6 (no pasa por `app.validar_transicion`).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c5a8e2f71d43"
down_revision: str | Sequence[str] | None = "a41e7c2b9d03"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE abasto.resumen_empresa (
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            plan_codigo text NOT NULL,
            estado text NOT NULL,
            empresa_creado_en timestamptz,
            ultima_actividad_en timestamptz,
            productos integer NOT NULL DEFAULT 0,
            limite_productos integer NOT NULL,
            sucursales_activas integer NOT NULL DEFAULT 0,
            limite_sucursales integer NOT NULL,
            membresias_activas integer NOT NULL DEFAULT 0,
            invitaciones_pendientes integer NOT NULL DEFAULT 0,
            usuarios integer NOT NULL DEFAULT 0,
            limite_usuarios integer NOT NULL,
            compradores_activos integer NOT NULL DEFAULT 0,
            encargados_activos integer NOT NULL DEFAULT 0,
            ultima_carga_aceptada_en timestamptz,
            corridas_exitosas_7_dias_corridos integer NOT NULL DEFAULT 0,
            ultima_corrida_exitosa_en timestamptz,
            ultima_corrida_fecha_datos date,
            solicitud_plan_pago_estado text,
            tiene_bodega_central boolean NOT NULL DEFAULT false,
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_resumen_empresa PRIMARY KEY (empresa_id),
            CONSTRAINT fk_resumen_empresa_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id)
        )
        """
    )
    op.execute("ALTER TABLE abasto.resumen_empresa ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.resumen_empresa FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY resumen_empresa_empresa ON abasto.resumen_empresa
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY resumen_empresa_soporte ON abasto.resumen_empresa AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY resumen_empresa_soporte_borra ON abasto.resumen_empresa AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY resumen_empresa_plataforma_lectura ON abasto.resumen_empresa FOR SELECT TO abasto_api
          USING ((SELECT app.es_plataforma()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.resumen_empresa TO abasto_api")
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.resumen_empresa TO abasto_worker")

    op.execute(
        """
        CREATE TABLE abasto.resultado_traslado (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            corrida_id uuid NOT NULL,
            producto_id uuid NOT NULL,
            sucursal_origen_id uuid NOT NULL,
            sucursal_destino_id uuid NOT NULL,
            tipo text NOT NULL,
            cantidad abasto.cantidad NOT NULL,
            motivo text NOT NULL,
            costo_estimado_clp abasto.monto_clp,
            explicacion text[] NOT NULL DEFAULT '{}',
            creado_en timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_resultado_traslado PRIMARY KEY (id),
            CONSTRAINT fk_resultado_traslado_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_resultado_traslado_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_resultado_traslado_empresa_id_corrida_id_corrida_motor FOREIGN KEY (empresa_id, corrida_id) REFERENCES abasto.corrida_motor (empresa_id, id),
            CONSTRAINT fk_resultado_traslado_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT fk_resultado_traslado_empresa_id_sucursal_origen_id_sucursal FOREIGN KEY (empresa_id, sucursal_origen_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_resultado_traslado_empresa_id_sucursal_destino_id_sucursal FOREIGN KEY (empresa_id, sucursal_destino_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT uq_resultado_traslado_corrida_producto_origen_destino UNIQUE (corrida_id, producto_id, sucursal_origen_id, sucursal_destino_id),
            CONSTRAINT ck_resultado_traslado_origen_distinto CHECK (sucursal_origen_id <> sucursal_destino_id),
            CONSTRAINT ck_resultado_traslado_tipo_valido CHECK (tipo IN ('reparto_central', 'entre_sucursales')),
            CONSTRAINT ck_resultado_traslado_cantidad_positiva CHECK (cantidad > 0)
        )
        """
    )
    op.execute("ALTER TABLE abasto.resultado_traslado ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.resultado_traslado FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY resultado_traslado_empresa ON abasto.resultado_traslado
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY resultado_traslado_soporte ON abasto.resultado_traslado AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY resultado_traslado_soporte_borra ON abasto.resultado_traslado AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY resultado_traslado_sucursal ON abasto.resultado_traslado AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (app.sucursal_permitida(sucursal_origen_id) OR app.sucursal_permitida(sucursal_destino_id))
          WITH CHECK (app.sucursal_permitida(sucursal_origen_id) OR app.sucursal_permitida(sucursal_destino_id))
        """
    )
    op.execute("GRANT SELECT, INSERT ON abasto.resultado_traslado TO abasto_api")
    op.execute("GRANT SELECT, INSERT, DELETE ON abasto.resultado_traslado TO abasto_worker")

    op.execute(
        """
        CREATE TABLE abasto.integracion_plan_pago (
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            avance text NOT NULL DEFAULT 'pendiente',
            notas text,
            avance_cambiado_en timestamptz NOT NULL DEFAULT now(),
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_integracion_plan_pago PRIMARY KEY (empresa_id),
            CONSTRAINT fk_integracion_plan_pago_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT fk_integracion_plan_pago_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_integracion_plan_pago_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_integracion_plan_pago_avance_valido CHECK (avance IN ('pendiente', 'en_curso', 'lista')),
            CONSTRAINT ck_integracion_plan_pago_notas_largo CHECK (char_length(notas) <= 2000)
        )
        """
    )
    op.execute("ALTER TABLE abasto.integracion_plan_pago ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.integracion_plan_pago FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY integracion_plan_pago_plataforma ON abasto.integracion_plan_pago FOR ALL TO abasto_api
          USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.integracion_plan_pago TO abasto_api")
    op.execute(
        """
        CREATE TRIGGER integracion_plan_pago_marcar_actualizacion BEFORE UPDATE ON abasto.integracion_plan_pago FOR EACH ROW
            EXECUTE FUNCTION app.marcar_actualizacion()
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE abasto.integracion_plan_pago")
    op.execute("DROP TABLE abasto.resultado_traslado")
    op.execute("DROP TABLE abasto.resumen_empresa")
