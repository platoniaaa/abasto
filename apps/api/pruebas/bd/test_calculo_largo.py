"""Un cálculo largo no corta su transacción ni detiene el bucle (prueba de escala, docs/operacion/prueba-de-escala.md).

Con la flota de la prueba, el motor de una empresa grande tarda minutos: la conexión queda ociosa dentro de la transacción y
`idle_in_transaction_session_timeout` (60 s en `crear_motores`) la cortaba antes del guardado. Aquí se baja esa espera a 1 s y
el motor se reemplaza por uno que duerme 2,5 s.
"""

import asyncio
import threading
import time
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from abasto_api.bd.adaptador import _con_tiempos, url_sqlalchemy
from abasto_api.compras import motor_entrada, servicio, traslados
from abasto_motor.reposicion import Parametros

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
            await servicio.ampliar_espera_del_calculo(sesion, servicio.ESPERA_DURANTE_EL_MOTOR)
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


def _preparar_calculo_que_lee(monkeypatch: pytest.MonkeyPatch, vistas: list[str]) -> None:
    async def leer_entrada(sesion: Any, *_: Any) -> Any:
        vistas.append((await sesion.execute(text("SHOW idle_in_transaction_session_timeout"))).scalar_one())
        await asyncio.to_thread(time.sleep, ESPERA_MOTOR_SEGUNDOS)  # Python armando la foto sin hablar con la base
        raise LookupError("basta con llegar aquí")

    monkeypatch.setattr(motor_entrada, "leer_entrada", leer_entrada)
    monkeypatch.setattr(servicio, "_ITEMS", text("SELECT 1"))
    monkeypatch.setattr(servicio, "_LIMITES", text("SELECT DATE '2026-01-01' AS desde, DATE '2026-01-02' AS hasta"))


async def _espera_vista_al_leer(base_desechable: Any, monkeypatch: pytest.MonkeyPatch, **argumentos: str) -> list[str]:
    vistas: list[str] = []
    motor = _motor_con_espera_corta(base_desechable.trabajador)
    _preparar_calculo_que_lee(monkeypatch, vistas)
    try:
        async with AsyncSession(motor) as sesion, sesion.begin():
            with pytest.raises(LookupError):
                await servicio.correr_calculo(sesion, Parametros(0.95, 90, 14), **argumentos)
            assert (await sesion.execute(text("SELECT 3"))).scalar_one() == 3  # la conexión siguió viva
    finally:
        await motor.dispose()
    return vistas


@pytest.mark.bd
async def test_toda_la_transaccion_del_calculo_amplia_la_espera(base_desechable, monkeypatch) -> None:
    """La espera se amplía antes de leer nada: en una empresa grande, armar la foto de entrada también pasa del minuto."""
    vistas = await _espera_vista_al_leer(base_desechable, monkeypatch, espera=servicio.ESPERA_DURANTE_EL_MOTOR)
    assert vistas == [servicio.ESPERA_DURANTE_EL_MOTOR]


@pytest.mark.bd
async def test_un_calculo_pedido_por_una_ruta_espera_menos(base_desechable, monkeypatch) -> None:
    """Sin `espera`, la de la API: una solicitud abandonada no retiene una conexión del pool media hora."""
    vistas = await _espera_vista_al_leer(base_desechable, monkeypatch)
    assert vistas == [servicio.ESPERA_DEL_MOTOR_EN_LA_API]


async def test_la_espera_solo_acepta_las_dos_constantes() -> None:
    with pytest.raises(ValueError, match="no prevista"):
        await servicio.ampliar_espera_del_calculo(None, "1h'; SELECT 1; --")  # type: ignore[arg-type]


_EMPRESA = "SELECT set_config('app.empresa_id', :empresa, true)"


@pytest.mark.bd
async def test_dos_calculos_de_la_misma_empresa_no_corren_a_la_vez(base_desechable, monkeypatch) -> None:
    """Con el motor en un hilo ya no hay bucle bloqueado que los ponga en fila: el candado por empresa lo hace."""
    _preparar_calculo_que_lee(monkeypatch, [])
    motor = create_async_engine(url_sqlalchemy(base_desechable.trabajador))
    empresa, otra = str(uuid4()), str(uuid4())
    try:
        async with AsyncSession(motor) as primera, primera.begin():
            await primera.execute(text(_EMPRESA), {"empresa": empresa})
            await primera.execute(servicio._CANDADO_DEL_CALCULO)  # un cálculo en curso
            async with AsyncSession(motor) as segunda, segunda.begin():
                await segunda.execute(text(_EMPRESA), {"empresa": empresa})
                await segunda.execute(text("SET LOCAL lock_timeout = '300ms'"))
                with pytest.raises(DBAPIError) as espero:
                    await servicio.correr_calculo(segunda, Parametros(0.95, 90, 14))
                assert getattr(espero.value.orig, "sqlstate", None) == "55P03"  # lock_not_available: esperó al candado
            async with AsyncSession(motor) as de_otra, de_otra.begin():
                await de_otra.execute(text(_EMPRESA), {"empresa": otra})
                await de_otra.execute(text("SET LOCAL lock_timeout = '300ms'"))
                with pytest.raises(LookupError):  # otra empresa no espera: llega a leer la entrada
                    await servicio.correr_calculo(de_otra, Parametros(0.95, 90, 14))
            # Armar órdenes usa otra llave: no queda esperando a un cálculo largo.
            async with AsyncSession(motor) as ordenes, ordenes.begin():
                await ordenes.execute(text(_EMPRESA), {"empresa": empresa})
                libre = await ordenes.execute(
                    text("SELECT pg_try_advisory_xact_lock(hashtext(CAST(app.empresa_actual() AS text)))")
                )
                assert libre.scalar_one() is True
    finally:
        await motor.dispose()


@pytest.mark.bd
async def test_la_vista_previa_calcula_en_un_hilo_con_la_espera_ampliada(base_desechable, monkeypatch) -> None:
    """`filas_de_prueba` (03 RF-MOT-142) corre el motor completo dos veces: no puede congelar el bucle de la API."""
    hilos_vistos: list[bool] = []
    esperas: list[str] = []

    async def leer_entrada(sesion: Any, *_: Any) -> Any:
        esperas.append((await sesion.execute(text("SHOW idle_in_transaction_session_timeout"))).scalar_one())
        return "e"

    def motor_que_mira(entrada: Any) -> list[dict[str, Any]]:
        hilos_vistos.append(threading.current_thread() is not threading.main_thread())
        return []

    async def sin_red(*_: Any) -> None:
        return None

    monkeypatch.setattr(motor_entrada, "leer_entrada", leer_entrada)
    monkeypatch.setattr(servicio, "_ITEMS", text("SELECT 1"))
    monkeypatch.setattr(servicio, "calcular_motor", motor_que_mira)
    monkeypatch.setattr(traslados, "aplicar_red", sin_red)
    motor = create_async_engine(url_sqlalchemy(base_desechable.trabajador))
    try:
        async with AsyncSession(motor) as sesion, sesion.begin():
            assert await servicio.filas_de_prueba(sesion, None) == []
    finally:
        await motor.dispose()
    assert hilos_vistos == [True]
    assert esperas == [servicio.ESPERA_DEL_MOTOR_EN_LA_API]
