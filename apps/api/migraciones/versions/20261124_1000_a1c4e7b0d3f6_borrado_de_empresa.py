# ruff: noqa: E501 -- cada sentencia SQL va completa
"""Borrado físico de una empresa con el plazo cumplido (01 RF-PLAT-083; 06 RF-SEG-028; 07 RF-BD-030 y RF-API-023)

Revision ID: a1c4e7b0d3f6
Revises: f6a8c0e2b4d5
Create Date: 2026-11-24 10:00:00

Solo agrega. Tres funciones de puerta que solo ejecuta `abasto_worker` con el contexto `sistema` de esa misma empresa y que
abortan con `ELIMINACION_NO_PERMITIDA` si no está `por_eliminar` o si su plazo no se cumplió:

- `app.eliminar_datos_empresa_lote` borra un lote de una tabla con `empresa_id` y suma el conteo en `empresa.eliminacion_filas`
  (en la misma transacción, así un borrado que se corta no pierde la cuenta);
- `app.dar_de_baja_miembros_empresa` da de baja las cuentas que no tienen membresía en otra empresa;
- `app.finalizar_eliminacion_empresa` recorre el catálogo, se niega si queda una fila y deja el registro mínimo.

`app.borrar_cuenta_usuario` cambia solo en la auditoría: una baja hecha por el trabajador queda a nombre del sistema y no de la
persona.
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import dar_a_la_puerta

revision: str = "a1c4e7b0d3f6"
down_revision: str | Sequence[str] | None = "f6a8c0e2b4d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FUNCIONES = (
    "app.eliminar_datos_empresa_lote(uuid, text, integer)",
    "app.dar_de_baja_miembros_empresa(uuid, boolean)",
    "app.finalizar_eliminacion_empresa(uuid)",
)

TABLAS_CON_LECTURA_PREVIA = (
    "acceso_soporte",
    "alerta_plataforma",
    "aviso_canal",
    "canal_persona",
    "invitacion",
    "membresia",
    "reunion",
)
"""Las que `abasto_puerta` ya podía leer: aquí solo suman `DELETE`."""

TABLAS = (
    "ajuste_manual",
    "auditoria",
    "carga_parte",
    "carga_previa",
    "clave_idempotencia",
    "comprometido",
    "conector",
    "conector_ejecucion",
    "configuracion_motor",
    "consumo_ia",
    "conversacion",
    "corrida_motor",
    "envio_correo",
    "foto_stock",
    "integracion_plan_pago",
    "mapeo_columna",
    "membresia_sucursal",
    "mensaje",
    "notificacion",
    "onboarding",
    "orden_compra",
    "orden_compra_linea",
    "plan_asignado",
    "politica_asignada",
    "producto",
    "producto_equivalencia",
    "producto_proveedor",
    "proveedor",
    "recepcion",
    "recepcion_linea",
    "reserva_ia",
    "resultado_motor",
    "resultado_traslado",
    "resumen_empresa",
    "solicitud_plan_pago",
    "sucursal",
    "suscripcion_push",
    "traslado",
    "traslado_linea",
    "traslado_recepcion",
    "venta",
    # De la persona, sin empresa: se olvidan con su cuenta.
    "cambio_correo",
    "dispositivo_conocido",
)

COLUMNAS_DEL_REGISTRO_MINIMO = (
    "razon_social, nombre_fantasia, rut, rubro, estado, motivo_suspension, motivo_suspension_texto, sistema_ventas, "
    "sistema_ventas_detalle, dolor_principal, corrida_vigente_id, suspendida_en, estado_antes_de_eliminar, "
    "eliminacion_pedida_por, correo_oc_pausado_en, eliminada_en, contrato_encargo_version, contrato_encargo_aceptado_en, "
    "contrato_encargo_aceptado_por, creado_por, abastin_revision_hora, abastin_revision_ultima_en, abastin_aprobadores, "
    "abastin_monto_maximo_clp, eliminacion_filas"
)

_BORRAR_CUENTA = """
CREATE OR REPLACE FUNCTION app.borrar_cuenta_usuario(p_usuario_id uuid) RETURNS boolean
  LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
DECLARE
    v_auth_user_id text;
    v_correo text;
