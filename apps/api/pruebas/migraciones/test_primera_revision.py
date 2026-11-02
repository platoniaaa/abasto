"""Primera revisión de Alembic: esquemas, dominios, funciones de contexto e historia de migraciones (07 RF-BD-001, 003, 027)."""

import re

import psycopg
import pytest
import sqlalchemy.exc
from migraciones.utiles import preparar_conexion
from sqlalchemy import create_engine
from utiles_bd import USUARIO, aplicar_migraciones_desde, revision_de

from abasto_api.semilla import valores_configuracion_semilla
from abasto_api.ubicaciones import RUTA_MIGRACIONES
from infra.local.bd_local import aplicar_migraciones, bajar_migraciones, url_sqlalchemy

ESQUEMAS = {"abasto", "app", "better_auth", "procrastinate"}


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA1", "RF-BD-003.CA2")
def test_existen_los_cuatro_esquemas_de_abasto_owner(conexion_migrada) -> None:
    filas = dict(conexion_migrada.execute("SELECT nspname, pg_get_userbyid(nspowner) FROM pg_namespace").fetchall())
    assert {e: filas[e] for e in ESQUEMAS} == dict.fromkeys(ESQUEMAS, "abasto_owner")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA1")
def test_alembic_version_vive_en_abasto(conexion_migrada) -> None:
    assert conexion_migrada.execute(
        "SELECT to_regclass('abasto.alembic_version'), to_regclass('public.alembic_version')"
    ).fetchone() == (
        "abasto.alembic_version",
        None,
    )


@pytest.mark.criterio("RF-BD-027.CA1")
def test_nombres_de_archivo_de_revisiones() -> None:
    for archivo in (RUTA_MIGRACIONES / "versions").glob("*.py"):
        assert re.fullmatch(r"\d{8}_\d{4}_[0-9a-z]+_[a-z0-9_]+\.py", archivo.name), archivo.name


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA4")
@pytest.mark.parametrize(
    "expresion",
    [
        "1.5::abasto.fraccion",
        "(-1)::abasto.dias_habiles",
        "'12.345.678-5'::abasto.rut",
        "'Ana@abasto.test'::abasto.correo",
        "ARRAY[8]::smallint[]::abasto.dias_semana",
    ],
)
def test_dominio_fuera_de_rango_da_23514(conexion_migrada, expresion: str) -> None:
    with pytest.raises(psycopg.errors.CheckViolation) as error:
        conexion_migrada.execute(f"SELECT {expresion}")
    assert error.value.sqlstate == "23514"


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA4")
def test_dominios_aceptan_valores_validos(conexion_migrada) -> None:
    assert (
        conexion_migrada.execute(
            "SELECT '12345678-5'::abasto.rut, 'ana@abasto.test'::abasto.correo, 0.25::abasto.fraccion, "
            "ARRAY[1,7]::smallint[]::abasto.dias_semana"
        ).fetchone()
        is not None
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA2")
def test_gen_random_uuid_sin_extensiones(conexion_migrada) -> None:
    assert conexion_migrada.execute("SELECT gen_random_uuid()").fetchone()[0] is not None


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-001.CA5")
def test_marcar_actualizacion_fija_auditoria_y_revision(base_desechable, conexion_desechable) -> None:
    """El caso real de B1: la tabla y el disparador son de `abasto_owner` y quien actualiza es `abasto_api`.

    `abasto_api` no tiene EXECUTE sobre `app.marcar_actualizacion()` (PostgreSQL lo pide al crear el disparador, que crea el
    dueño, y no al dispararlo) y la función lee `app.usuario_actual()` con los permisos de quien actualiza. `conexion_desechable`,
    que es superusuario, solo prepara la tabla. La fila nace con `actualizado_en` en el año 2000: si el disparador no lo moviera
    a `now()`, seguiría ahí.
    """
    conexion_desechable.execute("SET ROLE abasto_owner")
    try:
        conexion_desechable.execute(
            "CREATE TABLE abasto.demo (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), x int, "
            "creado_en timestamptz NOT NULL DEFAULT now(), "
            "actualizado_en timestamptz NOT NULL DEFAULT now(), actualizado_por uuid, revision integer NOT NULL DEFAULT 1); "
            "CREATE TRIGGER demo_marcar BEFORE UPDATE ON abasto.demo FOR EACH ROW EXECUTE FUNCTION app.marcar_actualizacion(); "
            "INSERT INTO abasto.demo (x, actualizado_en) VALUES (1, '2000-01-01T00:00:00Z'); "
            "GRANT SELECT, UPDATE ON abasto.demo TO abasto_api"
        )
    finally:
        conexion_desechable.execute("RESET ROLE")
    with psycopg.connect(base_desechable.api, autocommit=True) as conexion_api:
        assert conexion_api.execute(
            "SELECT current_user, has_function_privilege('app.marcar_actualizacion()', 'EXECUTE')"
        ).fetchone() == ("abasto_api", False)
        with conexion_api.transaction():
            conexion_api.execute("SELECT set_config('app.usuario_id', %s, true)", (str(USUARIO),))
            conexion_api.execute("UPDATE abasto.demo SET x = 2")
            fila = conexion_api.execute("SELECT x, revision, actualizado_por, actualizado_en = now() FROM abasto.demo").fetchone()
    assert fila == (2, 2, USUARIO, True)


@pytest.mark.bd
def test_funciones_de_contexto_sin_contexto(conexion_migrada) -> None:
    assert conexion_migrada.execute(
        "SELECT app.empresa_actual(), app.usuario_actual(), app.rol_actual(), app.es_plataforma(), app.acceso_soporte_actual()"
    ).fetchone() == (None, None, "ninguno", False, None)


@pytest.mark.bd
def test_marcar_actualizacion_sin_execute_publico(conexion_migrada) -> None:
    assert conexion_migrada.execute(
        "SELECT has_function_privilege('anon', 'app.marcar_actualizacion()', 'EXECUTE')"
    ).fetchone() == (False,)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-028.CA1")
def test_ida_y_vuelta_completa(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones)
    bajar_migraciones(base_vacia.migraciones, "base")
    aplicar_migraciones(base_vacia.migraciones)


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-028.CA4")
def test_conexion_de_migraciones_fija_lock_timeout(base_vacia) -> None:
    segundos = valores_configuracion_semilla()["migracion_lock_timeout_segundos"]
    assert isinstance(segundos, int)
    with create_engine(url_sqlalchemy(base_vacia.migraciones)).connect() as conexion:
        preparar_conexion(conexion, segundos)
        # `pg_settings` da el plazo en milisegundos; `current_setting` lo reescribe en la unidad más grande ('60s' se lee '1min').
        assert conexion.exec_driver_sql(
            "SELECT current_user, setting::int FROM pg_settings WHERE name = 'lock_timeout'"
        ).one() == (
            "abasto_owner",
            segundos * 1000,
        )


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-012.CA6", "RF-BD-028.CA5")
def test_migracion_que_falla_deja_la_revision_anterior(base_vacia, migraciones_con_revision_que_falla) -> None:
    ubicacion, cabeza_original = migraciones_con_revision_que_falla
    with pytest.raises(sqlalchemy.exc.DataError):
        aplicar_migraciones_desde(ubicacion, base_vacia.migraciones)
    assert revision_de(base_vacia.migraciones) == cabeza_original
