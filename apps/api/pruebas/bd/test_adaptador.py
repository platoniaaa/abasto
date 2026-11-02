"""Adaptador único de base: rol por pieza, bucle, revisión, tiempos, pools y claves de plataforma (Tarea 9)."""

import asyncio
import os
import sys

import psycopg
import psycopg.errors
import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import create_async_engine
from utiles_bd import RolTemporal, motor_de

from abasto_api.bd.adaptador import (
    ErrorBaseInalcanzable,
    ErrorConfiguracionBase,
    ErrorRolIndebido,
    _es_configuracion,
    base_responde,
    leer_claves_plataforma,
    revision_actual,
    url_sqlalchemy,
    verificar_rol,
)
from abasto_api.bd.revision import cabeza_esperada
from infra.local.bd_local import url_de_rol


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
async def test_verificar_rol_acepta_el_rol_esperado(motores_migrados) -> None:
    await verificar_rol(motores_migrados.api, "abasto_api")
    await verificar_rol(motores_migrados.trabajador, "abasto_worker")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
async def test_verificar_rol_rechaza_otro_rol(base_desechable) -> None:
    motor = create_async_engine(url_sqlalchemy(base_desechable.migraciones))
    try:
        with pytest.raises(ErrorRolIndebido, match="se esperaba abasto_api y la conexión es abasto_migraciones"):
            await verificar_rol(motor, "abasto_api")
    finally:
        await motor.dispose()


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
async def test_verificar_rol_rechaza_rol_dueno(base_desechable, rol_temporal_dueno) -> None:
    motor = motor_de(rol_temporal_dueno)
    try:
        with pytest.raises(ErrorRolIndebido, match="es dueño de abasto.demo"):
            await verificar_rol(motor, rol_temporal_dueno.nombre)
    finally:
        await motor.dispose()


async def _rechaza(rol: RolTemporal, esperado: str) -> None:
    motor = motor_de(rol)
    try:
        with pytest.raises(ErrorRolIndebido, match=esperado):
            await verificar_rol(motor, rol.nombre)
    finally:
        await motor.dispose()


# Las pruebas `async` no se parametrizan aquí: el marcador `anyio` se agrega al colectar y choca con `parametrize`.


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
async def test_verificar_rol_rechaza_rol_que_salta_la_rls(rol_con_sesion) -> None:
    await _rechaza(rol_con_sesion("LOGIN BYPASSRLS"), "salta la seguridad por filas")
    # un superusuario salta la RLS aunque su rolbypassrls sea falso
    await _rechaza(rol_con_sesion("LOGIN SUPERUSER NOBYPASSRLS"), "salta la seguridad por filas")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
async def test_verificar_rol_rechaza_miembro_de_rol_privilegiado(rol_con_sesion) -> None:
    for grupo in ("abasto_owner", "abasto_migraciones", "abasto_puerta", "abasto_respaldo"):
        await _rechaza(rol_con_sesion(miembro_de=(grupo,)), f"es miembro de {grupo}")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
async def test_verificar_rol_rechaza_miembro_indirecto_de_rol_que_salta_la_rls(rol_con_sesion) -> None:
    for opciones in ("NOLOGIN BYPASSRLS", "NOLOGIN SUPERUSER NOBYPASSRLS"):
        salta = rol_con_sesion(opciones)
        intermedio = rol_con_sesion("NOLOGIN", miembro_de=(salta.nombre,))
        # la membresía es transitiva: rol → intermedio → salta
        await _rechaza(rol_con_sesion(miembro_de=(intermedio.nombre,)), f"es miembro de {salta.nombre}")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
async def test_verificar_rol_acepta_rol_sin_privilegios(rol_con_sesion) -> None:
    rol = rol_con_sesion(miembro_de=(rol_con_sesion("NOLOGIN").nombre,))  # una membresía inocua no basta para rechazarlo
    motor = motor_de(rol)
    try:
        await verificar_rol(motor, rol.nombre)
    finally:
        await motor.dispose()


@pytest.mark.criterio("RF-BD-003.CA4")
async def test_base_inalcanzable_es_otro_error() -> None:
    motor = create_async_engine(
        "postgresql+psycopg://abasto_api:x@127.0.0.1:1/abasto",
        connect_args={"connect_timeout": 2},  # en Windows, select no avisa de un puerto cerrado: sin plazo tarda minutos
    )
    try:
        with pytest.raises(ErrorBaseInalcanzable):
            await verificar_rol(motor, "abasto_api")
        assert await base_responde(motor) is False
    finally:
        await motor.dispose()


