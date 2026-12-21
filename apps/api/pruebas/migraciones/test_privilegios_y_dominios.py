"""Lo que la primera revisión deja en la base, más allá de lo mínimo: privilegios, dueños, RLS de `alembic_version` y bajada.

Complementa a `test_primera_revision.py`. La lista de GRANT de la revisión es la fuente de la matriz inicial de la Tarea 6.
"""

import psycopg
import pytest
from utiles_bd import revision_de

from infra.local.bd_local import aplicar_migraciones, bajar_migraciones

ESQUEMAS = ("abasto", "app", "better_auth", "procrastinate")
FUNCIONES_DE_CONTEXTO = (
    "app.empresa_actual()",
    "app.usuario_actual()",
    "app.rol_actual()",
    "app.es_plataforma()",
    "app.acceso_soporte_actual()",
    "app.todas_las_sucursales()",
    "app.sucursales_del_contexto()",
)
# (rol, esquema, tiene USAGE): la API y el trabajador no tocan better_auth; el trabajador usa procrastinate y la API solo lo
# encola (revisión `encolado_api`, Tarea 7a de B1);
# abasto_auth solo better_auth; el respaldo, los cuatro.
USO_DE_ESQUEMAS = [
    *[(rol, esquema, esquema in ("abasto", "app", "procrastinate")) for rol in ("abasto_api",) for esquema in ESQUEMAS],
    *[("abasto_worker", esquema, esquema in ("abasto", "app", "procrastinate")) for esquema in ESQUEMAS],
    *[("abasto_auth", esquema, esquema == "better_auth") for esquema in ESQUEMAS],
    *[("abasto_respaldo", esquema, True) for esquema in ESQUEMAS],
    *[(rol, esquema, False) for rol in ("anon", "authenticated", "service_role") for esquema in ESQUEMAS],
]


@pytest.mark.bd
@pytest.mark.parametrize(("rol", "esquema", "esperado"), USO_DE_ESQUEMAS)
def test_uso_de_los_esquemas_por_rol(conexion_migrada, rol: str, esquema: str, esperado: bool) -> None:
    assert conexion_migrada.execute("SELECT has_schema_privilege(%s, %s, 'USAGE')", (rol, esquema)).fetchone() == (esperado,)


@pytest.mark.bd
def test_ningun_esquema_da_privilegios_a_public(conexion_migrada) -> None:
    consulta = (
        "SELECT n.nspname FROM pg_namespace n, aclexplode(coalesce(n.nspacl, acldefault('n', n.nspowner))) a "
        "WHERE n.nspname = ANY(%s) AND a.grantee = 0"
    )
    assert conexion_migrada.execute(consulta, (list(ESQUEMAS),)).fetchall() == []


@pytest.mark.bd
@pytest.mark.parametrize("funcion", FUNCIONES_DE_CONTEXTO)
@pytest.mark.parametrize(
    ("rol", "esperado"),
    [("abasto_api", True), ("abasto_worker", True), ("abasto_auth", False), ("abasto_respaldo", False), ("anon", False)],
)
def test_ejecutan_las_funciones_de_contexto_solo_la_api_y_el_trabajador(
    conexion_migrada, funcion: str, rol: str, esperado: bool
) -> None:
    assert conexion_migrada.execute("SELECT has_function_privilege(%s, %s, 'EXECUTE')", (rol, funcion)).fetchone() == (esperado,)


@pytest.mark.bd
def test_ninguna_funcion_de_app_tiene_execute_para_public(conexion_migrada) -> None:
    consulta = (
        "SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace, "
        "aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a WHERE n.nspname = 'app' AND a.grantee = 0"
    )
    assert conexion_migrada.execute(consulta).fetchall() == []


