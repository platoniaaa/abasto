# ruff: noqa: E501 -- cada sentencia SQL va completa
"""conectores: sistema de ventas y stock del cliente conectado, con credenciales cifradas y bitácora de sincronizaciones

Revision ID: a9d4c2e7f1b3
Revises: c6e8a0b2d4f7
Create Date: 2026-11-20 10:00:00

02 RF-DAT-200 a RF-DAT-204 [E2], adelantado por el fundador para la puesta en marcha de Premium y Corporativo:

- `conector`: uno por empresa y tipo (`bsale`, `defontana`, `archivo`, `webhook`). Las credenciales van cifradas con AES-GCM
  (`credenciales_cifradas`, ligadas a la empresa y al conector); nunca en texto plano. `configuracion` y `mapeo_sucursales`
  no llevan secretos. `avance` es el cursor de la sincronización incremental por tipo de dato. RLS E, Sp y Pl-L (el panel del
  fundador y el trabajador leen el estado, nunca escriben fuera de la empresa).
- `conector_ejecucion`: la bitácora visible de cada sincronización (programada, manual, webhook o prueba), con su resultado,
  intentos y detalle por tipo; `clave_idempotencia` hace que el mismo envío no se procese dos veces. RLS E, Sp y H (su conector).
- `plan`: Premium (`pago`) recibe una versión con `conectores` encendida; Corporativo ya la tenía. Es una copia de la versión
  vigente de la base que se migra (tope de IA, límites y precio que haya fijado el fundador) con `vigente_desde = now()`, igual
  que `planes._NUEVA_VERSION_TOPE`: no se siembra desde un archivo, que pisaría un cambio hecho antes o quedaría detrás de
  uno hecho hoy. Si la versión vigente ya tiene `conectores`, no inserta nada.
- `alerta_plataforma.tipo` suma `conector_fallando` (RF-DAT-204.CA2).
- `abasto_worker` puede escribir proveedores, productos, condiciones, ventas y stock: la sincronización programada los
  guarda con el mismo `compras.servicio.cargar` que la carga manual.

Sin columna `estado`: el conector usa `activo` y la ejecución `resultado` (estado técnico, como `respaldo_ejecucion`).
"""

from collections.abc import Sequence

from alembic import op
from migraciones.utiles import ROL_DUENO, registrar_migracion_datos
from sqlalchemy import text

revision: str = "a9d4c2e7f1b3"
down_revision: str | Sequence[str] | None = "c6e8a0b2d4f7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_MOTIVO = "Premium con la función conectores: integración con el sistema de ventas del cliente (fundador, 20-11-2026)"
_COLUMNAS_COPIADAS = (
    "codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, ia_tope_mensual_usd, red_multisucursal, "
    "abastin_permanente, canales_mensajeria, cobro_en_linea, onboarding_conversacional, portal_b2b, precio_mensual_clp"
)
_PREMIUM_CON_CONECTORES = f"""
    INSERT INTO abasto.plan ({_COLUMNAS_COPIADAS}, conectores, vigente_desde, motivo)
    SELECT {_COLUMNAS_COPIADAS}, true, now(), :motivo
    FROM (
      SELECT p.* FROM abasto.plan p
      WHERE p.codigo = 'pago' AND p.vigente_desde <= now() ORDER BY p.vigente_desde DESC LIMIT 1
    ) vigente
    WHERE NOT vigente.conectores
"""
"""La versión vigente de Premium (la misma consulta de `app.plan_vigente`) copiada con `conectores` encendida."""
_TIPOS_ALERTA = (
    "'sin_carga', 'corrida_fallida', 'tope_ia', 'limite_alcanzado', 'borrado_solicitado', 'borrado_fallido', "
    "'feriados_faltantes', 'precio_ia_faltante', 'cola_atrasada', 'respaldo_fallido', 'disco_alto', 'ia_sin_saldo', "
    "'gasto_ia_alto', 'correo_oc_pausado'"
)


