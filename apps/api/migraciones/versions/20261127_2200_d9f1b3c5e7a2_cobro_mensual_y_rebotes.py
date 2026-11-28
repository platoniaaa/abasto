# ruff: noqa: E501 -- cada sentencia SQL va completa
"""cobro mensual, cancelación del plan y correos rebotados (docs/superpowers/specs/2026-11-27-cobro.md)

Revision ID: d9f1b3c5e7a2
Revises: d4f6a8c0e2b4
Create Date: 2026-11-27 22:00:00

- `cobro` [T]: el cobro de cada mes de un plan de pago, por transferencia. La empresa solo lo lee (`cobro_empresa` FOR SELECT);
  lo marca pagado o lo anula la plataforma (el fundador) y lo emite el trabajador en el contexto de sistema de cada empresa
  (`cobro_sistema_inserta`, solo en la suya).
  Máquina `pendiente → pagado | anulado`. Sin filas mientras el fundador no configure un monto (`cobro_mensual`, que no se
  siembra: sin la clave el cobro está apagado).
- `solicitud_plan_pago`: estado nuevo `cancelada` (`activo → cancelada`, el cliente cancela y vuelve a Gratis) con
  `cancelada_en`, `cancelada_por` y `motivo_cancelacion`. El CHECK de estados se amplía con NOT VALID y VALIDATE.
- `envio_correo`: `rebote_tipo` (`rebote`, `queja`) y `rebotado_en`, más un índice para no volver a escribir a una dirección
  que rebotó. `app.registrar_rebote_correo(text, text)` (función de puerta, 07 §3.3.4): el webhook firmado del proveedor no
  tiene empresa, así que la marca `enviado → rebotado` la hace esta función, una sola vez por mensaje.
- Bajada: deja las contrataciones `cancelada` como `descartada` (`retirada_por_cliente`), borra la función, las columnas, la
  tabla y las transiciones nuevas, y deja el CHECK como estaba.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO, dar_a_la_puerta

revision: str = "d9f1b3c5e7a2"
down_revision: str | Sequence[str] | None = "d4f6a8c0e2b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TRANSICIONES = (
    ("cobro", "_nueva", "pendiente"),
    ("cobro", "pendiente", "pagado"),
    ("cobro", "pendiente", "anulado"),
    ("solicitud_plan_pago", "activo", "cancelada"),
)
_FUNCION = "app.registrar_rebote_correo(text, text)"


def upgrade() -> None:
    # --- solicitud_plan_pago: cancelación por el cliente
    op.execute("ALTER TABLE abasto.solicitud_plan_pago ADD COLUMN cancelada_en timestamptz")
    op.execute("ALTER TABLE abasto.solicitud_plan_pago ADD COLUMN cancelada_por uuid")
    op.execute("ALTER TABLE abasto.solicitud_plan_pago ADD COLUMN motivo_cancelacion text")
    op.execute(
        "ALTER TABLE abasto.solicitud_plan_pago ADD CONSTRAINT fk_solicitud_plan_pago_cancelada_por_usuario FOREIGN KEY (cancelada_por) REFERENCES abasto.usuario (id)"
    )
    op.execute(
        "ALTER TABLE abasto.solicitud_plan_pago ADD CONSTRAINT ck_solicitud_plan_pago_motivo_cancelacion_largo CHECK (char_length(motivo_cancelacion) <= 500)"
    )
    op.execute(
        "ALTER TABLE abasto.solicitud_plan_pago ADD CONSTRAINT ck_solicitud_plan_pago_cancelada_coherente CHECK ((estado = 'cancelada') = (cancelada_en IS NOT NULL)) NOT VALID"
    )
    op.execute("ALTER TABLE abasto.solicitud_plan_pago VALIDATE CONSTRAINT ck_solicitud_plan_pago_cancelada_coherente")
    # Ampliar una enumeración: NOT VALID y luego VALIDATE (RF-BD-028.CA6).
    op.execute("ALTER TABLE abasto.solicitud_plan_pago DROP CONSTRAINT ck_solicitud_plan_pago_estado_valido")
    op.execute(
        "ALTER TABLE abasto.solicitud_plan_pago ADD CONSTRAINT ck_solicitud_plan_pago_estado_valido CHECK (estado IN ('solicitada', 'llamada_agendada', 'integrando', 'activo', 'descartada', 'cancelada')) NOT VALID"
    )
    op.execute("ALTER TABLE abasto.solicitud_plan_pago VALIDATE CONSTRAINT ck_solicitud_plan_pago_estado_valido")

    # --- envio_correo: rebotes y quejas
    op.execute("ALTER TABLE abasto.envio_correo ADD COLUMN rebote_tipo text")
    op.execute("ALTER TABLE abasto.envio_correo ADD COLUMN rebotado_en timestamptz")
    op.execute(
        "ALTER TABLE abasto.envio_correo ADD CONSTRAINT ck_envio_correo_rebote_tipo_valido CHECK (rebote_tipo IN ('rebote', 'queja'))"
    )
    op.execute(
        "CREATE INDEX ix_envio_correo_empresa_id_destinatario_rebotado_en ON abasto.envio_correo (empresa_id, destinatario, rebotado_en) WHERE estado = 'rebotado'"
    )

    # --- cobro
    op.execute(
        """
        CREATE TABLE abasto.cobro (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            plan_asignado_id uuid NOT NULL,
            periodo date NOT NULL,
            plan_codigo text NOT NULL,
            monto_lista_clp abasto.monto_clp NOT NULL,
            descuento_pct numeric(5,2) NOT NULL DEFAULT 0,
            monto_clp abasto.monto_clp NOT NULL,
            vence_el date NOT NULL,
            estado text NOT NULL DEFAULT 'pendiente',
            pagado_en timestamptz,
            pagado_por uuid,
            anulado_en timestamptz,
            anulado_por uuid,
            motivo_anulacion text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_cobro PRIMARY KEY (id),
            CONSTRAINT fk_cobro_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_cobro_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_cobro_empresa_id_plan_asignado_id_plan_asignado FOREIGN KEY (empresa_id, plan_asignado_id) REFERENCES abasto.plan_asignado (empresa_id, id),
            CONSTRAINT fk_cobro_pagado_por_usuario FOREIGN KEY (pagado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_cobro_anulado_por_usuario FOREIGN KEY (anulado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_cobro_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_cobro_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_cobro_estado_valido CHECK (estado IN ('pendiente', 'pagado', 'anulado')),
            CONSTRAINT ck_cobro_plan_codigo_valido CHECK (plan_codigo IN ('una_sucursal', 'pago', 'corporativo')),
            CONSTRAINT ck_cobro_periodo_primer_dia CHECK (extract(day FROM periodo) = 1),
            CONSTRAINT ck_cobro_monto_lista_positivo CHECK (monto_lista_clp >= 1),
            CONSTRAINT ck_cobro_monto_positivo CHECK (monto_clp >= 1 AND monto_clp <= monto_lista_clp),
            CONSTRAINT ck_cobro_montos_en_pesos CHECK (monto_clp = round(monto_clp) AND monto_lista_clp = round(monto_lista_clp)),
            CONSTRAINT ck_cobro_descuento_rango CHECK (descuento_pct BETWEEN 0 AND 100),
            CONSTRAINT ck_cobro_vence_posterior CHECK (vence_el >= periodo),
            CONSTRAINT ck_cobro_pagado_coherente CHECK ((estado = 'pagado') = (pagado_en IS NOT NULL)),
            CONSTRAINT ck_cobro_anulado_coherente CHECK ((estado = 'anulado') = (anulado_en IS NOT NULL AND motivo_anulacion IS NOT NULL)),
            CONSTRAINT ck_cobro_motivo_largo CHECK (char_length(motivo_anulacion) BETWEEN 3 AND 300)
        )
        """
    )
    op.execute("CREATE UNIQUE INDEX uq_cobro_periodo ON abasto.cobro (empresa_id, periodo) WHERE estado <> 'anulado'")
    op.execute("CREATE INDEX ix_cobro_estado_vence_el ON abasto.cobro (estado, vence_el)")
    op.execute("ALTER TABLE abasto.cobro ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.cobro FORCE ROW LEVEL SECURITY")
    # La empresa solo lee su cobro: marcarlo pagado o anularlo es del fundador.
    op.execute(
        """
        CREATE POLICY cobro_empresa ON abasto.cobro
          FOR SELECT TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY cobro_soporte ON abasto.cobro AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY cobro_soporte_borra ON abasto.cobro AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        "CREATE POLICY cobro_plataforma ON abasto.cobro FOR ALL TO abasto_api, abasto_worker "
        "USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))"
    )
    # El trabajo diario emite el cobro de cada empresa en el contexto de sistema de esa empresa: solo inserta en la suya.
    op.execute(
        """
        CREATE POLICY cobro_sistema_inserta ON abasto.cobro FOR INSERT TO abasto_worker
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()) AND (SELECT app.rol_actual()) = 'sistema')
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.cobro TO abasto_api")
    op.execute("GRANT SELECT, INSERT ON abasto.cobro TO abasto_worker")
    op.execute("GRANT SELECT, DELETE ON abasto.cobro TO abasto_puerta")  # borrado de la empresa (app.eliminar_datos_empresa_lote)
    op.execute(
        "CREATE TRIGGER cobro_marcar_actualizacion BEFORE UPDATE ON abasto.cobro FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute(
        "CREATE TRIGGER cobro_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.cobro FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()"
    )

    # --- función de puerta del webhook de rebotes (sin empresa: busca el envío por el id del proveedor)
    op.execute(
        """
        CREATE FUNCTION app.registrar_rebote_correo(p_proveedor_mensaje_id text, p_tipo text)
          RETURNS TABLE (envio_correo_id uuid, empresa_id uuid)
          LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
        BEGIN
            IF p_tipo IS NULL OR p_tipo NOT IN ('rebote', 'queja') THEN
                RAISE EXCEPTION 'TIPO_DE_REBOTE_INVALIDO' USING ERRCODE = 'P0001';
            END IF;
            IF p_proveedor_mensaje_id IS NULL OR btrim(p_proveedor_mensaje_id) = '' THEN
                RETURN;
            END IF;
            RETURN QUERY
            UPDATE abasto.envio_correo e
               SET estado = 'rebotado', rebote_tipo = p_tipo, rebotado_en = now()
             WHERE e.proveedor_mensaje_id = p_proveedor_mensaje_id AND e.estado = 'enviado'
            RETURNING e.id, e.empresa_id;
        END
        $cuerpo$
        """
    )
    op.execute("GRANT EXECUTE ON FUNCTION app.registrar_rebote_correo(text, text) TO abasto_api")
    op.execute("GRANT UPDATE (estado, rebote_tipo, rebotado_en) ON abasto.envio_correo TO abasto_puerta")
    dar_a_la_puerta(op.get_bind(), (_FUNCION,))

    op.execute("RESET ROLE")
    try:
        valores = ", ".join(f"('{e}', '{d}', '{h}')" for e, d, h in _TRANSICIONES)
        op.execute(f"INSERT INTO abasto.transicion_permitida (entidad, desde, hacia) VALUES {valores} ON CONFLICT DO NOTHING")  # noqa: S608
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    op.execute("RESET ROLE")
    try:
        # El CHECK de antes no tiene `cancelada`: esas contrataciones quedan `descartada` como retiradas por el cliente (no se
        # borran: el plan asignado las referencia). La transición `cancelada → descartada` vale solo para esta bajada.
        op.execute(
            "INSERT INTO abasto.transicion_permitida (entidad, desde, hacia) VALUES ('solicitud_plan_pago', 'cancelada', 'descartada') ON CONFLICT DO NOTHING"
        )
        op.execute(
            "UPDATE abasto.solicitud_plan_pago SET estado = 'descartada', motivo_descarte = 'retirada_por_cliente', descartada_en = coalesce(cancelada_en, now()), descartada_por = cancelada_por, cancelada_en = NULL, cancelada_por = NULL, estado_cambiado_en = now() WHERE estado = 'cancelada'"
        )
        op.execute(
            "DELETE FROM abasto.transicion_permitida WHERE entidad = 'solicitud_plan_pago' AND desde = 'cancelada' AND hacia = 'descartada'"
        )
        for entidad, desde, hacia in _TRANSICIONES:
            op.execute(
                f"DELETE FROM abasto.transicion_permitida WHERE entidad = '{entidad}' AND desde = '{desde}' AND hacia = '{hacia}'"  # noqa: S608
            )
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("RESET ROLE")
    op.execute("SET ROLE abasto_puerta")
    op.execute("DROP FUNCTION app.registrar_rebote_correo(text, text)")
    op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("REVOKE UPDATE (estado, rebote_tipo, rebotado_en) ON abasto.envio_correo FROM abasto_puerta")
    op.execute("DROP TABLE abasto.cobro")
    op.execute("DROP INDEX abasto.ix_envio_correo_empresa_id_destinatario_rebotado_en")
    op.execute("ALTER TABLE abasto.envio_correo DROP COLUMN rebotado_en")
    op.execute("ALTER TABLE abasto.envio_correo DROP COLUMN rebote_tipo")
    op.execute("ALTER TABLE abasto.solicitud_plan_pago DROP CONSTRAINT ck_solicitud_plan_pago_estado_valido")
    op.execute(
        "ALTER TABLE abasto.solicitud_plan_pago ADD CONSTRAINT ck_solicitud_plan_pago_estado_valido CHECK (estado IN ('solicitada', 'llamada_agendada', 'integrando', 'activo', 'descartada'))"
    )
    op.execute("ALTER TABLE abasto.solicitud_plan_pago DROP COLUMN motivo_cancelacion")
    op.execute("ALTER TABLE abasto.solicitud_plan_pago DROP COLUMN cancelada_por")
    op.execute("ALTER TABLE abasto.solicitud_plan_pago DROP COLUMN cancelada_en")