@pytest.mark.bd
def test_las_funciones_de_app_son_del_dueno_con_search_path_vacio(conexion_migrada) -> None:
    consulta = (
        "SELECT p.proname, pg_get_userbyid(p.proowner), p.prosecdef, p.provolatile, l.lanname, p.proconfig "
        "FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace JOIN pg_language l ON l.oid = p.prolang "
        "WHERE n.nspname = 'app' ORDER BY p.proname"
    )
    filas = {fila[0]: fila[1:] for fila in conexion_migrada.execute(consulta).fetchall()}
    vacio = ['search_path=""']
    contexto = ("abasto_owner", False, "s", "sql", vacio)  # dueño, SECURITY INVOKER, STABLE, LANGUAGE sql, SET search_path = ''
    disparador = ("abasto_owner", False, "v", "plpgsql", vacio)  # función de disparador: INVOKER, VOLATILE, plpgsql
    puerta_sql = ("abasto_puerta", True, "s", "sql", vacio)  # función de puerta STABLE, LANGUAGE sql (B1, Tarea 5)
    puerta_plpgsql = ("abasto_puerta", True, "v", "plpgsql", vacio)  # función de puerta o disparador de puerta (B1, Tarea 5)
    assert filas == {
        "agenda_ocupados": puerta_sql,  # horarios libres de la reunión de puesta en marcha (01 RF-PLAT-074)
        "acceso_soporte_actual": contexto,
        "borrar_canales_de_membresia": puerta_plpgsql,  # dejar una empresa borra los canales de ahí (24-11-2026)
        "borrar_cuenta_usuario": puerta_plpgsql,
        "borrar_datos_personales_de_usuario": puerta_plpgsql,  # baja de la cuenta (24-11-2026)
        "buscar_invitacion": puerta_sql,
        "cambiar_nombre_usuario": puerta_plpgsql,
        "configuracion_vigente": contexto,  # B1, Tarea 4
        "empresa_actual": contexto,
        "empresas_del_usuario": puerta_sql,
        "es_plataforma": contexto,
        "empresa_eliminada_sin_encargado": disparador,  # compañero: deja nulos el encargado de compras y su reemplazo
        "espejo_miembro": puerta_plpgsql,
        "espejo_organizacion": puerta_plpgsql,
        "espejo_usuario": puerta_plpgsql,
        "es_super_admin": ("abasto_puerta", True, "s", "sql", vacio),  # función de puerta (B1, Tarea 2)
        "exigir_administrador": disparador,  # B1, Tarea 3
        "fijar_contexto": ("abasto_owner", False, "v", "plpgsql", vacio),
        "limites_validos": ("abasto_owner", False, "i", "sql", vacio),  # IMMUTABLE (B1, Tarea 3)
        "marcar_actualizacion": ("abasto_owner", False, "v", "plpgsql", vacio),
        "marcar_actualizacion_empresa": disparador,
        "plan_vigente": contexto,  # B1, Tarea 4
        "preferencias_correo": puerta_sql,
        "canal_avisos_pendientes": puerta_sql,  # B10: webhook entrante de WhatsApp y Teams
        "canal_por_codigo": puerta_sql,  # B10: vincular la conversación de Teams
        "canal_por_enlace": puerta_sql,  # B10: vincular WhatsApp con el enlace wa.me
        "canal_vinculos_de_destino": puerta_sql,  # B10: número ya vinculado y «salir»
        "restablecer_segundo_factor": puerta_plpgsql,  # B10: recuperación asistida de la 2FA
        "registrar_respaldo": puerta_plpgsql,  # B10: cron de respaldo (RF-OPS-007.CA6)
        "registrar_rebote_correo": puerta_plpgsql,  # webhook de rebotes del proveedor de correo (spec 2026-11-27-cobro)
        "revisar_respaldo_ausente": puerta_plpgsql,  # B10: alerta por ausencia (RF-OPS-007.CA7)
        "cargas_interrumpidas": puerta_sql,  # cargas de un proceso caído (robustez, 27-11-2026)
        "exigir_eliminacion_vencida": disparador,  # INVOKER: la llaman las tres funciones de puerta del borrado
        "proteger_eliminacion": disparador,
        "rechazar_empresa_eliminada": disparador,
        "eliminar_datos_empresa_lote": puerta_plpgsql,  # borrado de una empresa (07 RF-BD-030)
        "dar_de_baja_miembros_empresa": puerta_plpgsql,
        "finalizar_eliminacion_empresa": puerta_plpgsql,
        "podar_corridas_motor": puerta_plpgsql,  # cálculos anteriores que nadie cita (16-12-2026)
        "prohibir_cambio": disparador,  # B1, Tarea 4
        "puede_escribir": contexto,
        "registrar_bloqueo_ingreso": puerta_plpgsql,
        "registrar_ingreso": puerta_plpgsql,
        "registrar_proveedor_vinculado": puerta_plpgsql,  # entrar con Google y Microsoft (20-11-2026)
        "resolver_acceso_soporte": ("abasto_puerta", True, "v", "sql", vacio),
        "revocar_sesiones_usuario": puerta_plpgsql,
        "rol_actual": contexto,
        "sesion_vigente": puerta_sql,
        "soporte_vigente": ("abasto_puerta", True, "v", "sql", vacio),  # función de puerta VOLATILE (B1, Tarea 3)
        "sucursal_permitida": contexto,
        "sucursales_del_contexto": contexto,  # T12: política de sucursal en subconsulta escalar
        "todas_las_sucursales": contexto,  # T12
        "subir_revision_usuario": disparador,
        "sumar_recibido": disparador,  # recepciones: suma lo recibido en la línea de la OC (07 RF-BD-014.CA3)
        "usuario_actual": contexto,
        "validar_autorizacion_soporte": disparador,
        "validar_correo_nuevo": disparador,
        "validar_membresia_sucursal": disparador,
        "validar_recepcion": disparador,
        "validar_recepcion_linea": disparador,
        "validar_sucursales_invitacion": disparador,
        "validar_transicion": ("abasto_owner", False, "v", "plpgsql", vacio),
    }