_ESCRITURA_DEL_TRABAJADOR = (
    ("proveedor", "INSERT, UPDATE"),
    ("producto", "INSERT, UPDATE"),
    ("producto_proveedor", "INSERT, UPDATE"),
    ("venta", "INSERT, DELETE"),
    ("foto_stock", "INSERT, UPDATE"),
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE abasto.conector (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            tipo text NOT NULL,
            nombre text NOT NULL,
            activo boolean NOT NULL DEFAULT true,
            credenciales_cifradas bytea,
            credenciales_pista text,
            configuracion jsonb NOT NULL DEFAULT '{}'::jsonb,
            mapeo_sucursales jsonb NOT NULL DEFAULT '{}'::jsonb,
            avance jsonb NOT NULL DEFAULT '{}'::jsonb,
            frecuencia_minutos integer NOT NULL DEFAULT 60,
            proxima_ejecucion_en timestamptz,
            ultima_ejecucion_en timestamptz,
            ultima_exitosa_en timestamptz,
            conexion_probada_en timestamptz,
            fallas_seguidas smallint NOT NULL DEFAULT 0,
            ultimo_error text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            actualizado_en timestamptz NOT NULL DEFAULT now(),
            actualizado_por uuid,
            revision integer NOT NULL DEFAULT 1,
            CONSTRAINT pk_conector PRIMARY KEY (id),
            CONSTRAINT fk_conector_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_conector_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT uq_conector_empresa_id_tipo UNIQUE (empresa_id, tipo),
            CONSTRAINT fk_conector_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT fk_conector_actualizado_por_usuario FOREIGN KEY (actualizado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_conector_tipo_valido CHECK (tipo IN ('bsale', 'defontana', 'archivo', 'webhook')),
            CONSTRAINT ck_conector_nombre_largo CHECK (char_length(nombre) BETWEEN 1 AND 80),
            CONSTRAINT ck_conector_credenciales_pista_largo CHECK (char_length(credenciales_pista) <= 20),
            CONSTRAINT ck_conector_frecuencia_valida CHECK (frecuencia_minutos BETWEEN 15 AND 1440),
            CONSTRAINT ck_conector_fallas_no_negativas CHECK (fallas_seguidas >= 0),
            CONSTRAINT ck_conector_ultimo_error_largo CHECK (char_length(ultimo_error) <= 500)
        )
        """
    )
    op.execute("CREATE INDEX ix_conector_proxima_ejecucion_en ON abasto.conector (proxima_ejecucion_en) WHERE activo")
    op.execute("ALTER TABLE abasto.conector ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.conector FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY conector_empresa ON abasto.conector
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY conector_soporte ON abasto.conector AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY conector_soporte_borra ON abasto.conector AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY conector_plataforma_lectura ON abasto.conector FOR SELECT TO abasto_api, abasto_worker
          USING ((SELECT app.es_plataforma()))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.conector TO abasto_api")
    op.execute("GRANT SELECT, UPDATE ON abasto.conector TO abasto_worker")
    op.execute(
        "CREATE TRIGGER conector_marcar_actualizacion BEFORE UPDATE ON abasto.conector FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion()"
    )

    op.execute(
        """
        CREATE TABLE abasto.conector_ejecucion (
            id uuid NOT NULL DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual(),
            conector_id uuid NOT NULL,
            disparo text NOT NULL,
            resultado text NOT NULL DEFAULT 'en_curso',
            intentos smallint NOT NULL DEFAULT 1,
            clave_idempotencia text,
            iniciada_en timestamptz NOT NULL DEFAULT now(),
            terminada_en timestamptz,
            detalle jsonb NOT NULL DEFAULT '{}'::jsonb,
            mensaje_error text,
            creado_en timestamptz NOT NULL DEFAULT now(),
            creado_por uuid DEFAULT app.usuario_actual(),
            CONSTRAINT pk_conector_ejecucion PRIMARY KEY (id),
            CONSTRAINT fk_conector_ejecucion_empresa_id_empresa FOREIGN KEY (empresa_id) REFERENCES abasto.empresa (id),
            CONSTRAINT uq_conector_ejecucion_empresa_id_id UNIQUE (empresa_id, id),
            CONSTRAINT uq_conector_ejecucion_conector_id_clave_idempotencia UNIQUE (conector_id, clave_idempotencia),
            CONSTRAINT fk_conector_ejecucion_empresa_id_conector_id_conector FOREIGN KEY (empresa_id, conector_id) REFERENCES abasto.conector (empresa_id, id) ON DELETE CASCADE,
            CONSTRAINT fk_conector_ejecucion_creado_por_usuario FOREIGN KEY (creado_por) REFERENCES abasto.usuario (id),
            CONSTRAINT ck_conector_ejecucion_disparo_valido CHECK (disparo IN ('programada', 'manual', 'webhook', 'prueba')),
            CONSTRAINT ck_conector_ejecucion_resultado_valido CHECK (resultado IN ('en_curso', 'exitosa', 'parcial', 'fallida', 'esperando_mapeo')),
            CONSTRAINT ck_conector_ejecucion_intentos_positivos CHECK (intentos >= 1),
            CONSTRAINT ck_conector_ejecucion_clave_idempotencia_largo CHECK (char_length(clave_idempotencia) <= 200),
            CONSTRAINT ck_conector_ejecucion_mensaje_error_largo CHECK (char_length(mensaje_error) <= 500)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_conector_ejecucion_empresa_id_conector_id_iniciada_en ON abasto.conector_ejecucion (empresa_id, conector_id, iniciada_en DESC)"
    )
    op.execute("ALTER TABLE abasto.conector_ejecucion ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE abasto.conector_ejecucion FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY conector_ejecucion_empresa ON abasto.conector_ejecucion
          FOR ALL TO abasto_api, abasto_worker
          USING (empresa_id = (SELECT app.empresa_actual()))
          WITH CHECK (empresa_id = (SELECT app.empresa_actual()))
        """
    )
    op.execute(
        """
        CREATE POLICY conector_ejecucion_soporte ON abasto.conector_ejecucion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING ((SELECT app.soporte_vigente()))
          WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY conector_ejecucion_soporte_borra ON abasto.conector_ejecucion AS RESTRICTIVE
          FOR DELETE TO abasto_api, abasto_worker
          USING ((SELECT app.puede_escribir()))
        """
    )
    op.execute(
        """
        CREATE POLICY conector_ejecucion_padre ON abasto.conector_ejecucion AS RESTRICTIVE
          FOR ALL TO abasto_api, abasto_worker
          USING (EXISTS (SELECT 1 FROM abasto.conector c WHERE c.id = conector_id))
          WITH CHECK (EXISTS (SELECT 1 FROM abasto.conector c WHERE c.id = conector_id))
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.conector_ejecucion TO abasto_api")
    op.execute("GRANT SELECT, INSERT, UPDATE ON abasto.conector_ejecucion TO abasto_worker")

    op.execute("ALTER TABLE abasto.alerta_plataforma DROP CONSTRAINT ck_alerta_plataforma_tipo_valido")
    op.execute(
        f"ALTER TABLE abasto.alerta_plataforma ADD CONSTRAINT ck_alerta_plataforma_tipo_valido CHECK (tipo IN ({_TIPOS_ALERTA}, 'conector_fallando')) NOT VALID"
    )
    op.execute("ALTER TABLE abasto.alerta_plataforma VALIDATE CONSTRAINT ck_alerta_plataforma_tipo_valido")

    # El trabajador guarda lo que trae el conector con el mismo `compras.servicio.cargar` de la API (06 RF-ARQ-007:
    # `cargas.procesar` es del trabajador). La RLS de cada tabla ya incluye a `abasto_worker`.
    for tabla, privilegios in _ESCRITURA_DEL_TRABAJADOR:
        op.execute(f"GRANT {privilegios} ON abasto.{tabla} TO abasto_worker")

    op.execute("RESET ROLE")
    try:
        insertadas = op.get_bind().execute(text(_PREMIUM_CON_CONECTORES), {"motivo": _MOTIVO}).rowcount
        registrar_migracion_datos(op.get_bind(), revision, "plan", max(insertadas, 0))
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")


def downgrade() -> None:
    op.execute("ALTER TABLE abasto.plan DISABLE TRIGGER plan_prohibir_cambio")
    op.execute("RESET ROLE")
    try:
        op.execute(f"DELETE FROM abasto.plan WHERE motivo = '{_MOTIVO}'")
        op.execute("DELETE FROM abasto.alerta_plataforma WHERE tipo = 'conector_fallando'")
    finally:
        op.execute(f"SET ROLE {ROL_DUENO}")
    op.execute("ALTER TABLE abasto.plan ENABLE TRIGGER plan_prohibir_cambio")
    op.execute("ALTER TABLE abasto.alerta_plataforma DROP CONSTRAINT ck_alerta_plataforma_tipo_valido")
    op.execute(
        f"ALTER TABLE abasto.alerta_plataforma ADD CONSTRAINT ck_alerta_plataforma_tipo_valido CHECK (tipo IN ({_TIPOS_ALERTA}))"
    )
    for tabla, privilegios in _ESCRITURA_DEL_TRABAJADOR:
        op.execute(f"REVOKE {privilegios} ON abasto.{tabla} FROM abasto_worker")
    op.execute("DROP TABLE abasto.conector_ejecucion")
    op.execute("DROP TABLE abasto.conector")
