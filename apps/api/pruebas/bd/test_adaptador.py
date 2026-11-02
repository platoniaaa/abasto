"""Adaptador único de base: rol por pieza, bucle, revisión, tiempos, pools y claves de plataforma (Tarea 9)."""

import asyncio
import sys

import psycopg
import pytest
from sqlalchemy.ext.asyncio import create_async_engine
from utiles_bd import motor_de

from abasto_api.bd.adaptador import (
    ErrorBaseInalcanzable,
    ErrorRolIndebido,
    base_responde,
    leer_claves_plataforma,
    revision_actual,
    url_sqlalchemy,
    verificar_rol,
)
from abasto_api.bd.revision import cabeza_esperada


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
@pytest.mark.criterio("RF-ARQ-006.CA5")
async def test_tiempos_y_pools(motores_migrados) -> None:
    async with motores_migrados.api.connect() as c:
        assert (
            await c.exec_driver_sql(
                "SELECT current_setting('statement_timeout'), current_setting('idle_in_transaction_session_timeout')"
            )
        ).one() == ("15s", "1min")
    assert (motores_migrados.api.pool.size(), motores_migrados.trabajador.pool.size()) == (10, 5)


@pytest.mark.bd
async def test_leer_claves_plataforma(motores_migrados) -> None:
    assert await leer_claves_plataforma(motores_migrados.api, ["api_pagina_max"]) == {"api_pagina_max": 500}
    assert await base_responde(motores_migrados.api) is True