@pytest.mark.bd
@pytest.mark.parametrize(
    ("dominio", "tipo_base"),
    [
        ("cantidad", "numeric(14,4)"),
        ("monto_clp", "numeric(16,4)"),
        ("fraccion", "numeric(7,6)"),
        ("dias_habiles", "numeric(8,2)"),
        ("dias_semana", "smallint[]"),
        ("rut", "text"),
        ("correo", "text"),
    ],
)
def test_dominios_con_su_tipo_base_y_dueno(conexion_migrada, dominio: str, tipo_base: str) -> None:
    consulta = (
        "SELECT format_type(t.typbasetype, t.typtypmod), pg_get_userbyid(t.typowner) FROM pg_type t "
        "JOIN pg_namespace n ON n.oid = t.typnamespace WHERE n.nspname = 'abasto' AND t.typname = %s AND t.typtype = 'd'"
    )
    assert conexion_migrada.execute(consulta, (dominio,)).fetchone() == (tipo_base, "abasto_owner")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA4")
@pytest.mark.parametrize(
    "expresion",
    [
        "1::abasto.fraccion",
        "0::abasto.fraccion",
        "0::abasto.dias_habiles",
        "12.5::abasto.dias_habiles",
        "ARRAY[]::smallint[]::abasto.dias_semana",
        "ARRAY[1,2,3,4,5,6,7]::smallint[]::abasto.dias_semana",
        "'1234567-K'::abasto.rut",
        "'12345678-0'::abasto.rut",
        "'a@b'::abasto.correo",
        "-5::abasto.cantidad",
        "123.45678::abasto.cantidad",
    ],
)
def test_dominios_aceptan_los_bordes_validos(conexion_migrada, expresion: str) -> None:
    assert conexion_migrada.execute(f"SELECT {expresion}").fetchone() is not None


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA4")
@pytest.mark.parametrize(
    "expresion",
    [
        "1.000001::abasto.fraccion",
        "(-0.000001)::abasto.fraccion",
        "(-0.01)::abasto.dias_habiles",
        "ARRAY[0]::smallint[]::abasto.dias_semana",
        "ARRAY[1,8]::smallint[]::abasto.dias_semana",
        "'123456-5'::abasto.rut",
        "'123456789-5'::abasto.rut",
        "'1234567-k'::abasto.rut",
        "'12345678'::abasto.rut",
        "'ana @abasto.test'::abasto.correo",
        "'ana@@abasto.test'::abasto.correo",
        "'abasto.test'::abasto.correo",
    ],
)
def test_dominios_rechazan_los_bordes_invalidos(conexion_migrada, expresion: str) -> None:
    with pytest.raises(psycopg.errors.CheckViolation):
        conexion_migrada.execute(f"SELECT {expresion}")


