"""Conversación con Claude, con el SDK oficial (`anthropic`): traduce su formato al de `abastin/ia.py`, que lleva el bucle.

La clave se lee de `ANTHROPIC_API_KEY` en el entorno y nunca se escribe en ningún lado.
"""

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


class ClienteClaude(Protocol):
    """Lo que se usa del cliente: `messages.create`. Las pruebas pasan uno falso con la misma forma."""

    @property
    def messages(self) -> Any: ...


def _llamada(respuesta: Any, modelo: str) -> Llamada:
    """Un cliente sin `usage` (los falsos de las pruebas) cuenta 0."""
    uso = getattr(respuesta, "usage", None)

    def tokens(nombre: str) -> int:
        return int(getattr(uso, nombre, 0) or 0)

    return Llamada(
        modelo=str(getattr(respuesta, "model", None) or modelo),
        tokens_entrada=tokens("input_tokens"),
        tokens_salida=tokens("output_tokens"),
        tokens_cache_lectura=tokens("cache_read_input_tokens"),
        tokens_cache_escritura=tokens("cache_creation_input_tokens"),
        stop_reason=getattr(respuesta, "stop_reason", None),
        id_solicitud=getattr(respuesta, "id", None) if isinstance(getattr(respuesta, "id", None), str) else None,
    )


def crear_cliente(clave: str) -> ClienteClaude:
    return anthropic.AsyncAnthropic(api_key=clave)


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

    async def _enviar(self) -> Any:
        try:
            return await self._cliente.messages.create(
                model=self._modelo,
                max_tokens=MAX_TOKENS,
                system=self._sistema,
                tools=self._herramientas,
                messages=self._historia,
                output_config={"effort": "medium"},
            )
        except anthropic.AuthenticationError as error:
            raise IANoDisponibleError(NO_DISPONIBLE) from error
        except anthropic.RateLimitError as error:
            raise IANoDisponibleError(CON_DEMANDA) from error
        except anthropic.APIConnectionError as error:
            raise IANoDisponibleError(SIN_CONEXION) from error
        except anthropic.APIStatusError as error:
            raise IANoDisponibleError(FALLO) from error

    async def pedir(self) -> Turno:
        respuesta = await self._enviar()
        llamada = _llamada(respuesta, self._modelo)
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
