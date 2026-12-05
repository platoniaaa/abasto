# ruff: noqa: E501 -- cada sentencia SQL va completa
"""flexibilidad de compras: «No reponer», motivo opcional, líneas calzadas y pedidos de sucursal

Revision ID: a7c9e1f3b5d8
Revises: d3f5a7c9e1b4
Create Date: 2026-12-05 10:00:00

Decisión del fundador del bloque 4 («flexibilidad»):

- `politica_asignada` gana `motivo_codigo` (por qué no se repone: descontinuado por el proveedor, sale de la línea u otro) y
  `vigente_desde` (desde qué fecha rige). «No reponer» es la política `no_comprar` de alcance producto; no hay otra marca.
- `ajuste_manual.motivo` pasa a ser opcional: subir o bajar lo sugerido no pide motivo (si lo trae, no puede ser vacío).
- `orden_compra_linea.tipo_linea` separa la reposición normal de la compra calzada (contra un pedido confirmado de un cliente)
  y del pedido de una sucursal. Un mismo producto puede ir dos veces en la OC si es de tipos distintos: la UNIQUE pasa a
  `(orden_compra_id, producto_id, tipo_linea)`.
- `compra_calzada`: la compra para un cliente, con su referencia (texto libre) y la fecha en que lo necesita. RLS E, Sp, S.
- `solicitud_sucursal`: lo que pide un Encargado para su sucursal (del catálogo o como texto); el Comprador la acepta o la
  rechaza. RLS E, Sp, S.

`orden_compra_linea_id` de las dos tablas nuevas no lleva acción al borrar: los servicios sueltan la calzada o la solicitud antes
de borrar la línea (la FK compuesta no admite `SET NULL` sin dejar `empresa_id` nulo).
Corre como `abasto_owner`; las transiciones se escriben sin rol, como en `b7e2c4a9d351`.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO

revision: str = "a7c9e1f3b5d8"
down_revision: str | Sequence[str] | None = "d3f5a7c9e1b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TRANSICIONES = (
    ("compra_calzada", "_nueva", "pendiente"),
    ("compra_calzada", "_nueva", "en_orden"),
    ("compra_calzada", "pendiente", "en_orden"),
    ("compra_calzada", "pendiente", "anulada"),
    ("compra_calzada", "en_orden", "pendiente"),
    ("compra_calzada", "en_orden", "entregada"),
    ("compra_calzada", "en_orden", "anulada"),
    ("solicitud_sucursal", "_nueva", "pendiente"),
    ("solicitud_sucursal", "pendiente", "aceptada"),
    ("solicitud_sucursal", "pendiente", "rechazada"),
    ("solicitud_sucursal", "aceptada", "pendiente"),
)


def upgrade() -> None:
    # 1. «No reponer»: por qué y desde cuándo, en la política `no_comprar` de alcance producto.
    op.execute("ALTER TABLE abasto.politica_asignada ADD COLUMN motivo_codigo text, ADD COLUMN vigente_desde date")
    op.execute(
        "ALTER TABLE abasto.politica_asignada ADD CONSTRAINT ck_politica_asignada_motivo_codigo_valido "
        "CHECK (motivo_codigo IN ('descontinuado_proveedor', 'sale_de_linea', 'otro')) NOT VALID"
    )
    op.execute("ALTER TABLE abasto.politica_asignada VALIDATE CONSTRAINT ck_politica_asignada_motivo_codigo_valido")

    # 2. El motivo del ajuste deja de ser obligatorio; si viene, no puede ser solo espacios.
    op.execute("ALTER TABLE abasto.ajuste_manual ALTER COLUMN motivo DROP NOT NULL")
    op.execute(
        "ALTER TABLE abasto.ajuste_manual DROP CONSTRAINT ck_ajuste_manual_motivo_con_texto, "
        "ADD CONSTRAINT ck_ajuste_manual_motivo_con_texto CHECK (motivo IS NULL OR btrim(motivo) <> '') NOT VALID"
    )
    op.execute("ALTER TABLE abasto.ajuste_manual VALIDATE CONSTRAINT ck_ajuste_manual_motivo_con_texto")

    # 3. Tipo de línea de la OC: reposición, calzada o pedido de sucursal.
    op.execute("ALTER TABLE abasto.orden_compra_linea ADD COLUMN tipo_linea text NOT NULL DEFAULT 'reposicion'")
    op.execute(
        "ALTER TABLE abasto.orden_compra_linea ADD CONSTRAINT ck_orden_compra_linea_tipo_linea_valido "
        "CHECK (tipo_linea IN ('reposicion', 'calzada', 'pedido_sucursal')) NOT VALID"
    )
    op.execute("ALTER TABLE abasto.orden_compra_linea VALIDATE CONSTRAINT ck_orden_compra_linea_tipo_linea_valido")
    op.execute(
        "ALTER TABLE abasto.orden_compra_linea DROP CONSTRAINT uq_orden_compra_linea_orden_compra_id_producto_id, "
        "ADD CONSTRAINT uq_orden_compra_linea_orden_compra_id_producto_id_tipo_linea UNIQUE (orden_compra_id, producto_id, tipo_linea)"
    )

    # 4. Compra calzada.
    op.execute(
        """
        CREATE TABLE abasto.compra_calzada (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            sucursal_id uuid NOT NULL,
            producto_id uuid NOT NULL,
            cantidad abasto.cantidad NOT NULL,
            referencia_cliente text NOT NULL,
            necesita_para date NOT NULL,
            estado text NOT NULL DEFAULT 'pendiente',
            orden_compra_linea_id uuid,
            fecha_entrega date,
            nota text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_compra_calzada PRIMARY KEY (id),
            CONSTRAINT fk_compra_calzada_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_compra_calzada_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_compra_calzada_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_compra_calzada_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_compra_calzada_empresa_id_sucursal_id_sucursal FOREIGN KEY (empresa_id, sucursal_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_compra_calzada_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT fk_compra_calzada_empresa_id_orden_compra_linea_id_orden_compra_linea FOREIGN KEY (empresa_id, orden_compra_linea_id) REFERENCES abasto.orden_compra_linea (empresa_id, id),
            CONSTRAINT ck_compra_calzada_cantidad_positiva CHECK (cantidad > 0),
            CONSTRAINT ck_compra_calzada_referencia_largo CHECK (char_length(btrim(referencia_cliente)) BETWEEN 1 AND 120),
            CONSTRAINT ck_compra_calzada_nota_largo CHECK (char_length(nota) <= 300),
            CONSTRAINT ck_compra_calzada_estado_valido CHECK (estado IN ('pendiente', 'en_orden', 'entregada', 'anulada')),
            CONSTRAINT ck_compra_calzada_linea_si_en_orden CHECK (estado <> 'en_orden' OR orden_compra_linea_id IS NOT NULL),
            CONSTRAINT ck_compra_calzada_entregada_con_fecha CHECK ((estado = 'entregada') = (fecha_entrega IS NOT NULL))
        )
        """
    )
    op.execute("CREATE INDEX ix_compra_calzada_empresa_id_estado ON abasto.compra_calzada (empresa_id, estado)")
    op.execute(
        "CREATE INDEX ix_compra_calzada_empresa_id_orden_compra_linea_id ON abasto.compra_calzada (empresa_id, orden_compra_linea_id)"
    )
    op.execute("ALTER TABLE abasto.compra_calzada ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.compra_calzada FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY compra_calzada_empresa ON abasto.compra_calzada
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY compra_calzada_soporte ON abasto.compra_calzada AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY compra_calzada_soporte_borra ON abasto.compra_calzada AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY compra_calzada_sucursal ON abasto.compra_calzada AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (app.sucursal_permitida(sucursal_id))
          WITH CHECK (app.sucursal_permitida(sucursal_id))
        """
    )
    op.execute(
        "CREATE TRIGGER compra_calzada_marcar_actualizacion BEFORE UPDATE ON abasto.compra_calzada FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute(
        "CREATE TRIGGER compra_calzada_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.compra_calzada FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.compra_calzada TO abasto_api")
    op.execute("GRANT SELECT ON abasto.compra_calzada TO abasto_worker")
    op.execute("GRANT SELECT, DELETE ON abasto.compra_calzada TO abasto_puerta")  # borrado de la empresa

    # 5. Pedido de una sucursal.
    op.execute(
        """
        CREATE TABLE abasto.solicitud_sucursal (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            sucursal_id uuid NOT NULL,
            producto_id uuid,
            texto_producto text,
            cantidad abasto.cantidad NOT NULL,
            motivo text NOT NULL,
            estado text NOT NULL DEFAULT 'pendiente',
            respuesta text,
            resuelta_por uuid,
            resuelta_en timestamptz,
            orden_compra_linea_id uuid,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_solicitud_sucursal PRIMARY KEY (id),
            CONSTRAINT fk_solicitud_sucursal_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_solicitud_sucursal_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_solicitud_sucursal_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_solicitud_sucursal_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_solicitud_sucursal_resuelta_por_usuario FOREIGN KEY (resuelta_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_solicitud_sucursal_empresa_id_sucursal_id_sucursal FOREIGN KEY (empresa_id, sucursal_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_solicitud_sucursal_empresa_id_producto_id_producto FOREIGN KEY (empresa_id, producto_id) REFERENCES abasto.producto (empresa_id, id),
            CONSTRAINT fk_solicitud_sucursal_empresa_id_orden_compra_linea_id_orden_compra_linea FOREIGN KEY (empresa_id, orden_compra_linea_id) REFERENCES abasto.orden_compra_linea (empresa_id, id),
            CONSTRAINT ck_solicitud_sucursal_cantidad_positiva CHECK (cantidad > 0),
            CONSTRAINT ck_solicitud_sucursal_producto_o_texto CHECK (producto_id IS NOT NULL OR btrim(coalesce(texto_producto, '')) <> ''),
            CONSTRAINT ck_solicitud_sucursal_texto_producto_largo CHECK (char_length(texto_producto) <= 200),
            CONSTRAINT ck_solicitud_sucursal_motivo_largo CHECK (char_length(btrim(motivo)) BETWEEN 1 AND 300),
            CONSTRAINT ck_solicitud_sucursal_respuesta_largo CHECK (char_length(respuesta) <= 300),
            CONSTRAINT ck_solicitud_sucursal_estado_valido CHECK (estado IN ('pendiente', 'aceptada', 'rechazada'))
        )
        """
    )
    op.execute("CREATE INDEX ix_solicitud_sucursal_empresa_id_estado ON abasto.solicitud_sucursal (empresa_id, estado)")
    op.execute(
        "CREATE INDEX ix_solicitud_sucursal_empresa_id_orden_compra_linea_id ON abasto.solicitud_sucursal (empresa_id, orden_compra_linea_id)"
    )
    op.execute("ALTER TABLE abasto.solicitud_sucursal ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.solicitud_sucursal FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY solicitud_sucursal_empresa ON abasto.solicitud_sucursal
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY solicitud_sucursal_soporte ON abasto.solicitud_sucursal AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY solicitud_sucursal_soporte_borra ON abasto.solicitud_sucursal AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY solicitud_sucursal_sucursal ON abasto.solicitud_sucursal AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (app.sucursal_permitida(sucursal_id))
          WITH CHECK (app.sucursal_permitida(sucursal_id))
        """
    )
    op.execute(
        "CREATE TRIGGER solicitud_sucursal_marcar_actualizacion BEFORE UPDATE ON abasto.solicitud_sucursal FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute(
        "CREATE TRIGGER solicitud_sucursal_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.solicitud_sucursal FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.solicitud_sucursal TO abasto_api")
    op.execute("GRANT SELECT ON abasto.solicitud_sucursal TO abasto_worker")
    op.execute("GRANT SELECT, DELETE ON abasto.solicitud_sucursal TO abasto_puerta")  # borrado de la empresa

    # Como toda tabla con `empresa_id` (a1c4e7b0d3f6): una empresa eliminada no recibe filas nuevas.
    for tabla in ("compra_calzada", "solicitud_sucursal"):
        op.execute(
            f"CREATE TRIGGER {tabla}_empresa_eliminada AFTER INSERT ON abasto.{tabla} REFERENCING NEW TABLE AS nuevas "
            "FOR EACH STATEMENT EXECUTE FUNCTION app.rechazar_empresa_eliminada()"
        )

    op.execute("RESET ROLE")
    try:
        op.execute("DELETE FROM abasto.transicion_permitida WHERE entidad IN ('compra_calzada', 'solicitud_sucursal')")
        valores = ", ".join(f"('{e}', '{d}', '{h}')" for e, d, h in _TRANSICIONES)
        op.execute(f"INSERT INTO abasto.transicion_permitida (entidad, desde, hacia) VALUES {valores}")  # noqa: S608
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    # Las transiciones quedan: `transiciones.csv` ya trae las máquinas nuevas, como en `b7e2c4a9d351`.
    op.execute("DROP TABLE abasto.solicitud_sucursal")
    op.execute("DROP TABLE abasto.compra_calzada")
    # Volver a la UNIQUE por producto falla si una OC ya tiene el mismo producto en dos tipos de línea, y así debe ser.
    op.execute(
        "ALTER TABLE abasto.orden_compra_linea DROP CONSTRAINT uq_orden_compra_linea_orden_compra_id_producto_id_tipo_linea, "
        "ADD CONSTRAINT uq_orden_compra_linea_orden_compra_id_producto_id UNIQUE (orden_compra_id, producto_id)"
    )
    op.execute("ALTER TABLE abasto.orden_compra_linea DROP CONSTRAINT ck_orden_compra_linea_tipo_linea_valido")
    op.execute("ALTER TABLE abasto.orden_compra_linea DROP COLUMN tipo_linea")
    op.execute("RESET ROLE")  # abasto_migraciones (BYPASSRLS): con abasto_owner la RLS forzada no deja ver las filas
    try:
        op.execute("UPDATE abasto.ajuste_manual SET motivo = 'Sin motivo' WHERE motivo IS NULL")
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute(
        "ALTER TABLE abasto.ajuste_manual DROP CONSTRAINT ck_ajuste_manual_motivo_con_texto, "
        "ADD CONSTRAINT ck_ajuste_manual_motivo_con_texto CHECK (btrim(motivo) <> '')"
    )
    op.execute("ALTER TABLE abasto.ajuste_manual ALTER COLUMN motivo SET NOT NULL")
    op.execute("ALTER TABLE abasto.politica_asignada DROP CONSTRAINT ck_politica_asignada_motivo_codigo_valido")
    op.execute("ALTER TABLE abasto.politica_asignada DROP COLUMN motivo_codigo, DROP COLUMN vigente_desde")
