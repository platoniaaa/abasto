"""Respuestas entrantes de WhatsApp y Teams → `aprobacion.responder_por_aviso` (05 §3.15.2; B10).

El webhook ya verificó la firma de Meta o el JWT de Bot Framework. Aquí:

1. Se busca, entre empresas y solo con la función de puerta `app.canal_avisos_pendientes`, el aviso sin responder de ese número o
   conversación **verificado** (`canal_persona`). Con la referencia del botón se toma ese aviso; con «dale»/«no» escrito a mano,
   solo si hay exactamente uno pendiente (si hay varios, no se adivina: la persona responde con el botón o en la app).
2. Se abre el contexto de la empresa como esa persona (`identidad_de_persona`: membresía activa, empresa activa, términos) y se
   exige que su rol apruebe OC (`ordenes_compra.aprobar`), que el canal elegido por el dueño siga siendo este y que el plan lo
   permita.
3. `responder_por_aviso` marca el aviso respondido una sola vez y aprueba o descarta con los mismos controles que el botón (monto
   máximo, aprobadores, enlace vigente).
   Un mensaje reenviado o un reintento de Meta encuentra el aviso ya respondido y no hace nada.

Nunca va al registro el número, el texto ni la referencia: solo cuántos mensajes se aplicaron o se ignoraron y por qué.
"""

import re
from dataclasses import dataclass
from typing import Final, Literal
from uuid import UUID

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.autenticacion.contexto import ContextoSolicitud, contexto_sin_empresa, identidad_de_persona
from abasto_api.bd import adaptador
from abasto_api.canales import personas
from abasto_api.compras import aprobacion
from abasto_api.compras.comprador import Envio
from abasto_api.errores import ErrorAbasto
from abasto_api.permisos import MATRIZ, Accion
from abasto_api.registros import obtener_registrador

Resultado = Literal["aplicada", "ya_respondida", "sin_aviso", "ambigua", "no_entendida", "rechazada", "vinculada"]
_CODIGO = re.compile(r"\d{6}")
ROLES_QUE_APRUEBAN: Final = frozenset(r.value for r in MATRIZ[Accion.ORDENES_COMPRA_APROBAR])


@dataclass(frozen=True)
class Respuesta:
    """Lo que llegó por el canal, ya separado del formato de Meta o de Bot Framework."""

    canal: Literal["whatsapp", "teams"]
    clave: str
    """El número (`56912345678`) o el id de la conversación de Teams."""
    texto: str
    referencia: str | None
    """La referencia de un solo uso del botón, si la respuesta vino por un botón."""
    palabra_del_boton: str | None
    mensaje_externo: str
    """El id del mensaje en Meta (`wamid`) o de la actividad de Teams; queda en `aviso_canal.mensaje_externo`."""
    service_url: str | None = None
    """Teams: la `serviceUrl` de la actividad, para guardar la conversación al vincularla."""


def desde_payload(payload: str | None) -> tuple[str | None, str | None]:
    """`dale:<ref>` o `no:<ref>` → `(palabra, ref)`. Otro formato: `(None, None)`."""
    if not payload:
        return None, None
    palabra, separador, referencia = payload.partition(":")
    if not separador or palabra not in ("dale", "no") or not referencia:
        return None, None
    return palabra, referencia


async def _pendientes(motor: AsyncEngine, canal: str, destino_hash: str) -> list[tuple[UUID, UUID, UUID, UUID, str]]:
    async with adaptador.sesion_de_empresa(motor, contexto_sin_empresa()) as sesion:
        filas = await sesion.execute(
            text(
                "SELECT aviso_id, empresa_id, usuario_id, orden_compra_id, referencia_hash "
                "FROM app.canal_avisos_pendientes(CAST(:c AS text), CAST(:dh AS text))"
            ),
            {"c": canal, "dh": destino_hash},
        )
        return [(f.aviso_id, f.empresa_id, f.usuario_id, f.orden_compra_id, f.referencia_hash) for f in filas]


