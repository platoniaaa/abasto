"""Tablas de sucursales, equipo, plan y soporte con RLS.

Revision ID: a7c3e91d5b26
Revises: e2f5a7c91b34
Create Date: 2026-11-04 10:00

Tarea 3 del bloque B1 (07 RF-BD-010, RF-BD-005, RF-BD-006, RF-BD-008, RF-BD-002; 06 RF-SEG-001; 01 RNF-PLAT-002.CA3). Corre como
`abasto_owner` (`SET ROLE` de env.py). Crea `app.limites_validos`, las diez tablas (`sucursal`, `membresia`, `membresia_sucursal`,
`invitacion`, `plan_asignado`, `preferencia_aviso`, `solicitud_plan_pago`, `acceso_soporte`, `alerta_plataforma` y
`cambio_correo`; las cuatro últimas de B2 van completas y sin rutas: D19), la función de puerta `app.soporte_vigente`, las
políticas del patrón de RF-BD-005 y las 17 de plataforma y especiales de 07 §3.3.5, los disparadores y los grants. La función de
puerta se crea después de las tablas, que su cuerpo lee, y antes de las políticas, que la nombran.

Cada sentencia va escrita completa en su `op.execute` (07 RF-BD-027.CA3 y CA7). Los nombres de restricciones e índices siguen
`CONVENCION_DE_NOMBRES` de `modelos/base.py`.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a7c3e91d5b26"
down_revision: str | Sequence[str] | None = "e2f5a7c91b34"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Función auxiliar de los CHECK de `plan_asignado.limites_propios` (07 RF-BD-010.CA7; decisión 3j).
    op.execute(
        """
        CREATE FUNCTION app.limites_validos(p jsonb) RETURNS boolean
          LANGUAGE sql IMMUTABLE SET search_path = '' AS $cuerpo$
          SELECT jsonb_typeof(p) = 'object' AND NOT EXISTS (
            SELECT 1 FROM jsonb_each(p) AS e(clave, valor)
            WHERE e.clave NOT IN ('limite_sucursales', 'limite_usuarios', 'limite_productos', 'ia_tope_mensual_usd')
               OR jsonb_typeof(e.valor) <> 'number'
               OR (e.valor)::numeric < 0
               OR (e.clave <> 'ia_tope_mensual_usd' AND (e.valor)::numeric <> trunc((e.valor)::numeric)))
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.limites_validos(jsonb) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.limites_validos(jsonb) TO abasto_api, abasto_worker")

    # 2. Las diez tablas, en el orden del plan. Todas con las columnas exactas de 07 §3.4.1.
    op.execute(
        """
        CREATE TABLE abasto.sucursal (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            codigo text NOT NULL,
            nombre text NOT NULL,
            rol text NOT NULL DEFAULT 'sucursal',
            vende_al_publico boolean NOT NULL DEFAULT true,
            activa boolean NOT NULL DEFAULT true,
            prioridad_reparto smallint,
            region_codigo text,
            comuna text,
            fecha_apertura date,
            direccion text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            eliminado_en timestamptz,
            CONSTRAINT pk_sucursal PRIMARY KEY (id),
            CONSTRAINT fk_sucursal_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_sucursal_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_sucursal_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_sucursal_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario
                (id),
            CONSTRAINT ck_sucursal_rol_valido CHECK (rol IN ('sucursal', 'bodega_central')),
            CONSTRAINT ck_sucursal_prioridad_reparto_positiva CHECK (prioridad_reparto >= 1),
            CONSTRAINT ck_sucursal_region_codigo_valido CHECK (region_codigo ~ '^CL-[A-Z]{2,3}$')
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_sucursal_codigo ON abasto.sucursal (empresa_id, lower(codigo)) WHERE eliminado_en IS
            NULL
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_sucursal_nombre ON abasto.sucursal (empresa_id, lower(nombre)) WHERE eliminado_en IS
            NULL
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_sucursal_bodega_central ON abasto.sucursal (empresa_id) WHERE rol = 'bodega_central'
            AND eliminado_en IS NULL
        """
    )
    op.execute("CREATE INDEX ix_sucursal_empresa_id_activa ON abasto.sucursal (empresa_id, activa)")
    op.execute(
        """
        CREATE TABLE abasto.membresia (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            usuario_id uuid NOT NULL,
            rol text NOT NULL,
            estado text NOT NULL DEFAULT 'activa',
            invitacion_id uuid,
            desactivada_en timestamptz,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_membresia PRIMARY KEY (id),
            CONSTRAINT fk_membresia_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_membresia_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_membresia_usuario_id_usuario FOREIGN KEY (usuario_id) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_membresia_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_membresia_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario
                (id),
            CONSTRAINT uq_membresia_empresa_id_usuario_id UNIQUE (empresa_id, usuario_id),
            CONSTRAINT ck_membresia_rol_valido CHECK (rol IN ('administrador', 'comprador', 'encargado_sucursal')),
            CONSTRAINT ck_membresia_estado_valido CHECK (estado IN ('activa', 'desactivada'))
        )
        """
    )
    op.execute("CREATE INDEX ix_membresia_usuario_id ON abasto.membresia (usuario_id)")
    op.execute("CREATE INDEX ix_membresia_empresa_id_rol_estado ON abasto.membresia (empresa_id, rol, estado)")
    op.execute(
        """
        CREATE TABLE abasto.membresia_sucursal (
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            membresia_id uuid NOT NULL,
            sucursal_id uuid NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_membresia_sucursal PRIMARY KEY (membresia_id, sucursal_id),
            CONSTRAINT fk_membresia_sucursal_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa
                (id),
            CONSTRAINT fk_membresia_sucursal_empresa_id_membresia_id_membresia
                FOREIGN KEY (empresa_id, membresia_id) REFERENCES abasto.membresia (empresa_id, id),
            CONSTRAINT fk_membresia_sucursal_empresa_id_sucursal_id_sucursal
                FOREIGN KEY (empresa_id, sucursal_id) REFERENCES abasto.sucursal (empresa_id, id),
            CONSTRAINT fk_membresia_sucursal_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario
                (id)
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_membresia_sucursal_empresa_id_sucursal_id ON abasto.membresia_sucursal (empresa_id,
            sucursal_id)
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.invitacion (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            correo abasto.correo NOT NULL,
            rol text NOT NULL,
            sucursal_ids uuid[] NOT NULL DEFAULT '{}',
            estado text NOT NULL DEFAULT 'pendiente',
            vence_en timestamptz NOT NULL,
            token_hash text NOT NULL,
            invitada_por uuid,
            aceptada_en timestamptz,
            revocada_en timestamptz,
            correo_enviado_en timestamptz,
            aceptada_por uuid,
            revocada_por uuid,
            correo_error text,
            membresia_id uuid,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_invitacion PRIMARY KEY (id),
            CONSTRAINT fk_invitacion_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_invitacion_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_invitacion_invitada_por_usuario FOREIGN KEY (invitada_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_invitacion_aceptada_por_usuario FOREIGN KEY (aceptada_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_invitacion_revocada_por_usuario FOREIGN KEY (revocada_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_invitacion_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_invitacion_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario
                (id),
            CONSTRAINT fk_invitacion_empresa_id_membresia_id_membresia
                FOREIGN KEY (empresa_id, membresia_id) REFERENCES abasto.membresia (empresa_id, id),
            CONSTRAINT uq_invitacion_token_hash UNIQUE (token_hash),
            CONSTRAINT ck_invitacion_rol_valido CHECK (rol IN ('administrador', 'comprador', 'encargado_sucursal')),
            CONSTRAINT ck_invitacion_estado_valido CHECK (estado IN ('pendiente', 'aceptada', 'vencida',
                'revocada')),
            CONSTRAINT ck_invitacion_encargado_con_sucursal CHECK (rol <> 'encargado_sucursal' OR
                cardinality(sucursal_ids) >= 1)
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_invitacion_correo_pendiente ON abasto.invitacion (empresa_id, correo) WHERE estado =
            'pendiente'
        """
    )
    op.execute(
        """
        ALTER TABLE abasto.membresia ADD CONSTRAINT fk_membresia_empresa_id_invitacion_id_invitacion
          FOREIGN KEY (empresa_id, invitacion_id) REFERENCES abasto.invitacion (empresa_id, id)
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.solicitud_plan_pago (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            estado text NOT NULL,
            origen text NOT NULL,
            contacto_nombre text NOT NULL,
            contacto_correo abasto.correo NOT NULL,
            contacto_telefono text,
            sucursales_estimadas smallint,
            fecha_llamada date,
            notas_cliente text,
            notas text,
            motivo_descarte text,
            motivo_descarte_texto text,
            estado_cambiado_en timestamptz NOT NULL DEFAULT now(),
            agendada_en timestamptz,
            integrando_en timestamptz,
            activada_en timestamptz,
            descartada_en timestamptz,
            descartada_por uuid,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_solicitud_plan_pago PRIMARY KEY (id),
            CONSTRAINT fk_solicitud_plan_pago_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa
                (id),
            CONSTRAINT uq_solicitud_plan_pago_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_solicitud_plan_pago_descartada_por_usuario FOREIGN KEY (descartada_por) REFERENCES
                abasto.usuario (id),
            CONSTRAINT fk_solicitud_plan_pago_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario
                (id),
            CONSTRAINT fk_solicitud_plan_pago_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES
                abasto.usuario (id),
            CONSTRAINT ck_solicitud_plan_pago_estado_valido
                CHECK (estado IN ('solicitada', 'llamada_agendada', 'integrando', 'activo', 'descartada')),
            CONSTRAINT ck_solicitud_plan_pago_origen_valido CHECK (origen IN ('desde_abasto', 'contacto_directo')),
            CONSTRAINT ck_solicitud_plan_pago_motivo_descarte_valido
                CHECK (motivo_descarte IN ('no_responde', 'no_califica', 'precio', 'prefiere_gratis',
                    'retirada_por_cliente', 'otro')),
            CONSTRAINT ck_solicitud_plan_pago_sucursales_estimadas_positivas CHECK (sucursales_estimadas >= 1),
            CONSTRAINT ck_solicitud_plan_pago_notas_cliente_largo CHECK (char_length(notas_cliente) <= 1000),
            CONSTRAINT ck_solicitud_plan_pago_descarte_con_motivo CHECK (estado <> 'descartada' OR motivo_descarte
                IS NOT NULL),
            CONSTRAINT ck_solicitud_plan_pago_otro_con_texto
                CHECK (motivo_descarte IS DISTINCT FROM 'otro' OR motivo_descarte_texto IS NOT NULL)
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_solicitud_plan_pago_abierta ON abasto.solicitud_plan_pago (empresa_id) WHERE estado
            IN ('solicitada', 'llamada_agendada', 'integrando')
        """
    )
    op.execute(
        """
        CREATE INDEX ix_solicitud_plan_pago_estado_creado_en ON abasto.solicitud_plan_pago (estado, creado_en)
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.plan_asignado (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            plan_id uuid NOT NULL,
            desde timestamptz NOT NULL,
            hasta timestamptz,
            limites_propios jsonb NOT NULL DEFAULT '{}',
            precio_acordado_clp abasto.monto_clp,
            forma_cobro text,
            activado_por uuid,
            solicitud_plan_pago_id uuid,
            motivo text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_plan_asignado PRIMARY KEY (id),
            CONSTRAINT fk_plan_asignado_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_plan_asignado_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_plan_asignado_plan_id_plan FOREIGN KEY (plan_id) REFERENCES abasto.plan (id),
            CONSTRAINT fk_plan_asignado_activado_por_usuario FOREIGN KEY (activado_por) REFERENCES abasto.usuario
                (id),
            CONSTRAINT fk_plan_asignado_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_plan_asignado_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES
                abasto.usuario (id),
            -- PostgreSQL corta los identificadores a 63 bytes: el nombre de la convención (70) queda así.
            CONSTRAINT fk_plan_asignado_empresa_id_solicitud_plan_pago_id_solicitud_pl
                FOREIGN KEY (empresa_id, solicitud_plan_pago_id) REFERENCES abasto.solicitud_plan_pago (empresa_id,
                    id),
            CONSTRAINT ck_plan_asignado_hasta_posterior CHECK (hasta > desde),
            CONSTRAINT ck_plan_asignado_limites_validos CHECK (app.limites_validos(limites_propios)),
            CONSTRAINT ck_plan_asignado_forma_cobro_valida CHECK (forma_cobro IN ('transferencia', 'factura',
                'en_linea')),
            CONSTRAINT ck_plan_asignado_sin_cobro_en_linea CHECK (forma_cobro IS DISTINCT FROM 'en_linea')
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_plan_asignado_vigente ON abasto.plan_asignado (empresa_id) WHERE hasta IS NULL
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.preferencia_aviso (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            usuario_id uuid NOT NULL,
            evento text NOT NULL,
            por_correo boolean NOT NULL,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_preferencia_aviso PRIMARY KEY (id),
            CONSTRAINT fk_preferencia_aviso_usuario_id_usuario FOREIGN KEY (usuario_id) REFERENCES abasto.usuario
                (id),
            CONSTRAINT fk_preferencia_aviso_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario
                (id),
            CONSTRAINT fk_preferencia_aviso_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES
                abasto.usuario (id),
            CONSTRAINT uq_preferencia_aviso_usuario_id_evento UNIQUE (usuario_id, evento)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.acceso_soporte (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            estado text NOT NULL,
            alcance text NOT NULL,
            motivo text NOT NULL,
            duracion_horas integer NOT NULL,
            solicitado_por uuid,
            solicitud_vence_en timestamptz,
            autorizado_por uuid,
            autorizado_en timestamptz,
            vence_en timestamptz,
            terminado_en timestamptz,
            terminado_por uuid,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_acceso_soporte PRIMARY KEY (id),
            CONSTRAINT fk_acceso_soporte_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_acceso_soporte_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT fk_acceso_soporte_solicitado_por_usuario FOREIGN KEY (solicitado_por) REFERENCES
                abasto.usuario (id),
            CONSTRAINT fk_acceso_soporte_autorizado_por_usuario FOREIGN KEY (autorizado_por) REFERENCES
                abasto.usuario (id),
            CONSTRAINT fk_acceso_soporte_terminado_por_usuario FOREIGN KEY (terminado_por) REFERENCES abasto.usuario
                (id),
            CONSTRAINT fk_acceso_soporte_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_acceso_soporte_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES
                abasto.usuario (id),
            CONSTRAINT ck_acceso_soporte_estado_valido
                CHECK (estado IN ('solicitado', 'autorizado', 'rechazado', 'vencido', 'revocado')),
            CONSTRAINT ck_acceso_soporte_alcance_valido CHECK (alcance IN ('lectura', 'lectura_escritura')),
            CONSTRAINT ck_acceso_soporte_motivo_largo CHECK (char_length(motivo) BETWEEN 10 AND 500),
            CONSTRAINT ck_acceso_soporte_duracion_positiva CHECK (duracion_horas >= 1),
            CONSTRAINT ck_acceso_soporte_vence_si_autorizado CHECK (autorizado_en IS NULL OR vence_en IS NOT NULL)
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_acceso_soporte_abierto ON abasto.acceso_soporte (empresa_id) WHERE estado IN
            ('solicitado', 'autorizado')
        """
    )
    op.execute("CREATE INDEX ix_acceso_soporte_estado_vence_en ON abasto.acceso_soporte (estado, vence_en)")
    op.execute(
        """
        CREATE TABLE abasto.alerta_plataforma (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid DEFAULT app.empresa_actual(),
            tipo text NOT NULL,
            detalle jsonb NOT NULL,
            estado text NOT NULL DEFAULT 'abierta',
            abierta_en timestamptz NOT NULL DEFAULT now(),
            ultima_ocurrencia_en timestamptz NOT NULL DEFAULT now(),
            ocurrencias smallint NOT NULL DEFAULT 1,
            atendida_por uuid,
            atendida_en timestamptz,
            nota text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_alerta_plataforma PRIMARY KEY (id),
            CONSTRAINT fk_alerta_plataforma_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa
                (id),
            CONSTRAINT fk_alerta_plataforma_atendida_por_usuario FOREIGN KEY (atendida_por) REFERENCES
                abasto.usuario (id),
            CONSTRAINT ck_alerta_plataforma_tipo_valido CHECK (tipo IN ('sin_carga', 'corrida_fallida', 'tope_ia',
                'limite_alcanzado', 'borrado_solicitado', 'borrado_fallido', 'feriados_faltantes', 'precio_ia_faltante',
                'cola_atrasada', 'respaldo_fallido', 'disco_alto', 'ia_sin_saldo', 'gasto_ia_alto',
                'correo_oc_pausado')),
            CONSTRAINT ck_alerta_plataforma_estado_valido CHECK (estado IN ('abierta', 'atendida')),
            CONSTRAINT ck_alerta_plataforma_ocurrencias_positivas CHECK (ocurrencias >= 1)
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_alerta_plataforma_abierta ON abasto.alerta_plataforma (empresa_id, tipo) NULLS NOT
            DISTINCT WHERE estado = 'abierta'
        """
    )
    op.execute(
        """
        CREATE INDEX ix_alerta_plataforma_empresa_id_abierta_en ON abasto.alerta_plataforma (empresa_id, abierta_en
            DESC)
        """
    )
    op.execute(
        """
        CREATE TABLE abasto.cambio_correo (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            usuario_id uuid NOT NULL,
            correo_nuevo abasto.correo NOT NULL,
            motivo text NOT NULL,
            estado text NOT NULL,
            token_nuevo_hash text NOT NULL,
            token_objecion_hash text NOT NULL,
            confirmado_nuevo_en timestamptz,
            confirmaciones jsonb NOT NULL DEFAULT '[]',
            causa_cancelacion text,
            aplicado_en timestamptz,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid NOT NULL DEFAULT app.usuario_actual(),
            CONSTRAINT pk_cambio_correo PRIMARY KEY (id),
            CONSTRAINT fk_cambio_correo_usuario_id_usuario FOREIGN KEY (usuario_id) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_cambio_correo_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_cambio_correo_estado_valido CHECK (estado IN ('pendiente', 'aplicado', 'cancelado')),
            CONSTRAINT ck_cambio_correo_causa_cancelacion_valida
                CHECK (causa_cancelacion IN ('no_fui_yo', 'rechazado_administrador', 'enlace_vencido',
                    'cancelado_super_admin'))
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_cambio_correo_pendiente ON abasto.cambio_correo (usuario_id) WHERE estado =
            'pendiente'
        """
    )

    # 3. `app.soporte_vigente()` (07 §3.2 y §3.3.4; decisiones 3a y 3b). Es de `abasto_puerta`: PostgreSQL exige CREATE en `app`
    # para ser dueño de una función nueva, así que `abasto_puerta` lo recibe solo mientras se crea (como en la Tarea 2). Va antes
    # de las políticas, que la nombran, y después de las tablas, que su cuerpo lee. Lee el contexto con `current_setting`, porque
    # `abasto_puerta` no tiene `EXECUTE` sobre las funciones de contexto.
    op.execute("GRANT SELECT ON abasto.acceso_soporte, abasto.membresia TO abasto_puerta")
    op.execute("GRANT USAGE, CREATE ON SCHEMA app TO abasto_puerta")
    op.execute("RESET ROLE")
    op.execute("SET ROLE abasto_puerta")
    op.execute(
        """
        CREATE FUNCTION app.soporte_vigente() RETURNS boolean
          LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
          WITH c AS (
            SELECT nullif(current_setting('app.empresa_id', true), '')::uuid AS empresa_id,
                   nullif(current_setting('app.usuario_id', true), '')::uuid AS usuario_id,
                   coalesce(nullif(current_setting('app.rol', true), ''), 'ninguno') AS rol,
                   coalesce(current_setting('app.es_plataforma', true) = 'si', false) AS es_plataforma,
                   nullif(current_setting('app.acceso_soporte_id', true), '')::uuid AS acceso_id)
          SELECT CASE
            WHEN c.es_plataforma THEN true
            WHEN c.acceso_id IS NULL THEN
              c.rol = 'sistema' OR NOT coalesce((SELECT u.es_super_admin FROM abasto.usuario u WHERE u.id =
                  c.usuario_id), false)
            ELSE
              coalesce((SELECT u.es_super_admin FROM abasto.usuario u WHERE u.id = c.usuario_id), false)
              AND EXISTS (
                SELECT 1 FROM abasto.acceso_soporte a
                WHERE a.id = c.acceso_id AND a.empresa_id = c.empresa_id AND a.estado = 'autorizado'
                  AND a.vence_en > clock_timestamp()
                  AND (c.rol <> 'soporte_escritura' OR a.alcance = 'lectura_escritura')
                  AND EXISTS (SELECT 1 FROM abasto.membresia m
                              WHERE m.empresa_id = a.empresa_id AND m.usuario_id = a.autorizado_por
                                AND m.estado = 'activa' AND m.rol = 'administrador'))
          END FROM c
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.soporte_vigente() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.soporte_vigente() TO abasto_api, abasto_worker")
    op.execute("SET ROLE abasto_owner")
    op.execute("REVOKE USAGE, CREATE ON SCHEMA app FROM abasto_puerta")

    # 4. RLS activada y forzada en las diez tablas; el patrón de 07 RF-BD-005 en las siete con [T].
    op.execute("ALTER TABLE abasto.sucursal ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.sucursal FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.membresia ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.membresia FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.membresia_sucursal ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.membresia_sucursal FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.invitacion ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.invitacion FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.plan_asignado ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.plan_asignado FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.solicitud_plan_pago ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.solicitud_plan_pago FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.acceso_soporte ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.acceso_soporte FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.preferencia_aviso ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.preferencia_aviso FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.alerta_plataforma ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.alerta_plataforma FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.cambio_correo ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.cambio_correo FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY sucursal_empresa ON abasto.sucursal
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY sucursal_soporte ON abasto.sucursal AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY sucursal_soporte_borra ON abasto.sucursal AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY membresia_empresa ON abasto.membresia
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY membresia_soporte ON abasto.membresia AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY membresia_soporte_borra ON abasto.membresia AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY membresia_sucursal_empresa ON abasto.membresia_sucursal
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY membresia_sucursal_soporte ON abasto.membresia_sucursal AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY membresia_sucursal_soporte_borra ON abasto.membresia_sucursal AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY membresia_sucursal_sucursal ON abasto.membresia_sucursal AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (app.sucursal_permitida(sucursal_id))
          WITH CHECK (app.sucursal_permitida(sucursal_id))
        """
    )
    op.execute(
        """
        CREATE POLICY invitacion_empresa ON abasto.invitacion
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY invitacion_soporte ON abasto.invitacion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY invitacion_soporte_borra ON abasto.invitacion AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY plan_asignado_empresa ON abasto.plan_asignado
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY plan_asignado_soporte ON abasto.plan_asignado AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY plan_asignado_soporte_borra ON abasto.plan_asignado AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY solicitud_plan_pago_empresa ON abasto.solicitud_plan_pago
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY solicitud_plan_pago_soporte ON abasto.solicitud_plan_pago AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY solicitud_plan_pago_soporte_borra ON abasto.solicitud_plan_pago AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY acceso_soporte_empresa ON abasto.acceso_soporte
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY acceso_soporte_soporte ON abasto.acceso_soporte AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY acceso_soporte_soporte_borra ON abasto.acceso_soporte AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )

    # 5. Las 17 políticas de plataforma y especiales (07 §3.3.5, bloque normativo; decisiones 3f y 3g).
    op.execute(
        """
        CREATE POLICY plan_plataforma_inserta ON abasto.plan FOR INSERT TO abasto_api
          WITH CHECK ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY configuracion_plataforma_plataforma_inserta ON abasto.configuracion_plataforma FOR INSERT TO
            abasto_api
          WITH CHECK ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY feriado_plataforma_inserta ON abasto.feriado FOR INSERT TO abasto_api
          WITH CHECK ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY feriado_plataforma_cambia ON abasto.feriado FOR UPDATE TO abasto_api
          USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY usuario_de_la_empresa ON abasto.usuario FOR SELECT TO abasto_api, abasto_worker
          USING (EXISTS (SELECT 1 FROM abasto.membresia m WHERE m.usuario_id = usuario.id))
        """
    )
    op.execute(
        """
        CREATE POLICY preferencia_aviso_usuario ON abasto.preferencia_aviso FOR ALL TO abasto_api
          USING (usuario_id = (SELECT app.usuario_actual())) WITH CHECK (usuario_id = (SELECT app.usuario_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY membresia_plataforma_lectura ON abasto.membresia FOR SELECT TO abasto_api
          USING ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY plan_asignado_plataforma ON abasto.plan_asignado FOR ALL TO abasto_api
          USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY solicitud_plan_pago_plataforma ON abasto.solicitud_plan_pago FOR ALL TO abasto_api
          USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY acceso_soporte_plataforma_lee ON abasto.acceso_soporte FOR SELECT TO abasto_api
          USING ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY acceso_soporte_plataforma_solicita ON abasto.acceso_soporte FOR INSERT TO abasto_api
          WITH CHECK ((SELECT app.es_plataforma()) AND estado = 'solicitado' AND solicitado_por = (SELECT
              app.usuario_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY acceso_soporte_plataforma_revoca ON abasto.acceso_soporte FOR UPDATE TO abasto_api
          USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()) AND estado = 'revocado')
        """
    )
    op.execute(
        """
        CREATE POLICY alerta_plataforma_lectura ON abasto.alerta_plataforma FOR SELECT TO abasto_api, abasto_worker
          USING ((SELECT app.es_plataforma())
                 OR ((SELECT app.rol_actual()) = 'sistema' AND empresa_id = (SELECT app.empresa_actual())))
        """
    )
    op.execute(
        """
        CREATE POLICY alerta_plataforma_cambia ON abasto.alerta_plataforma FOR UPDATE TO abasto_api, abasto_worker
          USING ((SELECT app.es_plataforma())
                 OR ((SELECT app.rol_actual()) = 'sistema' AND empresa_id = (SELECT app.empresa_actual())))
          WITH CHECK ((SELECT app.es_plataforma())
                      OR ((SELECT app.rol_actual()) = 'sistema' AND empresa_id = (SELECT app.empresa_actual())))
        """
    )
    op.execute(
        """
        CREATE POLICY alerta_plataforma_inserta ON abasto.alerta_plataforma FOR INSERT TO abasto_api, abasto_worker
          WITH CHECK ((SELECT app.es_plataforma()) OR empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY cambio_correo_plataforma ON abasto.cambio_correo FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()))
        """
    )
    op.execute(
        """
        CREATE POLICY cambio_correo_administrador ON abasto.cambio_correo FOR SELECT TO abasto_api
          USING ((SELECT app.rol_actual()) = 'administrador'
                 AND EXISTS (SELECT 1 FROM abasto.membresia m WHERE m.usuario_id = cambio_correo.usuario_id))
        """
    )

    # 6. Funciones de disparador (de `abasto_owner`, `SECURITY INVOKER`) y disparadores; los SQLSTATE son los de 3i.
    op.execute(
        """
        CREATE FUNCTION app.exigir_administrador() RETURNS trigger LANGUAGE plpgsql SET search_path = ''
        AS $cuerpo$
        DECLARE
            v_estado text;
        BEGIN
            -- Toma la fila de la empresa antes de contar: una segunda desactivación espera a la primera y, en
            -- READ COMMITTED, su consulta siguiente ve el cambio confirmado (decisión 3h).
            SELECT e.estado INTO v_estado FROM abasto.empresa e WHERE e.id = OLD.empresa_id FOR NO KEY UPDATE;
            -- Falla cerrado: si el contexto vigente no ve la fila de la empresa no se puede validar nada.
            IF NOT FOUND THEN
                RAISE EXCEPTION 'ULTIMO_ADMINISTRADOR' USING ERRCODE = 'raise_exception';
            END IF;
            IF v_estado IN ('por_eliminar', 'eliminada') THEN
                RETURN NULL;  -- solo estas dos empresas pueden quedar sin Administrador
            END IF;
            IF NOT EXISTS (SELECT 1 FROM abasto.membresia m WHERE m.empresa_id = OLD.empresa_id
                           AND m.estado = 'activa' AND m.rol = 'administrador') THEN
                RAISE EXCEPTION 'ULTIMO_ADMINISTRADOR' USING ERRCODE = 'raise_exception';
            END IF;
            RETURN NULL;
        END
        $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.validar_autorizacion_soporte() RETURNS trigger LANGUAGE plpgsql SET search_path = ''
        AS $cuerpo$
        BEGIN
            IF NEW.estado = 'autorizado' AND (TG_OP = 'INSERT' OR OLD.estado IS DISTINCT FROM 'autorizado') THEN
                IF app.es_plataforma()
                   OR app.empresa_actual() IS DISTINCT FROM NEW.empresa_id
                   OR app.rol_actual() IS DISTINCT FROM 'administrador'
                   OR NEW.autorizado_por IS DISTINCT FROM app.usuario_actual()
                   OR NEW.autorizado_en IS NULL THEN
                    RAISE EXCEPTION 'AUTORIZACION_SOPORTE_NO_PERMITIDA' USING ERRCODE = 'insufficient_privilege';
                END IF;
            END IF;
            RETURN NEW;
        END
        $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.validar_membresia_sucursal() RETURNS trigger LANGUAGE plpgsql SET search_path = ''
        AS $cuerpo$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM abasto.membresia m
                           WHERE m.empresa_id = NEW.empresa_id AND m.id = NEW.membresia_id AND m.rol =
                               'encargado_sucursal') THEN
                RAISE EXCEPTION 'La membresía no es de un Encargado de sucursal.'
                    USING ERRCODE = 'check_violation', CONSTRAINT = 'ck_membresia_sucursal_rol_encargado';
            END IF;
            RETURN NEW;
        END
        $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.validar_sucursales_invitacion() RETURNS trigger LANGUAGE plpgsql SET search_path = ''
        AS $cuerpo$
        BEGIN
            IF EXISTS (SELECT 1 FROM unnest(NEW.sucursal_ids) AS s(id)
                       WHERE NOT EXISTS (SELECT 1 FROM abasto.sucursal x
                                         WHERE x.empresa_id = NEW.empresa_id AND x.id = s.id AND x.eliminado_en IS
                                             NULL)) THEN
                RAISE EXCEPTION 'Una de las sucursales de la invitación no existe en la empresa.'
                    USING ERRCODE = 'foreign_key_violation', CONSTRAINT = 'fk_invitacion_sucursal_ids_sucursal';
            END IF;
            RETURN NEW;
        END
        $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.validar_correo_nuevo() RETURNS trigger LANGUAGE plpgsql SET search_path = ''
        AS $cuerpo$
        BEGIN
            IF EXISTS (SELECT 1 FROM abasto.usuario u WHERE u.correo = NEW.correo_nuevo) THEN
                RAISE EXCEPTION 'El correo nuevo ya es de otra cuenta.'
                    USING ERRCODE = 'unique_violation', CONSTRAINT = 'uq_cambio_correo_correo_nuevo_libre';
            END IF;
            RETURN NEW;
        END
        $cuerpo$
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.exigir_administrador() FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION app.validar_autorizacion_soporte() FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION app.validar_membresia_sucursal() FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION app.validar_sucursales_invitacion() FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION app.validar_correo_nuevo() FROM PUBLIC")
    op.execute(
        """
        CREATE TRIGGER sucursal_marcar_actualizacion BEFORE UPDATE ON abasto.sucursal FOR EACH ROW EXECUTE FUNCTION
            app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER membresia_marcar_actualizacion BEFORE UPDATE ON abasto.membresia FOR EACH ROW EXECUTE
            FUNCTION app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER invitacion_marcar_actualizacion BEFORE UPDATE ON abasto.invitacion FOR EACH ROW EXECUTE
            FUNCTION app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER plan_asignado_marcar_actualizacion BEFORE UPDATE ON abasto.plan_asignado FOR EACH ROW EXECUTE
            FUNCTION app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER preferencia_aviso_marcar_actualizacion BEFORE UPDATE ON abasto.preferencia_aviso FOR EACH ROW
            EXECUTE FUNCTION app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER solicitud_plan_pago_marcar_actualizacion BEFORE UPDATE ON abasto.solicitud_plan_pago FOR EACH
            ROW EXECUTE FUNCTION app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER acceso_soporte_marcar_actualizacion BEFORE UPDATE ON abasto.acceso_soporte FOR EACH ROW
            EXECUTE FUNCTION app.marcar_actualizacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER membresia_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.membresia FOR EACH
            ROW EXECUTE FUNCTION app.validar_transicion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER invitacion_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.invitacion FOR EACH
            ROW EXECUTE FUNCTION app.validar_transicion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER solicitud_plan_pago_validar_transicion BEFORE INSERT OR UPDATE OF estado ON
            abasto.solicitud_plan_pago FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER acceso_soporte_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.acceso_soporte
            FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER alerta_plataforma_validar_transicion BEFORE INSERT OR UPDATE OF estado ON
            abasto.alerta_plataforma FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER cambio_correo_validar_transicion BEFORE INSERT OR UPDATE OF estado ON abasto.cambio_correo
            FOR EACH ROW EXECUTE FUNCTION app.validar_transicion()
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER membresia_exigir_administrador AFTER UPDATE OR DELETE ON abasto.membresia
            DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION app.exigir_administrador()
        """
    )
    op.execute(
        """
        CREATE TRIGGER acceso_soporte_validar_autorizacion BEFORE INSERT OR UPDATE OF estado ON
            abasto.acceso_soporte FOR EACH ROW EXECUTE FUNCTION app.validar_autorizacion_soporte()
        """
    )
    op.execute(
        """
        CREATE TRIGGER membresia_sucursal_validar_encargado BEFORE INSERT OR UPDATE ON abasto.membresia_sucursal FOR
            EACH ROW EXECUTE FUNCTION app.validar_membresia_sucursal()
        """
    )
    op.execute(
        """
        CREATE TRIGGER invitacion_validar_sucursales BEFORE INSERT OR UPDATE OF sucursal_ids, empresa_id ON
            abasto.invitacion FOR EACH ROW EXECUTE FUNCTION app.validar_sucursales_invitacion()
        """
    )
    op.execute(
        """
        CREATE TRIGGER cambio_correo_correo_nuevo_libre BEFORE INSERT OR UPDATE OF correo_nuevo ON
            abasto.cambio_correo FOR EACH ROW EXECUTE FUNCTION app.validar_correo_nuevo()
        """
    )

    # 7. Grants (la matriz de `infra/sql/matriz_grants.csv`): los roles en ejecución no tienen DELETE salvo donde se indica.
    op.execute(
        """
        GRANT SELECT, INSERT, UPDATE ON abasto.sucursal, abasto.membresia, abasto.invitacion, abasto.plan_asignado,
            abasto.solicitud_plan_pago TO abasto_api
        """
    )
    op.execute(
        """
        GRANT SELECT ON abasto.sucursal, abasto.membresia, abasto.plan_asignado, abasto.solicitud_plan_pago TO
            abasto_worker
        """
    )
    op.execute("GRANT SELECT, UPDATE ON abasto.invitacion TO abasto_worker")
    op.execute("GRANT SELECT, INSERT, DELETE ON abasto.membresia_sucursal TO abasto_api")
    op.execute("GRANT SELECT ON abasto.membresia_sucursal TO abasto_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.preferencia_aviso TO abasto_api")
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.acceso_soporte, abasto.cambio_correo TO abasto_api")
    op.execute("GRANT SELECT, UPDATE ON abasto.acceso_soporte, abasto.cambio_correo TO abasto_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.alerta_plataforma TO abasto_api, abasto_worker")
    op.execute("GRANT INSERT ON abasto.plan, abasto.configuracion_plataforma TO abasto_api")
    op.execute("GRANT INSERT, UPDATE ON abasto.feriado TO abasto_api")


def downgrade() -> None:
    op.execute("REVOKE INSERT, UPDATE ON abasto.feriado FROM abasto_api")
    op.execute("REVOKE INSERT ON abasto.plan, abasto.configuracion_plataforma FROM abasto_api")
    op.execute("DROP POLICY usuario_de_la_empresa ON abasto.usuario")
    op.execute("DROP POLICY feriado_plataforma_cambia ON abasto.feriado")
    op.execute("DROP POLICY feriado_plataforma_inserta ON abasto.feriado")
    op.execute("DROP POLICY configuracion_plataforma_plataforma_inserta ON abasto.configuracion_plataforma")
    op.execute("DROP POLICY plan_plataforma_inserta ON abasto.plan")

    # Las tablas se llevan sus políticas, grants, índices, restricciones y disparadores.
    op.execute("DROP TABLE abasto.cambio_correo")
    op.execute("DROP TABLE abasto.alerta_plataforma")
    op.execute("DROP TABLE abasto.acceso_soporte")
    op.execute("DROP TABLE abasto.preferencia_aviso")
    op.execute("DROP TABLE abasto.plan_asignado")
    op.execute("DROP TABLE abasto.solicitud_plan_pago")
    op.execute("ALTER TABLE abasto.membresia DROP CONSTRAINT fk_membresia_empresa_id_invitacion_id_invitacion")
    op.execute("DROP TABLE abasto.invitacion")
    op.execute("DROP TABLE abasto.membresia_sucursal")
    op.execute("DROP TABLE abasto.membresia")
    op.execute("DROP TABLE abasto.sucursal")

    # `app.soporte_vigente` es de `abasto_puerta`: se borra con ese rol después de las tablas.
    op.execute("GRANT USAGE ON SCHEMA app TO abasto_puerta")
    op.execute("RESET ROLE")
    op.execute("SET ROLE abasto_puerta")
    op.execute("DROP FUNCTION app.soporte_vigente()")
    op.execute("SET ROLE abasto_owner")
    op.execute("REVOKE USAGE ON SCHEMA app FROM abasto_puerta")
    op.execute("DROP FUNCTION app.exigir_administrador()")
    op.execute("DROP FUNCTION app.validar_autorizacion_soporte()")
    op.execute("DROP FUNCTION app.validar_membresia_sucursal()")
    op.execute("DROP FUNCTION app.validar_sucursales_invitacion()")
    op.execute("DROP FUNCTION app.validar_correo_nuevo()")
    op.execute("DROP FUNCTION app.limites_validos(jsonb)")
