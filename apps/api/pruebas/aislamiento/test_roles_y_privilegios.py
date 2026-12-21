"""Batería de catálogo, roles y privilegios: cada regla pasa sobre el esquema vigente y falla sobre un objeto roto a propósito.

Los roles son globales del clúster: las pruebas de roles rotos crean un rol temporal `prueba_<hex8>` y lo borran al terminar,
sin tocar nunca los roles de Abasto (los privilegios que sí cambian son de la base desechable de cada prueba).
"""

import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import psycopg
import pytest
from catalogo_bd import (
    ESQUEMAS_ABASTO,
    FUNCIONES_PENDIENTES,
    ROLES_COMPARADOS,
    ROLES_ESPERADOS,
    FilaMatriz,
    Hallazgo,
    execute_de_puerta_indebido,
    funciones_definer_faltantes,
    funciones_definer_indebidas,
    leer_matriz,
    objetos_de_roles,
    objetos_en_public,
    privilegios_de_roles_supabase,
    privilegios_fuera_de_matriz,
    roles_con_atributos_indebidos,
    vistas_indebidas,
)
from utiles_especificacion import execute_de_funciones_puerta, funciones_puerta

from infra.rutas import RAIZ_REPO, RUTA_07

MATRIZ = RAIZ_REPO / "infra" / "sql" / "matriz_grants.csv"


def pares(hallazgos: list[Hallazgo]) -> list[tuple[str, str]]:
    return [(h.regla, h.objeto) for h in hallazgos]


@pytest.fixture
def rol_temporal(conexion_desechable: psycopg.Connection[Any]) -> Iterator[Callable[[str], str]]:
    """Crea roles `prueba_<hex8>` con las opciones que se pidan y los borra, con lo que posean, al terminar la prueba."""
    creados: list[str] = []

    def crear(opciones: str = "") -> str:
        nombre = f"prueba_{uuid.uuid4().hex[:8]}"
        conexion_desechable.execute(f"CREATE ROLE {nombre} {opciones}")
        creados.append(nombre)
        return nombre

    yield crear
    for nombre in creados:
        conexion_desechable.execute(f"DROP OWNED BY {nombre}")
        conexion_desechable.execute(f"DROP ROLE {nombre}")


# ---------------------------------------------------------------- esquema vigente


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA1", "RF-PRU-001.CA4", "RF-SEG-002.CA2", "RF-BD-003.CA3")
def test_roles_con_atributos_indebidos_esquema_vigente(conexion_migrada) -> None:
    assert roles_con_atributos_indebidos(conexion_migrada, ROLES_ESPERADOS) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA4", "RF-BD-003.CA2")
