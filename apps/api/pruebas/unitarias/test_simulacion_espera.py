"""Prueba con el pasado (confianza T5): si se cancela la llamada que calculaba, la que esperaba la calcula de nuevo."""

import asyncio
from typing import Any

import pytest

from abasto_api.compras import simulacion

RESULTADO: Any = object()


class _Fila:
    def scalar_one(self) -> bool:
        return True


class _Sesion:
    async def execute(self, *_a: Any, **_k: Any) -> _Fila:
        return _Fila()


async def test_si_se_cancela_la_primera_la_segunda_calcula(monkeypatch: pytest.MonkeyPatch) -> None:
    simulacion.vaciar_cache()
    llamadas: list[int] = []
    soltar = asyncio.Event()

    async def clave(_s: Any, meses: int) -> simulacion.Clave:
        return "e", "todas", "c", 1, meses

    async def calcular(_s: Any, _meses: int) -> Any:
        llamadas.append(1)
        if len(llamadas) == 1:
            await soltar.wait()  # la primera queda colgada hasta que la cancelan
        return RESULTADO

    monkeypatch.setattr(simulacion, "_clave", clave)
    monkeypatch.setattr(simulacion, "_calcular", calcular)
    primera = asyncio.create_task(simulacion.correr_simulacion(_Sesion()))  # type: ignore[arg-type]
    await asyncio.sleep(0)
    segunda = asyncio.create_task(simulacion.correr_simulacion(_Sesion()))  # type: ignore[arg-type]
    await asyncio.sleep(0)
    primera.cancel()
    assert await segunda is RESULTADO
    assert len(llamadas) == 2
    with pytest.raises(asyncio.CancelledError):
        await primera
    simulacion.vaciar_cache()
