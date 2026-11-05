"""Último acceso de la persona (07 RF-API-002.CA8).

Cuando una solicitud autenticada termina bien, se actualiza `usuario.ultimo_acceso_en` si el valor guardado es nulo o tiene más
de `actividad_resolucion_minutos`. Va después de enviar la respuesta, en su propia transacción: una falla se registra y va al
monitoreo, pero nunca cambia lo que ya recibió la persona. La regla de `empresa.ultima_actividad_en` la aplica la Tarea 10 con
01 RF-PLAT-013, con la misma marca.
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from abasto_api.autenticacion.contexto import ContextoSolicitud
from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import TODAS, ContextoC7, RolContexto
from abasto_api.monitoreo import capturar_excepcion

_REGISTRO = logging.getLogger("abasto_api.autenticacion.actividad")
_ESTADO_DE_ERROR_MINIMO = 400
_ACTUALIZAR = text(
    """
    UPDATE abasto.usuario SET ultimo_acceso_en = now()
     WHERE id = app.usuario_actual()
       AND (ultimo_acceso_en IS NULL OR ultimo_acceso_en < now() - make_interval(mins => :minutos))
    """
)


class MiddlewareActividad:
    """Middleware ASGI: va dentro de `MiddlewareSolicitud` (usa su id) y fuera del límite de cuerpo."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        scope.setdefault("state", {})
        estado = 0

        async def enviar(mensaje: Message) -> None:
            nonlocal estado
            if mensaje["type"] == "http.response.start":
                estado = mensaje["status"]
            await send(mensaje)

        await self.app(scope, receive, enviar)
        if 0 < estado < _ESTADO_DE_ERROR_MINIMO:
            await self._registrar(scope)

    async def _registrar(self, scope: Scope) -> None:
        """Actualiza el último acceso si corresponde. Nunca lanza: la respuesta ya salió."""
        resuelto: ContextoSolicitud | None = scope["state"].get("contexto_solicitud")
        if resuelto is None:
            return
        try:
            app = scope["app"]
            claves = await app.state.claves_solicitud.vigentes(app.state.motores.api)
            minutos = claves.actividad_resolucion_minutos
            visto = resuelto.ultimo_acceso_en
            if visto is not None and datetime.now(UTC) - visto <= timedelta(minutes=minutos):
                return
            base = resuelto.contexto
            contexto = ContextoC7(
                empresa_id=None,
                usuario_id=resuelto.usuario_id,
                rol=RolContexto.USUARIO,
                sucursal_ids=TODAS,
                acceso_soporte_id=None,
                es_plataforma=False,
                actor_tipo=base.actor_tipo,
                solicitud_id=base.solicitud_id,
            )
            async with adaptador.sesion_de_empresa(app.state.motores.api, contexto) as sesion:
                await sesion.execute(_ACTUALIZAR, {"minutos": minutos})
        except Exception as error:  # noqa: BLE001 -- el último acceso no puede cambiar una respuesta que ya salió
            _REGISTRO.error("No se pudo actualizar el último acceso (%s).", type(error).__name__)
            capturar_excepcion(error, resuelto.contexto.solicitud_id)
