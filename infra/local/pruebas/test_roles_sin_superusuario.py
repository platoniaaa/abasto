"""`roles.sql` como lo corre Supabase alojado: con un rol sin SUPERUSER, con CREATEROLE y BYPASSRLS (06 RF-SEG-002.CA1, Tarea 25).

En el clúster local `postgres` es superusuario y casi todo se permite. Desde PostgreSQL 16, en cambio, solo un superusuario puede
nombrar SUPERUSER en un `ALTER ROLE` (aunque sea para dejarlo en falso), y nombrar NOCREATEDB exige tener CREATEDB: un guion
que pasa aquí puede fallar allá. Estas pruebas levantan un clúster temporal y corren `roles.sql` con `aplicar_roles` como un rol
`LOGIN CREATEROLE BYPASSRLS NOSUPERUSER` que es dueño de la base, como el de un proveedor administrado.

Como `test_levantar.py`, se saltan enteras si el equipo no tiene el binario de `[postgres.windows].destino` (Linux y CI).
"""

import secrets
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import psycopg
import pytest

from infra.local.bd_local import ErrorRoles, aplicar_roles, ejecutar_psql, leer_env, url_con_base, url_de_rol
from infra.local.levantar import detener, levantar
from infra.local.preparar_env import preparar_env

ROLES = (
    "abasto_owner",
    "abasto_migraciones",
    "abasto_puerta",
    "abasto_api",
    "abasto_worker",
    "abasto_auth",
    "abasto_respaldo",
)
GESTOR = "gestor"  # el administrador sin SUPERUSER
ATRIBUTOS = (
    "SELECT rolname, rolcanlogin, rolsuper, rolinherit, rolcreaterole, rolcreatedb, rolbypassrls, rolreplication, rolconfig"
    " FROM pg_roles WHERE rolname LIKE 'abasto\\_%' ORDER BY 1"
)
MEMBRESIAS = (
    "SELECT miembro.rolname, grupo.rolname FROM pg_auth_members a"
    " JOIN pg_roles miembro ON miembro.oid = a.member JOIN pg_roles grupo ON grupo.oid = a.roleid"
    " WHERE miembro.rolname LIKE 'abasto\\_%' ORDER BY 1, 2"
)
DUENO_PUEDE_CREAR = "SELECT has_database_privilege('abasto_owner', 'abasto', 'CREATE')"


@dataclass
class Servidor:
    """Un clúster temporal con su administrador sin SUPERUSER y dos bases: `abasto` (suya) y `ajena` (de `postgres`)."""

    entorno: dict[str, str]
    clave_gestor: str = field(default_factory=lambda: secrets.token_urlsafe(16))
    referencia: Any = None

    def url_postgres(self, base: str) -> str:
        return url_con_base(self.entorno["BD_ADMIN_URL"], base)

    def url_gestor(self, base: str) -> str:
        return url_de_rol(GESTOR, self.clave_gestor, "127.0.0.1", self.entorno["BD_PUERTO"], base)

    def sql(self, *sentencias: str) -> None:
        """Corre sentencias como `postgres` (superusuario) en la base `postgres`, cada una por separado."""
        ejecutar_psql(self.url_postgres("postgres"), [opcion for s in sentencias for opcion in ("-c", s)], self.entorno)

    def roles(self) -> list[str]:
        with psycopg.connect(self.url_postgres("postgres"), autocommit=True) as conexion:
            return [
                fila[0] for fila in conexion.execute("SELECT rolname FROM pg_roles WHERE rolname LIKE 'abasto\\_%' ORDER BY 1")
            ]

    def estado(self) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]], Any]:
        """Atributos, membresías y permiso de `abasto_owner` sobre `abasto`: lo que `roles.sql` deja hecho."""
        with psycopg.connect(self.url_postgres("postgres"), autocommit=True) as conexion:
            atributos = conexion.execute(ATRIBUTOS).fetchall()
            membresias = conexion.execute(MEMBRESIAS).fetchall()
            dueno = conexion.execute(DUENO_PUEDE_CREAR).fetchone()
        return atributos, membresias, dueno

    def reiniciar(self) -> None:
        """Sin roles de Abasto; el administrador sin SUPERUSER es dueño de `abasto` y la base `ajena` es de `postgres`."""
        self.sql("DROP DATABASE IF EXISTS abasto WITH (FORCE)", "DROP DATABASE IF EXISTS ajena WITH (FORCE)")
        self.sql(f"DROP ROLE IF EXISTS {', '.join(ROLES)}, {GESTOR}")
        self.sql(
            f"CREATE ROLE {GESTOR} LOGIN CREATEROLE BYPASSRLS NOSUPERUSER PASSWORD '{self.clave_gestor}'",
            f"CREATE DATABASE abasto OWNER {GESTOR}",
            "CREATE DATABASE ajena",
        )


