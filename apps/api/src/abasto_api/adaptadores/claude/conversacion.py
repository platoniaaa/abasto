"""Conversación con Claude, con el SDK oficial (`anthropic`): traduce su formato al de `abastin/ia.py`, que lleva el bucle.

La clave se lee de `ANTHROPIC_API_KEY` en el entorno y nunca se escribe en ningún lado.
"""

import json
from collections.abc import Sequence
from typing import Any, Final, Protocol

import anthropic

from abasto_api.abastin import ia
from abasto_api.abastin.ia import (
    CON_DEMANDA,
    FALLO,
    NO_DISPONIBLE,
    RESPUESTA_SEGURA,
    SIN_CONEXION,
    Ejecutar,
    IANoDisponibleError,
    Llamada,
    Pedido,
    Respuesta,
    Turno,
    cifras_sin_respaldo,
)

__all__ = ["MODELO", "RESPUESTA_SEGURA", "ClienteClaude", "ProveedorClaude", "cifras_sin_respaldo", "conversar"]

MODELO: Final = "claude-sonnet-5-5"
MODELOS: Final = frozenset({MODELO, "claude-opus-5-5"})
"""Los que acepta `ABASTO_IA_MODELO`: con precio oficial verificado (docs/operacion/verificaciones-arranque.md, 4-CLAUDE)."""
MAX_TOKENS: Final = 4096
SEGUNDOS_ESPERA: Final = 90
_SIN_ENVIAR: Final = frozenset({"ConnectError", "ConnectTimeout", "PoolTimeout", "UnsupportedProtocol"})
"""Por nombre: el SDK trae su propia copia del cliente HTTP (`httpx2`), que la API no declara.
Fallas anteriores a enviar la petición: no se cobran. Cualquier otra (esperando la respuesta, cortada) pudo cobrarse."""


class ClienteClaude(Protocol):
    """Lo que se usa del cliente: `messages.create`. Las pruebas pasan uno falso con la misma forma."""

    @property
    def messages(self) -> Any: ...