def _url_api(base: str, usuario: str = "abasto_api", clave: str | None = None) -> str:
    return url_de_rol(
        usuario,
        os.environ["BD_CLAVE_ABASTO_API"] if clave is None else clave,
        os.environ["BD_HOST"],
        os.environ["BD_PUERTO"],
        base,
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
async def test_mala_configuracion_no_es_base_inalcanzable(base_desechable) -> None:
    urls = {
        "clave_erronea": _url_api(base_desechable.nombre, clave="clave-que-no-es"),
        "rol_inexistente": _url_api(base_desechable.nombre, usuario="rol_que_no_existe"),
        "base_inexistente": _url_api("base_que_no_existe"),
    }
    for caso, url in urls.items():
        motor = create_async_engine(url_sqlalchemy(url), connect_args={"connect_timeout": 5})
        try:
            with pytest.raises(ErrorConfiguracionBase) as dentro:
                await verificar_rol(motor, "abasto_api")
            assert not isinstance(dentro.value, ErrorBaseInalcanzable), caso
            mensaje = str(dentro.value)  # conserva el mensaje del servidor, sin la clave
            assert "does not exist" in mensaje or "authentication failed" in mensaje, caso
            assert "clave-que-no-es" not in mensaje, caso
            with pytest.raises(ErrorConfiguracionBase):
                await revision_actual(motor)
            with pytest.raises(ErrorConfiguracionBase):
                await leer_claves_plataforma(motor, ["api_pagina_max"])
            assert await base_responde(motor) is False, caso
        finally:
            await motor.dispose()


@pytest.mark.criterio("RF-BD-003.CA4")
@pytest.mark.parametrize(
    ("causa", "es_configuracion"),
    [
        (psycopg.errors.InvalidPassword("x"), True),  # 28P01
        (psycopg.errors.InvalidAuthorizationSpecification("x"), True),  # 28000
        (psycopg.errors.InvalidCatalogName("x"), True),  # 3D000
        (psycopg.errors.CannotConnectNow("the database system is starting up"), False),  # 57P03
        (psycopg.errors.AdminShutdown("x"), False),  # 57P01
        (psycopg.errors.ConnectionFailure("x"), False),  # 08006
        (psycopg.OperationalError("connection timeout expired"), False),  # sin sqlstate ni rechazo del servidor
        (psycopg.OperationalError('FATAL:  password authentication failed for user "x"'), True),  # sin sqlstate
        (psycopg.OperationalError('FATAL:  database "x" does not exist'), True),  # sin sqlstate
        (psycopg.OperationalError('FATAL:  role "x" does not exist'), True),  # sin sqlstate
    ],
)
def test_clasificacion_de_fallas_de_conexion(causa: Exception, es_configuracion: bool) -> None:
    assert _es_configuracion(OperationalError("SELECT 1", {}, causa)) is es_configuracion


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-006.CA1")
async def test_bucle_compatible_con_psycopg(base_desechable) -> None:
    assert sys.platform != "win32" or isinstance(asyncio.get_running_loop(), asyncio.SelectorEventLoop)
    async with await psycopg.AsyncConnection.connect(base_desechable.api) as c:
        assert (await (await c.execute("SELECT current_user")).fetchone()) == ("abasto_api",)


@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-027.CA5")
async def test_revision_actual_igual_a_la_cabeza(motores_migrados) -> None:
    assert await revision_actual(motores_migrados.api) == cabeza_esperada()


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-006.CA5", "RF-ARQ-002.CA3")
async def test_tiempos_y_pools(motores_migrados) -> None:
    consulta = "SELECT current_setting('statement_timeout'), current_setting('idle_in_transaction_session_timeout')"
    async with motores_migrados.api.connect() as c:
        assert (await c.exec_driver_sql(consulta)).one() == ("15s", "1min")
    async with motores_migrados.trabajador.connect() as c:
        assert (await c.exec_driver_sql(consulta)).one() == ("0", "1min")  # el trabajador no tiene tope de sentencia
    assert (motores_migrados.api.pool.size(), motores_migrados.trabajador.pool.size()) == (10, 5)
    # sin sobrecupo: el pool nunca pasa de pool_size
    assert (motores_migrados.api.pool._max_overflow, motores_migrados.trabajador.pool._max_overflow) == (0, 0)  # noqa: SLF001


@pytest.mark.bd
async def test_leer_claves_plataforma(motores_migrados) -> None:
    assert await leer_claves_plataforma(motores_migrados.api, ["api_pagina_max"]) == {"api_pagina_max": 500}
    assert await base_responde(motores_migrados.api) is True


@pytest.mark.bd
async def test_la_clave_vigente_es_la_mayor_no_futura(base_desechable) -> None:
    clave = "clave_de_prueba_de_vigencias"
    with psycopg.connect(base_desechable.admin, autocommit=True) as admin:
        for valor, desfase in [
            (1, "-3 days"),
            (2, "-1 day"),
            (3, "-2 days"),
            (4, "+1 day"),
        ]:  # la 4 es futura; la vigente es la 2
            admin.execute(
                "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
                "VALUES (%s, to_jsonb(%s::int), now() + %s::interval, 'prueba de vigencias')",
                (clave, valor, desfase),
            )
    motor = create_async_engine(url_sqlalchemy(base_desechable.api))
    try:
        assert await leer_claves_plataforma(motor, [clave, "no_existe"]) == {clave: 2}
    finally:
        await motor.dispose()
