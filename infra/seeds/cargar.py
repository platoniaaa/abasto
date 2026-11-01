"""Cargador de conjuntos de datos sintéticos: el punto donde cada bloque registra los suyos (06 RF-ARQ-011.CA2 y CA3).

En B0 no hay conjuntos: las tablas de referencia entran por revisiones de datos y los datos de las pruebas viven en
`apps/api/pruebas/datos/`, nunca por migración (07 RF-BD-029.CA4). Cada bloque agrega aquí su conjunto con
`CONJUNTOS["local"] = funcion` (B1, la empresa ficticia; B4, G1 y P15). La función recibe la conexión y un `random.Random`
con la semilla pedida, y devuelve cuántas filas escribió. `levantar` la corre en cada arranque, así que tiene que ser
idempotente: dos corridas dejan los mismos datos que una.
"""

import random
from collections.abc import Callable
from typing import Any

import psycopg

CONJUNTOS: dict[str, Callable[[psycopg.Connection[Any], random.Random], int]] = {}


def cargar(url: str, conjunto: str, semilla: int) -> int:
    """Corre el conjunto `conjunto` en una sola transacción y devuelve las filas que escribió.

    Si `conjunto` no está registrado devuelve 0 sin conectarse. Con la misma `semilla` genera los mismos datos.
    """
    funcion = CONJUNTOS.get(conjunto)
    if funcion is None:
        return 0
    with psycopg.connect(url) as conexion:  # confirma al salir sin error y deshace si el conjunto falla
        return funcion(conexion, random.Random(semilla))
