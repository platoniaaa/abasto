"""Bases efímeras de las pruebas: `base_vacia`, `crear_base` (con plantilla) y `borrar_base` sobre el clúster del ambiente."""

import os
import uuid

import psycopg
import pytest

from infra.local.bd_local import borrar_base, crear_base, url_con_base

CONSULTA_EXISTE = "SELECT count(*) FROM pg_database WHERE datname = %s"
CONSULTA_PERMISO = "SELECT has_database_privilege('abasto_owner', %s, 'CREATE')"


def _nombre_nuevo() -> str:
    return f"abasto_prueba_{uuid.uuid4().hex[:8]}"


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_base_vacia_entrega_una_base_nueva_donde_el_dueno_crea_esquemas(base_vacia, conexion_admin) -> None:
    assert len(base_vacia.nombre) == len("abasto_prueba_") + 8 and base_vacia.nombre.startswith("abasto_prueba_")
    assert conexion_admin.execute(CONSULTA_EXISTE, [base_vacia.nombre]).fetchone() == (1,)
    # abasto_migraciones cambia el esquema con SET ROLE abasto_owner (06 RF-SEG-002): necesita CREATE sobre la base.
    with psycopg.connect(base_vacia.migraciones, autocommit=True) as conexion:
        conexion.execute("SET ROLE abasto_owner")
        conexion.execute("CREATE SCHEMA prueba")
        assert conexion.execute("SELECT nspowner::regrole::text FROM pg_namespace WHERE nspname = 'prueba'").fetchone() == (
            "abasto_owner",
        )
    for usuario, url in (
        ("abasto_api", base_vacia.api),
        ("abasto_worker", base_vacia.trabajador),
        ("abasto_auth", base_vacia.auth),
    ):
        with psycopg.connect(url) as conexion:
            assert conexion.execute("SELECT current_user").fetchone() == (usuario,)


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_crear_base_desde_plantilla_vuelve_a_dar_el_permiso_al_dueno(conexion_admin) -> None:
    plantilla, copia = _nombre_nuevo(), _nombre_nuevo()
    url_admin = os.environ["BD_ADMIN_URL"]
    try:
        crear_base(url_admin, plantilla)
        conexion_admin.execute(f'REVOKE CREATE ON DATABASE "{plantilla}" FROM abasto_owner')
        crear_base(url_admin, copia, plantilla=plantilla)
        assert conexion_admin.execute(CONSULTA_PERMISO, [plantilla]).fetchone() == (False,)
        assert conexion_admin.execute(CONSULTA_PERMISO, [copia]).fetchone() == (True,)
    finally:
        borrar_base(url_admin, copia)
        borrar_base(url_admin, plantilla)


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_borrar_base_la_quita_aunque_tenga_conexiones_y_no_falla_si_no_existe(conexion_admin) -> None:
    nombre = _nombre_nuevo()
    url_admin = os.environ["BD_ADMIN_URL"]
    crear_base(url_admin, nombre)
    abierta = psycopg.connect(url_con_base(url_admin, nombre), autocommit=True)
    try:
        borrar_base(url_admin, nombre)
        with pytest.raises(psycopg.OperationalError):
            abierta.execute("SELECT 1")
    finally:
        abierta.close()
    assert conexion_admin.execute(CONSULTA_EXISTE, [nombre]).fetchone() == (0,)
    borrar_base(url_admin, nombre)


def _definiciones(request: pytest.FixtureRequest, nombre: str) -> list[pytest.FixtureDef[object]]:
    return list(request._fixturemanager.getfixturedefs(nombre, request.node) or [])  # noqa: SLF001


@pytest.mark.parametrize("fixture", ["base_migrada", "base_de_lectura"])
def test_las_bases_de_sesion_declaran_la_conexion_admin(request: pytest.FixtureRequest, fixture: str) -> None:
    """Declararla (no pedirla con `getfixturevalue`) obliga a pytest a desmontar la base antes que la conexión y el clúster."""
    (definicion,) = _definiciones(request, fixture)
    assert "conexion_admin" in definicion.argnames


def test_conexion_admin_tiene_una_sola_definicion_comun(request: pytest.FixtureRequest) -> None:
    (definicion,) = _definiciones(request, "conexion_admin")
    assert definicion.func.__module__ == "infra.pruebas_comunes"