BEGIN
    IF p_usuario_id IS DISTINCT FROM app.usuario_actual()
       AND NOT app.es_plataforma() AND app.rol_actual() <> 'sistema' THEN
        RAISE EXCEPTION 'CONTEXTO_INVALIDO' USING ERRCODE = 'P0001';
    END IF;
    SELECT u.auth_user_id, u.correo INTO v_auth_user_id, v_correo
      FROM abasto.usuario u WHERE u.id = p_usuario_id AND u.eliminado_en IS NULL;
    IF NOT FOUND THEN
        RETURN false;
    END IF;
    INSERT INTO abasto.auditoria
        (empresa_id, actor_usuario_id, actor_tipo, accion, entidad, entidad_id, despues, canal)
    VALUES (NULL, {actor}, {tipo}, 'usuario.eliminado', 'usuario', p_usuario_id,
            jsonb_build_object('id', p_usuario_id), {canal});
    DELETE FROM better_auth.verification
     WHERE lower(identifier) = v_correo
        OR right(lower(identifier), length(v_correo) + 1) = ':' || v_correo
        OR value = v_auth_user_id;
    DELETE FROM better_auth.session WHERE "userId" = v_auth_user_id;
    DELETE FROM better_auth.account WHERE "userId" = v_auth_user_id;
    DELETE FROM better_auth."user" WHERE id = v_auth_user_id;
    DELETE FROM abasto.preferencia_aviso WHERE usuario_id = p_usuario_id;
    UPDATE abasto.usuario
       SET nombre = 'Usuario eliminado', correo = 'eliminado-' || p_usuario_id::text || '@anonimo.abasto.invalid'
     WHERE id = p_usuario_id;
    -- La comprobación de "último Administrador" de las membresías desactivadas es diferida y, al confirmar,
    -- correría con el rol de quien llama, que no ve la empresa. Se resuelve aquí, con el rol de la puerta,
    -- que sí la ve.
    SET CONSTRAINTS abasto.membresia_exigir_administrador IMMEDIATE;
    SET CONSTRAINTS abasto.membresia_exigir_administrador DEFERRED;
    RETURN true;
