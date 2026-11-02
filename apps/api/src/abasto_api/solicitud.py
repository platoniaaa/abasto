"""Identificador de solicitud: la cabecera `X-Abasto-Solicitud` y su variable de contexto (decisión 12 del plan).

El mismo id viaja en la respuesta, en `error.traza_id` (07 RF-API-003.CA1) y, desde la Tarea 13, en el registro y en el monitoreo.
"""

from contextvars import ContextVar
from uuid import UUID, uuid4

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CABECERA_SOLICITUD = "X-Abasto-Solicitud"

solicitud_actual: ContextVar[str] = ContextVar("solicitud_actual")
"""El id de la solicitud en curso. No tiene valor fuera de una solicitud (`.get()` lanza `LookupError`)."""


def solicitud_o_nueva() -> str:
    """El id de la solicitud en curso; si no hay ninguna (fuera del middleware), un uuid4 nuevo."""
    return solicitud_actual.get(None) or str(uuid4())


def _uuid_canonico(texto: str) -> str | None:
    """El UUID escrito de forma canónica (minúsculas, con guiones), o `None` si `texto` no es un UUID."""
    try:
        return str(UUID(texto))
    except ValueError:
        return None


class MiddlewareSolicitud:
    """Middleware ASGI del id de solicitud: usa `X-Abasto-Solicitud` si es un UUID válido (si no, genera uno).

    Lo fija en `solicitud_actual` y lo devuelve en la respuesta.

    No restablece la variable al terminar: el `ServerErrorMiddleware` de Starlette, que está afuera de éste, arma la respuesta
    de un error no previsto cuando la excepción ya salió y necesita ver el id. Cada solicitud corre en su propia tarea (su propia
    copia del contexto) y vuelve a fijarlo al empezar.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        nombre = CABECERA_SOLICITUD.lower().encode("latin-1")
        recibido = next((valor.decode("latin-1") for clave, valor in scope["headers"] if clave == nombre), "")
        solicitud_id = _uuid_canonico(recibido) or str(uuid4())
        solicitud_actual.set(solicitud_id)

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start":
                MutableHeaders(scope=mensaje)[CABECERA_SOLICITUD] = solicitud_id
            await send(mensaje)

        await self.app(scope, receive, enviar)