async def procesar(solicitud: Request, respuesta: Respuesta) -> Resultado:
    """Aplica una respuesta entrante; devuelve qué pasó (para contar, nunca para el registro con datos)."""
    motor = solicitud.app.state.motores.api
    palabra = aprobacion.palabra_de(respuesta.palabra_del_boton or respuesta.texto)
    if respuesta.canal == "teams" and palabra is None and _CODIGO.fullmatch(respuesta.texto.strip()):
        return "vinculada" if await _vincular_teams(motor, respuesta) else "sin_aviso"
    if palabra is None:
        return "no_entendida"
    pendientes = await _pendientes(motor, respuesta.canal, personas.hash_de(f"{respuesta.canal}:{respuesta.clave}"))
    if respuesta.referencia is not None:
        buscado = personas.hash_de(respuesta.referencia)
        pendientes = [p for p in pendientes if p[4] == buscado]
    if not pendientes:
        return "sin_aviso" if respuesta.referencia is None else "ya_respondida"
    if len(pendientes) > 1:
        return "ambigua"
    aviso_id, empresa_id, usuario_id, orden_id, _ = pendientes[0]
    try:
        identidad = await identidad_de_persona(motor, usuario_id, empresa_id)
        if str(identidad.contexto.rol) not in ROLES_QUE_APRUEBAN:
            return "rechazada"
        async with adaptador.sesion_de_empresa(motor, identidad.contexto) as sesion:
            config = await aprobacion.leer(sesion)  # si el plan ya no permite el canal, `leer` devuelve `app`
            if config.canal != respuesta.canal:
                return "rechazada"
            hecho = await aprobacion.responder_por_aviso(
                sesion, aviso_id, orden_id, palabra, usuario_id, respuesta.canal, respuesta.mensaje_externo
            )
    except ErrorAbasto as error:
        obtener_registrador("api").info(
            f"respuesta por {respuesta.canal} no aplicada ({error.codigo})", extra={"empresa_id": str(empresa_id)}
        )
        return "rechazada"
    if hecho is None:
        return "ya_respondida"
    _, envio, _ = hecho
    if envio is not None:
        await _seguir_con_el_envio(solicitud, identidad, envio)
    return "aplicada"


async def _seguir_con_el_envio(solicitud: Request, identidad: ContextoSolicitud, envio: Envio) -> None:
    """Después de confirmar: igual que el botón, la OC sigue al proveedor por su canal (correo en cola, WhatsApp o portal)."""
    from abasto_api.rutas.comprador import _responder_envio  # noqa: PLC0415 -- evita el ciclo entre rutas y canales

    try:
        await _responder_envio(solicitud, identidad, envio)
    except Exception as error:  # noqa: BLE001 -- la aprobación ya está confirmada; el envío se reintenta desde la OC
        obtener_registrador("api").error(
            f"no siguió el envío de la OC aprobada por canal ({type(error).__name__})",
            extra={"empresa_id": str(identidad.contexto.empresa_id)},
        )


async def _vincular_teams(motor: AsyncEngine, respuesta: Respuesta) -> bool:
    """El código de 6 dígitos que la app le mostró a la persona: guarda esta conversación como su canal de Teams."""
    async with adaptador.sesion_de_empresa(motor, contexto_sin_empresa()) as sesion:
        fila = (
            await sesion.execute(
                text("SELECT empresa_id, usuario_id FROM app.canal_por_codigo('teams', CAST(:h AS text))"),
                {"h": personas.hash_de(respuesta.texto.strip())},
            )
        ).first()
    if fila is None:
        return False
    if not respuesta.service_url:
        return False
    try:
        identidad = await identidad_de_persona(motor, fila.usuario_id, fila.empresa_id)
    except ErrorAbasto:
        return False
    async with adaptador.sesion_de_empresa(motor, identidad.contexto) as sesion:
        await personas.vincular_teams(sesion, fila.usuario_id, respuesta.service_url, respuesta.clave)
    return True