def test_objetos_de_roles_esquema_vigente(conexion_migrada) -> None:
    assert objetos_de_roles(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-003.CA5", "RF-BD-003.CA8", "RNF-BD-002.CA2", "RF-SEG-002.CA3")
def test_privilegios_fuera_de_matriz_esquema_vigente(conexion_migrada) -> None:
    assert privilegios_fuera_de_matriz(conexion_migrada, leer_matriz(MATRIZ), ROLES_COMPARADOS) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA5", "RNF-BD-002.CA2")
def test_funciones_definer_indebidas_esquema_vigente(conexion_migrada) -> None:
    assert funciones_definer_indebidas(conexion_migrada, funciones_puerta(RUTA_07)) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA5", "RNF-BD-002.CA2", "RF-SEG-004.CA1", "RF-SEG-004.CA2")
def test_vistas_indebidas_esquema_vigente(conexion_migrada) -> None:
    assert vistas_indebidas(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA6", "RF-BD-003.CA6", "RF-SEG-008.CA3")
def test_privilegios_de_roles_supabase_esquema_vigente(conexion_migrada) -> None:
    assert privilegios_de_roles_supabase(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-008.CA2")
def test_objetos_en_public_esquema_vigente(conexion_migrada) -> None:
    assert objetos_en_public(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-003.CA5", "RF-SEG-002.CA3", "RF-ARQ-001.CA3")
def test_roles_en_ejecucion_no_cruzan_esquemas(conexion_migrada) -> None:
    filas = leer_matriz(RAIZ_REPO / "infra/sql/matriz_grants.csv")
    assert not {f for f in filas if f.rol in ("abasto_api", "abasto_worker") and f.esquema == "better_auth"}
    assert not {f for f in filas if f.rol == "abasto_auth" and f.esquema in ("abasto", "app")}


# ---------------------------------------------------------------- lectores de archivos (sin base)


@pytest.mark.criterio("RF-BD-003.CA8")
def test_leer_matriz_lee_filas_y_rechaza_tipos_desconocidos(tmp_path: Path) -> None:
    ruta = tmp_path / "matriz.csv"
    ruta.write_text(
        "rol,esquema,objeto,tipo,privilegio\n"
        "abasto_api,abasto,plan,tabla,SELECT\n"
        'abasto_api,app,"f(uuid, text)",funcion,EXECUTE\n',
        encoding="utf-8",
    )
    assert leer_matriz(ruta) == {
        FilaMatriz("abasto_api", "abasto", "plan", "tabla", "SELECT"),
        FilaMatriz("abasto_api", "app", "f(uuid, text)", "funcion", "EXECUTE"),
    }
    ruta.write_text("rol,esquema,objeto,tipo,privilegio\nabasto_api,abasto,plan,vista,SELECT\n", encoding="utf-8")
    with pytest.raises(ValueError, match="vista"):
        leer_matriz(ruta)


@pytest.mark.criterio("RF-BD-003.CA8")
def test_matriz_solo_nombra_roles_y_esquemas_de_abasto() -> None:
    filas = leer_matriz(MATRIZ)
    assert filas
    assert {f.rol for f in filas} <= set(ROLES_COMPARADOS)
    assert {f.esquema for f in filas} <= set(ESQUEMAS_ABASTO)


@pytest.mark.criterio("RF-PRU-001.CA5")
def test_funciones_puerta_lee_la_primera_columna_de_07() -> None:
    funciones = funciones_puerta(RUTA_07)
    assert {
        "app.soporte_vigente",
        "app.sesion_vigente",
        "app.purgar_auditoria",
        "app.espejo_miembro",
        "app.registrar_ingreso",
        "app.registrar_bloqueo_ingreso",
    } <= funciones
    assert all("(" not in f and "`" not in f and f.startswith("app.") for f in funciones)


# ---------------------------------------------------------------- objetos rotos


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA4", "RF-SEG-002.CA2", "RF-SEG-002.CA6", "RF-BD-003.CA3")
def test_roles_con_atributos_indebidos_detecta_bypass_y_miembro_de_owner(conexion_desechable, rol_temporal) -> None:
    con_bypass = rol_temporal("LOGIN BYPASSRLS")
    miembro = rol_temporal("LOGIN IN ROLE abasto_owner")
    esperados = {con_bypass: ROLES_ESPERADOS["abasto_api"], miembro: ROLES_ESPERADOS["abasto_api"]}
    assert pares(roles_con_atributos_indebidos(conexion_desechable, esperados)) == sorted(
        [("atributo_rol", f"{con_bypass}.bypass"), ("miembro_indebido", f"{miembro}.abasto_owner")]
    )


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA4", "RF-SEG-002.CA6", "RF-BD-003.CA3")
def test_roles_con_atributos_indebidos_detecta_el_resto_de_atributos_y_el_rol_ausente(conexion_desechable, rol_temporal) -> None:
    ruidoso = rol_temporal("LOGIN CREATEROLE CREATEDB")
    de_solo_lectura = rol_temporal("LOGIN")
    conexion_desechable.execute(f"ALTER ROLE {de_solo_lectura} SET default_transaction_read_only = on")
    sin_sesion = rol_temporal("NOLOGIN")
    ausente = f"prueba_{uuid.uuid4().hex[:8]}"
    api = ROLES_ESPERADOS["abasto_api"]
    esperados = {ruidoso: api, de_solo_lectura: api, sin_sesion: api, ausente: api}
    assert pares(roles_con_atributos_indebidos(conexion_desechable, esperados)) == sorted(
        [
            ("atributo_rol", f"{ruidoso}.crea_roles"),
            ("atributo_rol", f"{ruidoso}.crea_bases"),
            ("atributo_rol", f"{de_solo_lectura}.solo_lectura"),
            ("atributo_rol", f"{sin_sesion}.inicia_sesion"),
            ("rol_faltante", ausente),
        ]
    )


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA4", "RF-SEG-002.CA6", "RF-BD-003.CA2")
def test_objetos_de_roles_detecta_dueno_indebido(conexion_desechable, rol_temporal) -> None:
    # Un dueño que ninguna lista conocía: la regla es "distinto de abasto_owner", no "uno de estos roles".
    dueno = rol_temporal()
    conexion_desechable.execute("CREATE TABLE abasto.demo (id int)")
    conexion_desechable.execute(f"ALTER TABLE abasto.demo OWNER TO {dueno}")
    assert pares(objetos_de_roles(conexion_desechable)) == [("dueno_indebido", "abasto.demo")]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA4", "RF-SEG-002.CA6", "RF-BD-003.CA2")
def test_objetos_de_roles_detecta_objetos_de_otros_esquemas_y_de_roles_de_supabase(conexion_desechable, rol_temporal) -> None:
    dueno = rol_temporal()
    conexion_desechable.execute("CREATE TABLE better_auth.demo (id int)")
    conexion_desechable.execute(f"ALTER TABLE better_auth.demo OWNER TO {dueno}")
    conexion_desechable.execute("CREATE FUNCTION procrastinate.demo_f() RETURNS int LANGUAGE sql AS 'SELECT 1'")
    conexion_desechable.execute(f"ALTER FUNCTION procrastinate.demo_f() OWNER TO {dueno}")
    assert pares(objetos_de_roles(conexion_desechable)) == [
        ("dueno_indebido", "better_auth.demo"),
        ("dueno_indebido", "procrastinate.demo_f"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA4", "RF-SEG-002.CA6", "RF-BD-003.CA2")
def test_objetos_de_roles_deja_a_la_puerta_ser_duena_de_sus_funciones_definer_y_de_nada_mas(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE FUNCTION app.demo_puerta() RETURNS int LANGUAGE sql SECURITY DEFINER SET search_path = '' AS 'SELECT 1';"
        "CREATE FUNCTION app.demo_invoker() RETURNS int LANGUAGE sql AS 'SELECT 1';"
        "ALTER FUNCTION app.demo_puerta() OWNER TO abasto_puerta;"
        "ALTER FUNCTION app.demo_invoker() OWNER TO abasto_puerta;"
        "CREATE TABLE abasto.demo (id int); ALTER TABLE abasto.demo OWNER TO abasto_puerta"
    )
    assert pares(objetos_de_roles(conexion_desechable)) == [
        ("dueno_indebido", "abasto.demo"),
        ("dueno_indebido", "app.demo_invoker"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-003.CA5", "RF-BD-003.CA8", "RNF-BD-002.CA2")
def test_privilegios_fuera_de_matriz_detecta_de_mas_y_de_menos(conexion_desechable) -> None:
    conexion_desechable.execute("GRANT DELETE ON abasto.plan TO abasto_api")
    conexion_desechable.execute("REVOKE SELECT ON abasto.feriado FROM abasto_worker")
    assert pares(privilegios_fuera_de_matriz(conexion_desechable, leer_matriz(MATRIZ), ROLES_COMPARADOS)) == sorted(
        [
            ("privilegio_fuera_de_matriz", "abasto_api:abasto.plan:DELETE"),
            ("privilegio_faltante", "abasto_worker:abasto.feriado:SELECT"),
        ]
    )


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-003.CA8", "RNF-BD-002.CA2", "RF-SEG-002.CA3")
def test_privilegios_fuera_de_matriz_detecta_defecto_de_migraciones(conexion_desechable) -> None:
    conexion_desechable.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE abasto_migraciones IN SCHEMA abasto GRANT SELECT ON TABLES TO abasto_api"
    )
    assert pares(privilegios_fuera_de_matriz(conexion_desechable, leer_matriz(MATRIZ), ROLES_COMPARADOS)) == [
        ("privilegio_fuera_de_matriz", "abasto_api:abasto:defecto(abasto_migraciones):SELECT")
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-003.CA8", "RF-SEG-002.CA3")
def test_privilegios_fuera_de_matriz_detecta_privilegios_de_columna_y_de_secuencia(conexion_desechable) -> None:
    conexion_desechable.execute("GRANT UPDATE (motivo) ON abasto.plan TO abasto_worker")
    # La crea el dueño, para que los privilegios por defecto del respaldo la cubran como a cualquier objeto de las migraciones.
    conexion_desechable.execute(
        "SET ROLE abasto_owner; CREATE SEQUENCE abasto.demo_seq; RESET ROLE;GRANT USAGE ON SEQUENCE abasto.demo_seq TO abasto_api"
    )
    assert pares(privilegios_fuera_de_matriz(conexion_desechable, leer_matriz(MATRIZ), ROLES_COMPARADOS)) == sorted(
        [
            ("privilegio_fuera_de_matriz", "abasto_worker:abasto.plan:UPDATE(motivo)"),
            ("privilegio_fuera_de_matriz", "abasto_api:abasto.demo_seq:USAGE"),
        ]
    )


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-003.CA8", "RNF-BD-002.CA2")
def test_privilegios_fuera_de_matriz_cuenta_public_y_la_herencia(conexion_desechable) -> None:
    conexion_desechable.execute("GRANT SELECT ON abasto.plan TO PUBLIC")
    hallazgos = pares(privilegios_fuera_de_matriz(conexion_desechable, leer_matriz(MATRIZ), ROLES_COMPARADOS))
    # PUBLIC llega a todos los roles comparados menos a los que ya lo tienen en la matriz (abasto_respaldo, api y worker).
    assert ("privilegio_fuera_de_matriz", "abasto_auth:abasto.plan:SELECT") in hallazgos
    assert ("privilegio_fuera_de_matriz", "anon:abasto.plan:SELECT") in hallazgos
    assert ("privilegio_fuera_de_matriz", "abasto_api:abasto.plan:SELECT") not in hallazgos


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA5", "RNF-BD-002.CA2")
def test_funciones_definer_indebidas_detecta_dueno_lista_y_search_path(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE FUNCTION app.demo() RETURNS int LANGUAGE sql SECURITY DEFINER AS 'SELECT 1';"
        "ALTER FUNCTION app.demo() OWNER TO abasto_owner"
    )
    assert pares(funciones_definer_indebidas(conexion_desechable, funciones_puerta(RUTA_07))) == [
        ("definer_dueno", "app.demo"),
        ("definer_no_permitida", "app.demo"),
        ("definer_sin_search_path", "app.demo"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA5", "RNF-BD-002.CA2")
def test_funciones_definer_indebidas_acepta_la_funcion_de_la_lista_y_exige_search_path_vacio(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE FUNCTION app.buena() RETURNS int LANGUAGE sql SECURITY DEFINER SET search_path = '' AS 'SELECT 1';"
        "CREATE FUNCTION app.con_ruta() RETURNS int LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog AS 'SELECT 1';"
        "CREATE FUNCTION app.invoker() RETURNS int LANGUAGE sql AS 'SELECT 1';"
        "ALTER FUNCTION app.buena() OWNER TO abasto_puerta;"
        "ALTER FUNCTION app.con_ruta() OWNER TO abasto_puerta"
    )
    assert pares(funciones_definer_indebidas(conexion_desechable, funciones_puerta(RUTA_07) | {"app.buena", "app.con_ruta"})) == [
        ("definer_sin_search_path", "app.con_ruta")
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA5", "RNF-BD-002.CA2", "RF-SEG-004.CA1", "RF-SEG-004.CA2")
def test_vistas_indebidas_detecta_vista_sin_security_invoker_y_materializada(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE VIEW abasto.v_demo AS SELECT 1 AS uno;"
        "CREATE MATERIALIZED VIEW abasto.mv_demo AS SELECT 1 AS uno;"
        "CREATE VIEW abasto.v_buena WITH (security_invoker = true) AS SELECT 1 AS uno"
    )
    assert pares(vistas_indebidas(conexion_desechable)) == [
        ("vista_materializada", "abasto.mv_demo"),
        ("vista_sin_security_invoker", "abasto.v_demo"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA6", "RF-BD-003.CA6", "RF-SEG-008.CA3")
def test_privilegios_de_roles_supabase_detecta_uso_y_defecto(conexion_desechable) -> None:
    conexion_desechable.execute("GRANT USAGE ON SCHEMA abasto TO anon")
    conexion_desechable.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE abasto_owner IN SCHEMA app GRANT EXECUTE ON FUNCTIONS TO authenticated"
    )
    assert pares(privilegios_de_roles_supabase(conexion_desechable)) == sorted(
        [("privilegio_supabase", "anon:abasto:USAGE"), ("privilegio_supabase", "authenticated:app:defecto:EXECUTE")]
    )


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA6", "RF-BD-003.CA6")
def test_privilegios_de_roles_supabase_detecta_tablas_y_funciones_abiertas_a_public(conexion_desechable) -> None:
    conexion_desechable.execute("GRANT SELECT ON abasto.plan TO authenticated")
    conexion_desechable.execute("GRANT EXECUTE ON FUNCTION app.empresa_actual() TO PUBLIC")
    assert pares(privilegios_de_roles_supabase(conexion_desechable)) == sorted(
        [
            ("privilegio_supabase", "authenticated:abasto.plan:SELECT"),
            ("privilegio_supabase", "anon:app.empresa_actual():EXECUTE"),
            ("privilegio_supabase", "authenticated:app.empresa_actual():EXECUTE"),
        ]
    )


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-SEG-008.CA2")
def test_objetos_en_public_detecta_tabla(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE TABLE public.demo (id int)")
    assert pares(objetos_en_public(conexion_desechable)) == [("objeto_en_public", "public.demo")]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-SEG-008.CA2")
def test_objetos_en_public_ignora_extensiones(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE TABLE public.demo (id int)")
    conexion_desechable.execute("CREATE EXTENSION citext WITH SCHEMA public")
    assert pares(objetos_en_public(conexion_desechable)) == [("objeto_en_public", "public.demo")]


# ---------------------------------------------------------------- igualdad exacta con 07 §3.3.4 (D22)


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA5", "RF-BD-007.CA1", "RF-SEG-004.CA4")
def test_funciones_definer_son_exactamente_las_de_07_menos_pendientes(conexion_migrada) -> None:
    esperadas = funciones_puerta(RUTA_07) - FUNCIONES_PENDIENTES.keys()
    # + los dos disparadores de la baja (`b7d9f1a3c5e8`), las tres del borrado de una empresa (`a1c4e7b0d3f6`),
    # `app.cargas_interrumpidas` de la vigilancia (`d9f2b4c6a8e1`) y la de los correos rebotados (`d9f1b3c5e7a2`),
    # `app.podar_corridas_motor` de los cálculos anteriores (`e5a7c9d1f3b6`).
    assert len(esperadas) == 32
    assert funciones_definer_faltantes(conexion_migrada, esperadas) == []
    assert funciones_definer_indebidas(conexion_migrada, esperadas) == []


@pytest.mark.criterio("RF-PRU-001.CA5", "RF-BD-007.CA1")
def test_funciones_pendientes_son_de_07_y_de_un_bloque_posterior() -> None:
    assert FUNCIONES_PENDIENTES.keys() <= funciones_puerta(RUTA_07)
    assert (len(FUNCIONES_PENDIENTES), set(FUNCIONES_PENDIENTES.values())) == (9, {"B2", "B3"})


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA5", "RF-BD-007.CA1")
def test_funciones_definer_faltantes_detecta_una_que_falta(conexion_desechable) -> None:
    conexion_desechable.execute("DROP FUNCTION app.buscar_invitacion(text)")
    assert pares(funciones_definer_faltantes(conexion_desechable, {"app.buscar_invitacion", "app.sesion_vigente"})) == [
        ("definer_faltante", "app.buscar_invitacion")
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA5", "RF-BD-007.CA1")
def test_funciones_definer_indebidas_detecta_una_pendiente_que_ya_existe(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE FUNCTION app.purgar_idempotencia() RETURNS integer LANGUAGE sql "
        "SECURITY DEFINER SET search_path = '' AS 'SELECT 0'; ALTER FUNCTION app.purgar_idempotencia() OWNER TO abasto_puerta"
    )
    esperadas = funciones_puerta(RUTA_07) - FUNCIONES_PENDIENTES.keys()
    assert pares(funciones_definer_indebidas(conexion_desechable, esperadas)) == [
        ("definer_no_permitida", "app.purgar_idempotencia")
    ]


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-007.CA2", "RF-SEG-004.CA4", "RF-PRU-001.CA5")
def test_execute_de_las_funciones_de_puerta_es_el_de_07(conexion_migrada) -> None:
    assert execute_de_puerta_indebido(conexion_migrada, execute_de_funciones_puerta(RUTA_07)) == []


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-007.CA2", "RF-SEG-004.CA4")
def test_execute_de_puerta_indebido_detecta_grants_de_mas_y_de_menos(conexion_desechable) -> None:
    conexion_desechable.execute(
        "GRANT EXECUTE ON FUNCTION app.sesion_vigente(text) TO abasto_worker; "
        "GRANT EXECUTE ON FUNCTION app.espejo_usuario() TO PUBLIC; "
        "REVOKE EXECUTE ON FUNCTION app.buscar_invitacion(text) FROM abasto_api"
    )
    assert pares(execute_de_puerta_indebido(conexion_desechable, execute_de_funciones_puerta(RUTA_07))) == [
        ("execute_faltante", "app.buscar_invitacion:abasto_api"),
        ("execute_indebido", "app.espejo_usuario:PUBLIC"),
        ("execute_indebido", "app.sesion_vigente:abasto_worker"),
    ]


@pytest.mark.criterio("RF-BD-007.CA2")
def test_execute_de_funciones_puerta_lee_la_columna_de_07() -> None:
    execute = execute_de_funciones_puerta(RUTA_07)
    assert (execute["app.sesion_vigente"], execute["app.borrar_cuenta_usuario"], execute["app.registrar_ingreso"]) == (
        frozenset({"abasto_api"}),
        frozenset({"abasto_api", "abasto_worker"}),
        frozenset(),
    )
