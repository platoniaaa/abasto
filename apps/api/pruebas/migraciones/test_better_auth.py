"""El DDL de Better Auth en el esquema `better_auth`, la tabla propia `bloqueo_ingreso` (D15, D29) y la 2FA de B10."""

import os
import re
from pathlib import Path

import psycopg
import pytest
from utiles_bd import revision_de, ultima_revision_de_better_auth, version_en_package_lock

from abasto_api.ubicaciones import RUTA_DATOS_MIGRACIONES, RUTA_MIGRACIONES
from infra.local.bd_local import aplicar_migraciones, bajar_migraciones
from infra.local.ddl_better_auth import generar_ddl
from infra.rutas import RAIZ_REPO

TABLAS = {
    "account", "bloqueo_ingreso", "invitation", "jwks", "member",
    "organization", "rateLimit", "session", "twoFactor", "user", "verification",
}  # fmt: skip
SUFIJO_ESQUEMA_VIGENTE = "_esquema_mfa.sql"
"""El DDL vigente de `esquema.ts` es `better_auth_<versión del lock>_esquema_mfa.sql`: `c8d41f6a0e92`, la 2FA de `b3d5f7a9c1e4` y
`segundo_factor_verificado_en` de `d5f7b9c1e3a4`. La versión sale del lock: si se actualiza better-auth sin fijar el DDL nuevo, la
prueba falla en vez de comparar contra el archivo viejo."""
INDICE_REDUNDANTE = 'create unique index "organization_slug_uidx" on "organization" ("slug");\n\n'
"""Lo emitía `@better-auth/cli` 1.4.22 y lo instaló `c8d41f6a0e92`; `getMigrations` de 1.7.10 no lo emite (`slug` ya es
`unique`)."""
TS = "timestamp with time zone"
REVISION_ANTERIOR = "9c4e2a7f1b53"

# Columnas que Abasto usa, con el tipo del DDL real. Si la CLI de la versión fijada difiere, se corrige aquí y en la revisión
# que lo aplica, como manda 07 RF-BD-026.CA8 (los nombres de 07 son los de la documentación de Better Auth).
COLUMNAS_QUE_USA_ABASTO = {
    "user": {
        "id": "text", "name": "text", "email": "text", "emailVerified": "boolean", "role": "text", "banned": "boolean",
        "banReason": "text", "banExpires": TS, "terminos_version": "text", "terminos_aceptados_en": TS,
        "twoFactorEnabled": "boolean",
    },
    "session": {
        "id": "text", "token": "text", "userId": "text", "expiresAt": TS, "activeOrganizationId": "text",
        "impersonatedBy": "text", "reautenticado_en": TS, "segundo_factor_verificado_en": TS,
    },
    "account": {"id": "text", "accountId": "text", "providerId": "text", "userId": "text", "password": "text"},
    "verification": {"id": "text", "identifier": "text", "value": "text", "expiresAt": TS},
    "organization": {"id": "text", "name": "text", "slug": "text"},
    "member": {"id": "text", "organizationId": "text", "userId": "text", "role": "text"},
    "jwks": {"id": "text", "publicKey": "text", "privateKey": "text", "createdAt": TS},
    "rateLimit": {"key": "text", "count": "integer", "lastRequest": "bigint"},
    "twoFactor": {
        "id": "text", "secret": "text", "backupCodes": "text", "userId": "text", "verified": "boolean",
        "failedVerificationCount": "integer", "lockedUntil": TS,
    },
}  # fmt: skip