@pytest.mark.bd
def test_lo_que_crea_el_dueno_nace_sin_execute_para_public_y_con_lectura_para_el_respaldo(conexion_desechable) -> None:
    conexion_desechable.execute("SET ROLE abasto_owner")
    conexion_desechable.execute("CREATE TABLE abasto.prueba_privilegios (id integer PRIMARY KEY)")
    conexion_desechable.execute("CREATE SEQUENCE abasto.prueba_secuencia")
    conexion_desechable.execute("CREATE FUNCTION app.prueba_funcion() RETURNS integer LANGUAGE sql AS 'SELECT 1'")
    conexion_desechable.execute("RESET ROLE")
    consulta = (
        "SELECT has_table_privilege('abasto_respaldo', 'abasto.prueba_privilegios', 'SELECT'), "
        "has_table_privilege('abasto_respaldo', 'abasto.prueba_privilegios', 'INSERT'), "
        "has_sequence_privilege('abasto_respaldo', 'abasto.prueba_secuencia', 'SELECT'), "
        "has_table_privilege('abasto_api', 'abasto.prueba_privilegios', 'SELECT'), "
        "has_function_privilege('anon', 'app.prueba_funcion()', 'EXECUTE')"
    )
    assert conexion_desechable.execute(consulta).fetchone() == (True, False, True, False, False)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA1")
def test_alembic_version_tiene_rls_forzada_y_dos_politicas(conexion_migrada) -> None:
    banderas = conexion_migrada.execute(
        "SELECT relrowsecurity, relforcerowsecurity, pg_get_userbyid(relowner) "
        "FROM pg_class WHERE oid = 'abasto.alembic_version'::regclass"
    ).fetchone()
    assert banderas == (True, True, "abasto_owner")
    politicas = conexion_migrada.execute(
        "SELECT policyname, cmd, roles FROM pg_policies WHERE schemaname = 'abasto' AND tablename = 'alembic_version'"
    ).fetchall()
    assert {(nombre, orden, frozenset(roles)) for nombre, orden, roles in politicas} == {
        ("alembic_version_migraciones", "ALL", frozenset({"abasto_owner"})),
        ("alembic_version_lectura", "SELECT", frozenset({"abasto_api", "abasto_worker"})),
    }


@pytest.mark.bd
def test_la_api_y_el_trabajador_leen_la_revision_y_abasto_auth_no(base_desechable) -> None:
    revision = revision_de(base_desechable.migraciones)
    assert revision is not None
    assert revision_de(base_desechable.api) == revision
    assert revision_de(base_desechable.trabajador) == revision
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        revision_de(base_desechable.auth)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-028.CA1")
def test_bajar_a_base_deja_solo_el_esquema_abasto_con_su_tabla_de_version(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones)
    bajar_migraciones(base_vacia.migraciones, "base")
    assert revision_de(base_vacia.migraciones) is None
    with psycopg.connect(base_vacia.admin, autocommit=True) as conexion:
        esquemas = {
            fila[0]
            for fila in conexion.execute(
                "SELECT nspname FROM pg_namespace WHERE nspname = ANY(%s)", (["abasto", "app", "better_auth", "procrastinate"],)
            )
        }
        assert esquemas == {"abasto"}
        assert conexion.execute(
            "SELECT count(*) FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace "
            "WHERE n.nspname = 'abasto' AND t.typtype = 'd'"
        ).fetchone() == (0,)
        assert conexion.execute("SELECT count(*) FROM pg_policies WHERE schemaname = 'abasto'").fetchone() == (0,)
        assert conexion.execute(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = 'abasto.alembic_version'::regclass"
        ).fetchone() == (False, False)
        assert conexion.execute("SELECT count(*) FROM pg_default_acl WHERE defaclrole = 'abasto_owner'::regrole").fetchone() == (
            0,
        )
        assert conexion.execute(
            "SELECT has_schema_privilege('abasto_api', 'abasto', 'USAGE'), "
            "has_schema_privilege('abasto_respaldo', 'abasto', 'USAGE')"
        ).fetchone() == (False, False)
