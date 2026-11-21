"""El trabajo `push.enviar`: manda por push el aviso de la bandeja a las suscripciones de su destinatario (proto/pwa).

Lo encola `avisos.emision` después de confirmar, solo para los eventos de `EVENTOS_PUSH` y si la persona no apagó ese aviso. Corre
con el contexto de la empresa del aviso (rol `sistema`): la RLS deja ver solo las suscripciones de esa empresa, así que un aviso
de una empresa nunca sale por la suscripción que la misma persona tiene en otra. Borra las suscripciones vencidas (el servicio
respondió 404/410 o pasó su `expira_en`). Una falla de un envío no reintenta: el aviso sigue en la bandeja y en el correo.
"""

from typing import Any, Final
from uuid import UUID

import procrastinate
from procrastinate.job_context import JobContext
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.push.envio import AdaptadorPush, Destino, ResultadoPush, crear_adaptador_push, mensaje_de_aviso
from abasto_api.registros import obtener_registrador
from abasto_api.trabajos.contexto import contexto_de_trabajo

NOMBRE_TRABAJO: Final = "push.enviar"
COLA_PUSH: Final = "push"

_AVISO = text("SELECT id, usuario_id, evento, entidad, entidad_id, texto FROM abasto.notificacion WHERE id = :id")
_VENCIDAS = text("DELETE FROM abasto.suscripcion_push WHERE expira_en IS NOT NULL AND expira_en < now()")
_SUSCRIPCIONES = text(
    "SELECT id, endpoint, clave_p256dh, clave_auth FROM abasto.suscripcion_push WHERE usuario_id = :u ORDER BY creado_en"
)
_BORRAR = text("DELETE FROM abasto.suscripcion_push WHERE id = ANY(CAST(:ids AS uuid[]))")
_MARCAR = text("UPDATE abasto.suscripcion_push SET ultimo_envio_en = now() WHERE id = ANY(CAST(:ids AS uuid[]))")


async def enviar_push(
    motor: AsyncEngine, adaptador: AdaptadorPush | None, empresa_id: UUID, notificacion_id: UUID, trabajo_id: str
) -> dict[str, int]:
    """Una pasada para un aviso. Devuelve cuántos salieron, cuántas suscripciones se borraron y cuántos fallaron."""
    cuenta = {"enviados": 0, "borradas": 0, "fallidos": 0}
    async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
        cuenta["borradas"] += (await sesion.execute(_VENCIDAS)).rowcount or 0  # type: ignore[attr-defined]
        aviso = (await sesion.execute(_AVISO, {"id": notificacion_id})).first()
        if aviso is None or adaptador is None:
            return cuenta
        destinos = [
            Destino(f.id, f.endpoint, f.clave_p256dh, f.clave_auth)
            for f in await sesion.execute(_SUSCRIPCIONES, {"u": aviso.usuario_id})
        ]
    mensaje = mensaje_de_aviso(aviso.evento, aviso.texto, aviso.entidad, aviso.entidad_id, aviso.id)
    salidos: list[str] = []
    vencidas: list[str] = []
    for destino in destinos:
        try:
            resultado = await adaptador.enviar(destino, mensaje, empresa_id=empresa_id, usuario_id=aviso.usuario_id)
        except Exception as error:  # noqa: BLE001 -- un servicio caído no frena a las demás suscripciones
            capturar_excepcion(error, trabajo_id)
            resultado = ResultadoPush.FALLIDO
        if resultado == ResultadoPush.ENVIADO:
            salidos.append(str(destino.id))
        elif resultado == ResultadoPush.VENCIDA:
            vencidas.append(str(destino.id))
        else:
            cuenta["fallidos"] += 1
    if salidos or vencidas:
        async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
            if salidos:
                await sesion.execute(_MARCAR, {"ids": salidos})
            if vencidas:
                await sesion.execute(_BORRAR, {"ids": vencidas})
    cuenta["enviados"] = len(salidos)
    cuenta["borradas"] += len(vencidas)
    obtener_registrador("trabajador").info(
        f"{NOMBRE_TRABAJO}: {cuenta['enviados']} enviados, {cuenta['borradas']} vencidas, {cuenta['fallidos']} fallidos",
        extra={"trabajo": NOMBRE_TRABAJO, "empresa_id": str(empresa_id)},
    )
    return cuenta


def registrar_push_enviar(app: procrastinate.App, motor: AsyncEngine, ambiente: str) -> None:
    adaptadores: list[AdaptadorPush | None] = []

    @app.task(name=NOMBRE_TRABAJO, queue=COLA_PUSH, pass_context=True)
    async def push_enviar(contexto: JobContext, /, **kwargs: Any) -> Any:
        if not adaptadores:
            adaptadores.append(crear_adaptador_push(ambiente))
        return await enviar_push(
            motor, adaptadores[0], UUID(str(kwargs["empresa_id"])), UUID(str(kwargs["notificacion_id"])), str(contexto.job.id)
        )


async def encolar_push(cola: procrastinate.App, *, empresa_id: UUID, notificacion_id: UUID) -> None:
    await cola.configure_task(name=NOMBRE_TRABAJO, queue=COLA_PUSH).defer_async(
        empresa_id=str(empresa_id), notificacion_id=str(notificacion_id)
    )