def _columnas(con: psycopg.Connection, tabla: str) -> dict[str, tuple[str, str]]:
    filas = con.execute(
        "SELECT column_name, data_type, is_nullable FROM information_schema.columns "
        "WHERE table_schema = 'better_auth' AND table_name = %s",
        (tabla,),
    ).fetchall()
    return {str(nombre): (str(tipo), str(nulo)) for nombre, tipo, nulo in filas}


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-009.CA2", "RF-BD-026.CA1")
def test_tablas_de_better_auth_en_su_esquema(conexion_migrada) -> None:
    filas = conexion_migrada.execute(
        "SELECT c.relname, pg_get_userbyid(c.relowner) FROM pg_class c WHERE c.relnamespace = 'better_auth'::regnamespace "
        "AND c.relkind IN ('r', 'p')"
    ).fetchall()
    assert {str(f[0]) for f in filas} == TABLAS  # con la 2FA (B10), jwks, rateLimit y bloqueo_ingreso
    assert {str(f[1]) for f in filas} == {"abasto_owner"}
    assert conexion_migrada.execute(
        "SELECT count(*) FROM pg_class WHERE relnamespace = 'better_auth'::regnamespace AND relkind = 'S'"
    ).fetchone() == (0,)
    assert conexion_migrada.execute(
        "SELECT count(*) FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relname = ANY(%s)", (sorted(TABLAS),)
    ).fetchone() == (0,)


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-026.CA8", "RF-SEG-009.CA2")
def test_columnas_de_better_auth_que_citan_los_requisitos(conexion_migrada) -> None:
    for tabla, esperadas in COLUMNAS_QUE_USA_ABASTO.items():
        reales = _columnas(conexion_migrada, tabla)
        assert {c: reales.get(c, ("falta", ""))[0] for c in esperadas} == esperadas, tabla


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-026.CA1")
def test_campos_adicionales_de_d15_y_d29_son_opcionales(conexion_migrada) -> None:
    usuario = _columnas(conexion_migrada, "user")
    sesion = _columnas(conexion_migrada, "session")
    assert usuario["terminos_version"] == ("text", "YES")
    assert usuario["terminos_aceptados_en"] == (TS, "YES")
    assert sesion["reautenticado_en"] == (TS, "YES")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA1")
def test_bloqueo_ingreso_forma_y_restricciones(conexion_desechable) -> None:
    con = conexion_desechable
    assert {c: v[0] for c, v in _columnas(con, "bloqueo_ingreso").items()} == {
        "auth_user_id": "text",
        "intentos": "integer",
        "bloqueado_hasta": TS,
    }
    assert _columnas(con, "bloqueo_ingreso")["auth_user_id"][0] == _columnas(con, "user")["id"][0]
    con.execute(
        'INSERT INTO better_auth."user" (id, name, email, "emailVerified", "createdAt", "updatedAt") '
        "VALUES ('u1', 'Persona Prueba', 'persona@abasto.test', true, now(), now())"
    )
    con.execute("INSERT INTO better_auth.bloqueo_ingreso (auth_user_id) VALUES ('u1')")
    assert con.execute("SELECT intentos, bloqueado_hasta FROM better_auth.bloqueo_ingreso").fetchone() == (0, None)
    with pytest.raises(psycopg.errors.UniqueViolation):
        con.execute("INSERT INTO better_auth.bloqueo_ingreso (auth_user_id) VALUES ('u1')")
    with pytest.raises(psycopg.errors.CheckViolation):
        con.execute("UPDATE better_auth.bloqueo_ingreso SET intentos = -1 WHERE auth_user_id = 'u1'")
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        con.execute("INSERT INTO better_auth.bloqueo_ingreso (auth_user_id) VALUES ('no-existe')")
    con.execute("DELETE FROM better_auth.\"user\" WHERE id = 'u1'")  # ON DELETE CASCADE
    assert con.execute("SELECT count(*) FROM better_auth.bloqueo_ingreso").fetchone() == (0,)


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-009.CA2")
def test_abasto_auth_opera_las_tablas_y_los_demas_roles_no(conexion_migrada) -> None:
    def tiene(rol: str, tabla: str, privilegio: str) -> bool:
        fila = conexion_migrada.execute(
            "SELECT has_table_privilege(%s, %s, %s)", (rol, f'better_auth."{tabla}"', privilegio)
        ).fetchone()
        return bool(fila and fila[0])

    for tabla in TABLAS:
        assert all(tiene("abasto_auth", tabla, p) for p in ("SELECT", "INSERT", "UPDATE", "DELETE")), tabla
        assert not tiene("abasto_auth", tabla, "TRUNCATE"), tabla
        assert tiene("abasto_respaldo", tabla, "SELECT") and not tiene("abasto_respaldo", tabla, "INSERT"), tabla
        for rol in ("abasto_api", "abasto_worker"):
            assert not tiene(rol, tabla, "SELECT"), (rol, tabla)


