# ruff: noqa: E501 -- cada sentencia SQL va completa
"""motor completo de la etapa 1 (03): calendario de atención, marcas del producto, unidades de compra, monto mínimo y el
resultado con clases, política, nivel de servicio y explicación por pasos

Revision ID: d9c1e5a7b3f2
Revises: e4f6a8c0d2b3
Create Date: 2026-11-19 13:00:00

Las columnas nuevas tienen valores por defecto que dejan el cálculo como lo pide 03 sin datos extra (lunes a viernes, sin
crítico, activo, factor 1). TODO(definitiva): las planillas de 02 las cargan; en el prototipo se editan en la base.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "d9c1e5a7b3f2"
down_revision: str | Sequence[str] | None = "e4f6a8c0d2b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE abasto.sucursal
            ADD COLUMN dias_semana_atencion smallint[] NOT NULL DEFAULT '{1,2,3,4,5}',
            ADD COLUMN abre_feriados boolean NOT NULL DEFAULT false,
            ADD CONSTRAINT ck_sucursal_dias_semana_atencion_validos CHECK (cardinality(dias_semana_atencion) > 0 AND dias_semana_atencion <@ '{1,2,3,4,5,6,7}'::smallint[])
        """
    )
    op.execute(
        """
        ALTER TABLE abasto.producto
            ADD COLUMN es_critico boolean NOT NULL DEFAULT false,
            ADD COLUMN estado_ciclo_vida text NOT NULL DEFAULT 'activo',
            ADD COLUMN es_estacional_declarado boolean NOT NULL DEFAULT false,
            ADD COLUMN es_fraccionable boolean NOT NULL DEFAULT false,
            ADD COLUMN es_kit_virtual boolean NOT NULL DEFAULT false,
            ADD COLUMN es_importado boolean NOT NULL DEFAULT false,
            ADD COLUMN precio_venta_clp abasto.monto_clp,
            ADD COLUMN venta_mensual_esperada abasto.cantidad,
            ADD COLUMN piso abasto.cantidad,
            ADD CONSTRAINT ck_producto_estado_ciclo_vida_valido CHECK (estado_ciclo_vida IN ('activo', 'descontinuado', 'liquidacion', 'reemplazado', 'solo_a_pedido')),
            ADD CONSTRAINT ck_producto_precio_no_negativo CHECK (precio_venta_clp >= 0),
            ADD CONSTRAINT ck_producto_piso_no_negativo CHECK (piso >= 0)
        """
    )
    op.execute(
        """
        ALTER TABLE abasto.producto_proveedor
            ADD COLUMN factor abasto.cantidad,
            ADD COLUMN unidad_compra text,
            ADD COLUMN costo_compra_clp abasto.monto_clp,
            ADD CONSTRAINT ck_producto_proveedor_factor_positivo CHECK (factor > 0)
        """
    )
    op.execute(
        """
        ALTER TABLE abasto.proveedor
            ADD COLUMN monto_minimo_clp abasto.monto_clp NOT NULL DEFAULT 0,
            ADD COLUMN costo_flete_clp abasto.monto_clp,
            ADD COLUMN dias_pedido smallint[],
            ADD COLUMN cada_dias_habiles abasto.dias_habiles,
            ADD COLUMN es_importado boolean NOT NULL DEFAULT false,
            ADD CONSTRAINT ck_proveedor_dias_pedido_validos CHECK (dias_pedido <@ '{1,2,3,4,5,6,7}'::smallint[]),
            ADD CONSTRAINT ck_proveedor_cada_dias_habiles_positivo CHECK (cada_dias_habiles > 0)
        """
    )
    op.execute("ALTER TABLE abasto.venta ADD COLUMN es_venta_especial boolean NOT NULL DEFAULT false")
    op.execute(
        """
        ALTER TABLE abasto.resultado_motor
            ALTER COLUMN punto_pedido DROP NOT NULL,
            ADD COLUMN plazo_dias_habiles abasto.dias_habiles,
            ADD COLUMN fuente_plazo text,
            ADD COLUMN revision_dias_habiles abasto.dias_habiles,
            ADD COLUMN espera_dias_habiles abasto.dias_habiles,
            ADD COLUMN proximo_dia_pedido date,
            ADD COLUMN clase_frecuencia text,
            ADD COLUMN clase_valor text,
            ADD COLUMN patron_demanda text,
            ADD COLUMN semaforo text,
            ADD COLUMN es_referencial boolean NOT NULL DEFAULT false,
            ADD COLUMN paso_arbol smallint,
            ADD COLUMN modo text,
            ADD COLUMN variante text,
            ADD COLUMN origen_politica text,
            ADD COLUMN csl_objetivo abasto.fraccion,
            ADD COLUMN factor_seguridad numeric(6,3),
            ADD COLUMN distribucion text,
            ADD COLUMN quiebres_esperados_anio numeric(10,2),
            ADD COLUMN fill_rate_estimado abasto.fraccion,
            ADD COLUMN sugerido_unidades_compra abasto.cantidad,
            ADD COLUMN factor_compra abasto.cantidad,
            ADD COLUMN unidad_compra text,
            ADD COLUMN redondeo_aplicado text,
            ADD COLUMN cantidad_relleno abasto.cantidad NOT NULL DEFAULT 0,
            ADD COLUMN motivos text[] NOT NULL DEFAULT '{}',
            ADD COLUMN banderas text[] NOT NULL DEFAULT '{}',
            ADD COLUMN explicacion_pasos jsonb NOT NULL DEFAULT '[]'
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE abasto.resultado_motor
            DROP COLUMN plazo_dias_habiles, DROP COLUMN fuente_plazo, DROP COLUMN revision_dias_habiles,
            DROP COLUMN espera_dias_habiles, DROP COLUMN proximo_dia_pedido, DROP COLUMN clase_frecuencia,
            DROP COLUMN clase_valor, DROP COLUMN patron_demanda, DROP COLUMN semaforo, DROP COLUMN es_referencial,
            DROP COLUMN paso_arbol, DROP COLUMN modo, DROP COLUMN variante, DROP COLUMN origen_politica, DROP COLUMN csl_objetivo,
            DROP COLUMN factor_seguridad, DROP COLUMN distribucion, DROP COLUMN quiebres_esperados_anio,
            DROP COLUMN fill_rate_estimado, DROP COLUMN sugerido_unidades_compra, DROP COLUMN factor_compra,
            DROP COLUMN unidad_compra, DROP COLUMN redondeo_aplicado, DROP COLUMN cantidad_relleno, DROP COLUMN motivos,
            DROP COLUMN banderas, DROP COLUMN explicacion_pasos
        """
    )
    op.execute("UPDATE abasto.resultado_motor SET punto_pedido = 0 WHERE punto_pedido IS NULL")
    op.execute("ALTER TABLE abasto.resultado_motor ALTER COLUMN punto_pedido SET NOT NULL")
    op.execute("ALTER TABLE abasto.venta DROP COLUMN es_venta_especial")
    op.execute(
        """
        ALTER TABLE abasto.proveedor DROP COLUMN monto_minimo_clp, DROP COLUMN costo_flete_clp, DROP COLUMN dias_pedido,
            DROP COLUMN cada_dias_habiles, DROP COLUMN es_importado
        """
    )
    op.execute(
        "ALTER TABLE abasto.producto_proveedor DROP COLUMN factor, DROP COLUMN unidad_compra, DROP COLUMN costo_compra_clp"
    )
    op.execute(
        """
        ALTER TABLE abasto.producto DROP COLUMN es_critico, DROP COLUMN estado_ciclo_vida, DROP COLUMN es_estacional_declarado,
            DROP COLUMN es_fraccionable, DROP COLUMN es_kit_virtual, DROP COLUMN es_importado, DROP COLUMN precio_venta_clp,
            DROP COLUMN venta_mensual_esperada, DROP COLUMN piso
        """
    )
    op.execute("ALTER TABLE abasto.sucursal DROP COLUMN dias_semana_atencion, DROP COLUMN abre_feriados")
