# ruff: noqa: E501 -- cada sentencia SQL va completa
"""pregunta diaria de recepción: «¿Llegó el pedido?» (04 RF-COM-035, decisión del fundador del 05-12-2026)

Revision ID: d3f5a7c9e1b4
Revises: c1e3a5b7d9f2
Create Date: 2026-12-05 10:00:00

- `orden_compra_pregunta_recepcion`: una fila por OC que Abasto preguntó alguna vez si llegó. Guarda la serie de avisos sin
  respuesta (`primera_pregunta_dia`, `ultimo_aviso_dia`, `avisos_enviados`), desde cuándo se vuelve a preguntar
  (`preguntar_desde`: la fecha nueva que dio la persona o el día hábil siguiente) y la última respuesta con quién y cuándo.
  `fecha_nueva` guarda la fecha que dio la persona al responder «No ha llegado»: pasa a ser la fecha esperada de la OC (y su
  atraso se mide desde ella) mientras el proveedor no confirme otra después (04 RF-COM-020, decisión punto 2c).
- La columna de la respuesta se llama `ultima_respuesta`, no `estado`: no es una máquina de estados (07 RF-BD-002.CA2).
- RLS E, Sp y S, como `recepcion`: cada empresa ve solo sus filas y el Encargado solo las de sus sucursales.
- `abasto_api` y `abasto_worker` leen, insertan y cambian; nadie borra salvo `abasto_puerta` en el borrado de la empresa.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "d3f5a7c9e1b4"
down_revision: str | Sequence[str] | None = "c1e3a5b7d9f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLA = "orden_compra_pregunta_recepcion"
_SUCURSAL = (
    "(SELECT app.todas_las_sucursales()) OR sucursal_id = ANY (coalesce((SELECT app.sucursales_del_contexto()), '{}'::uuid[]))"
)


def upgrade() -> None:
    op.execute(
        f"""
        CREATE TABLE abasto.{_TABLA} (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            orden_compra_id uuid NOT NULL,
            sucursal_id uuid NOT NULL,
            primera_pregunta_dia date,
            ultimo_aviso_dia date,
            avisos_enviados smallint NOT NULL DEFAULT 0,
            preguntar_desde date,
            fecha_nueva date,
            ultima_respuesta text,
            respondida_por uuid,
            respondida_en timestamptz,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_{_TABLA} PRIMARY KEY (id),
            CONSTRAINT fk_{_TABLA}_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_{_TABLA}_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT uq_{_TABLA}_empresa_id_orden_compra_id UNIQUE (empresa_id, orden_compra_id),
            CONSTRAINT fk_{_TABLA}_empresa_id_orden_compra_id_orden_compra FOREIGN KEY (empresa_id, orden_compra_id) REFERENCES abasto.orden_compra (empresa_id, id) ON DELETE CASCADE,
            CONSTRAINT fk_{_TABLA}_empresa_id_sucursal_id_sucursal FOREIGN KEY (empresa_id, sucursal_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_{_TABLA}_respondida_por_usuario FOREIGN KEY (respondida_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_{_TABLA}_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_{_TABLA}_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_{_TABLA}_avisos_enviados_no_negativo CHECK (avisos_enviados >= 0),
            CONSTRAINT ck_{_TABLA}_ultima_respuesta_valida CHECK (ultima_respuesta IS NULL OR ultima_respuesta IN ('completo', 'parcial', 'no_llego'))
        )
        """
    )
    op.execute(f"CREATE INDEX ix_{_TABLA}_empresa_id_sucursal_id ON abasto.{_TABLA} (empresa_id, sucursal_id)")
    op.execute(f"ALTER TABLE abasto.{_TABLA} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE abasto.{_TABLA} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY {_TABLA}_empresa ON abasto.{_TABLA}
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        f"""
        CREATE POLICY {_TABLA}_soporte ON abasto.{_TABLA} AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        f"""
        CREATE POLICY {_TABLA}_soporte_borra ON abasto.{_TABLA} AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        f"""
        CREATE POLICY {_TABLA}_sucursal ON abasto.{_TABLA} AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ({_SUCURSAL})
          WITH CHECK ({_SUCURSAL})
        """
    )
    op.execute(
        f"CREATE TRIGGER {_TABLA}_marcar_actualizacion BEFORE UPDATE ON abasto.{_TABLA} FOR EACH ROW "
        "EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    # Como toda tabla con `empresa_id` (a1c4e7b0d3f6): una empresa eliminada no recibe filas nuevas.
    op.execute(
        f"CREATE TRIGGER {_TABLA}_empresa_eliminada AFTER INSERT ON abasto.{_TABLA} REFERENCING NEW TABLE AS nuevas "
        "FOR EACH STATEMENT EXECUTE FUNCTION app.rechazar_empresa_eliminada()"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON abasto.{_TABLA} TO abasto_api, abasto_worker")
    # Borrado de la empresa (app.eliminar_datos_empresa_lote).
    op.execute(f"GRANT SELECT, DELETE ON abasto.{_TABLA} TO abasto_puerta")


def downgrade() -> None:
    op.execute(f"DROP TABLE abasto.{_TABLA}")