@pytest.mark.criterio("RF-BD-027.CA8")
def test_esquema_better_auth_de_la_version_fijada() -> None:
    version = version_en_package_lock(RAIZ_REPO / "package-lock.json", "better-auth")
    archivo = f"better_auth_{version}_esquema.sql"
    assert (RUTA_DATOS_MIGRACIONES / archivo).is_file()
    assert archivo in ultima_revision_de_better_auth(RUTA_MIGRACIONES).read_text(encoding="utf-8")
    web = (RAIZ_REPO / "apps/web/package.json").read_text(encoding="utf-8")
    for paquete in ("better-auth", "pg", "@types/pg"):
        assert re.search(rf'"{re.escape(paquete)}": "\d+\.\d+\.\d+"', web), paquete  # versión exacta, sin ^ ni ~
    # El DDL sale de `getMigrations` de la `better-auth` de la web: la CLI traía su propia copia 1.4.22, con avisos críticos.
    assert "@better-auth/cli" not in web
    assert '"node_modules/@better-auth/cli"' not in (RAIZ_REPO / "package-lock.json").read_text(encoding="utf-8")


@pytest.mark.criterio("RF-BD-027.CA8")
def test_la_unica_diferencia_conocida_con_get_migrations_es_un_indice_redundante() -> None:
    """La CLI emitía `organization_slug_uidx` y `getMigrations` no; `slug` ya es `unique`, así que no cambia nada."""
    version = version_en_package_lock(RAIZ_REPO / "package-lock.json", "better-auth")
    fijado = (RUTA_DATOS_MIGRACIONES / f"better_auth_{version}_esquema.sql").read_text(encoding="utf-8")
    assert fijado.count('create unique index "organization_slug_uidx" on "organization" ("slug")') == 1
    assert '"slug" text not null unique' in fijado
    revision = ultima_revision_de_better_auth(RUTA_MIGRACIONES).read_text(encoding="utf-8")
    versiones = (RAIZ_REPO / "docs/operacion/versiones.md").read_text(encoding="utf-8")
    assert "organization_slug_uidx" in revision
    assert "organization_slug_uidx" in versiones


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA8", "RF-BD-026.CA1")
def test_el_ddl_fijado_es_el_que_genera_get_migrations(conexion_admin) -> None:
    version = version_en_package_lock(RAIZ_REPO / "package-lock.json", "better-auth")
    fijado = (RUTA_DATOS_MIGRACIONES / f"better_auth_{version}{SUFIJO_ESQUEMA_VIGENTE}").read_text(encoding="utf-8")
    assert fijado.count(INDICE_REDUNDANTE) == 1
    assert generar_ddl(os.environ["BD_ADMIN_URL"]) == fijado.replace(INDICE_REDUNDANTE, "")
    assert len(re.findall(r"create table", fijado, flags=re.IGNORECASE)) == 10  # TABLAS menos bloqueo_ingreso
    # La revisión base no cambia: la 2FA llega como diferencia en b3d5f7a9c1e4.
    base = (RUTA_DATOS_MIGRACIONES / f"better_auth_{version}_esquema.sql").read_text(encoding="utf-8")
    assert "twoFactor" not in base and '"twoFactorEnabled" boolean' in fijado


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA1")
def test_ida_y_vuelta_de_la_revision_de_better_auth(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones)
    bajar_migraciones(base_vacia.migraciones, REVISION_ANTERIOR)
    assert revision_de(base_vacia.migraciones) == REVISION_ANTERIOR
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute("SELECT count(*) FROM pg_class WHERE relnamespace = 'better_auth'::regnamespace").fetchone() == (0,)
        assert con.execute("SELECT has_schema_privilege('abasto_auth', 'better_auth', 'USAGE')").fetchone() == (True,)
        assert con.execute("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = 'better_auth'").fetchone() == (
            "abasto_owner",
        )
    aplicar_migraciones(base_vacia.migraciones)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(
            "SELECT count(*) FROM pg_class WHERE relnamespace = 'better_auth'::regnamespace AND relkind IN ('r', 'p')"
        ).fetchone() == (len(TABLAS),)