END $cuerpo$
"""
_ES_DEL_SISTEMA = "p_usuario_id IS DISTINCT FROM app.usuario_actual() AND app.rol_actual() = 'sistema'"


def _borrar_cuenta(actor: str, tipo: str, canal: str) -> None:
    """Reemplaza `app.borrar_cuenta_usuario`, que es de `abasto_puerta`: solo cambia quién queda en la auditoría."""
    op.execute("RESET ROLE")
    op.execute("GRANT CREATE ON SCHEMA app TO abasto_puerta")
    op.execute("SET ROLE abasto_puerta")
    op.execute(_BORRAR_CUENTA.format(actor=actor, tipo=tipo, canal=canal))
    op.execute("RESET ROLE")
    op.execute("REVOKE CREATE ON SCHEMA app FROM abasto_puerta")
    op.execute("SET ROLE abasto_owner")


def upgrade() -> None:
    op.execute("ALTER TABLE abasto.empresa ADD COLUMN eliminacion_filas jsonb")

    # Privilegios de `abasto_puerta`, solo los que usan estas funciones (07 RF-BD-003.CA2).
    for tabla in TABLAS:
        op.execute(f"GRANT SELECT, DELETE ON abasto.{tabla} TO abasto_puerta")
    for tabla in TABLAS_CON_LECTURA_PREVIA:
        op.execute(f"GRANT DELETE ON abasto.{tabla} TO abasto_puerta")
    op.execute("GRANT UPDATE (invitacion_id) ON abasto.membresia TO abasto_puerta")
    op.execute("GRANT UPDATE (cantidad_recibida) ON abasto.orden_compra_linea TO abasto_puerta")  # app.sumar_recibido
    op.execute("GRANT UPDATE (ultima_empresa_id) ON abasto.usuario TO abasto_puerta")
    op.execute(f"GRANT UPDATE ({COLUMNAS_DEL_REGISTRO_MINIMO}) ON abasto.empresa TO abasto_puerta")

    op.execute(
        """
        CREATE FUNCTION app.eliminar_datos_empresa_lote(p_empresa_id uuid, p_tabla text, p_limite integer) RETURNS integer
          LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
        DECLARE
            v_filas integer;
        BEGIN
            IF p_empresa_id IS NULL OR app.empresa_actual() IS DISTINCT FROM p_empresa_id
               OR app.rol_actual() IS DISTINCT FROM 'sistema' THEN
                RAISE EXCEPTION 'CONTEXTO_INVALIDO' USING ERRCODE = 'P0001';
            END IF;
            PERFORM 1 FROM abasto.empresa e
              WHERE e.id = p_empresa_id AND e.estado = 'por_eliminar' AND e.eliminacion_programada_en <= now()
              FOR NO KEY UPDATE;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'ELIMINACION_NO_PERMITIDA' USING ERRCODE = 'P0001';
            END IF;
            IF p_limite IS NULL OR p_limite < 1 OR p_limite > 100000 THEN
                RAISE EXCEPTION 'LIMITE_FUERA_DE_RANGO' USING ERRCODE = 'P0001';
            END IF;
            -- Solo tablas de `abasto` con `empresa_id`; `empresa` no la lleva, así que su registro mínimo nunca se borra aquí.
            IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_class c
                             JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                             JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid AND a.attname = 'empresa_id' AND NOT a.attisdropped
                            WHERE n.nspname = 'abasto' AND c.relname = p_tabla AND c.relkind IN ('r', 'p')) THEN
                RAISE EXCEPTION 'TABLA_NO_PERMITIDA' USING ERRCODE = 'P0001';
            END IF;
            IF p_tabla = 'invitacion' THEN  -- la única referencia circular: membresia <-> invitacion (07 RF-BD-030.CA1)
                UPDATE abasto.membresia SET invitacion_id = NULL WHERE empresa_id = p_empresa_id AND invitacion_id IS NOT NULL;
            END IF;
            EXECUTE pg_catalog.format(
                'DELETE FROM abasto.%1$I WHERE empresa_id = $1 AND ctid = ANY (ARRAY('
                'SELECT t.ctid FROM abasto.%1$I t WHERE t.empresa_id = $1 LIMIT $2))', p_tabla) USING p_empresa_id, p_limite;
            GET DIAGNOSTICS v_filas = ROW_COUNT;
            IF p_tabla IN ('invitacion', 'membresia') THEN
                -- Diferida correría al confirmar con el rol del trabajador, que no puede bloquear la fila de la empresa.
                SET CONSTRAINTS abasto.membresia_exigir_administrador IMMEDIATE;
                SET CONSTRAINTS abasto.membresia_exigir_administrador DEFERRED;
            END IF;
            IF v_filas > 0 THEN
                UPDATE abasto.empresa e
                   SET eliminacion_filas = coalesce(e.eliminacion_filas, '{}'::jsonb) || jsonb_build_object(
                           p_tabla, coalesce((e.eliminacion_filas ->> p_tabla)::bigint, 0) + v_filas)
                 WHERE e.id = p_empresa_id;
            END IF;
            RETURN v_filas;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.dar_de_baja_miembros_empresa(p_empresa_id uuid, p_simular boolean) RETURNS SETOF uuid
          LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
        DECLARE
            v_usuario uuid;
        BEGIN
            IF p_empresa_id IS NULL OR app.empresa_actual() IS DISTINCT FROM p_empresa_id
               OR app.rol_actual() IS DISTINCT FROM 'sistema' THEN
                RAISE EXCEPTION 'CONTEXTO_INVALIDO' USING ERRCODE = 'P0001';
            END IF;
            PERFORM 1 FROM abasto.empresa e
              WHERE e.id = p_empresa_id AND e.estado = 'por_eliminar' AND e.eliminacion_programada_en <= now();
            IF NOT FOUND THEN
                RAISE EXCEPTION 'ELIMINACION_NO_PERMITIDA' USING ERRCODE = 'P0001';
            END IF;
            FOR v_usuario IN
                SELECT m.usuario_id FROM abasto.membresia m WHERE m.empresa_id = p_empresa_id ORDER BY m.usuario_id
            LOOP
                IF NOT p_simular THEN
                    -- Una membresía nueva en otra empresa toma `FOR KEY SHARE` de esta fila: espera, o se ve abajo.
                    PERFORM 1 FROM abasto.usuario u WHERE u.id = v_usuario FOR UPDATE;
                END IF;
                IF EXISTS (SELECT 1 FROM abasto.usuario u
                            WHERE u.id = v_usuario AND u.eliminado_en IS NULL AND NOT u.es_super_admin)
                   AND NOT EXISTS (SELECT 1 FROM abasto.membresia o
                                    WHERE o.usuario_id = v_usuario AND o.empresa_id <> p_empresa_id) THEN
                    IF NOT p_simular THEN
                        PERFORM app.borrar_cuenta_usuario(v_usuario);
                        DELETE FROM abasto.dispositivo_conocido d WHERE d.usuario_id = v_usuario;
                        DELETE FROM abasto.cambio_correo c WHERE c.usuario_id = v_usuario;
                        DELETE FROM abasto.clave_idempotencia k WHERE k.usuario_id = v_usuario AND k.empresa_id IS NULL;
                    END IF;
                    RETURN NEXT v_usuario;
                END IF;
            END LOOP;
        END $cuerpo$
        """
    )
    op.execute(
        """
        CREATE FUNCTION app.finalizar_eliminacion_empresa(p_empresa_id uuid) RETURNS void
          LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $cuerpo$
        DECLARE
            v_tabla text;
            v_queda boolean;
            v_conteo jsonb;
        BEGIN
            IF p_empresa_id IS NULL OR app.empresa_actual() IS DISTINCT FROM p_empresa_id
               OR app.rol_actual() IS DISTINCT FROM 'sistema' THEN
                RAISE EXCEPTION 'CONTEXTO_INVALIDO' USING ERRCODE = 'P0001';
            END IF;
            SELECT coalesce(e.eliminacion_filas, '{}'::jsonb) INTO v_conteo FROM abasto.empresa e
              WHERE e.id = p_empresa_id AND e.estado = 'por_eliminar' AND e.eliminacion_programada_en <= now()
              FOR NO KEY UPDATE;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'ELIMINACION_NO_PERMITIDA' USING ERRCODE = 'P0001';
            END IF;
            -- 06 RF-SEG-028.CA4: del catálogo y no de una lista; una tabla nueva que nadie borró detiene el cierre.
            FOR v_tabla IN
                SELECT c.relname FROM pg_catalog.pg_class c
                  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                  JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid AND a.attname = 'empresa_id' AND NOT a.attisdropped
                 WHERE n.nspname = 'abasto' AND c.relkind IN ('r', 'p') ORDER BY c.relname
            LOOP
                EXECUTE pg_catalog.format('SELECT EXISTS (SELECT 1 FROM abasto.%I WHERE empresa_id = $1)', v_tabla)
                   INTO v_queda USING p_empresa_id;
                IF v_queda THEN
                    RAISE EXCEPTION 'ELIMINACION_INCOMPLETA' USING ERRCODE = 'P0001', DETAIL = v_tabla;
                END IF;
            END LOOP;
            UPDATE abasto.usuario SET ultima_empresa_id = NULL WHERE ultima_empresa_id = p_empresa_id;
            -- El registro mínimo de 00 §6.7: id, estado, fechas y el tipo de quien lo pidió. `nombre_fantasia` no admite nulo.
            UPDATE abasto.empresa
               SET estado = 'eliminada', eliminada_en = now(), nombre_fantasia = 'Empresa eliminada', razon_social = NULL,
                   rut = NULL, rubro = NULL, motivo_suspension = NULL, motivo_suspension_texto = NULL, sistema_ventas = NULL,
                   sistema_ventas_detalle = NULL, dolor_principal = NULL, corrida_vigente_id = NULL,
                   ultima_actividad_en = NULL, suspendida_en = NULL, estado_antes_de_eliminar = NULL,
                   eliminacion_pedida_por = NULL, correo_oc_pausado_en = NULL, contrato_encargo_version = NULL,
                   contrato_encargo_aceptado_en = NULL, contrato_encargo_aceptado_por = NULL, creado_por = NULL,
                   abastin_revision_hora = NULL, abastin_revision_ultima_en = NULL, abastin_aprobadores = NULL,
                   abastin_monto_maximo_clp = NULL, eliminacion_filas = NULL
             WHERE id = p_empresa_id;
            INSERT INTO abasto.auditoria
                (empresa_id, actor_usuario_id, actor_tipo, accion, entidad, entidad_id, detalle, traza_id, canal)
            VALUES (NULL, NULL, 'sistema', 'empresa.eliminada', 'empresa', p_empresa_id,
                    jsonb_build_object('empresa_id', p_empresa_id, 'filas', v_conteo),
                    nullif(current_setting('app.solicitud_id', true), ''), 'trabajador');
        END $cuerpo$
        """
    )
    for firma in FUNCIONES:
        op.execute(f"REVOKE EXECUTE ON FUNCTION {firma} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {firma} TO abasto_worker")
    dar_a_la_puerta(op.get_bind(), FUNCIONES)
    _borrar_cuenta(
        f"CASE WHEN {_ES_DEL_SISTEMA} THEN NULL ELSE p_usuario_id END",
        f"CASE WHEN {_ES_DEL_SISTEMA} THEN 'sistema' ELSE 'usuario' END",
        f"CASE WHEN {_ES_DEL_SISTEMA} THEN 'trabajador' ELSE 'web' END",
    )


def downgrade() -> None:
    _borrar_cuenta("p_usuario_id", "'usuario'", "'web'")
    op.execute("RESET ROLE")
    for firma in FUNCIONES:
        op.execute(f"DROP FUNCTION {firma}")
    op.execute("SET ROLE abasto_owner")
    op.execute(f"REVOKE UPDATE ({COLUMNAS_DEL_REGISTRO_MINIMO}) ON abasto.empresa FROM abasto_puerta")
    op.execute("REVOKE UPDATE (ultima_empresa_id) ON abasto.usuario FROM abasto_puerta")
    op.execute("REVOKE UPDATE (cantidad_recibida) ON abasto.orden_compra_linea FROM abasto_puerta")
    op.execute("REVOKE UPDATE (invitacion_id) ON abasto.membresia FROM abasto_puerta")
    for tabla in TABLAS_CON_LECTURA_PREVIA:
        op.execute(f"REVOKE DELETE ON abasto.{tabla} FROM abasto_puerta")
    for tabla in TABLAS:
        op.execute(f"REVOKE SELECT, DELETE ON abasto.{tabla} FROM abasto_puerta")
    op.execute("ALTER TABLE abasto.empresa DROP COLUMN eliminacion_filas")
