"""Poda de los cálculos anteriores: `app.podar_corridas_motor`

Revision ID: e5a7c9d1f3b6
Revises: c4e6a8b0d2f1
Create Date: 2026-12-16 10:00

Cada cálculo guarda una fila por producto y sucursal y nada borraba los anteriores: la base se llenaba (revisión del
16-12-2026). La función trabaja solo con la empresa del contexto y deja enteros los últimos `p_conservar` cálculos y el
último de cada uno de los tres meses más recientes (la comparación del capital parado con el inicio del mes). De los demás
conserva solo las filas que cita una línea de orden, un ajuste a mano o un traslado, y la sugerencia de compra más nueva de
cada producto y sucursal en los últimos 30 días (la cuenta `compras/ahorro.py`). Los cálculos de los últimos 7 días siguen en la
lista aunque ya no tengan filas (los cuenta `plataforma/resumen.py`). Es de `abasto_puerta`, que ya tenía
`SELECT` y `DELETE` en estas tablas: ni la API ni el trabajador ganan permiso para borrar cálculos, y quien ve solo algunas
sucursales poda igual.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import dar_a_la_puerta

revision: str = "e5a7c9d1f3b6"
down_revision: str | Sequence[str] | None = "c4e6a8b0d2f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION app.podar_corridas_motor(p_conservar integer) RETURNS integer
          LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
        DECLARE
            v_empresa uuid := app.empresa_actual();
            v_viejas uuid[];
            v_filas integer;
        BEGIN
            IF v_empresa IS NULL OR coalesce(app.rol_actual(), 'soporte_lectura') = 'soporte_lectura' THEN
                RAISE EXCEPTION 'CONTEXTO_INVALIDO' USING ERRCODE = 'P0001';
            END IF;
            IF p_conservar IS NULL OR p_conservar < 1 THEN
                RAISE EXCEPTION 'LIMITE_FUERA_DE_RANGO' USING ERRCODE = 'P0001';
            END IF;
            SELECT array_agg(o.id) INTO v_viejas FROM (
                SELECT c.id, row_number() OVER (ORDER BY c.creado_en DESC, c.id) AS lugar,
                       row_number() OVER (PARTITION BY date_trunc('month', c.fecha_corte::timestamp)
                                          ORDER BY c.fecha_corte DESC, c.creado_en DESC, c.id) AS lugar_en_el_mes,
                       dense_rank() OVER (ORDER BY date_trunc('month', c.fecha_corte::timestamp) DESC) AS mes
                  FROM abasto.corrida_motor c WHERE c.empresa_id = v_empresa) o
             WHERE o.lugar > p_conservar AND NOT (o.lugar_en_el_mes = 1 AND o.mes <= 3);
            IF v_viejas IS NULL THEN
                RETURN 0;
            END IF;
            -- Por lotes: el primer cálculo después de publicar esto puede encontrar meses acumulados; lo que falte sale después.
            DELETE FROM abasto.resultado_motor r WHERE r.empresa_id = v_empresa AND r.id = ANY (ARRAY(
                SELECT x.id FROM abasto.resultado_motor x
                 WHERE x.empresa_id = v_empresa AND x.corrida_id = ANY (v_viejas)
                   AND NOT EXISTS (SELECT 1 FROM abasto.orden_compra_linea l
                                    WHERE l.empresa_id = v_empresa AND l.resultado_motor_id = x.id)
                   AND NOT EXISTS (SELECT 1 FROM abasto.ajuste_manual a
                                    WHERE a.empresa_id = v_empresa AND a.resultado_motor_id = x.id)
                   AND NOT EXISTS (SELECT 1 FROM abasto.traslado t
                                     JOIN abasto.traslado_linea tl ON tl.empresa_id = v_empresa AND tl.traslado_id = t.id
                                    WHERE t.empresa_id = v_empresa AND t.corrida_id = x.corrida_id
                                      AND t.sucursal_destino_id = x.sucursal_id AND tl.producto_id = x.producto_id)
                   AND x.id NOT IN (SELECT DISTINCT ON (s.producto_id, s.sucursal_id) s.id
                                      FROM abasto.resultado_motor s
                                      JOIN abasto.corrida_motor m ON m.empresa_id = v_empresa AND m.id = s.corrida_id
                                     WHERE s.empresa_id = v_empresa AND s.sugerido > 0
                                       AND m.creado_en >= now() - interval '30 days'
                                     ORDER BY s.producto_id, s.sucursal_id, m.creado_en DESC, s.id)
                 LIMIT 200000));
            GET DIAGNOSTICS v_filas = ROW_COUNT;
            DELETE FROM abasto.resultado_traslado rt WHERE rt.empresa_id = v_empresa AND rt.corrida_id = ANY (v_viejas)
               AND NOT EXISTS (SELECT 1 FROM abasto.traslado t WHERE t.empresa_id = v_empresa AND t.corrida_id = rt.corrida_id);
            DELETE FROM abasto.corrida_motor c WHERE c.empresa_id = v_empresa AND c.id = ANY (v_viejas)
               AND c.creado_en < now() - interval '7 days'
               AND NOT EXISTS (SELECT 1 FROM abasto.resultado_motor r WHERE r.empresa_id = v_empresa AND r.corrida_id = c.id)
               AND NOT EXISTS (SELECT 1 FROM abasto.resultado_traslado x WHERE x.empresa_id = v_empresa AND x.corrida_id = c.id)
               AND NOT EXISTS (SELECT 1 FROM abasto.orden_compra o WHERE o.empresa_id = v_empresa AND o.corrida_id = c.id)
               AND NOT EXISTS (SELECT 1 FROM abasto.traslado t WHERE t.empresa_id = v_empresa AND t.corrida_id = c.id);
            RETURN v_filas;
        END $cuerpo$
        """
    )
    op.execute("GRANT EXECUTE ON FUNCTION app.podar_corridas_motor(integer) TO abasto_api, abasto_worker")
    dar_a_la_puerta(op.get_bind(), ["app.podar_corridas_motor(integer)"])


def downgrade() -> None:
    op.execute("RESET ROLE")
    op.execute("DROP FUNCTION app.podar_corridas_motor(integer)")
    op.execute("SET ROLE abasto_owner")
