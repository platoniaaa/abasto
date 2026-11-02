"""Tablas de referencia: plan, configuracion_plataforma, feriado y transicion_permitida.

Revision ID: 3f8a1c5d9e27
Revises: 51061504b894
Create Date: 2026-11-01 12:10

Crea las cuatro tablas sin empresa de 07 §3.4.1, §3.4.2 y §3.4.8 (RF-BD-010, RF-BD-011, RF-BD-019), cada una con RLS activada y
forzada, la política de lectura global y el GRANT de lectura (decisión 2 del plan B0); todo en esta misma revisión
(RF-BD-027.CA3). Solo se lee: la escritura en contexto de plataforma llega con RF-BD-006, en B1. Las FK de `creado_por` y
`actualizado_por` a `usuario` las agrega B1. Cada sentencia va escrita a mano y completa (RF-BD-027.CA7).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "3f8a1c5d9e27"
down_revision: str | Sequence[str] | None = "51061504b894"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # plan (07 §3.4.1): una fila por versión; de solo inserción.
    op.execute(
        """
        CREATE TABLE abasto.plan (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            codigo text NOT NULL,
            nombre text NOT NULL,
            limite_sucursales integer NOT NULL,
            limite_usuarios integer NOT NULL,
            limite_productos integer NOT NULL,
            ia_tope_mensual_usd numeric(10,2) NOT NULL,
            red_multisucursal boolean NOT NULL,
            abastin_permanente boolean NOT NULL,
            conectores boolean NOT NULL,
            canales_mensajeria boolean NOT NULL,
            cobro_en_linea boolean NOT NULL,
            onboarding_conversacional boolean NOT NULL,
            precio_mensual_clp abasto.monto_clp,
            vigente_desde timestamptz NOT NULL,
            motivo text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_plan PRIMARY KEY (id),
            CONSTRAINT uq_plan_codigo_vigente_desde UNIQUE (codigo, vigente_desde),
            CONSTRAINT ck_plan_codigo_valido CHECK (codigo IN ('gratis', 'pago')),
            CONSTRAINT ck_plan_limites_minimos CHECK (limite_sucursales >= 1 AND limite_usuarios >= 1 AND limite_productos >= 1),
            CONSTRAINT ck_plan_ia_tope_no_negativo CHECK (ia_tope_mensual_usd >= 0)
        )
        """
    )
    op.execute("ALTER TABLE abasto.plan ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.plan FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY plan_lectura_global ON abasto.plan FOR SELECT TO abasto_api, abasto_worker USING (true)")
    op.execute("GRANT SELECT ON abasto.plan TO abasto_api, abasto_worker")

    # configuracion_plataforma (07 §3.4.1): las claves de nivel P de 00 §8; de solo inserción.
    op.execute(
        """
        CREATE TABLE abasto.configuracion_plataforma (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            clave text NOT NULL,
            valor jsonb NOT NULL,
            vigente_desde timestamptz NOT NULL,
            motivo text NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_configuracion_plataforma PRIMARY KEY (id),
            CONSTRAINT uq_configuracion_plataforma_clave_vigente_desde UNIQUE (clave, vigente_desde)
        )
        """
    )
    op.execute("ALTER TABLE abasto.configuracion_plataforma ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.configuracion_plataforma FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY configuracion_plataforma_lectura_global ON abasto.configuracion_plataforma "
        "FOR SELECT TO abasto_api, abasto_worker USING (true)"
    )
    op.execute("GRANT SELECT ON abasto.configuracion_plataforma TO abasto_api, abasto_worker")

    # feriado (07 §3.4.2): sin empresa; editable [AE], con su trigger de autoría y versión de fila (RF-BD-001.CA5).
    op.execute(
        """
        CREATE TABLE abasto.feriado (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            fecha date NOT NULL,
            nombre text NOT NULL,
            tipo text NOT NULL,
            region_codigo text,
            comuna text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_feriado PRIMARY KEY (id),
            CONSTRAINT ck_feriado_tipo_valido CHECK (tipo IN ('nacional', 'irrenunciable', 'regional')),
            CONSTRAINT ck_feriado_region_si_y_solo_si_regional CHECK ((tipo = 'regional') = (region_codigo IS NOT NULL)),
            CONSTRAINT ck_feriado_comuna_solo_regional CHECK (tipo = 'regional' OR comuna IS NULL)
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_feriado_fecha_region_comuna "
        "ON abasto.feriado (fecha, coalesce(region_codigo, ''), coalesce(comuna, ''))"
    )
    op.execute(
        "CREATE TRIGGER feriado_marcar_actualizacion BEFORE UPDATE ON abasto.feriado "
        "FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute("ALTER TABLE abasto.feriado ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.feriado FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY feriado_lectura_global ON abasto.feriado FOR SELECT TO abasto_api, abasto_worker USING (true)")
    op.execute("GRANT SELECT ON abasto.feriado TO abasto_api, abasto_worker")

    # transicion_permitida (07 §3.4.8): solo la cambian las migraciones; PK (entidad, desde, hacia).
    op.execute(
        """
        CREATE TABLE abasto.transicion_permitida (
            entidad text NOT NULL,
            desde text NOT NULL,
            hacia text NOT NULL,
            CONSTRAINT pk_transicion_permitida PRIMARY KEY (entidad, desde, hacia)
        )
        """
    )
    op.execute("ALTER TABLE abasto.transicion_permitida ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.transicion_permitida FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY transicion_permitida_lectura_global ON abasto.transicion_permitida "
        "FOR SELECT TO abasto_api, abasto_worker USING (true)"
    )
    op.execute("GRANT SELECT ON abasto.transicion_permitida TO abasto_api, abasto_worker")


def downgrade() -> None:
    op.execute("DROP TABLE abasto.transicion_permitida")
    op.execute("DROP TABLE abasto.feriado")
    op.execute("DROP TABLE abasto.configuracion_plataforma")
    op.execute("DROP TABLE abasto.plan")
