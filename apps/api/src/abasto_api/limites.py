"""Límite de tamaño del cuerpo de una solicitud (06 RF-SEG-018.CA4)."""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from abasto_api.errores import CodigoError, ErrorAbasto, cuerpo_de_error
from abasto_api.errores.catalogo import ESTADO_HTTP
from abasto_api.errores.manejadores import CUERPO_MAX_MB
from abasto_api.solicitud import CABECERA_SOLICITUD, solicitud_o_nueva

CUERPO_MAX_BYTES = 1_048_576
"""Tamaño máximo de un cuerpo: 1 MB (`CUERPO_MAX_MB` en los manejadores es el mismo valor, en MB)."""


class CuerpoDemasiadoGrande(Exception):  # noqa: N818 -- el nombre dice lo que pasó, no es un error de la API
    """Lanzada desde `receive` cuando el flujo real supera `CUERPO_MAX_BYTES` con un `Content-Length` que decía menos."""


def _respuesta_413() -> JSONResponse:
    traza_id = solicitud_o_nueva()
    error = ErrorAbasto(CodigoError.ARCHIVO_DEMASIADO_GRANDE, detalle={"maximo_mb": CUERPO_MAX_MB})
    return JSONResponse(
        cuerpo_de_error(error, traza_id), status_code=ESTADO_HTTP[error.codigo], headers={CABECERA_SOLICITUD: traza_id}
    )


def _cabecera(scope: Scope, nombre: bytes) -> bytes | None:
    return next((valor for clave, valor in scope["headers"] if clave == nombre), None)


class LimiteCuerpo:
    """Middleware ASGI: responde 413 `ARCHIVO_DEMASIADO_GRANDE` a un cuerpo de más de `CUERPO_MAX_BYTES`.

    Cuenta el `Content-Length` (rechaza sin leer nada) y los bytes reales del flujo. Una solicitud sin `Content-Length` pero con
    `Transfer-Encoding` (el cuerpo viene en trozos) se lee antes de llegar a la aplicación, con tope de `CUERPO_MAX_BYTES + 1`
    bytes en memoria, porque la ruta puede responder sin leer el cuerpo y entonces nadie lo contaría. Va dentro de
    `MiddlewareSolicitud`, para que el 413 lleve el id de la solicitud.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        declarado = _cabecera(scope, b"content-length")
        if declarado is not None:
            if declarado.isdigit() and int(declarado) > CUERPO_MAX_BYTES:
                await _respuesta_413()(scope, receive, send)
                return
            await self._pasar_contando(scope, receive, send)
            return
        if _cabecera(scope, b"transfer-encoding") is not None:
            await self._leer_y_pasar(scope, receive, send)
            return
        await self.app(scope, receive, send)

    async def _pasar_contando(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Entrega el flujo a la aplicación contando los bytes; si se pasa del tope, lo que lee la aplicación es un 413."""
        recibidos = 0
        respondiendo = False

        async def enviar(mensaje: Message) -> None:
            nonlocal respondiendo
            respondiendo = respondiendo or mensaje["type"] == "http.response.start"
            await send(mensaje)

        async def contar() -> Message:
            nonlocal recibidos
            mensaje = await receive()
            if mensaje["type"] == "http.request":
                recibidos += len(mensaje.get("body", b""))
                if recibidos > CUERPO_MAX_BYTES:
                    raise CuerpoDemasiadoGrande
            return mensaje

        try:
            await self.app(scope, contar, enviar)
        except CuerpoDemasiadoGrande:
            if respondiendo:  # ya empezó otra respuesta: no se puede reemplazar
                raise
            await _respuesta_413()(scope, receive, send)

    async def _leer_y_pasar(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Lee el cuerpo en trozos: si pasa de `CUERPO_MAX_BYTES` responde 413; si no, lo reenvía a la aplicación."""
        mensajes: list[Message] = []
        total = 0
        while True:
            mensaje = await receive()
            if mensaje["type"] != "http.request":  # el cliente se fue antes de terminar de enviar
                return
            mensajes.append(mensaje)
            total += len(mensaje.get("body", b""))
            if total > CUERPO_MAX_BYTES:
                await _respuesta_413()(scope, receive, send)
                return
            if not mensaje.get("more_body", False):
                break

        pendientes = iter(mensajes)

        async def reenviar() -> Message:
            return next(pendientes, None) or await receive()

        await self.app(scope, reenviar, send)