@pytest.fixture(scope="module")
def servidor(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Servidor]:
    raiz: Path = tmp_path_factory.mktemp("sin_superusuario")
    preparar_env(raiz)
    try:
        levantar(raiz)  # `levantar` aplica los roles como superusuario: ese resultado es la referencia.
        actual = Servidor(entorno=leer_env(raiz / ".env"))
        actual.referencia = actual.estado()
        yield actual
    finally:
        detener(raiz)


@pytest.fixture
def cluster(servidor: Servidor) -> Servidor:
    servidor.reiniciar()
    assert servidor.roles() == []
    return servidor


@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_corre_dos_veces_como_un_rol_sin_superusuario(cluster: Servidor) -> None:
    url = cluster.url_gestor("abasto")
    aplicar_roles(url, cluster.entorno, simular_supabase=False)
    primera = cluster.estado()
    aplicar_roles(url, cluster.entorno, simular_supabase=False)  # la segunda corrida prueba la idempotencia
    assert cluster.estado() == primera
    # Los mismos siete roles, atributos, membresías y permiso que deja el superusuario del clúster local; ninguno es superusuario.
    assert primera == cluster.referencia
    assert [fila[0] for fila in primera[0]] == sorted(ROLES) and not any(fila[2] for fila in primera[0])
    # La clave llegó: el verificador que calculó el cliente es el que el servidor acepta.
    api = url_de_rol("abasto_api", cluster.entorno["BD_CLAVE_ABASTO_API"], "127.0.0.1", cluster.entorno["BD_PUERTO"], "abasto")
    with psycopg.connect(api, connect_timeout=5) as conexion:
        assert conexion.execute("SELECT current_user").fetchone() == ("abasto_api",)


@pytest.mark.criterio("RF-SEG-002.CA1")
@pytest.mark.parametrize("quien", ["postgres", GESTOR])
def test_roles_sql_aborta_si_un_rol_de_abasto_es_superusuario(cluster: Servidor, quien: str) -> None:
    cluster.sql("CREATE ROLE abasto_api LOGIN SUPERUSER", "CREATE ROLE abasto_auth LOGIN SUPERUSER")
    url = cluster.url_postgres("abasto") if quien == "postgres" else cluster.url_gestor("abasto")
    with pytest.raises(ErrorRoles, match=r"Son superusuarios y no deben serlo: abasto_api, abasto_auth\."):
        aplicar_roles(url, cluster.entorno, simular_supabase=False)
    assert cluster.roles() == ["abasto_api", "abasto_auth"]  # no creó ni cambió nada: la transacción se deshizo


@pytest.mark.criterio("RF-SEG-002.CA1")
def test_roles_sql_aborta_si_abasto_owner_no_puede_crear_en_la_base(cluster: Servidor) -> None:
    # `ajena` es de `postgres`: el administrador sin SUPERUSER no puede darle CREATE a abasto_owner. GRANT solo avisa.
    with pytest.raises(ErrorRoles, match="abasto_owner no tiene CREATE sobre la base ajena porque gestor no es su dueño"):
        aplicar_roles(cluster.url_gestor("ajena"), cluster.entorno, simular_supabase=False)
    assert cluster.roles() == []
