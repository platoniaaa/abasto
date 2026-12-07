# ruff: noqa: E501 -- cada sentencia SQL va completa
"""Abasto como compañero: encargado de compras, canal por persona y preguntas por orden (decisión del fundador, 05-12-2026)

Revision ID: a7c3e9f1b5d2
Revises: d5f7a9c1e3b6
Create Date: 2026-12-05 10:00:00

- `empresa.encargado_compras_id` y `empresa.encargado_reemplazo_id`: a quién le habla primero Abasto (05 RF-ABA-150). Nulas =
  se resuelve al leer (quien creó la empresa, si es Administrador o Comprador activo; si no, el Administrador activo más
  antiguo). Apuntan a `usuario` y no a `membresia`: la membresía no se borra nunca (solo se desactiva) y la persona se filtra al
  leer, igual que `abastin_aprobadores`. Al eliminar la empresa (registro mínimo de 00 §6.7) un disparador las deja nulas.
- `canal_preferido` [T]: dónde le habla Abasto a cada persona (05 RF-ABA-151). Solo la propia persona escribe su fila.
- `pregunta_compra` [T]: cada pregunta «¿Envío la orden a X por $Y?» a una persona en un día (Santiago), con su respuesta
  («dale», «ajustar», «ahora_no» con motivo, o «pidio_aprobacion» si quien dijo «dale» no aprueba) y el enlace «Ahora no» de un
  solo uso (solo su SHA-256). UNIQUE por orden, persona y día: la revisión manual no duplica (05 RF-ABA-152 y 153).
- `matutino_persona` [T]: a lo más un mensaje de la mañana por persona y día (05 RF-ABA-153).

RLS E y Sp como `canal_persona`; en `canal_preferido` solo la propia persona escribe, y en `pregunta_compra` solo la propia persona
responde la suya. Las tres llevan `<tabla>_empresa_eliminada` y `abasto_puerta` las puede borrar al eliminar la empresa.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO

revision: str = "a7c3e9f1b5d2"
down_revision: str | Sequence[str] | None = "d5f7a9c1e3b6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = ("canal_preferido", "pregunta_compra", "matutino_persona")


_BAJA_USUARIO = """
CREATE OR REPLACE FUNCTION app.borrar_datos_personales_de_usuario() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $cuerpo$
BEGIN
    DELETE FROM abasto.canal_persona WHERE usuario_id = NEW.id;
    DELETE FROM abasto.suscripcion_push WHERE usuario_id = NEW.id;
{extra}    UPDATE abasto.mensaje SET contenido = NULL, datos = NULL, contenido_borrado_en = now()
     WHERE conversacion_id IN (SELECT c.id FROM abasto.conversacion c WHERE c.usuario_id = NEW.id)
       AND contenido_borrado_en IS NULL;
    UPDATE abasto.conversacion SET titulo = NULL, contexto_pagina = NULL WHERE usuario_id = NEW.id;
    RETURN NULL;
END $cuerpo$
"""
_BAJA_MEMBRESIA = """
CREATE OR REPLACE FUNCTION app.borrar_canales_de_membresia() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $cuerpo$
BEGIN
    DELETE FROM abasto.canal_persona WHERE empresa_id = NEW.empresa_id AND usuario_id = NEW.usuario_id;
    DELETE FROM abasto.suscripcion_push WHERE empresa_id = NEW.empresa_id AND usuario_id = NEW.usuario_id;
{extra}    RETURN NULL;
END $cuerpo$
"""
_EXTRA_USUARIO = """    DELETE FROM abasto.canal_preferido WHERE usuario_id = NEW.id;
    UPDATE abasto.pregunta_compra SET motivo_texto = NULL WHERE usuario_id = NEW.id AND motivo_texto IS NOT NULL;
"""
_EXTRA_MEMBRESIA = """    DELETE FROM abasto.canal_preferido WHERE empresa_id = NEW.empresa_id AND usuario_id = NEW.usuario_id;
    UPDATE abasto.pregunta_compra SET motivo_texto = NULL
     WHERE empresa_id = NEW.empresa_id AND usuario_id = NEW.usuario_id AND motivo_texto IS NOT NULL;
