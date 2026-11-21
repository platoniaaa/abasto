"""El encolado de trabajos de correo desde la API y desde el trabajador (07 RF-API-018; Tarea 7 de B1).

La API encola con su propio rol (`abasto_api`, revisión `encolado_api`): puede insertar trabajos, no tomarlos ni cerrarlos. Los
argumentos llevan solo ids (06 RF-ARQ-007.CA2) y el candado de encolado evita dos trabajos iguales esperando.
"""

from typing import Protocol
from uuid import UUID

import procrastinate
from procrastinate.exceptions import AlreadyEnqueued
from procrastinate.types import JSONValue

from abasto_api.bd.adaptador import crear_conector_de_encolado
from abasto_api.claves import ClavesPlataforma
from abasto_api.config import Configuracion
from abasto_api.solicitud import solicitud_o_nueva
from abasto_api.trabajos.correo import COLA_CORREO, NOMBRE_TRABAJO
from abasto_api.trabajos.push import encolar_push


class Encolador(Protocol):
    """Lo que necesitan los emisores de avisos para pedir un correo."""

    async def encolar_correo(
        self,
        *,
        tipo: str,
        referencia_id: UUID,
        empresa_id: UUID,
        disparado_por: UUID | None = None,
        revision: int | None = None,
    ) -> bool: ...


async def encolar_correo(
    cola: procrastinate.App,
    *,
    tipo: str,
    referencia_id: UUID,
    empresa_id: UUID,
    disparado_por: UUID | None = None,
    revision: int | None = None,
) -> bool:
    """Encola `correo.enviar`. Devuelve `False` si ya hay un trabajo esperando con el mismo candado de encolado."""
    clave = f"correo:{tipo}:{referencia_id}"
    argumentos: dict[str, JSONValue] = {
        "v": 1,
        "empresa_id": str(empresa_id),
        "tipo": tipo,
        "referencia_id": str(referencia_id),
        "revision": revision,
        "disparado_por": None if disparado_por is None else str(disparado_por),
        "traza_id": solicitud_o_nueva(),
    }
    try:
        await cola.configure_task(name=NOMBRE_TRABAJO, queue=COLA_CORREO, lock=clave, queueing_lock=clave).defer_async(
            **argumentos
        )
    except AlreadyEnqueued:
        return False
    return True


class EncoladorProcrastinate:
    """Un `Encolador` sobre una aplicación de Procrastinate abierta."""

    def __init__(self, cola: procrastinate.App) -> None:
        self._cola = cola

    async def encolar_correo(
        self,
        *,
        tipo: str,
        referencia_id: UUID,
        empresa_id: UUID,
        disparado_por: UUID | None = None,
        revision: int | None = None,
    ) -> bool:
        return await encolar_correo(
            self._cola,
            tipo=tipo,
            referencia_id=referencia_id,
            empresa_id=empresa_id,
            disparado_por=disparado_por,
            revision=revision,
        )

    async def encolar_push(self, *, empresa_id: UUID, notificacion_id: UUID) -> None:
        """Encola `push.enviar` para un aviso de la bandeja (proto/pwa)."""
        await encolar_push(self._cola, empresa_id=empresa_id, notificacion_id=notificacion_id)


def crear_cola_de_encolado(config: Configuracion, claves: ClavesPlataforma) -> procrastinate.App:
    """La aplicación de Procrastinate con que la API encola (rol `abasto_api`). No registra tareas."""
    return procrastinate.App(connector=crear_conector_de_encolado(config, claves))


_encolador: Encolador | None = None


def configurar_encolador(encolador: Encolador | None) -> None:
    """Fija el encolador del proceso: la API, en su lifespan, y el trabajador, con su propia cola."""
    global _encolador  # noqa: PLW0603 -- un solo encolador por proceso
    _encolador = encolador


def encolador_configurado() -> Encolador | None:
    """El encolador del proceso, o `None` si nadie lo configuró."""
    return _encolador
