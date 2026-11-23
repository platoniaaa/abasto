"""Idempotencia de las rutas que crean algo o cambian un estado (07 RF-API-005; decisiones T9-3 y T9-4 del plan de B1).

La web manda una clave (`Idempotency-Key`, un UUID) en cada solicitud "Idem" de 07 §3.12. Si la misma solicitud llega dos
veces, la
segunda devuelve el código y el cuerpo guardados de la primera, con `Idempotency-Replayed: true`, sin repetir el efecto.

Son tres transacciones: la clave `en_curso` (corta, propia y confirmada antes de la acción, hecha por la dependencia que devuelve
`con_idempotencia`), la acción (la de la ruta) y el cierre (`completada`, o borrado si la respuesta es 5xx), hecho por
`MiddlewareIdempotencia` antes de enviar el cuerpo. Se guarda el cuerpo, no las cabeceras: la repetición trae el mismo código y
cuerpo y el `ETag` recalculado del cuerpo, pero no `Location`. La idempotencia no reemplaza el control de estado: una clave nueva
sobre una entidad que ya no admite la acción da 409 `TRANSICION_NO_PERMITIDA` (CA6).
"""

import hashlib
import json
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Any, Final
from uuid import UUID

from fastapi import Depends, FastAPI, Header, Request, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from abasto_api.autenticacion.contexto import ContextoSolicitud
from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import ContextoC7, leer_claves_plataforma
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.registros import obtener_registrador
from abasto_api.revision_fila import CABECERA_IF_MATCH, RespuestaEditable

CABECERA_IDEMPOTENCIA: Final = "Idempotency-Key"
CABECERA_REPETIDA: Final = "Idempotency-Replayed"
CLAVE_VIGENCIA_HORAS: Final = "idempotencia_vigencia_horas"
_ESTADO_EN_STATE: Final = "idempotencia"
_ESTADO_HTTP_DE_FALLA: Final = 500

_REGISTRO = obtener_registrador("api")

_INSERTAR = text(
    "INSERT INTO abasto.clave_idempotencia (empresa_id, usuario_id, clave, metodo, ruta, hash_cuerpo, estado, vence_en) "
    "VALUES (app.empresa_actual(), app.usuario_actual(), :clave, :metodo, :ruta, :huella, 'en_curso', "
    "now() + make_interval(hours => CAST(:horas AS integer))) "
    "ON CONFLICT (usuario_id, clave) DO NOTHING RETURNING id"
)
_LEER = text(
    "SELECT id, empresa_id, metodo, ruta, hash_cuerpo, estado, codigo_http, respuesta, vence_en <= now() AS vencida "
    "FROM abasto.clave_idempotencia WHERE usuario_id = app.usuario_actual() AND clave = :clave"
)
_BORRAR = text("DELETE FROM abasto.clave_idempotencia WHERE id = :id")
_COMPLETAR = text(
    "UPDATE abasto.clave_idempotencia SET estado = 'completada', codigo_http = :codigo, respuesta = CAST(:cuerpo AS jsonb) "
    "WHERE id = :id"
)


@dataclass(frozen=True)
class ClaveRegistrada:
    """La clave que esta solicitud dejó `en_curso` y el contexto C7 con que se cierra."""

    id: UUID
    contexto: ContextoC7


