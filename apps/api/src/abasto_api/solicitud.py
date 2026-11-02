"""Identificador de solicitud: la cabecera `X-Abasto-Solicitud` y su variable de contexto (decisión 12 del plan).

El mismo id viaja en la respuesta, en `error.traza_id` (07 RF-API-003.CA1), en la línea de registro de la petición y en el
monitoreo (06 RF-OPS-004.CA2).
"""

import logging
import time
from contextvars import ContextVar
from uuid import UUID, uuid4

import sentry_sdk
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CABECERA_SOLICITUD = "X-Abasto-Solicitud"
RUTA_DESCONOCIDA = "(sin ruta)"

# Es el registrador de la pieza `api` (`obtener_registrador("api")`); `registros` importa este módulo y aquí no se puede importar.
_REGISTRO = logging.LoggerAdapter(logging.getLogger("abasto"), {"pieza": "api"}, merge_extra=True)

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


def ruta_de(scope: Scope) -> str:
    """La plantilla de la ruta que atendió la petición (`/api/v1/salud/{id}`), nunca la dirección concreta ni su consulta.

    FastAPI deja en `scope["route"]` la ruta relativa a su enrutador más interno (`/salud`): se le antepone el prefijo de la
    dirección pedida, que es literal, sin tocar los valores de los parámetros.
    """
    plantilla = getattr(scope.get("route"), "path", None)
    if not isinstance(plantilla, str):
        return RUTA_DESCONOCIDA
    partes = str(scope.get("path", "")).split("/")
    tramos = plantilla.count("/")
    if ":path}" in plantilla or tramos == 0 or tramos > len(partes) - 1:
        return plantilla
    return "/".join(partes[:-tramos]) + plantilla


def _registrar_peticion(scope: Scope, estado: int, inicio: float, solicitud_id: str) -> None:
    """La línea de la petición: `resultado` es `ok` bajo 400, `rechazado` en 4xx y `error` desde 500 (o sin respuesta)."""
    if 0 < estado < 400:
        resultado = "ok"
    elif 400 <= estado < 500:
        resultado = "rechazado"
    else:
        resultado = "error"
    _REGISTRO.log(
        logging.ERROR if resultado == "error" else logging.INFO,
        "petición",
        extra={
            "ruta": ruta_de(scope),
            "duracion_ms": int((time.perf_counter() - inicio) * 1000),
            "resultado": resultado,
            "solicitud_id": solicitud_id,
        },
    )


class MiddlewareSolicitud:
    """Middleware ASGI del id de solicitud: usa `X-Abasto-Solicitud` si es un UUID válido (si no, genera uno).

    Lo fija en `solicitud_actual` y lo devuelve en la respuesta.

    No restablece la variable al terminar: el `ServerErrorMiddleware` de Starlette, que está afuera de éste, arma la respuesta
    de un error no previsto cuando la excepción ya salió y necesita ver el id. Cada solicitud corre en su propia tarea (su propia
    copia del contexto) y vuelve a fijarlo al empezar.

    Al terminar escribe una línea de registro por petición (06 RF-OPS-004.CA1), también cuando la ruta falla sin respuesta.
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
        if sentry_sdk.is_initialized():
            sentry_sdk.get_isolation_scope().set_tag("solicitud_id", solicitud_id)
        estado = 0
        inicio = time.perf_counter()

        async def enviar(mensaje: Message) -> None:
            nonlocal estado
            if mensaje["type"] == "http.response.start":
                estado = mensaje["status"]
                MutableHeaders(scope=mensaje)[CABECERA_SOLICITUD] = solicitud_id
            await send(mensaje)

        try:
            await self.app(scope, receive, enviar)
        except Exception:
            estado = 500  # la respuesta la arma el ServerErrorMiddleware, que está afuera de éste
            raise
        finally:
            _registrar_peticion(scope, estado, inicio, solicitud_id)
