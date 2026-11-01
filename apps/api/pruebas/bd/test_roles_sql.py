"""Roles de base de datos de Abasto (06 RF-SEG-002). B0 adelanta RF-SEG-002.CA1; los demás CA se cierran en B1."""

import os
from pathlib import Path

import psycopg
import pytest

from infra.local.bd_local import ErrorBdLocal, ErrorRoles, aplicar_roles, ejecutar_psql, url_de_rol
from infra.local.scram import verificador_scram
from infra.rutas import RAIZ_REPO

# Los roles dependen del clúster del ambiente: las pruebas lo levantan si no responde.
pytestmark = pytest.mark.usefixtures("conexion_admin")

ROLES_ABASTO = {
    "abasto_owner",
    "abasto_migraciones",
    "abasto_puerta",
    "abasto_api",
    "abasto_worker",
    "abasto_auth",
    "abasto_respaldo",
}
ROLES_CON_SESION = {
    "abasto_migraciones": "BD_CLAVE_ABASTO_MIGRACIONES",
    "abasto_api": "BD_CLAVE_ABASTO_API",
    "abasto_worker": "BD_CLAVE_ABASTO_WORKER",
    "abasto_auth": "BD_CLAVE_ABASTO_AUTH",
    "abasto_respaldo": "BD_CLAVE_ABASTO_RESPALDO",
}
CONSULTA_ROLES = "SELECT rolname, rolpassword FROM pg_authid WHERE rolname LIKE 'abasto_%' ORDER BY 1"


def _verificadores_validos(salvo: str | None = None) -> dict[str, str]:
    return {
        f"BD_VERIFICADOR_{rol.upper()}": verificador_scram(f"clave-de-prueba-{rol}")
        for rol in ROLES_CON_SESION
        if rol.upper() != salvo
    }


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_crea_los_siete_roles(conexion_admin) -> None:
    assert ROLES_ABASTO <= {f[0] for f in conexion_admin.execute("SELECT rolname FROM pg_roles")}


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_es_idempotente() -> None:
    aplicar_roles(os.environ["BD_ADMIN_URL"], os.environ, simular_supabase=True)
    aplicar_roles(os.environ["BD_ADMIN_URL"], os.environ, simular_supabase=True)


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_falla_sin_clave_y_sin_cambiar_nada(conexion_admin) -> None:
    antes = conexion_admin.execute(CONSULTA_ROLES).fetchall()
    entorno = {k: v for k, v in os.environ.items() if k != "BD_CLAVE_ABASTO_API"}
    with pytest.raises(ErrorRoles, match="Falta la variable BD_CLAVE_ABASTO_API"):
        aplicar_roles(os.environ["BD_ADMIN_URL"], entorno, simular_supabase=False)
    assert conexion_admin.execute(CONSULTA_ROLES).fetchall() == antes


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_los_roles_con_sesion_guardan_un_verificador_scram_y_no_la_clave(conexion_admin) -> None:
    # Corre en CI también: no depende del registro del servidor, solo de lo que quedó guardado en pg_authid.
    guardado = dict(
        conexion_admin.execute(
            "SELECT rolname, rolpassword FROM pg_authid WHERE rolcanlogin AND rolname LIKE 'abasto\\_%'"
        ).fetchall()
    )
    assert set(guardado) == set(ROLES_CON_SESION)
    assert all(p.startswith("SCRAM-SHA-256$4096:") for p in guardado.values())


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_psql_no_recibe_ninguna_clave_en_su_entorno() -> None:
    # Corre en CI también. Se le pregunta al propio psql (`\getenv`) qué variables le llegaron al aplicar los roles con las claves
    # y las URL con clave presentes en el entorno del proceso: ninguna de ellas debe llegar.
    secretas = sorted(k for k in os.environ if k.startswith("BD_CLAVE_") or (k.startswith("BD_") and k.endswith("_URL")))
    assert "BD_CLAVE_POSTGRES" in secretas and "BD_ADMIN_URL" in secretas
    # PGUSER sí llega (psql necesita los datos de conexión): sin este control, un `\getenv` roto daría siempre FALSE.
    nombres = ["PGUSER", *secretas]
    argumentos = ["-tA"]
    for i, nombre in enumerate(nombres):
        argumentos += ["-c", f"\\getenv v{i} {nombre}", "-c", f"\\echo {nombre}=:{{?v{i}}}"]
    salida = ejecutar_psql(os.environ["BD_ADMIN_URL"], argumentos, os.environ)
    assert dict(linea.split("=", 1) for linea in salida.split()) == {"PGUSER": "TRUE"} | dict.fromkeys(secretas, "FALSE")


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_no_envia_claves_en_claro_al_registro_del_servidor(conexion_admin) -> None:
    # Solo local: lee el registro del PostgreSQL que arrancó `levantar`. Con el servicio de CI no hay registro y se salta.
    registro = RAIZ_REPO / ".local/pg/postgres.log"
    if not registro.is_file():
        pytest.skip(
            f"No existe {registro}: el servidor de esta sesión no lo arrancó `levantar` (por ejemplo, el servicio de CI)."
        )
    (datos,) = conexion_admin.execute("SHOW data_directory").fetchone()
    if Path(datos).resolve() != (RAIZ_REPO / ".local/pg/datos").resolve():
        pytest.skip(
            f"El servidor al que apunta BD_ADMIN_URL guarda sus datos en {datos}, no en el clúster local de este worktree."
        )
    inicio = registro.stat().st_size
    aplicar_roles(os.environ["BD_ADMIN_URL"], os.environ | {"PGOPTIONS": "-c log_statement=all"}, simular_supabase=True)
    nuevo = registro.read_bytes()[inicio:].decode(errors="replace")
    assert "ALTER ROLE" in nuevo
    assert not any(v in nuevo for k, v in os.environ.items() if k.startswith("BD_CLAVE_"))