class RespuestaRepetida(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 9
    """La clave ya estaba `completada` con la misma solicitud: se responde lo guardado sin ejecutar la ruta."""

    def __init__(self, codigo_http: int, respuesta: object) -> None:
        super().__init__(codigo_http)
        self.codigo_http = codigo_http
        self.respuesta = respuesta


def _canonico(cuerpo: bytes) -> object:
    """El cuerpo como JSON si lo es, como texto si no, o `None` si está vacío."""
    if not cuerpo:
        return None
    try:
        return json.loads(cuerpo)
    except ValueError:
        return cuerpo.decode("utf-8", errors="replace")


def hash_de_solicitud(cuerpo: bytes, if_match: str | None) -> str:
    """SHA-256 en hexadecimal del cuerpo canónico y del valor de `If-Match` (decisión T9-3).

    El cuerpo canónico es el JSON con las claves ordenadas y sin espacios (el texto crudo si no es JSON). El `If-Match` entra para
    que un 412 guardado no se repita cuando la web reintenta con la revisión nueva y la misma clave.
    """
    canonico = json.dumps(
        {"cuerpo": _canonico(cuerpo), "if_match": if_match}, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _abrir(motor: Any, contexto: ContextoC7) -> AbstractAsyncContextManager[AsyncSession]:
    """La sesión corta de la clave: de plataforma si el contexto lo es, y si no de empresa (o de la persona sin empresa)."""
    if contexto.es_plataforma:
        return adaptador.sesion_de_plataforma(motor, contexto)
    return adaptador.sesion_de_empresa(motor, contexto)


def _uuid_de(texto: str | None) -> str | None:
    if texto is None:
        return None
    try:
        return str(UUID(texto.strip()))
    except ValueError:
        return None


async def _registrar(request: Request, contexto: ContextoC7, clave: str, huella: str) -> UUID:
    """Deja la clave `en_curso` en una transacción corta y propia. Sin fila nueva, decide según la que ya existe."""
    motor = request.app.state.motores.api
    horas = int(Decimal(str((await leer_claves_plataforma(motor, [CLAVE_VIGENCIA_HORAS]))[CLAVE_VIGENCIA_HORAS])))
    parametros = {
        "clave": clave,
        "metodo": request.method,
        "ruta": request.url.path,
        "huella": huella,
        "horas": horas,
    }
    async with _abrir(motor, contexto) as sesion:
        for _intento in range(2):
            nueva = (await sesion.execute(_INSERTAR, parametros)).scalar_one_or_none()
            if nueva is not None:
                return UUID(str(nueva))
            existente = (await sesion.execute(_LEER, {"clave": clave})).mappings().first()
            if existente is None:  # la borraron entre el intento y la lectura
                continue
            if existente["vencida"]:  # vencida y aún sin purgar (la purga es de B3): se trata como nueva
                await sesion.execute(_BORRAR, {"id": existente["id"]})
                continue
            if (
                existente["empresa_id"] != contexto.empresa_id
                or existente["metodo"] != parametros["metodo"]
                or existente["ruta"] != parametros["ruta"]
                or existente["hash_cuerpo"] != huella
            ):
                raise ErrorAbasto(CodigoError.IDEMPOTENCIA_CONFLICTO)
            if existente["estado"] == "en_curso":
                raise ErrorAbasto(
                    CodigoError.IDEMPOTENCIA_EN_CURSO,
                    reintentar_en_segundos=request.app.state.claves.api_reintento_despues_segundos,
                )
            raise RespuestaRepetida(int(existente["codigo_http"]), existente["respuesta"])
    raise ErrorAbasto(
        CodigoError.IDEMPOTENCIA_EN_CURSO, reintentar_en_segundos=request.app.state.claves.api_reintento_despues_segundos
    )


def con_idempotencia(
    dependencia_contexto: Callable[..., Awaitable[ContextoSolicitud | ContextoC7]],
) -> Callable[..., Awaitable[ClaveRegistrada]]:
    """La dependencia de una ruta "Idem": exige `Idempotency-Key`, deja la clave `en_curso` o repite la respuesta guardada.

    Se usa como `Depends(con_idempotencia(contexto_de_empresa))`; acepta las dependencias de contexto que devuelven
    `ContextoSolicitud` (Tarea 8) y las que ya devuelven el C7. Va después de `exigir_if_match` (RF-API-007.CA1: ambos son el
    tramo de encabezados, 428), así que un 428 de `If-Match` no deja una clave guardada. La función devuelta lleva
    `es_control_idempotencia = True`.
    """

    async def control(
        request: Request,
        identidad: Annotated[ContextoSolicitud | ContextoC7, Depends(dependencia_contexto)],
        clave: Annotated[str | None, Header(alias=CABECERA_IDEMPOTENCIA)] = None,
    ) -> ClaveRegistrada:
        contexto = identidad.contexto if isinstance(identidad, ContextoSolicitud) else identidad
        clave_canonica = _uuid_de(clave)
        if clave_canonica is None:
            raise ErrorAbasto(CodigoError.IDEMPOTENCIA_REQUERIDA)
        huella = hash_de_solicitud(await request.body(), request.headers.get(CABECERA_IF_MATCH))
        registrada = ClaveRegistrada(id=await _registrar(request, contexto, clave_canonica, huella), contexto=contexto)
        setattr(request.state, _ESTADO_EN_STATE, registrada)
        return registrada

    control.es_control_idempotencia = True  # type: ignore[attr-defined]
    return control


async def _responder_repeticion(_request: Request, exc: Exception) -> Response:
    assert isinstance(exc, RespuestaRepetida)
    cabeceras = {CABECERA_REPETIDA: "true"}
    if exc.codigo_http == 204 or exc.respuesta is None:
        return Response(status_code=exc.codigo_http, headers=cabeceras)
    return RespuestaEditable(exc.respuesta, status_code=exc.codigo_http, headers=cabeceras)


class MiddlewareIdempotencia:
    """Middleware ASGI que cierra la clave de la solicitud antes de enviar su respuesta.

    Si la dependencia dejó una clave `en_curso` (está en `scope["state"]`), junta el inicio y el cuerpo de la respuesta y,
    antes de
    enviarlos, la marca `completada` con el código y el cuerpo, o la borra si el código es 5xx. Si la aplicación lanza una
    excepción, borra la clave y la relanza. Si su propia escritura falla, lo registra, lo manda al monitoreo y responde igual
    (decisión T9-4); la clave queda `en_curso` hasta su vencimiento.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        estado: dict[str, Any] = scope.setdefault("state", {})
        inicio: Message | None = None
        cuerpos: list[bytes] = []
        cerrada = False

        async def enviar(mensaje: Message) -> None:
            nonlocal inicio, cerrada
            registrada: ClaveRegistrada | None = estado.get(_ESTADO_EN_STATE)
            if mensaje["type"] == "http.response.start" and registrada is not None:
                inicio = mensaje
                return
            if inicio is not None and registrada is not None and mensaje["type"] == "http.response.body":
                cuerpos.append(mensaje.get("body", b""))
                if mensaje.get("more_body", False):
                    return
                cuerpo = b"".join(cuerpos)
                await self._cerrar(scope, registrada, int(inicio["status"]), cuerpo)
                cerrada = True
                await send(inicio)
                await send({"type": "http.response.body", "body": cuerpo})
                return
            await send(mensaje)

        try:
            await self.app(scope, receive, enviar)
        except Exception:
            registrada = estado.get(_ESTADO_EN_STATE)
            if registrada is not None and not cerrada:
                await self._borrar(scope, registrada)
            raise

    async def _cerrar(self, scope: Scope, registrada: ClaveRegistrada, codigo: int, cuerpo: bytes) -> None:
        """Marca la clave `completada` con el código y el cuerpo, o la borra si fue una falla del servidor (5xx)."""
        if codigo >= _ESTADO_HTTP_DE_FALLA:
            await self._borrar(scope, registrada)
            return
        guardado = _json_o_nada(cuerpo)
        try:
            async with _abrir(scope["app"].state.motores.api, registrada.contexto) as sesion:
                await sesion.execute(_COMPLETAR, {"id": registrada.id, "codigo": codigo, "cuerpo": guardado})
        except Exception as error:  # noqa: BLE001 -- cerrar la clave no puede impedir que la persona reciba su respuesta
            _REGISTRO.error(f"no se pudo cerrar la clave de idempotencia ({type(error).__name__})")
            capturar_excepcion(error)

    async def _borrar(self, scope: Scope, registrada: ClaveRegistrada) -> None:
        """Borra la clave para que el reintento ejecute la acción."""
        try:
            async with _abrir(scope["app"].state.motores.api, registrada.contexto) as sesion:
                await sesion.execute(_BORRAR, {"id": registrada.id})
        except Exception as error:  # noqa: BLE001 -- ver `_cerrar`
            _REGISTRO.error(f"no se pudo borrar la clave de idempotencia ({type(error).__name__})")
            capturar_excepcion(error)


def _json_o_nada(cuerpo: bytes) -> str | None:
    """El cuerpo como texto JSON para la columna `jsonb`; `None` si está vacío o no es JSON."""
    if not cuerpo:
        return None
    try:
        json.loads(cuerpo)
    except ValueError:
        return None
    return cuerpo.decode("utf-8")


def registrar_idempotencia(app: FastAPI) -> None:
    """Agrega el manejador de `RespuestaRepetida` y `MiddlewareIdempotencia`.

    Se llama justo después de `registrar_manejadores` y antes de agregar `GuardaDeRol`, para que sea el más interno de los
    middlewares propios (el último que se agrega queda por fuera).
    """
    app.add_exception_handler(RespuestaRepetida, _responder_repeticion)
    app.add_middleware(MiddlewareIdempotencia)