"""


def upgrade() -> None:
    # --- empresa: encargado de compras y reemplazo
    op.execute(
        """
        ALTER TABLE abasto.empresa
            ADD COLUMN encargado_compras_id uuid,
            ADD COLUMN encargado_reemplazo_id uuid,
            ADD CONSTRAINT fk_empresa_encargado_compras_id_usuario FOREIGN KEY (encargado_compras_id) REFERENCES abasto.usuario (id),
            ADD CONSTRAINT fk_empresa_encargado_reemplazo_id_usuario FOREIGN KEY (encargado_reemplazo_id) REFERENCES abasto.usuario (id),
            ADD CONSTRAINT ck_empresa_reemplazo_distinto CHECK (encargado_reemplazo_id IS DISTINCT FROM encargado_compras_id OR encargado_reemplazo_id IS NULL)
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.empresa_eliminada_sin_encargado() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $cuerpo$
        BEGIN
            IF NEW.estado = 'eliminada' THEN
                NEW.encargado_compras_id := NULL;
                NEW.encargado_reemplazo_id := NULL;
            END IF;
            RETURN NEW;
        END
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.empresa_eliminada_sin_encargado() FROM PUBLIC")
    op.execute(
        "CREATE TRIGGER empresa_eliminada_sin_encargado BEFORE UPDATE OF estado ON abasto.empresa FOR EACH ROW EXECUTE FUNCTION app.empresa_eliminada_sin_encargado()"
    )

    # --- canal_preferido
    op.execute(
        """
        CREATE TABLE abasto.canal_preferido (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            usuario_id uuid NOT NULL DEFAULT app.usuario_actual(),
            canal text NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_canal_preferido PRIMARY KEY (id),
            CONSTRAINT fk_canal_preferido_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT fk_canal_preferido_empresa_id_usuario_id_membresia FOREIGN KEY (empresa_id, usuario_id) REFERENCES abasto.membresia (empresa_id, usuario_id),
            CONSTRAINT fk_canal_preferido_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_canal_preferido_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT uq_canal_preferido_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT uq_canal_preferido_empresa_id_usuario_id UNIQUE (empresa_id, usuario_id),
            CONSTRAINT ck_canal_preferido_canal_valido CHECK (canal IN ('app', 'correo', 'whatsapp', 'teams'))
        )
        """
    )
    op.execute("ALTER TABLE abasto.canal_preferido ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.canal_preferido FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY canal_preferido_empresa ON abasto.canal_preferido
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY canal_preferido_soporte ON abasto.canal_preferido AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY canal_preferido_soporte_borra ON abasto.canal_preferido AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    # Solo la propia persona escribe dónde le habla Abasto (igual que `canal_persona`).
    op.execute(
        """
        CREATE POLICY canal_preferido_propia_inserta ON abasto.canal_preferido AS RESTRICTIVE
          FOR INSERT TO abasto_api, abasto_worker
          WITH CHECK (usuario_id = (SELECT app.usuario_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY canal_preferido_propia_cambia ON abasto.canal_preferido AS RESTRICTIVE
          FOR UPDATE TO abasto_api, abasto_worker
          USING (usuario_id = (SELECT app.usuario_actual()))
          WITH CHECK (usuario_id = (SELECT app.usuario_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY canal_preferido_propia_borra ON abasto.canal_preferido AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING (usuario_id = (SELECT app.usuario_actual()))
        """
    )
    op.execute(
        "CREATE TRIGGER canal_preferido_marcar_actualizacion BEFORE UPDATE ON abasto.canal_preferido FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )
    op.execute("GRANT SELECT, INSERT, DELETE ON abasto.canal_preferido TO abasto_api")
    op.execute("GRANT UPDATE (canal) ON abasto.canal_preferido TO abasto_api")
    op.execute("GRANT SELECT ON abasto.canal_preferido TO abasto_worker")

    # --- pregunta_compra
    op.execute(
        """
        CREATE TABLE abasto.pregunta_compra (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            orden_compra_id uuid NOT NULL,
            usuario_id uuid NOT NULL,
            dia date NOT NULL,
            intento smallint NOT NULL DEFAULT 1,
            monto_clp abasto.monto_clp NOT NULL,
            productos integer NOT NULL,
            canal text NOT NULL DEFAULT 'app',
            respuesta text,
            motivo text,
            motivo_texto varchar(140),
            respondida_en timestamptz,
            referencia_hash text,
            vence_en timestamptz,
            creado_en timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_pregunta_compra PRIMARY KEY (id),
            CONSTRAINT fk_pregunta_compra_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT fk_pregunta_compra_empresa_id_orden_compra_id_orden_compra FOREIGN KEY (empresa_id, orden_compra_id) REFERENCES abasto.orden_compra (empresa_id, id),
            CONSTRAINT fk_pregunta_compra_empresa_id_usuario_id_membresia FOREIGN KEY (empresa_id, usuario_id) REFERENCES abasto.membresia (empresa_id, usuario_id),
            CONSTRAINT uq_pregunta_compra_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT uq_pregunta_compra_empresa_id_orden_compra_id_usuario_id_dia UNIQUE (empresa_id, orden_compra_id, usuario_id, dia),
            CONSTRAINT uq_pregunta_compra_referencia_hash UNIQUE (referencia_hash),
            CONSTRAINT ck_pregunta_compra_intento_valido CHECK (intento IN (1, 2)),
            CONSTRAINT ck_pregunta_compra_productos_positivo CHECK (productos >= 0),
            CONSTRAINT ck_pregunta_compra_canal_valido CHECK (canal IN ('app', 'correo', 'whatsapp', 'teams')),
            CONSTRAINT ck_pregunta_compra_respuesta_valida CHECK (respuesta IN ('dale', 'pidio_aprobacion', 'ajustar', 'ahora_no')),
            CONSTRAINT ck_pregunta_compra_motivo_valido CHECK (motivo IN ('sin_plata', 'pedido_por_fuera', 'espero_precio', 'otro')),
            CONSTRAINT ck_pregunta_compra_respondida_con_respuesta CHECK ((respondida_en IS NULL) = (respuesta IS NULL)),
            CONSTRAINT ck_pregunta_compra_motivo_solo_ahora_no CHECK ((motivo IS NULL AND motivo_texto IS NULL) OR respuesta = 'ahora_no'),
            CONSTRAINT ck_pregunta_compra_referencia_con_vencimiento CHECK ((referencia_hash IS NULL) OR (vence_en IS NOT NULL))
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_pregunta_compra_empresa_id_orden_compra_id_dia ON abasto.pregunta_compra (empresa_id, orden_compra_id, dia)"
    )
    op.execute("ALTER TABLE abasto.pregunta_compra ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.pregunta_compra FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY pregunta_compra_empresa ON abasto.pregunta_compra
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY pregunta_compra_soporte ON abasto.pregunta_compra AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY pregunta_compra_soporte_borra ON abasto.pregunta_compra AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    # El Encargado de una sucursal ve y toca solo las preguntas de órdenes cuyo destino es una sucursal suya, como la propia orden.
    op.execute(
        """
        CREATE POLICY pregunta_compra_sucursal ON abasto.pregunta_compra AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (EXISTS (SELECT 1 FROM abasto.orden_compra o
                          WHERE o.empresa_id = pregunta_compra.empresa_id AND o.id = pregunta_compra.orden_compra_id
                            AND app.sucursal_permitida(o.sucursal_destino_id)))
          WITH CHECK (EXISTS (SELECT 1 FROM abasto.orden_compra o
                               WHERE o.empresa_id = pregunta_compra.empresa_id AND o.id = pregunta_compra.orden_compra_id
                                 AND app.sucursal_permitida(o.sucursal_destino_id)))
        """
    )
    # Cada persona responde solo su pregunta.
    op.execute(
        """
        CREATE POLICY pregunta_compra_propia_responde ON abasto.pregunta_compra AS RESTRICTIVE
          FOR UPDATE TO abasto_api, abasto_worker
          USING (usuario_id = (SELECT app.usuario_actual()))
          WITH CHECK (usuario_id = (SELECT app.usuario_actual()))
        """
    )
    op.execute("GRANT SELECT, INSERT, DELETE ON abasto.pregunta_compra TO abasto_api")  # DELETE: «Quitar el ejemplo»
    op.execute(
        "GRANT UPDATE (respuesta, motivo, motivo_texto, respondida_en, referencia_hash) ON abasto.pregunta_compra TO abasto_api"
    )
    op.execute("GRANT SELECT, INSERT ON abasto.pregunta_compra TO abasto_worker")

    # --- matutino_persona
    op.execute(
        """
        CREATE TABLE abasto.matutino_persona (
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            usuario_id uuid NOT NULL,
            dia date NOT NULL,
            canal text NOT NULL,
            enviado_en timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_matutino_persona PRIMARY KEY (empresa_id, usuario_id, dia),
            CONSTRAINT fk_matutino_persona_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT fk_matutino_persona_empresa_id_usuario_id_membresia FOREIGN KEY (empresa_id, usuario_id) REFERENCES abasto.membresia (empresa_id, usuario_id),
            CONSTRAINT ck_matutino_persona_canal_valido CHECK (canal IN ('app', 'correo', 'whatsapp', 'teams'))
        )
        """
    )
    op.execute("ALTER TABLE abasto.matutino_persona ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.matutino_persona FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY matutino_persona_empresa ON abasto.matutino_persona
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY matutino_persona_soporte ON abasto.matutino_persona AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY matutino_persona_soporte_borra ON abasto.matutino_persona AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute("GRANT SELECT, INSERT ON abasto.matutino_persona TO abasto_api, abasto_worker")

    # La baja de la persona (b7d9f1a3c5e8) también limpia lo del compañero: el canal que eligió y el texto libre de sus motivos.
    op.execute("GRANT UPDATE (motivo_texto) ON abasto.pregunta_compra TO abasto_puerta")
    op.execute("RESET ROLE")  # abasto_migraciones es miembro de abasto_puerta, la dueña de las funciones
    try:
        op.execute(_BAJA_USUARIO.format(extra=_EXTRA_USUARIO))
        op.execute(_BAJA_MEMBRESIA.format(extra=_EXTRA_MEMBRESIA))
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")

    for tabla in TABLAS:
        op.execute(
            f"CREATE TRIGGER {tabla}_empresa_eliminada AFTER INSERT ON abasto.{tabla} REFERENCING NEW TABLE AS nuevas "
            "FOR EACH STATEMENT EXECUTE FUNCTION app.rechazar_empresa_eliminada()"
        )
        op.execute(f"GRANT SELECT, DELETE ON abasto.{tabla} TO abasto_puerta")  # app.eliminar_datos_empresa_lote


def downgrade() -> None:
    op.execute("RESET ROLE")
    try:
        op.execute(_BAJA_USUARIO.format(extra=""))
        op.execute(_BAJA_MEMBRESIA.format(extra=""))
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("REVOKE UPDATE (motivo_texto) ON abasto.pregunta_compra FROM abasto_puerta")
    for tabla in reversed(TABLAS):
        op.execute(f"REVOKE SELECT, DELETE ON abasto.{tabla} FROM abasto_puerta")
        op.execute(f"DROP TABLE abasto.{tabla}")
    op.execute("DROP TRIGGER empresa_eliminada_sin_encargado ON abasto.empresa")
    op.execute("DROP FUNCTION app.empresa_eliminada_sin_encargado()")
    op.execute(
        """
        ALTER TABLE abasto.empresa
            DROP CONSTRAINT ck_empresa_reemplazo_distinto,
            DROP CONSTRAINT fk_empresa_encargado_reemplazo_id_usuario,
            DROP CONSTRAINT fk_empresa_encargado_compras_id_usuario,
            DROP COLUMN encargado_reemplazo_id,
            DROP COLUMN encargado_compras_id
        """
    )
