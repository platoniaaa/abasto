# ruff: noqa: E501 -- cada sentencia SQL va completa
"""agenda propia de la reunión de puesta en marcha (01 RF-PLAT-074; decisión del fundador del 20-11-2026)

Revision ID: c6e8a0b2d4f7
Revises: b4d6f8a0c2e5
Create Date: 2026-11-20 12:00:00

- `agenda_configuracion` (una fila), `agenda_franja` y `agenda_bloqueo`: la disponibilidad del fundador. Son de la plataforma;
  la configuración y las franjas las lee cualquier contexto (no dicen nada de ninguna empresa), los bloqueos solo la plataforma.
- `reunion` [T]: la reunión de una contratación Premium o Corporativo. `ex_reunion_sin_choque` impide que dos reuniones
  agendadas se pisen, también entre empresas y con dos clientes a la vez; `uq_reunion_vigente`, más de una por solicitud.
- `app.agenda_ocupados` (función de puerta, 07 §3.3.4): los rangos ocupados entre dos instantes (reuniones agendadas de todas
  las empresas y días bloqueados), sin empresa ni persona. Así el cliente calcula sus horarios libres con su propia RLS.
- Transiciones: `reunion` `_nueva → agendada → cancelada`; `solicitud_plan_pago` `llamada_agendada → solicitada`.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO

revision: str = "c6e8a0b2d4f7"
down_revision: str | Sequence[str] | None = "b4d6f8a0c2e5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TRANSICIONES = (
    ("reunion", "_nueva", "agendada"),
    ("reunion", "agendada", "cancelada"),
    ("solicitud_plan_pago", "llamada_agendada", "solicitada"),
)
_AUTORIA_EDITABLE = """
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,"""


def _solo_plataforma(tabla: str, *, lee_todos: bool) -> None:
    op.execute(f"ALTER TABLE abasto.{tabla} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE abasto.{tabla} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {tabla}_plataforma ON abasto.{tabla} FOR ALL TO abasto_api "
        "USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))"
    )
    if lee_todos:
        # Disponibilidad del fundador: no es de ninguna empresa y el cliente la necesita para ver los horarios libres.
        op.execute(f"CREATE POLICY {tabla}_lee ON abasto.{tabla} FOR SELECT TO abasto_api USING (true)")


def upgrade() -> None:
    op.execute(
        f"""
        CREATE TABLE abasto.agenda_configuracion (
            id smallint NOT NULL DEFAULT 1,
            duracion_minutos smallint NOT NULL DEFAULT 45,
            margen_minutos smallint NOT NULL DEFAULT 15,
            anticipacion_minima_horas smallint NOT NULL DEFAULT 24,
            anticipacion_maxima_dias_corridos integer NOT NULL DEFAULT 21,
            cambio_hasta_horas smallint NOT NULL DEFAULT 12,
            enlace_videollamada text,
            zona_horaria text NOT NULL DEFAULT 'America/Santiago',{_AUTORIA_EDITABLE}
            CONSTRAINT pk_agenda_configuracion PRIMARY KEY (id),
            CONSTRAINT fk_agenda_configuracion_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_agenda_configuracion_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_agenda_configuracion_una_fila CHECK (id = 1),
            CONSTRAINT ck_agenda_configuracion_duracion_rango CHECK (duracion_minutos BETWEEN 15 AND 240),
            CONSTRAINT ck_agenda_configuracion_margen_rango CHECK (margen_minutos BETWEEN 0 AND 120),
            CONSTRAINT ck_agenda_configuracion_anticipacion_minima_rango CHECK (anticipacion_minima_horas BETWEEN 0 AND 720),
            CONSTRAINT ck_agenda_configuracion_anticipacion_maxima_rango CHECK (anticipacion_maxima_dias_corridos BETWEEN 1 AND 90),
            CONSTRAINT ck_agenda_configuracion_cambio_rango CHECK (cambio_hasta_horas BETWEEN 0 AND 168),
            CONSTRAINT ck_agenda_configuracion_enlace_https CHECK (enlace_videollamada ~ '^https://[^[:space:][:cntrl:]]+$' AND char_length(enlace_videollamada) <= 300),
            CONSTRAINT ck_agenda_configuracion_zona_santiago CHECK (zona_horaria = 'America/Santiago')
        )
        """
    )
    _solo_plataforma("agenda_configuracion", lee_todos=True)
    op.execute(
        "CREATE TRIGGER agenda_configuracion_marcar_actualizacion BEFORE UPDATE ON abasto.agenda_configuracion FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute(
        """
        CREATE TABLE abasto.agenda_franja (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            dia_semana smallint NOT NULL,
            hora_inicio time NOT NULL,
            hora_fin time NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_agenda_franja PRIMARY KEY (id),
            CONSTRAINT fk_agenda_franja_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT uq_agenda_franja_dia_semana_hora_inicio UNIQUE (dia_semana, hora_inicio),
            CONSTRAINT ck_agenda_franja_dia_semana_rango CHECK (dia_semana BETWEEN 1 AND 7),
            CONSTRAINT ck_agenda_franja_fin_posterior CHECK (hora_fin > hora_inicio)
        )
        """
    )
    _solo_plataforma("agenda_franja", lee_todos=True)
    op.execute(
        """
        CREATE TABLE abasto.agenda_bloqueo (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            fecha_desde date NOT NULL,
            fecha_hasta date NOT NULL,
            motivo text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_agenda_bloqueo PRIMARY KEY (id),
            CONSTRAINT fk_agenda_bloqueo_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_agenda_bloqueo_hasta_posterior CHECK (fecha_hasta >= fecha_desde),
            CONSTRAINT ck_agenda_bloqueo_motivo_largo CHECK (char_length(motivo) <= 200)
        )
        """
    )
    _solo_plataforma("agenda_bloqueo", lee_todos=False)
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.agenda_configuracion TO abasto_api")
    op.execute("GRANT SELECT, INSERT, DELETE ON abasto.agenda_franja, abasto.agenda_bloqueo TO abasto_api")

    op.execute(
        f"""
        CREATE TABLE abasto.reunion (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            solicitud_plan_pago_id uuid NOT NULL,
            estado text NOT NULL DEFAULT 'agendada',
            inicia_en timestamptz NOT NULL,
            termina_en timestamptz NOT NULL,
            bloqueo tstzrange NOT NULL,
            persona_nombre text NOT NULL,
            persona_correo abasto.correo NOT NULL,
            enlace_videollamada text,
            secuencia integer NOT NULL DEFAULT 0,
            recordatorio_enviado_en timestamptz,
            reprogramada_en timestamptz,
            cancelada_en timestamptz,
            cancelada_por uuid,
            motivo_cancelacion text,{_AUTORIA_EDITABLE}
            CONSTRAINT pk_reunion PRIMARY KEY (id),
            CONSTRAINT fk_reunion_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_reunion_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_reunion_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_reunion_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_reunion_cancelada_por_usuario FOREIGN KEY (cancelada_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_reunion_empresa_id_solicitud_plan_pago_id_solicitud_plan_pago FOREIGN KEY (empresa_id, solicitud_plan_pago_id) REFERENCES abasto.solicitud_plan_pago (empresa_id, id),
            CONSTRAINT ck_reunion_estado_valido CHECK (estado IN ('agendada', 'cancelada')),
            CONSTRAINT ck_reunion_termina_posterior CHECK (termina_en > inicia_en),
            CONSTRAINT ck_reunion_bloqueo_cubre CHECK (lower(bloqueo) = inicia_en AND upper(bloqueo) >= termina_en),
            CONSTRAINT ck_reunion_secuencia_no_negativa CHECK (secuencia >= 0),
            CONSTRAINT ck_reunion_persona_nombre_largo CHECK (char_length(persona_nombre) BETWEEN 2 AND 80 AND persona_nombre !~ '[[:cntrl:]]'),
            CONSTRAINT ck_reunion_enlace_https CHECK (enlace_videollamada ~ '^https://[^[:space:][:cntrl:]]+$'),
            CONSTRAINT ck_reunion_motivo_largo CHECK (char_length(motivo_cancelacion) <= 300),
            CONSTRAINT ck_reunion_cancelada_coherente CHECK ((estado = 'cancelada') = (cancelada_en IS NOT NULL)),
            CONSTRAINT ex_reunion_sin_choque EXCLUDE USING gist (bloqueo WITH &&) WHERE (estado = 'agendada')
        )
        """
    )
    op.execute("CREATE UNIQUE INDEX uq_reunion_vigente ON abasto.reunion (solicitud_plan_pago_id) WHERE estado = 'agendada'")
    op.execute("CREATE INDEX ix_reunion_estado_inicia_en ON abasto.reunion (estado, inicia_en)")
    op.execute("ALTER TABLE abasto.reunion ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.reunion FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY reunion_empresa ON abasto.reunion
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY reunion_soporte ON abasto.reunion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY reunion_soporte_borra ON abasto.reunion AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        "CREATE POLICY reunion_plataforma ON abasto.reunion FOR ALL TO abasto_api "
        "USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))"
    )
    # El trabajador `agenda.recordatorios` lee y marca en contexto de plataforma.
    op.execute(
        "CREATE POLICY reunion_plataforma_lee ON abasto.reunion FOR ALL TO abasto_worker "
        "USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.reunion TO abasto_api")
    op.execute("GRANT SELECT, UPDATE ON abasto.reunion TO abasto_worker")
    op.execute(
        "CREATE TRIGGER reunion_marcar_actualizacion BEFORE UPDATE ON abasto.reunion FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute(
        "CREATE TRIGGER reunion_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.reunion FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()"
    )

    # Función de puerta (07 §3.3.4): rangos ocupados sin empresa ni persona. Los días bloqueados van en hora de Santiago.
    op.execute("GRANT SELECT ON abasto.reunion, abasto.agenda_bloqueo TO abasto_puerta")
    op.execute("GRANT USAGE, CREATE ON SCHEMA app TO abasto_puerta")
    op.execute("RESET ROLE")
    op.execute("SET ROLE abasto_puerta")
    op.execute(
        """
        CREATE FUNCTION app.agenda_ocupados(p_desde timestamptz, p_hasta timestamptz) RETURNS SETOF tstzrange
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $cuerpo$
            SELECT r.bloqueo FROM abasto.reunion r
             WHERE r.estado = 'agendada' AND r.bloqueo OPERATOR(pg_catalog.&&) pg_catalog.tstzrange(p_desde, p_hasta)
            UNION ALL
            SELECT pg_catalog.tstzrange(b.fecha_desde::timestamp AT TIME ZONE 'America/Santiago',
                                        (b.fecha_hasta + 1)::timestamp AT TIME ZONE 'America/Santiago')
              FROM abasto.agenda_bloqueo b
             WHERE (b.fecha_hasta + 1)::timestamp AT TIME ZONE 'America/Santiago' > p_desde
               AND b.fecha_desde::timestamp AT TIME ZONE 'America/Santiago' < p_hasta
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.agenda_ocupados(timestamptz, timestamptz) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.agenda_ocupados(timestamptz, timestamptz) TO abasto_api")
    op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("REVOKE CREATE ON SCHEMA app FROM abasto_puerta")

    op.execute("RESET ROLE")
    try:
        op.execute("INSERT INTO abasto.agenda_configuracion (id) VALUES (1) ON CONFLICT DO NOTHING")
        valores = ", ".join(f"('{e}', '{d}', '{h}')" for e, d, h in _TRANSICIONES)
        op.execute(f"INSERT INTO abasto.transicion_permitida (entidad, desde, hacia) VALUES {valores} ON CONFLICT DO NOTHING")  # noqa: S608
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    # Las transiciones quedan: `transiciones.csv` ya trae la máquina nueva, así que una base creada desde cero la tiene antes.
    op.execute("RESET ROLE")
    op.execute("SET ROLE abasto_puerta")
    op.execute("DROP FUNCTION app.agenda_ocupados(timestamptz, timestamptz)")
    op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("REVOKE SELECT ON abasto.reunion, abasto.agenda_bloqueo FROM abasto_puerta")
    op.execute("DROP TABLE abasto.reunion")
    op.execute("DROP TABLE abasto.agenda_bloqueo")
    op.execute("DROP TABLE abasto.agenda_franja")
    op.execute("DROP TABLE abasto.agenda_configuracion")
