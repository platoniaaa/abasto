# ruff: noqa: E501 -- cada sentencia SQL va completa
"""traslados: documento de traslado con aprobación, preparación, despacho y recepción total o parcial

Revision ID: b7e2c4a9d351
Revises: c6e8a0b2d4f1
Create Date: 2026-11-18 14:00:00

Decisión del fundador del 18-11-2026: los traslados sugeridos (desde la bodega central y entre sucursales) se convierten en
un documento que nada mueve sin aprobación. La máquina de 00 §6.2 queda:

    (nuevo) → borrador → aprobado → en_preparacion → enviado → recibido_parcial → recibido
    borrador | aprobado | en_preparacion → anulado;  aprobado → enviado;  enviado → recibido

Tres tablas (07 §3.4.5):

- `traslado`: el documento, con número correlativo por empresa. RLS E, Sp y S (origen o destino): el Encargado ve los que
  tocan sus sucursales; qué puede hacer en cada uno (despachar si es del origen, recibir si es del destino) lo decide la API.
- `traslado_linea`: una por producto; `cantidad_enviada` es lo que se va a mandar en borrador y lo que salió desde `enviado`.
  `costo_unitario_clp` es el costo del producto al crear la línea, para los indicadores. RLS E, Sp y H (su traslado).
- `traslado_recepcion`: cada recepción de una línea con su fecha. Hace falta para el tránsito (lo recibido después de la
  última foto de stock todavía no está en esa foto, igual que en la OC). RLS E, Sp y H (su traslado).

Corre como `abasto_owner`; las transiciones se escriben sin rol, como en `a3e5c7d9b1f2`.
TODO(definitiva): `ruta_traslado` y la fecha esperada (RF-TRA-006), el aviso `traslado.enviado` y `traslado.con_diferencia`.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO

revision: str = "b7e2c4a9d351"
down_revision: str | Sequence[str] | None = "c6e8a0b2d4f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TRANSICIONES = (
    ("_nueva", "borrador"),
    ("borrador", "aprobado"),
    ("borrador", "anulado"),
    ("aprobado", "en_preparacion"),
    ("aprobado", "enviado"),
    ("aprobado", "anulado"),
    ("en_preparacion", "enviado"),
    ("en_preparacion", "anulado"),
    ("enviado", "recibido_parcial"),
    ("enviado", "recibido"),
    ("recibido_parcial", "recibido"),
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE abasto.traslado (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            numero integer NOT NULL,
            sucursal_origen_id uuid NOT NULL,
            sucursal_destino_id uuid NOT NULL,
            estado text NOT NULL DEFAULT 'borrador',
            tipo text NOT NULL,
            corrida_id uuid,
            fecha_envio date,
            fecha_recepcion date,
            tiene_diferencia boolean NOT NULL DEFAULT false,
            es_atrasado boolean NOT NULL DEFAULT false,
            motivo_anulacion text,
            aprobado_por uuid,
            aprobado_en timestamptz,
            preparado_por uuid,
            preparado_en timestamptz,
            enviado_por uuid,
            enviado_en timestamptz,
            recibido_en timestamptz,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_traslado PRIMARY KEY (id),
            CONSTRAINT fk_traslado_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_traslado_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT uq_traslado_empresa_id_numero UNIQUE (empresa_id, numero),
            CONSTRAINT fk_traslado_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_traslado_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_traslado_aprobado_por_usuario FOREIGN KEY (aprobado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_traslado_preparado_por_usuario FOREIGN KEY (preparado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_traslado_enviado_por_usuario FOREIGN KEY (enviado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_traslado_empresa_id_sucursal_origen_id_sucursal FOREIGN KEY (empresa_id, sucursal_origen_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_traslado_empresa_id_sucursal_destino_id_sucursal FOREIGN KEY (empresa_id, sucursal_destino_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_traslado_empresa_id_corrida_id_corrida_motor FOREIGN KEY (empresa_id, corrida_id) REFERENCES abasto.corrida_motor (empresa_id, id),
            CONSTRAINT ck_traslado_origen_distinto CHECK (sucursal_origen_id <> sucursal_destino_id),
            CONSTRAINT ck_traslado_tipo_valido CHECK (tipo IN ('reparto_central', 'entre_sucursales')),
            CONSTRAINT ck_traslado_estado_valido CHECK (estado IN ('borrador', 'aprobado', 'en_preparacion', 'enviado', 'recibido_parcial', 'recibido', 'anulado')),
            CONSTRAINT ck_traslado_numero_positivo CHECK (numero > 0),
            CONSTRAINT ck_traslado_motivo_anulacion_largo CHECK (char_length(motivo_anulacion) <= 300)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_traslado_empresa_id_sucursal_destino_id_estado ON abasto.traslado (empresa_id, sucursal_destino_id, estado)"
    )
    op.execute(
        "CREATE INDEX ix_traslado_empresa_id_sucursal_origen_id_estado ON abasto.traslado (empresa_id, sucursal_origen_id, estado)"
    )
    op.execute("ALTER TABLE abasto.traslado ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.traslado FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY traslado_empresa ON abasto.traslado
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY traslado_soporte ON abasto.traslado AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY traslado_soporte_borra ON abasto.traslado AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY traslado_sucursal ON abasto.traslado AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (app.sucursal_permitida(sucursal_origen_id) OR app.sucursal_permitida(sucursal_destino_id))
          WITH CHECK (app.sucursal_permitida(sucursal_origen_id) OR app.sucursal_permitida(sucursal_destino_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.traslado TO abasto_api")
    op.execute("GRANT SELECT ON abasto.traslado TO abasto_worker")
    op.execute(
        "CREATE TRIGGER traslado_marcar_actualizacion BEFORE UPDATE ON abasto.traslado FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute(
        "CREATE TRIGGER traslado_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.traslado FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()"
    )

    op.execute(
        """
        CREATE TABLE abasto.traslado_linea (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            traslado_id uuid NOT NULL,
            producto_id uuid NOT NULL,
            cantidad_sugerida abasto.cantidad,
            cantidad_enviada abasto.cantidad NOT NULL,
            cantidad_recibida abasto.cantidad NOT NULL DEFAULT 0,
            costo_unitario_clp abasto.monto_clp,
            motivo_cambio text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_traslado_linea PRIMARY KEY (id),
            CONSTRAINT fk_traslado_linea_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_traslado_linea_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_traslado_linea_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_traslado_linea_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_traslado_linea_empresa_id_traslado_id_traslado FOREIGN KEY (empresa_id, traslado_id) REFERENCES abasto.traslado (empresa_id, id),
            CONSTRAINT fk_traslado_linea_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT uq_traslado_linea_traslado_id_producto_id UNIQUE (traslado_id, producto_id),
            CONSTRAINT ck_traslado_linea_enviada_no_negativa CHECK (cantidad_enviada >= 0),
            CONSTRAINT ck_traslado_linea_recibida_no_negativa CHECK (cantidad_recibida >= 0),
            CONSTRAINT ck_traslado_linea_motivo_cambio_largo CHECK (char_length(motivo_cambio) <= 300)
        )
        """
    )
    op.execute("ALTER TABLE abasto.traslado_linea ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.traslado_linea FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY traslado_linea_empresa ON abasto.traslado_linea
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY traslado_linea_soporte ON abasto.traslado_linea AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY traslado_linea_soporte_borra ON abasto.traslado_linea AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY traslado_linea_padre ON abasto.traslado_linea AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (EXISTS (SELECT 1 FROM abasto.traslado t WHERE t.id = traslado_id))
          WITH CHECK (EXISTS (SELECT 1 FROM abasto.traslado t WHERE t.id = traslado_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.traslado_linea TO abasto_api")
    op.execute("GRANT SELECT ON abasto.traslado_linea TO abasto_worker")
    op.execute(
        "CREATE TRIGGER traslado_linea_marcar_actualizacion BEFORE UPDATE ON abasto.traslado_linea FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )

    op.execute(
        """
        CREATE TABLE abasto.traslado_recepcion (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            traslado_id uuid NOT NULL,
            traslado_linea_id uuid NOT NULL,
            producto_id uuid NOT NULL,
            fecha_recepcion date NOT NULL,
            cantidad abasto.cantidad NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_traslado_recepcion PRIMARY KEY (id),
            CONSTRAINT fk_traslado_recepcion_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_traslado_recepcion_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_traslado_recepcion_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_traslado_recepcion_empresa_id_traslado_id_traslado FOREIGN KEY (empresa_id, traslado_id) REFERENCES abasto.traslado (empresa_id, id),
            CONSTRAINT fk_traslado_recepcion_empresa_id_traslado_linea_id_traslado_linea FOREIGN KEY (empresa_id, traslado_linea_id) REFERENCES abasto.traslado_linea (empresa_id, id),
            CONSTRAINT fk_traslado_recepcion_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT ck_traslado_recepcion_cantidad_positiva CHECK (cantidad > 0)
        )
        """
    )
    op.execute("CREATE INDEX ix_traslado_recepcion_empresa_id_traslado_id ON abasto.traslado_recepcion (empresa_id, traslado_id)")
    op.execute("ALTER TABLE abasto.traslado_recepcion ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.traslado_recepcion FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY traslado_recepcion_empresa ON abasto.traslado_recepcion
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY traslado_recepcion_soporte ON abasto.traslado_recepcion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY traslado_recepcion_soporte_borra ON abasto.traslado_recepcion AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY traslado_recepcion_padre ON abasto.traslado_recepcion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (EXISTS (SELECT 1 FROM abasto.traslado t WHERE t.id = traslado_id))
          WITH CHECK (EXISTS (SELECT 1 FROM abasto.traslado t WHERE t.id = traslado_id))
        """
    )
    op.execute("GRANT SELECT, INSERT ON abasto.traslado_recepcion TO abasto_api")
    op.execute("GRANT SELECT ON abasto.traslado_recepcion TO abasto_worker")

    op.execute("RESET ROLE")
    try:
        op.execute("DELETE FROM abasto.transicion_permitida WHERE entidad = 'traslado'")
        valores = ", ".join(f"('traslado', '{d}', '{h}')" for d, h in _TRANSICIONES)
        op.execute(f"INSERT INTO abasto.transicion_permitida (entidad, desde, hacia) VALUES {valores}")  # noqa: S608
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    # Las transiciones quedan: `transiciones.csv` ya trae la máquina nueva, así que una base creada desde cero la tiene antes
    # de esta revisión.
    op.execute("DROP TABLE abasto.traslado_recepcion")
    op.execute("DROP TABLE abasto.traslado_linea")
    op.execute("DROP TABLE abasto.traslado")
