# ruff: noqa: E501 -- cada sentencia SQL va completa
"""el rebote de un correo se puede reintentar (spec 2026-11-27-rebotes; revisión final)

Revision ID: a4c6e8f0b2d7
Revises: e2b4d6f8a1c3
Create Date: 2026-11-28 12:00:00

- `app.registrar_rebote_correo(text, text)` (`d9f1b3c5e7a2`) devolvía solo los envíos que marcaba `enviado → rebotado`. Lo de
  la empresa (auditoría, OC rebotada, aviso y pausa) va en otra transacción: si esa fallaba, el reintento del webhook ya no
  encontraba filas y el rebote quedaba a medias. Ahora devuelve también los envíos de ese mensaje que ya estaban `rebotado`,
  con `nuevo = false`, y la API aplica lo de la empresa a los que aún no lo tienen (una sola vez).
- Bajada: la función vuelve a devolver solo los marcados.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO, dar_a_la_puerta

revision: str = "a4c6e8f0b2d7"
down_revision: str | Sequence[str] | None = "e2b4d6f8a1c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FIRMA = "app.registrar_rebote_correo(text, text)"
_INICIO = """
    BEGIN
        IF p_tipo IS NULL OR p_tipo NOT IN ('rebote', 'queja') THEN
            RAISE EXCEPTION 'TIPO_DE_REBOTE_INVALIDO' USING ERRCODE = 'P0001';
        END IF;
        IF p_proveedor_mensaje_id IS NULL OR btrim(p_proveedor_mensaje_id) = '' THEN
            RETURN;
        END IF;
"""
_NUEVA = f"""
    CREATE FUNCTION app.registrar_rebote_correo(p_proveedor_mensaje_id text, p_tipo text)
      RETURNS TABLE (envio_correo_id uuid, empresa_id uuid, nuevo boolean)
      LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
    {_INICIO}
        RETURN QUERY
        WITH marcados AS (
            UPDATE abasto.envio_correo e
               SET estado = 'rebotado', rebote_tipo = p_tipo, rebotado_en = now()
             WHERE e.proveedor_mensaje_id = p_proveedor_mensaje_id AND e.estado = 'enviado'
            RETURNING e.id, e.empresa_id
        )
        SELECT m.id, m.empresa_id, true FROM marcados m
        UNION ALL
        SELECT e.id, e.empresa_id, false FROM abasto.envio_correo e
         WHERE e.proveedor_mensaje_id = p_proveedor_mensaje_id AND e.estado = 'rebotado' AND e.empresa_id IS NOT NULL;
    END
    $cuerpo$
"""
_ANTERIOR = f"""
    CREATE FUNCTION app.registrar_rebote_correo(p_proveedor_mensaje_id text, p_tipo text)
      RETURNS TABLE (envio_correo_id uuid, empresa_id uuid)
      LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
    {_INICIO}
        RETURN QUERY
        UPDATE abasto.envio_correo e
           SET estado = 'rebotado', rebote_tipo = p_tipo, rebotado_en = now()
         WHERE e.proveedor_mensaje_id = p_proveedor_mensaje_id AND e.estado = 'enviado'
        RETURNING e.id, e.empresa_id;
    END
    $cuerpo$
"""


def _reemplazar(cuerpo: str) -> None:
    op.execute("RESET ROLE")
    op.execute("SET ROLE abasto_puerta")
    op.execute(f"DROP FUNCTION {_FIRMA}")
    op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute(cuerpo)
    op.execute(f"GRANT EXECUTE ON FUNCTION {_FIRMA} TO abasto_api")
    dar_a_la_puerta(op.get_bind(), (_FIRMA,))


def upgrade() -> None:
    _reemplazar(_NUEVA)


def downgrade() -> None:
    _reemplazar(_ANTERIOR)
