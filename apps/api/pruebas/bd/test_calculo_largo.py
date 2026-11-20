"""Un cálculo largo no corta su transacción ni detiene el bucle (prueba de escala, docs/operacion/prueba-de-escala.md).

Con la flota de la prueba, el motor de una empresa grande tarda minutos: la conexión queda ociosa dentro de la transacción y
`idle_in_transaction_session_timeout` (60 s en `crear_motores`) la cortaba antes del guardado. Aquí se baja esa espera a 1 s y
el motor se reemplaza por uno que duerme 2,5 s.
"""

import asyncio
import time
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from abasto_api.bd.adaptador import _con_tiempos, url_sqlalchemy
from abasto_api.compras import servicio

ESPERA_MOTOR_SEGUNDOS = 2.5


def _motor_lento(entrada: Any) -> list[dict[str, Any]]:
    time.sleep(ESPERA_MOTOR_SEGUNDOS)  # CPU del motor: bloquea el hilo donde corre
    return [{"entrada": entrada}]


async def _latidos(contador: list[int]) -> None:
    while True:
        await asyncio.sleep(0.1)
        contador[0] += 1


def _motor_con_espera_corta(url: str) -> Any:
    return _con_tiempos(create_async_engine(url_sqlalchemy(url)), ["SET idle_in_transaction_session_timeout = '1s'"])


@pytest.mark.bd
async def test_el_motor_largo_no_corta_la_transaccion_ni_bloquea_el_bucle(base_desechable, monkeypatch) -> None:
    monkeypatch.setattr(servicio, "calcular_motor", _motor_lento)
    motor = _motor_con_espera_corta(base_desechable.trabajador)
    contador = [0]
    latido = asyncio.create_task(_latidos(contador))
    try:
        async with AsyncSession(motor) as sesion, sesion.begin():
            await sesion.execute(text("SELECT 1"))
            assert await servicio.calcular_sin_bloquear(sesion, "e") == [{"entrada": "e"}]
            # La transacción sigue viva después de 2,5 s sin enviar nada, con una espera de 1 s en la conexión.
            assert (await sesion.execute(text("SELECT 2"))).scalar_one() == 2
            espera = (await sesion.execute(text("SHOW idle_in_transaction_session_timeout"))).scalar_one()
            assert espera == servicio.ESPERA_DURANTE_EL_MOTOR
        async with AsyncSession(motor) as sesion, sesion.begin():
            # SET LOCAL: la transacción siguiente vuelve a la espera de la conexión.
            assert (await sesion.execute(text("SHOW idle_in_transaction_session_timeout"))).scalar_one() == "1s"
    finally:
        latido.cancel()
        await motor.dispose()
    assert contador[0] >= 15  # el bucle siguió latiendo mientras el motor dormía en su hilo


@pytest.mark.bd
async def test_sin_ampliar_la_espera_postgres_corta_la_transaccion(base_desechable) -> None:
    """El control de la prueba anterior: con la espera de la conexión, el mismo silencio corta la transacción."""
    motor = _motor_con_espera_corta(base_desechable.trabajador)
    try:
        with pytest.raises(DBAPIError):
            async with AsyncSession(motor) as sesion, sesion.begin():
                await sesion.execute(text("SELECT 1"))
                await asyncio.to_thread(time.sleep, ESPERA_MOTOR_SEGUNDOS)
                await sesion.execute(text("SELECT 2"))
    finally:
        await motor.dispose()


@pytest.mark.bd
async def test_toda_la_transaccion_del_calculo_amplia_la_espera(base_desechable, monkeypatch) -> None:
    """La espera se amplía antes de leer nada: en una empresa grande, armar la foto de entrada también pasa del minuto."""
    vistas: list[str] = []
    motor = _motor_con_espera_corta(base_desechable.trabajador)

    async def leer_entrada(sesion: Any, *_: Any) -> Any:
        vistas.append((await sesion.execute(text("SHOW idle_in_transaction_session_timeout"))).scalar_one())
        await asyncio.to_thread(time.sleep, ESPERA_MOTOR_SEGUNDOS)  # Python armando la foto sin hablar con la base
        raise LookupError("basta con llegar aquí")

    monkeypatch.setattr(servicio.motor_entrada, "leer_entrada", leer_entrada)
    monkeypatch.setattr(servicio, "_ITEMS", text("SELECT 1"))
    monkeypatch.setattr(servicio, "text", lambda sql: text("SELECT DATE '2026-01-01' AS desde, DATE '2026-01-02' AS hasta")
                        if sql.startswith("SELECT min(fecha)") else text(sql))  # fmt: skip
    try:
        async with AsyncSession(motor) as sesion, sesion.begin():
            with pytest.raises(LookupError):
                await servicio.correr_calculo(sesion, servicio.Parametros(0.95, 90, 14))
            assert (await sesion.execute(text("SELECT 3"))).scalar_one() == 3  # la conexión siguió viva
    finally:
        await motor.dispose()
    assert vistas == [servicio.ESPERA_DURANTE_EL_MOTOR]
