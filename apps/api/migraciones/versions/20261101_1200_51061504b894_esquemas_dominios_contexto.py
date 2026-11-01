"""Esquemas, dominios y funciones de contexto.

Revision ID: 51061504b894
Revises:
Create Date: 2026-11-01 12:00

Primera revisión (07 RF-BD-001, RF-BD-003, RF-BD-004, RF-BD-027; 06 RF-SEG-002). Corre como `abasto_owner` (`SET ROLE` de env.py),
así que todo lo que crea queda a nombre de ese rol. Cada sentencia va escrita a mano y completa en su `op.execute`
(RF-BD-027.CA3 y CA7), sin armarla con bucles: esta lista de GRANT es la fuente de la matriz inicial de privilegios de la
batería de catálogo (Tarea 6) y debe poder leerse y buscarse tal cual.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "51061504b894"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Ninguna función que el dueño cree después queda con EXECUTE para PUBLIC. Va primero: las de esta revisión ya nacen así.
    op.execute("ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC")

    # Esquemas (RF-BD-003.CA1 y CA2). `abasto` ya existe: env.py lo crea, porque Alembic guarda su tabla de versión ahí.
    op.execute("CREATE SCHEMA app AUTHORIZATION abasto_owner")
    op.execute("CREATE SCHEMA better_auth AUTHORIZATION abasto_owner")
    op.execute("CREATE SCHEMA procrastinate AUTHORIZATION abasto_owner")
    op.execute("REVOKE ALL ON SCHEMA abasto FROM PUBLIC")
    op.execute("REVOKE ALL ON SCHEMA app FROM PUBLIC")
    op.execute("REVOKE ALL ON SCHEMA better_auth FROM PUBLIC")
    op.execute("REVOKE ALL ON SCHEMA procrastinate FROM PUBLIC")

    # Uso de los esquemas (RF-BD-003.CA5): la API y el trabajador no tocan better_auth; abasto_auth solo toca better_auth.
    op.execute("GRANT USAGE ON SCHEMA abasto, app TO abasto_api, abasto_worker")
    op.execute("GRANT USAGE ON SCHEMA better_auth TO abasto_auth")

    # El respaldo lee todo (06 RF-SEG-002 "lectura de todo"): lo que hay ahora y lo que el dueño cree después.
    op.execute("GRANT USAGE ON SCHEMA abasto, app, better_auth, procrastinate TO abasto_respaldo")
    op.execute("GRANT SELECT ON ALL TABLES IN SCHEMA abasto, app, better_auth, procrastinate TO abasto_respaldo")
    op.execute("GRANT SELECT ON ALL SEQUENCES IN SCHEMA abasto, app, better_auth, procrastinate TO abasto_respaldo")
    op.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA abasto, app, better_auth, procrastinate "
        "GRANT SELECT ON TABLES TO abasto_respaldo"
    )
    op.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA abasto, app, better_auth, procrastinate "
        "GRANT SELECT ON SEQUENCES TO abasto_respaldo"
    )

    # Dominios, con el texto de la "Especificación de tipos" de 07 RF-BD-001 (CA4: fuera de rango da SQLSTATE 23514).
    op.execute("CREATE DOMAIN abasto.cantidad AS numeric(14,4)")
    op.execute("CREATE DOMAIN abasto.monto_clp AS numeric(16,4)")
    op.execute("CREATE DOMAIN abasto.fraccion AS numeric(7,6) CHECK (VALUE >= 0 AND VALUE <= 1)")
    op.execute("CREATE DOMAIN abasto.dias_habiles AS numeric(8,2) CHECK (VALUE >= 0)")
    op.execute("CREATE DOMAIN abasto.dias_semana AS smallint[] CHECK (VALUE <@ ARRAY[1,2,3,4,5,6,7]::smallint[])")
    op.execute("CREATE DOMAIN abasto.rut AS text CHECK (VALUE ~ '^[0-9]{7,8}-[0-9K]$')")
    op.execute(r"CREATE DOMAIN abasto.correo AS text CHECK (VALUE = lower(VALUE) AND VALUE ~ '^[^@\s]+@[^@\s]+$')")

    # Funciones de contexto (07 RF-BD-004): leen las variables de la transacción que fija app.fijar_contexto (B1). Todas
    # LANGUAGE sql STABLE, SECURITY INVOKER y SET search_path = ''. Solo la API y el trabajador pueden ejecutarlas.
    op.execute(
        """
        CREATE FUNCTION app.empresa_actual() RETURNS uuid LANGUAGE sql STABLE SET search_path = ''
        AS $cuerpo$ SELECT nullif(current_setting('app.empresa_id', true), '')::uuid $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.usuario_actual() RETURNS uuid LANGUAGE sql STABLE SET search_path = ''
        AS $cuerpo$ SELECT nullif(current_setting('app.usuario_id', true), '')::uuid $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.rol_actual() RETURNS text LANGUAGE sql STABLE SET search_path = ''
        AS $cuerpo$ SELECT coalesce(nullif(current_setting('app.rol', true), ''), 'ninguno') $cuerpo$
        """
    )
    # `x = 'si'` da NULL en una sesión que nunca fijó la variable; una función `es_*` devuelve siempre true o false.
    op.execute(
        """
        CREATE FUNCTION app.es_plataforma() RETURNS boolean LANGUAGE sql STABLE SET search_path = ''
        AS $cuerpo$ SELECT coalesce(current_setting('app.es_plataforma', true) = 'si', false) $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.acceso_soporte_actual() RETURNS uuid LANGUAGE sql STABLE SET search_path = ''
        AS $cuerpo$ SELECT nullif(current_setting('app.acceso_soporte_id', true), '')::uuid $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.empresa_actual() FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION app.usuario_actual() FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION app.rol_actual() FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION app.es_plataforma() FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION app.acceso_soporte_actual() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.empresa_actual() TO abasto_api, abasto_worker")
    op.execute("GRANT EXECUTE ON FUNCTION app.usuario_actual() TO abasto_api, abasto_worker")
    op.execute("GRANT EXECUTE ON FUNCTION app.rol_actual() TO abasto_api, abasto_worker")
    op.execute("GRANT EXECUTE ON FUNCTION app.es_plataforma() TO abasto_api, abasto_worker")
    op.execute("GRANT EXECUTE ON FUNCTION app.acceso_soporte_actual() TO abasto_api, abasto_worker")

    # Trigger de autoría y versión de fila (07 RF-BD-001.CA5). Solo lo disparan los triggers de las tablas: nadie lo llama, así
    # que ningún rol necesita EXECUTE (PostgreSQL lo exige al crear el trigger, y lo crea el dueño).
    op.execute(
        """
        CREATE FUNCTION app.marcar_actualizacion() RETURNS trigger LANGUAGE plpgsql SET search_path = ''
        AS $cuerpo$
        BEGIN
            NEW.actualizado_en := now();
            NEW.actualizado_por := app.usuario_actual();
            NEW.revision := OLD.revision + 1;
            RETURN NEW;
        END
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.marcar_actualizacion() FROM PUBLIC")

    # La tabla de versión de Alembic también tiene RLS forzada (decisión 11 del plan B0): las migraciones corren como abasto_owner
    # (con SET ROLE ya no rige el BYPASSRLS de abasto_migraciones) y la API y el trabajador solo la leen, al arrancar.
    op.execute("ALTER TABLE abasto.alembic_version ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.alembic_version FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY alembic_version_migraciones ON abasto.alembic_version "
        "FOR ALL TO abasto_owner USING (true) WITH CHECK (true)"
    )
    op.execute(
        "CREATE POLICY alembic_version_lectura ON abasto.alembic_version FOR SELECT TO abasto_api, abasto_worker USING (true)"
    )
    op.execute("GRANT SELECT ON abasto.alembic_version TO abasto_api, abasto_worker")


def downgrade() -> None:
    # Quita todo lo de arriba salvo el esquema `abasto`, que guarda la tabla de versión de Alembic, y en el orden inverso.
    op.execute("REVOKE SELECT ON abasto.alembic_version FROM abasto_api, abasto_worker")
    op.execute("DROP POLICY alembic_version_lectura ON abasto.alembic_version")
    op.execute("DROP POLICY alembic_version_migraciones ON abasto.alembic_version")
    op.execute("ALTER TABLE abasto.alembic_version NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.alembic_version DISABLE ROW LEVEL SECURITY")

    op.execute("DROP FUNCTION app.marcar_actualizacion()")
    op.execute("DROP FUNCTION app.acceso_soporte_actual()")
    op.execute("DROP FUNCTION app.es_plataforma()")
    op.execute("DROP FUNCTION app.rol_actual()")
    op.execute("DROP FUNCTION app.usuario_actual()")
    op.execute("DROP FUNCTION app.empresa_actual()")

    op.execute("DROP DOMAIN abasto.correo")
    op.execute("DROP DOMAIN abasto.rut")
    op.execute("DROP DOMAIN abasto.dias_semana")
    op.execute("DROP DOMAIN abasto.dias_habiles")
    op.execute("DROP DOMAIN abasto.fraccion")
    op.execute("DROP DOMAIN abasto.monto_clp")
    op.execute("DROP DOMAIN abasto.cantidad")

    op.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA abasto, app, better_auth, procrastinate "
        "REVOKE SELECT ON SEQUENCES FROM abasto_respaldo"
    )
    op.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA abasto, app, better_auth, procrastinate "
        "REVOKE SELECT ON TABLES FROM abasto_respaldo"
    )
    op.execute("REVOKE SELECT ON ALL SEQUENCES IN SCHEMA abasto, app, better_auth, procrastinate FROM abasto_respaldo")
    op.execute("REVOKE SELECT ON ALL TABLES IN SCHEMA abasto, app, better_auth, procrastinate FROM abasto_respaldo")
    op.execute("REVOKE USAGE ON SCHEMA abasto, app, better_auth, procrastinate FROM abasto_respaldo")
    op.execute("REVOKE USAGE ON SCHEMA better_auth FROM abasto_auth")
    op.execute("REVOKE USAGE ON SCHEMA abasto, app FROM abasto_api, abasto_worker")

    op.execute("DROP SCHEMA procrastinate")
    op.execute("DROP SCHEMA better_auth")
    op.execute("DROP SCHEMA app")

    # Vuelve al valor de fábrica de PostgreSQL: las funciones nuevas del dueño quedan con EXECUTE para PUBLIC.
    op.execute("ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner GRANT EXECUTE ON FUNCTIONS TO PUBLIC")