@pytest.mark.bd
def test_roles_de_supabase_simulados(conexion_admin) -> None:
    filas = dict(
        conexion_admin.execute(
            "SELECT rolname, rolcanlogin FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role')"
        ).fetchall()
    )
    assert filas == {"anon": False, "authenticated": False, "service_role": False}


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_aplica_los_atributos_de_cada_rol(conexion_admin) -> None:
    # (inicia sesión, superusuario, salta RLS, crea bases, crea roles)
    filas = {
        f[0]: f[1:]
        for f in conexion_admin.execute(
            "SELECT rolname, rolcanlogin, rolsuper, rolbypassrls, rolcreatedb, rolcreaterole"
            " FROM pg_roles WHERE rolname LIKE 'abasto\\_%'"
        )
    }
    assert filas == {
        "abasto_owner": (False, False, False, False, False),
        "abasto_migraciones": (True, False, True, False, False),
        "abasto_puerta": (False, False, True, False, False),
        "abasto_api": (True, False, False, False, False),
        "abasto_worker": (True, False, False, False, False),
        "abasto_auth": (True, False, False, False, False),
        "abasto_respaldo": (True, False, True, False, False),
    }
    membresias = set(
        conexion_admin.execute(
            "SELECT miembro.rolname, grupo.rolname FROM pg_auth_members a"
            " JOIN pg_roles miembro ON miembro.oid = a.member JOIN pg_roles grupo ON grupo.oid = a.roleid"
            " WHERE miembro.rolname LIKE 'abasto\\_%'"
        ).fetchall()
    )
    assert membresias == {("abasto_migraciones", "abasto_owner"), ("abasto_migraciones", "abasto_puerta")}
    configuracion = conexion_admin.execute(
        "SELECT s.setconfig FROM pg_db_role_setting s JOIN pg_roles r ON r.oid = s.setrole WHERE r.rolname = 'abasto_respaldo'"
    ).fetchall()
    assert configuracion == [(["default_transaction_read_only=on"],)]
    assert conexion_admin.execute("SELECT has_database_privilege('abasto_owner', current_database(), 'CREATE')").fetchone() == (
        True,
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
@pytest.mark.parametrize(("rol", "variable"), sorted(ROLES_CON_SESION.items()))
def test_cada_rol_inicia_sesion_con_su_clave(rol: str, variable: str) -> None:
    url = url_de_rol(rol, os.environ[variable], os.environ["BD_HOST"], os.environ["BD_PUERTO"], os.environ["BD_NOMBRE"])
    with psycopg.connect(url, connect_timeout=5) as conexion:
        assert conexion.execute("SELECT current_user").fetchone() == (rol,)
        if rol == "abasto_respaldo":
            assert conexion.execute("SHOW default_transaction_read_only").fetchone() == ("on",)


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_aborta_y_nombra_el_verificador_que_falta(conexion_admin) -> None:
    antes = conexion_admin.execute(CONSULTA_ROLES).fetchall()
    entorno = _verificadores_validos(salvo="ABASTO_API")
    with pytest.raises(ErrorBdLocal, match="Falta la variable BD_VERIFICADOR_ABASTO_API"):
        ejecutar_psql(os.environ["BD_ADMIN_URL"], ["--single-transaction", "-f", str(RAIZ_REPO / "infra/sql/roles.sql")], entorno)
    assert conexion_admin.execute(CONSULTA_ROLES).fetchall() == antes


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_rechaza_un_verificador_que_es_una_clave_en_claro(conexion_admin) -> None:
    antes = conexion_admin.execute(CONSULTA_ROLES).fetchall()
    entorno = _verificadores_validos() | {"BD_VERIFICADOR_ABASTO_WORKER": "una-clave-en-claro"}
    with pytest.raises(ErrorBdLocal, match="abasto_worker") as error:
        ejecutar_psql(os.environ["BD_ADMIN_URL"], ["--single-transaction", "-f", str(RAIZ_REPO / "infra/sql/roles.sql")], entorno)
    assert "una-clave-en-claro" not in str(error.value)
    assert conexion_admin.execute(CONSULTA_ROLES).fetchall() == antes
