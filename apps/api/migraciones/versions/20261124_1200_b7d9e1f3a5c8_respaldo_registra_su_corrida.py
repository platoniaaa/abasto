# ruff: noqa: E501 -- cada sentencia SQL va completa
"""abasto_respaldo registra sus propias corridas con app.registrar_corrida_respaldo y nada más (06 RF-OPS-007.CA6)

Revision ID: b7d9e1f3a5c8
Revises: f6a8c0e2b4d5
Create Date: 2026-11-24 12:00:00

Antes el respaldo registraba con la URL de `abasto_worker`, que escribe en toda la base. `abasto_respaldo` sigue sin poder escribir
ninguna tabla: ejecuta solo esta función de puerta, que pone la hora del servidor y acepta únicamente campos de forma y largo fijos
(nada de jsonb, horas ni textos libres del cliente), con un tope de 20 corridas por hora. Por dentro usa `app.registrar_respaldo`:
inserta en `respaldo_ejecucion` y abre, suma o cierra la alerta `respaldo_fallido` de plataforma. `abasto_respaldo` no puede
ejecutar `app.registrar_respaldo` directamente.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import dar_a_la_puerta

revision: str = "b7d9e1f3a5c8"
down_revision: str | Sequence[str] | None = "f6a8c0e2b4d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REGISTRAR = "app.registrar_corrida_respaldo(text, boolean, integer, bigint, text, text, text)"


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION app.registrar_corrida_respaldo(
            p_tipo text, p_exitoso boolean, p_segundos integer, p_tamano_bytes bigint, p_sha256 text, p_archivo text, p_ubicacion text
        ) RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
        BEGIN
            IF p_tipo IS NULL OR p_tipo NOT IN ('dump_bd', 'archivos') OR p_exitoso IS NULL
               OR p_segundos IS NULL OR p_segundos < 0 OR p_segundos > 7200
               OR (p_tamano_bytes IS NOT NULL AND (p_tamano_bytes <= 0 OR p_tamano_bytes > 1000000000000))
               OR (p_sha256 IS NOT NULL AND p_sha256 !~ '^[0-9a-f]{64}$')
               OR (p_archivo IS NOT NULL AND p_archivo !~ '^abasto_[0-9]{8}T[0-9]{6}Z[.](dump|archivos[.]tar)[.]cifrado$')
               OR (p_ubicacion IS NOT NULL AND (length(p_ubicacion) > 200 OR p_ubicacion !~ '^(https://github[.]com|s3:/)(/[A-Za-z0-9._-]+)+$'))
               OR (p_exitoso AND (p_tamano_bytes IS NULL OR p_sha256 IS NULL OR p_archivo IS NULL))
               OR (NOT p_exitoso AND (p_tamano_bytes IS NOT NULL OR p_sha256 IS NOT NULL OR p_archivo IS NOT NULL)) THEN
                RAISE EXCEPTION 'CORRIDA_INVALIDA' USING ERRCODE = 'P0001';
            END IF;
            IF (SELECT count(*) FROM abasto.respaldo_ejecucion WHERE terminado_en > now() - interval '1 hour') >= 20 THEN
                RAISE EXCEPTION 'DEMASIADAS_CORRIDAS' USING ERRCODE = 'P0001';
            END IF;
            RETURN app.registrar_respaldo(
                p_tipo, CASE WHEN p_exitoso THEN 'exitoso' ELSE 'fallido' END, now() - make_interval(secs => p_segundos), now(),
                p_tamano_bytes, p_sha256, p_ubicacion,
                CASE WHEN p_archivo IS NULL THEN '{}'::jsonb ELSE jsonb_build_object('archivo', p_archivo) END
            );
        END $cuerpo$
        """
    )
    op.execute(f"REVOKE EXECUTE ON FUNCTION {REGISTRAR} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {REGISTRAR} TO abasto_respaldo")
    dar_a_la_puerta(op.get_bind(), (REGISTRAR,))


def downgrade() -> None:
    op.execute("RESET ROLE")
    op.execute(f"DROP FUNCTION {REGISTRAR}")
    op.execute("SET ROLE abasto_owner")
