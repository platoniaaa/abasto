# ruff: noqa: E501 -- cada sentencia SQL va completa
"""carga en dos pasos: archivo por partes, análisis con mapeo y limpieza, y mapeo de columnas recordado por empresa

Revision ID: d1a3c5e7f9b2
Revises: e4f6a8c0d2b3
Create Date: 2026-11-19 16:00:00

02 RF-DAT-040 a RF-DAT-046: la persona sube el archivo (por partes de hasta 1 MB, con avance), revisa el mapeo de columnas, la
limpieza y los duplicados propuestos, y solo al confirmar se guardan los datos. Tres tablas:

- `carga_previa`: el archivo que espera confirmación, con su máquina `subiendo → analizando → lista → confirmando →
  confirmada | rechazada` y `descartada`. RLS E y Sp.
- `carga_parte`: los trozos del archivo; se borran con su carga. RLS E, Sp y H (su carga).
- `mapeo_columna`: encabezado normalizado → campo, por empresa y tipo (RF-DAT-046). RLS E y Sp.

Corre como `abasto_owner`; las transiciones se escriben sin rol, como en `b7e2c4a9d351`.
TODO(definitiva): el archivo en el almacenamiento de objetos (06 RF-SEG-015) y el trabajo `cargas.procesar` en el trabajador.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO

revision: str = "d1a3c5e7f9b2"
down_revision: str | Sequence[str] | None = "e4f6a8c0d2b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TRANSICIONES = (
    ("_nueva", "subiendo"),
    ("subiendo", "analizando"),
    ("subiendo", "descartada"),
    ("analizando", "lista"),
    ("analizando", "rechazada"),
    ("lista", "analizando"),
    ("lista", "confirmando"),
    ("lista", "descartada"),
    ("confirmando", "confirmada"),
    ("confirmando", "rechazada"),
    ("confirmando", "lista"),
    ("rechazada", "analizando"),
    ("rechazada", "descartada"),
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE abasto.carga_previa (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            tipo text NOT NULL,
            nombre_archivo text NOT NULL,
            tamano_bytes bigint NOT NULL,
            partes_esperadas integer NOT NULL,
            estado text NOT NULL DEFAULT 'subiendo',
            progreso smallint NOT NULL DEFAULT 0,
            analisis jsonb,
            resultado jsonb,
            mensaje_error text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_carga_previa PRIMARY KEY (id),
            CONSTRAINT fk_carga_previa_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_carga_previa_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_carga_previa_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_carga_previa_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_carga_previa_tipo_valido CHECK (tipo IN ('proveedores', 'productos', 'ventas', 'stock')),
            CONSTRAINT ck_carga_previa_estado_valido CHECK (estado IN ('subiendo', 'analizando', 'lista', 'confirmando', 'confirmada', 'rechazada', 'descartada')),
            CONSTRAINT ck_carga_previa_tamano_positivo CHECK (tamano_bytes > 0),
            CONSTRAINT ck_carga_previa_partes_validas CHECK (partes_esperadas BETWEEN 1 AND 1000),
            CONSTRAINT ck_carga_previa_progreso_valido CHECK (progreso BETWEEN 0 AND 100),
            CONSTRAINT ck_carga_previa_nombre_archivo_largo CHECK (char_length(nombre_archivo) <= 255)
        )
        """
    )
    op.execute("CREATE INDEX ix_carga_previa_empresa_id_creado_en ON abasto.carga_previa (empresa_id, creado_en)")
    op.execute("ALTER TABLE abasto.carga_previa ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.carga_previa FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY carga_previa_empresa ON abasto.carga_previa
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY carga_previa_soporte ON abasto.carga_previa AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY carga_previa_soporte_borra ON abasto.carga_previa AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.carga_previa TO abasto_api")
    op.execute("GRANT SELECT, UPDATE ON abasto.carga_previa TO abasto_worker")
    op.execute(
        "CREATE TRIGGER carga_previa_marcar_actualizacion BEFORE UPDATE ON abasto.carga_previa FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute(
        "CREATE TRIGGER carga_previa_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.carga_previa FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()"
    )

    op.execute(
        """
        CREATE TABLE abasto.carga_parte (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            carga_previa_id uuid NOT NULL,
            numero integer NOT NULL,
            contenido bytea NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_carga_parte PRIMARY KEY (id),
            CONSTRAINT fk_carga_parte_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_carga_parte_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT uq_carga_parte_carga_previa_id_numero UNIQUE (carga_previa_id, numero),
            CONSTRAINT fk_carga_parte_empresa_id_carga_previa_id_carga_previa FOREIGN KEY (empresa_id, carga_previa_id) REFERENCES abasto.carga_previa (empresa_id, id) ON DELETE CASCADE,
            CONSTRAINT ck_carga_parte_numero_no_negativo CHECK (numero >= 0)
        )
        """
    )
    op.execute("ALTER TABLE abasto.carga_parte ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.carga_parte FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY carga_parte_empresa ON abasto.carga_parte
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY carga_parte_soporte ON abasto.carga_parte AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY carga_parte_soporte_borra ON abasto.carga_parte AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY carga_parte_padre ON abasto.carga_parte AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (EXISTS (SELECT 1 FROM abasto.carga_previa c WHERE c.id = carga_previa_id))
          WITH CHECK (EXISTS (SELECT 1 FROM abasto.carga_previa c WHERE c.id = carga_previa_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.carga_parte TO abasto_api")
    op.execute("GRANT SELECT ON abasto.carga_parte TO abasto_worker")

    op.execute(
        """
        CREATE TABLE abasto.mapeo_columna (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            tipo text NOT NULL,
            encabezado text NOT NULL,
            campo text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_mapeo_columna PRIMARY KEY (id),
            CONSTRAINT fk_mapeo_columna_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_mapeo_columna_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT uq_mapeo_columna_empresa_id_tipo_encabezado UNIQUE (empresa_id, tipo, encabezado),
            CONSTRAINT fk_mapeo_columna_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_mapeo_columna_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_mapeo_columna_tipo_valido CHECK (tipo IN ('proveedores', 'productos', 'ventas', 'stock')),
            CONSTRAINT ck_mapeo_columna_encabezado_normalizado CHECK (encabezado ~ '^[a-z0-9]{1,200}$'),
            CONSTRAINT ck_mapeo_columna_campo_valido CHECK (campo ~ '^[a-z_]{1,60}$')
        )
        """
    )
    op.execute("ALTER TABLE abasto.mapeo_columna ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.mapeo_columna FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY mapeo_columna_empresa ON abasto.mapeo_columna
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY mapeo_columna_soporte ON abasto.mapeo_columna AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY mapeo_columna_soporte_borra ON abasto.mapeo_columna AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.mapeo_columna TO abasto_api")
    op.execute("GRANT SELECT ON abasto.mapeo_columna TO abasto_worker")
    op.execute(
        "CREATE TRIGGER mapeo_columna_marcar_actualizacion BEFORE UPDATE ON abasto.mapeo_columna FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )

    op.execute("RESET ROLE")
    try:
        op.execute("DELETE FROM abasto.transicion_permitida WHERE entidad = 'carga_previa'")
        valores = ", ".join(f"('carga_previa', '{d}', '{h}')" for d, h in _TRANSICIONES)
        op.execute(f"INSERT INTO abasto.transicion_permitida (entidad, desde, hacia) VALUES {valores}")  # noqa: S608
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    # Las transiciones quedan: `transiciones.csv` ya trae la máquina, como en `b7e2c4a9d351`.
    op.execute("DROP TABLE abasto.mapeo_columna")
    op.execute("DROP TABLE abasto.carga_parte")
    op.execute("DROP TABLE abasto.carga_previa")
