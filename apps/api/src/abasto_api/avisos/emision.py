"""La emisión de avisos: `emitir_evento` crea los avisos de la bandeja y pide su correo (01 RF-PLAT-110 a 113; Tarea 7b de B1).

- Escribe siempre en la transacción del emisor. Si su rol es `sistema` (trabajadores, registro, aceptar invitación) escribe tal
  cual; si es una persona, la política de `notificacion` (07 §3.3.5) no le deja crear avisos de otro usuario, así que cambia a
  `sistema` solo mientras escribe y vuelve a su contexto (`contexto_de_sistema_temporal`; T7-a, corregido en T9-5): el aviso se
  confirma o se deshace con la escritura del emisor y no pide una segunda conexión.
- Agrupa por proceso (RF-PLAT-112): un aviso por destinatario y por `(evento, proceso_id)`; las ocurrencias siguientes suman a
  `cantidad_agrupada`, vuelven a dejar el aviso sin leer (T7-k) y no piden otro correo.
- Push (proto/pwa): los eventos de `push.envio.EVENTOS_PUSH` encolan `push.enviar` para cada aviso nuevo después de confirmar,
  salvo que la persona haya apagado ese aviso en sus preferencias (los obligatorios salen igual). Solo llega a quien activó las
  notificaciones en ese navegador y en esa empresa; el trabajo lee sus suscripciones con la RLS de la empresa.
- El correo se encola solo después de confirmar (T7-b). Si el encolado falla, el aviso queda con `requiere_correo` y sin
  `enviada_por_correo_en` para la reconciliación de B3, y la falla no llega al emisor.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.avisos.catalogo import SOLO_BANDEJA, EventoAviso, verificar_destinos
from abasto_api.avisos.destinatarios import resolver_destinatarios
from abasto_api.bd.adaptador import contexto_de_sistema_temporal
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.push.envio import EVENTOS_PUSH
from abasto_api.registros import obtener_registrador
from abasto_api.trabajos.correo import enlace_de_aviso, enlace_de_preferencias
from abasto_api.trabajos.encolado import Encolador, encolador_configurado

__all__ = [
    "AvisoCreado",
    "ContenidoEvento",
    "ErrorContextoDeEmision",
    "ResultadoEmision",
    "emitir_evento",
    "enlace_de_aviso",
    "enlace_de_preferencias",
    "esperar_encolados",
]

_PENDIENTES = "_abasto_avisos_pendientes"
_TAREAS: set[asyncio.Task[None]] = set()


class ErrorContextoDeEmision(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 7
    """El emisor llamó a `emitir_evento` sin empresa en el contexto. Error de programación: nunca llega a la persona."""


@dataclass(frozen=True)
class ContenidoEvento:
    """Lo que el emisor sabe del evento. `proceso_id` agrupa (la corrida, la carga o la tarea diaria; C8).

    `texto_agrupado` es el texto del aviso agrupado: `{cantidad}` se reemplaza por el total acumulado.
    """

    proceso_id: str
    texto: str
    entidad: str | None = None
    entidad_id: UUID | None = None
    personas: tuple[UUID, ...] = ()
    sucursal_ids: tuple[UUID, ...] = ()
    causante_id: UUID | None = None
    cantidad: int = 1
    texto_agrupado: str | None = None

    def __post_init__(self) -> None:
        if not self.proceso_id.strip():
            raise ValueError("proceso_id no puede estar vacío: todo emisor trae el id de su proceso")
        if not self.texto.strip():
            raise ValueError("texto no puede estar vacío")
        if self.cantidad < 1:
            raise ValueError("cantidad debe ser al menos 1")


@dataclass(frozen=True)
class AvisoCreado:
    """Un aviso de la bandeja que dejó la emisión (`nueva` es falso si sumó a uno agrupado)."""

    notificacion_id: UUID
    usuario_id: UUID
    nueva: bool
    requiere_correo: bool
    requiere_push: bool = False


@dataclass(frozen=True)
class ResultadoEmision:
    """Los avisos que dejó la emisión, ordenados por usuario."""

    avisos: tuple[AvisoCreado, ...] = ()

    @property
    def usuarios(self) -> frozenset[UUID]:
        return frozenset(a.usuario_id for a in self.avisos)


_LEER_CONTEXTO = text("SELECT app.rol_actual(), app.usuario_actual(), app.empresa_actual()")
_PREFERENCIAS = text("SELECT usuario_id, por_correo FROM app.preferencias_correo(:evento, CAST(:usuarios AS uuid[]))")
_INSERTAR = text(
    """
    INSERT INTO abasto.notificacion
        (empresa_id, usuario_id, evento, entidad, entidad_id, texto, requiere_correo, cantidad_agrupada, agrupacion_clave)
    VALUES (:empresa_id, :usuario_id, :evento, :entidad, CAST(:entidad_id AS uuid), :texto, :requiere_correo, :cantidad,
            :agrupacion_clave)
    ON CONFLICT (empresa_id, usuario_id, evento, agrupacion_clave) WHERE agrupacion_clave IS NOT NULL
    DO UPDATE SET
        cantidad_agrupada = notificacion.cantidad_agrupada + EXCLUDED.cantidad_agrupada,
        leida_en = NULL,
        texto = coalesce(
            replace(CAST(:texto_agrupado AS text), '{cantidad}',
                    (notificacion.cantidad_agrupada + EXCLUDED.cantidad_agrupada)::text),
            notificacion.texto)
    RETURNING id, requiere_correo, (xmax = 0) AS nueva
    """
)


async def _avisos_externos(sesion: AsyncSession) -> bool:
    """`True` si el plan de la empresa del contexto manda los avisos no obligatorios por correo (Premium y Corporativo)."""
    from abasto_api.planes import ClaveFuncion, funcion_habilitada  # noqa: PLC0415 -- planes importa este módulo

    return await funcion_habilitada(sesion, ClaveFuncion.AVISOS_EXTERNOS)


def requiere_correo(evento: str, definicion: EventoAviso, externos: bool, preferencia: bool | None) -> bool:
    """Si el aviso de una persona pide correo: siempre si es obligatorio; nunca si es de solo bandeja (`SOLO_BANDEJA`); si no,
    solo con avisos por correo en el plan y según su preferencia (o el valor por defecto del catálogo)."""
    if definicion.obligatorio:
        return True
    if evento in SOLO_BANDEJA:
        return False
    return externos and (definicion.correo_por_defecto if preferencia is None else preferencia)


async def _escribir(sesion: AsyncSession, evento: str, contenido: ContenidoEvento, empresa_id: UUID) -> tuple[AvisoCreado, ...]:
    definicion = verificar_destinos(evento)
    destinatarios = await resolver_destinatarios(sesion, definicion, contenido, empresa_id)
    if not destinatarios:
        return ()
    filas = (await sesion.execute(_PREFERENCIAS, {"evento": evento, "usuarios": list(destinatarios)})).all()
    preferencias = {UUID(str(usuario)): bool(por_correo) for usuario, por_correo in filas}
    # Gratis para siempre (25-11-2026): los avisos no obligatorios salen por correo solo con `avisos_externos` (Premium); en
    # Gratis quedan en la bandeja. Los obligatorios (seguridad, cuenta, cobro) salen siempre.
    externos = definicion.obligatorio or await _avisos_externos(sesion)
    creados: list[AvisoCreado] = []
    for usuario in destinatarios:  # ordenados por id: dos emisores a la vez toman los candados en el mismo orden
        requiere = requiere_correo(evento, definicion, externos, preferencias.get(usuario))
        push = evento in EVENTOS_PUSH and (definicion.obligatorio or preferencias.get(usuario, True))
        fila = (
            await sesion.execute(
                _INSERTAR,
                {
                    "empresa_id": empresa_id,
                    "usuario_id": usuario,
                    "evento": evento,
                    "entidad": contenido.entidad,
                    "entidad_id": None if contenido.entidad_id is None else str(contenido.entidad_id),
                    "texto": contenido.texto,
                    "requiere_correo": requiere,
                    "cantidad": contenido.cantidad,
                    "agrupacion_clave": contenido.proceso_id,
                    "texto_agrupado": contenido.texto_agrupado,
                },
            )
        ).one()
        creados.append(
            AvisoCreado(
                notificacion_id=UUID(str(fila[0])),
                usuario_id=usuario,
                nueva=bool(fila[2]),
                requiere_correo=bool(fila[1]),
                requiere_push=push,
            )
        )
    return tuple(creados)


async def _encolar(encolador: Encolador | None, empresa_id: UUID, disparado_por: UUID | None, aviso: AvisoCreado) -> None:
    """Pide el correo de un aviso. Una falla no se propaga: el aviso queda para la reconciliación (T7-b)."""
    registrador = obtener_registrador("api")
    destino = encolador or encolador_configurado()
    if destino is None:
        registrador.warning("aviso sin encolador: el correo no se pidió", extra={"empresa_id": str(empresa_id)})
        return
    try:
        await destino.encolar_correo(
            tipo="notificacion", referencia_id=aviso.notificacion_id, empresa_id=empresa_id, disparado_por=disparado_por
        )
    except Exception as error:  # noqa: BLE001 -- una cola caída no puede deshacer ni frenar al emisor
        registrador.error(
            f"no se pudo encolar el correo de un aviso ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
        )
        capturar_excepcion(error)


async def _encolar_push(encolador: Encolador | None, empresa_id: UUID, aviso: AvisoCreado) -> None:
    """Pide el push de un aviso. Sin encolador con push (pruebas, sin cola) no hace nada: el aviso queda en la bandeja."""
    destino = encolador or encolador_configurado()
    encolar = getattr(destino, "encolar_push", None)
    if encolar is None:
        return
    try:
        await encolar(empresa_id=empresa_id, notificacion_id=aviso.notificacion_id)
    except Exception as error:  # noqa: BLE001 -- el push es un atajo: nunca frena al emisor
        obtener_registrador("api").error(
            f"no se pudo encolar el push de un aviso ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
        )
        capturar_excepcion(error)


def _lanzar(encolador: Encolador | None, empresa_id: UUID, disparado_por: UUID | None, avisos: Sequence[AvisoCreado]) -> None:
    for aviso in avisos:
        trabajos = []
        if aviso.requiere_correo:
            trabajos.append(_encolar(encolador, empresa_id, disparado_por, aviso))
        if aviso.requiere_push:
            trabajos.append(_encolar_push(encolador, empresa_id, aviso))
        for trabajo in trabajos:
            tarea = asyncio.ensure_future(trabajo)
            _TAREAS.add(tarea)
            tarea.add_done_callback(_TAREAS.discard)


def _encolar_tras_confirmar(
    sesion: AsyncSession,
    encolador: Encolador | None,
    empresa_id: UUID,
    disparado_por: UUID | None,
    avisos: Sequence[AvisoCreado],
) -> None:
    """Deja los encolados en la sesión: `after_commit` los lanza y `after_rollback` los descarta (T7-b)."""
    info = sesion.info
    if _PENDIENTES not in info:
        info[_PENDIENTES] = []

        def al_confirmar(_sesion: Any) -> None:
            pendientes, info[_PENDIENTES] = info[_PENDIENTES], []
            for e, empresa, quien, lista in pendientes:
                _lanzar(e, empresa, quien, lista)

        def al_deshacer(_sesion: Any) -> None:
            info[_PENDIENTES] = []

        event.listen(sesion.sync_session, "after_commit", al_confirmar)
        event.listen(sesion.sync_session, "after_rollback", al_deshacer)
    info[_PENDIENTES].append((encolador, empresa_id, disparado_por, tuple(avisos)))


async def emitir_evento(
    sesion: AsyncSession, evento: str, contenido: ContenidoEvento, *, encolador: Encolador | None = None
) -> ResultadoEmision:
    """Crea los avisos del evento para sus destinatarios y encola el correo de los nuevos que lo piden.

    Lanza `ErrorEventoDesconocido` o `DestinoNoDisponible` antes de abrir nada si el evento no se puede emitir en B1.
    """
    verificar_destinos(evento)
    rol, usuario_ctx, empresa_ctx = (await sesion.execute(_LEER_CONTEXTO)).one()
    if empresa_ctx is None:
        raise ErrorContextoDeEmision("emitir_evento exige una empresa en el contexto de la transacción")
    empresa_id = UUID(str(empresa_ctx))
    usuario = None if usuario_ctx is None else UUID(str(usuario_ctx))
    if rol == "sistema":
        avisos = await _escribir(sesion, evento, contenido, empresa_id)
        _encolar_tras_confirmar(
            sesion, encolador, empresa_id, usuario, [a for a in avisos if a.nueva and (a.requiere_correo or a.requiere_push)]
        )
        return ResultadoEmision(avisos)
    async with contexto_de_sistema_temporal(sesion):
        avisos = await _escribir(sesion, evento, contenido, empresa_id)
    _encolar_tras_confirmar(
        sesion, encolador, empresa_id, usuario, [a for a in avisos if a.nueva and (a.requiere_correo or a.requiere_push)]
    )
    return ResultadoEmision(avisos)


async def esperar_encolados() -> None:
    """Espera los encolados que `emitir_evento` lanzó y siguen en curso (para las pruebas y para cerrar el proceso)."""
    bucle = asyncio.get_running_loop()
    while pendientes := [t for t in _TAREAS if t.get_loop() is bucle]:
        await asyncio.gather(*pendientes, return_exceptions=True)
    _TAREAS.difference_update([t for t in _TAREAS if t.get_loop() is not bucle])