_PROPIA_DE_BETTER_AUTH = re.compile(r"(better-auth|@better-auth/cli|\bauth)\s+migrate|runMigrations|getMigrations")
_EJECUTA_LA_MIGRACION = re.compile(r"(better-auth|@better-auth/cli|\bauth)\s+migrate|runMigrations")
_NO_ES_CODIGO_DE_PRODUCCION = ("test_better_auth.py", ".test.ts", "node_modules", "package-lock.json")
GUION_DEL_DDL = RAIZ_REPO / "apps/web/scripts/ddl-better-auth.mjs"
"""El único archivo que llama a `getMigrations`, y solo para compilar el DDL contra una base vacía y desechable."""


@pytest.mark.criterio("RF-BD-026.CA1")
def test_la_migracion_propia_de_better_auth_no_corre() -> None:
    texto_del_guion = GUION_DEL_DDL.read_text(encoding="utf-8")
    assert "compileMigrations" in texto_del_guion
    assert not _EJECUTA_LA_MIGRACION.search(texto_del_guion)
    raices = [
        RAIZ_REPO / "apps/web/src", RAIZ_REPO / "apps/web/scripts", RAIZ_REPO / "apps/api/src", RAIZ_REPO / "infra",
        RAIZ_REPO / ".github",
    ]  # fmt: skip
    fuentes = [RAIZ_REPO / "apps/web/package.json", RAIZ_REPO / "package.json"]
    for raiz in raices:
        fuentes.extend(
            p for p in raiz.rglob("*") if p.is_file() and p.suffix in {".py", ".ts", ".tsx", ".mjs", ".yml", ".yaml", ".sh"}
        )
    hallazgos = [
        str(p.relative_to(RAIZ_REPO))
        for p in fuentes
        if not any(marca in str(p) for marca in _NO_ES_CODIGO_DE_PRODUCCION)
        and p != GUION_DEL_DDL
        and _PROPIA_DE_BETTER_AUTH.search(p.read_text(encoding="utf-8"))
    ]
    assert hallazgos == []


# Las pruebas usan el DDL migrado, nunca una copia propia (07 RF-BD-026.CA8). Una prueba que crea un objeto roto a propósito
# figura aquí con su motivo.
CREAN_TABLAS_A_PROPOSITO = {"apps/api/pruebas/aislamiento/test_roles_y_privilegios.py": "crea better_auth.demo con otro dueño"}


@pytest.mark.criterio("RF-BD-026.CA8")
def test_ninguna_prueba_define_tablas_de_better_auth() -> None:
    patron = re.compile(r"CREATE\s+TABLE\s+(IF\s+NOT\s+EXISTS\s+)?\"?better_auth\"?\.", re.IGNORECASE)
    propios = {"apps/api/pruebas/migraciones/test_better_auth.py"}
    pruebas: list[Path] = [*(RAIZ_REPO / "apps/api/pruebas").rglob("*.py"), *(RAIZ_REPO / "infra").rglob("test_*.py")]
    hallazgos = []
    for ruta in pruebas:
        relativa = ruta.relative_to(RAIZ_REPO).as_posix()
        if relativa in propios or relativa in CREAN_TABLAS_A_PROPOSITO:
            continue
        if patron.search(ruta.read_text(encoding="utf-8")):
            hallazgos.append(relativa)
    assert hallazgos == []
    assert all(motivo for motivo in CREAN_TABLAS_A_PROPOSITO.values())
