# ruff: noqa: E501 -- cada sentencia SQL va completa
"""respaldo_ejecucion y la alerta respaldo_fallido (06 RF-OPS-007.CA6 y CA7; B10)

Revision ID: e6a8c0d2f4b5
Revises: d5f7b9c1e3a4
Create Date: 2026-11-20 14:00:00

`respaldo_ejecucion` (07 §5.2, tabla solo de plataforma, RLS Pu: una única política `respaldo_ejecucion_plataforma`) guarda cada
corrida del cron de respaldo: tipo (`dump_bd`, `archivos`, `simulacro`), estado técnico (`en_curso`, `exitoso`, `fallido`, sin
máquina de 00 §6), tamaño, SHA-256, ubicación sin credenciales y un detalle sin datos comerciales.

El cron corre con `abasto_respaldo`, que solo lee; registra con la función de puerta `app.registrar_respaldo`, que ejecuta
`abasto_worker` (la URL del trabajador va al cron). La función inserta la fila y, si falló, abre o suma la alerta
`respaldo_fallido` de plataforma (`empresa_id` nulo, 06 RF-OPS-006.CA2); un `dump_bd` exitoso la cierra (CA4). La ausencia de un
respaldo exitoso en 26 h la vigila el trabajador con `app.revisar_respaldo_ausente`.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import dar_a_la_puerta

revision: str = "e6a8c0d2f4b5"
down_revision: str | Sequence[str] | None = "d5f7b9c1e3a4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REGISTRAR = "app.registrar_respaldo(text, text, timestamptz, timestamptz, bigint, text, text, jsonb)"
AUSENTE = "app.revisar_respaldo_ausente(integer)"
NOTA_CIERRE = "Cerrada sola: hubo un respaldo exitoso."


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE abasto.respaldo_ejecucion (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            tipo text NOT NULL,
            estado text NOT NULL,
            iniciado_en timestamptz NOT NULL,
            terminado_en timestamptz,
            tamano_bytes bigint,
            sha256 text,
            ubicacion text,
            detalle jsonb,
            CONSTRAINT pk_respaldo_ejecucion PRIMARY KEY (id),
            CONSTRAINT ck_respaldo_ejecucion_tipo_valido CHECK (tipo IN ('dump_bd', 'archivos', 'simulacro')),
            CONSTRAINT ck_respaldo_ejecucion_estado_valido CHECK (estado IN ('en_curso', 'exitoso', 'fallido')),
            CONSTRAINT ck_respaldo_ejecucion_tamano_no_negativo CHECK (tamano_bytes >= 0),
            CONSTRAINT ck_respaldo_ejecucion_termina_despues CHECK (terminado_en IS NULL OR terminado_en >= iniciado_en),
            CONSTRAINT ck_respaldo_ejecucion_ubicacion_sin_credenciales CHECK (ubicacion !~ '://[^/]*@')
        )
        """
    )
    op.execute("CREATE INDEX ix_respaldo_ejecucion_tipo_iniciado_en ON abasto.respaldo_ejecucion (tipo, iniciado_en DESC)")
    op.execute("ALTER TABLE abasto.respaldo_ejecucion ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.respaldo_ejecucion FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY respaldo_ejecucion_plataforma ON abasto.respaldo_ejecucion
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))
        """
    )
    op.execute("GRANT SELECT ON abasto.respaldo_ejecucion TO abasto_api")
    op.execute(
        f"""
        CREATE FUNCTION app.registrar_respaldo(
            p_tipo text, p_estado text, p_iniciado_en timestamptz, p_terminado_en timestamptz, p_tamano_bytes bigint,
            p_sha256 text, p_ubicacion text, p_detalle jsonb
        ) RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
        DECLARE
            v_id uuid;
        BEGIN
            IF p_estado NOT IN ('exitoso', 'fallido') THEN
                RAISE EXCEPTION 'ESTADO_INVALIDO' USING ERRCODE = 'P0001';
            END IF;
            INSERT INTO abasto.respaldo_ejecucion (tipo, estado, iniciado_en, terminado_en, tamano_bytes, sha256, ubicacion, detalle)
                 VALUES (p_tipo, p_estado, p_iniciado_en, coalesce(p_terminado_en, now()), p_tamano_bytes, p_sha256, p_ubicacion, p_detalle)
              RETURNING id INTO v_id;
            IF p_estado = 'fallido' THEN
                INSERT INTO abasto.alerta_plataforma (empresa_id, tipo, detalle)
                     VALUES (NULL, 'respaldo_fallido', jsonb_build_object('respaldo_ejecucion_id', v_id, 'tipo', p_tipo))
                ON CONFLICT (empresa_id, tipo) WHERE estado = 'abierta'
                DO UPDATE SET ocurrencias = least(abasto.alerta_plataforma.ocurrencias + 1, 32767),
                              ultima_ocurrencia_en = now(), detalle = EXCLUDED.detalle;
            ELSIF p_tipo = 'dump_bd' THEN
                UPDATE abasto.alerta_plataforma SET estado = 'atendida', atendida_en = now(), nota = '{NOTA_CIERRE}'
                 WHERE empresa_id IS NULL AND tipo = 'respaldo_fallido' AND estado = 'abierta';
            END IF;
            RETURN v_id;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.revisar_respaldo_ausente(p_horas integer) RETURNS boolean
          LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
        BEGIN
            IF EXISTS (SELECT 1 FROM abasto.respaldo_ejecucion
                        WHERE tipo = 'dump_bd' AND estado = 'exitoso' AND terminado_en > now() - make_interval(hours => p_horas)) THEN
                RETURN false;
            END IF;
            INSERT INTO abasto.alerta_plataforma (empresa_id, tipo, detalle)
                 VALUES (NULL, 'respaldo_fallido', jsonb_build_object('motivo', 'sin_respaldo_exitoso', 'horas', p_horas))
            ON CONFLICT (empresa_id, tipo) WHERE estado = 'abierta'
            DO UPDATE SET ultima_ocurrencia_en = now();
            RETURN true;
        END $cuerpo$
        """
    )
    for firma in (REGISTRAR, AUSENTE):
        op.execute(f"REVOKE EXECUTE ON FUNCTION {firma} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {firma} TO abasto_worker")
    op.execute("GRANT SELECT, INSERT ON abasto.respaldo_ejecucion TO abasto_puerta")
    op.execute("GRANT SELECT, INSERT ON abasto.alerta_plataforma TO abasto_puerta")
    op.execute(
        "GRANT UPDATE (estado, atendida_en, nota, ocurrencias, ultima_ocurrencia_en, detalle) ON abasto.alerta_plataforma TO abasto_puerta"
    )
    dar_a_la_puerta(op.get_bind(), (REGISTRAR, AUSENTE))


def downgrade() -> None:
    op.execute("RESET ROLE")
    op.execute(f"DROP FUNCTION {REGISTRAR}")
    op.execute(f"DROP FUNCTION {AUSENTE}")
    op.execute("SET ROLE abasto_owner")
    op.execute(
        "REVOKE UPDATE (estado, atendida_en, nota, ocurrencias, ultima_ocurrencia_en, detalle) ON abasto.alerta_plataforma FROM abasto_puerta"
    )
    op.execute("REVOKE SELECT, INSERT ON abasto.alerta_plataforma FROM abasto_puerta")
    op.execute("DROP TABLE abasto.respaldo_ejecucion")
