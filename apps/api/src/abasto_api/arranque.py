"""Comprobación de arranque de la API y su vigilante (06 RF-ARQ-012.CA3 y CA7; 07 RF-BD-003.CA4 y RF-BD-027.CA5).

La API arranca aunque la base no responda: queda "no lista" y `vigilar_arranque` repite la comprobación cada
`api_reintento_despues_segundos`. Solo un rol indebido (otro rol, con bypass o dueño de tablas) detiene el arranque.
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from abasto_api.bd.adaptador import ErrorBaseInalcanzable, Motores, revision_actual, verificar_rol
from abasto_api.bd.revision import estado_de_revision

ROL_API = "abasto_api"
ROL_TRABAJADOR = "abasto_worker"
MOTIVO_BASE_INALCANZABLE = "base inalcanzable"
MOTIVO_BASE_ATRASADA = "base atrasada"


@dataclass
class EstadoArranque:
    """Si la API está lista para atender y, si no, por qué; `revision_bd` es la que tiene la base."""

    lista: bool = False
    motivo: str | None = None
    revision_bd: str | None = None


async def comprobar_arranque(motores: Motores, estado: EstadoArranque, con_trabajador: bool) -> None:
    """Comprueba los roles y la revisión de la base, y deja el resultado en `estado`.

    Propaga `ErrorRolIndebido` (y `ErrorConfiguracionBase`: reintentar no lo arregla). Una base inalcanzable deja
    `lista=False, motivo="base inalcanzable"`. Una base atrasada deja `motivo="base atrasada"`; una al día o adelantada (con
    migraciones de un código más nuevo, que el código anterior tolera) deja `lista=True` con su revisión.
    """
    try:
        await verificar_rol(motores.api, ROL_API)
        if con_trabajador:
            await verificar_rol(motores.trabajador, ROL_TRABAJADOR)
        revision = await revision_actual(motores.api)
    except ErrorBaseInalcanzable:
        estado.lista = False
        estado.motivo = MOTIVO_BASE_INALCANZABLE
        estado.revision_bd = None
        return
    estado.revision_bd = revision
    if estado_de_revision(revision) == "atrasada":
        estado.lista = False
        estado.motivo = MOTIVO_BASE_ATRASADA
        return
    estado.lista = True
    estado.motivo = None


async def vigilar_arranque(
    motores: Motores,
    estado: EstadoArranque,
    con_trabajador: bool,
    intervalo_segundos: int,
    dormir: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Repite `comprobar_arranque` cada `intervalo_segundos` mientras `estado.lista` sea falso."""
    while not estado.lista:
        await dormir(intervalo_segundos)
        await comprobar_arranque(motores, estado, con_trabajador)
