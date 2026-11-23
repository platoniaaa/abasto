"""Topes por proceso para el trabajo pesado que corre en hilos: leer planillas y el motor (prueba de escala).

Antes el bucle bloqueado hacía de candado: una sola lectura o un solo motor a la vez por proceso. En hilos, sin tope, varias
subidas de 90.000 filas o varios cálculos de una empresa grande corren juntos y se comen la memoria (del orden de 6 GB por
lectura y 5 GB por motor en la prueba). Los topes son `cargas_concurrencia_por_instancia` y
`motor_concurrencia_por_instancia` (00 §8.6), los mismos que limitan al trabajador, y valen para las rutas y para el
trabajador en proceso a la vez.
"""

import asyncio
import weakref
from collections.abc import Callable
from typing import Literal

from abasto_api.claves import ClavesPlataforma

type Trabajo = Literal["cargas", "motor"]

_tamanos: dict[Trabajo, int] = {}
# Un semáforo por bucle: un asyncio.Semaphore queda atado al primer bucle que lo usa (las pruebas abren uno por prueba).
_semaforos: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, dict[Trabajo, asyncio.Semaphore]] = weakref.WeakKeyDictionary()


def configurar_topes(claves: ClavesPlataforma) -> None:
    """Fija los topes con las claves vigentes. Los semáforos ya creados se rehacen con el tamaño nuevo."""
    _tamanos["cargas"] = max(1, claves.cargas_concurrencia_por_instancia)
    _tamanos["motor"] = max(1, claves.motor_concurrencia_por_instancia)
    _semaforos.clear()


def tope(trabajo: Trabajo) -> int:
    if not _tamanos:
        configurar_topes(ClavesPlataforma.por_defecto())
    return _tamanos[trabajo]


def _semaforo(trabajo: Trabajo) -> asyncio.Semaphore:
    propios = _semaforos.setdefault(asyncio.get_running_loop(), {})
    if trabajo not in propios:
        propios[trabajo] = asyncio.Semaphore(tope(trabajo))
    return propios[trabajo]


async def en_hilo[**P, R](trabajo: Trabajo, funcion: Callable[P, R], *args: P.args, **kwargs: P.kwargs) -> R:
    """`asyncio.to_thread(funcion, ...)` sin pasar del tope de `trabajo` en este proceso: los demás esperan su turno."""
    async with _semaforo(trabajo):
        return await asyncio.to_thread(funcion, *args, **kwargs)