def _llamada(respuesta: Any, maxima: Llamada) -> Llamada:
    """El uso informado. Sin uso de entrada o de salida, esa parte se cuenta al máximo, nunca cero."""
    uso = getattr(respuesta, "usage", None)

    def tokens(nombre: str) -> int:
        valor = getattr(uso, nombre, None)
        return valor if isinstance(valor, int) and not isinstance(valor, bool) and valor > 0 else 0

    entrada, lectura, escritura = (tokens(n) for n in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    sin_entrada = entrada + lectura + escritura == 0
    return Llamada(
        modelo=str(getattr(respuesta, "model", None) or maxima.modelo),
        tokens_entrada=maxima.tokens_entrada if sin_entrada else entrada,
        tokens_salida=maxima.tokens_salida if sin_entrada else tokens("output_tokens") or maxima.tokens_salida,
        tokens_cache_lectura=lectura,
        tokens_cache_escritura=escritura,
        stop_reason=getattr(respuesta, "stop_reason", None),
        id_solicitud=getattr(respuesta, "id", None) if isinstance(getattr(respuesta, "id", None), str) else None,
    )


def crear_cliente(clave: str) -> ClienteClaude:
    """Sin los reintentos del SDK: los hace `ia.conversar`, que aparta del tope cada intento y solo repite lo que no se cobró."""
    return anthropic.AsyncAnthropic(api_key=clave, max_retries=0, timeout=SEGUNDOS_ESPERA)


def _plano(objeto: Any) -> Any:
    """Los bloques que devuelve el SDK (pydantic) o un cliente falso, para medir lo que se enviará."""
    if hasattr(objeto, "model_dump"):
        return objeto.model_dump(mode="json")
    return vars(objeto) if hasattr(objeto, "__dict__") else str(objeto)


def _motivo(error: anthropic.APIError) -> str:
    if isinstance(error, anthropic.AuthenticationError | anthropic.PermissionDeniedError):
        return NO_DISPONIBLE
    if isinstance(error, anthropic.RateLimitError):
        return CON_DEMANDA
    return SIN_CONEXION if isinstance(error, anthropic.APIConnectionError) else FALLO


def _pasajera(error: anthropic.APIError) -> bool:
    """Sin conexión, demasiadas solicitudes (429) o Claude ocupado o caído (529 y demás 5xx)."""
    if isinstance(error, anthropic.APIStatusError):
        return error.status_code == 429 or error.status_code >= 500
    return isinstance(error, anthropic.APIConnectionError)


def _pudo_cobrarse(error: anthropic.APIError) -> bool:
    """Un código de error no se cobra; una conexión que se perdió después de enviar, o una respuesta ilegible, quizás sí."""
    if isinstance(error, anthropic.APIConnectionError):
        return type(error.__cause__).__name__ not in _SIN_ENVIAR
    return not isinstance(error, anthropic.APIStatusError)


def _texto(contenido: Sequence[Any]) -> str:
    return "\n\n".join(b.text for b in contenido if b.type == "text").strip()


class _CharlaClaude:
    def __init__(
        self,
        cliente: ClienteClaude,
        modelo: str,
        sistema: str,
        herramientas: list[dict[str, Any]],
        mensajes: list[dict[str, Any]],
    ) -> None:
        self._cliente = cliente
        self._modelo = modelo
        self._sistema = sistema
        self._herramientas = herramientas
        self._historia = list(mensajes)

    def maxima(self) -> Llamada:
        enviado = {"system": self._sistema, "tools": self._herramientas, "messages": self._historia}
        contenido = json.dumps(enviado, ensure_ascii=False, default=_plano).encode()
        return Llamada(self._modelo, len(contenido), MAX_TOKENS, 0, 0, None, None)

    async def _enviar(self, maxima: Llamada) -> Any:
        try:
            return await self._cliente.messages.create(
                model=self._modelo,
                max_tokens=MAX_TOKENS,
                system=self._sistema,
                tools=self._herramientas,
                messages=self._historia,
                output_config={"effort": "medium"},
            )
        except anthropic.APIError as error:
            cobrada = maxima if _pudo_cobrarse(error) else None
            falla = IANoDisponibleError(_motivo(error), cobrada, reintentable=_pasajera(error))
        raise falla  # fuera del `except`: el error del SDK lleva la petición con la clave y no queda como contexto

    async def pedir(self) -> Turno:
        maxima = self.maxima()
        respuesta = await self._enviar(maxima)
        llamada = _llamada(respuesta, maxima)
        if respuesta.stop_reason == "refusal":
            return Turno("bloqueada", llamada)
        if respuesta.stop_reason != "tool_use":
            return Turno("final", llamada, texto=_texto(respuesta.content))
        # El contenido vuelve completo: los bloques de razonamiento deben viajar sin cambios entre vueltas.
        self._historia.append({"role": "assistant", "content": respuesta.content})
        pedidos = tuple(Pedido(b.id, b.name, dict(b.input)) for b in respuesta.content if b.type == "tool_use")
        return Turno("herramientas", llamada, pedidos=pedidos)

    def entregar(self, resultados: Sequence[tuple[Pedido, str]]) -> None:
        contenido = [{"type": "tool_result", "tool_use_id": p.id, "content": c} for p, c in resultados]
        self._historia.append({"role": "user", "content": contenido})


class ProveedorClaude:
    def __init__(self, cliente: ClienteClaude, modelo: str = MODELO) -> None:
        self._cliente = cliente
        self._modelo = modelo

    def abrir(self, sistema: str, herramientas: list[dict[str, Any]], mensajes: list[dict[str, Any]]) -> ia.Charla:
        return _CharlaClaude(self._cliente, self._modelo, sistema, herramientas, mensajes)


async def conversar(
    cliente: ClienteClaude,
    sistema: str,
    herramientas: list[dict[str, Any]],
    mensajes: list[dict[str, Any]],
    ejecutar: Ejecutar,
) -> Respuesta:
    """`ia.conversar` con un cliente de Claude."""
    return await ia.conversar(ProveedorClaude(cliente), sistema, herramientas, mensajes, ejecutar)
