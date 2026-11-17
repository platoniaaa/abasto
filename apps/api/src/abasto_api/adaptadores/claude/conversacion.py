"""Conversación con Claude y bucle de herramientas, con el SDK oficial (`anthropic`).

La clave se lee de `ANTHROPIC_API_KEY` en el entorno y nunca se escribe en ningún lado. Cada herramienta la ejecuta quien llama,
en su propia transacción: aquí no se toca la base.
"""

import json
import os
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any, Final, Protocol

import anthropic

MODELO: Final = "claude-sonnet-5-5"
MAX_TOKENS: Final = 4096
MAX_VUELTAS: Final = 6
"""Vueltas de herramientas por pregunta: acota el gasto si el modelo no termina."""

Ejecutar = Callable[[str, dict[str, Any]], Awaitable[Any]]


class ClienteClaude(Protocol):
    """Lo que se usa del cliente: `messages.create`. Las pruebas pasan uno falso con la misma forma."""

    @property
    def messages(self) -> Any: ...


@dataclass(frozen=True)
class Llamada:
    """Lo que costó una llamada al modelo, para `consumo_ia` (07 RF-BD-016). Un cliente sin `usage` cuenta 0."""

    modelo: str
    tokens_entrada: int
    tokens_salida: int
    tokens_cache_lectura: int
    tokens_cache_escritura: int
    stop_reason: str | None
    id_solicitud: str | None


@dataclass(frozen=True)
class Respuesta:
    texto: str
    herramientas: tuple[str, ...]
    llamadas: tuple[Llamada, ...] = ()


def _llamada(respuesta: Any) -> Llamada:
    uso = getattr(respuesta, "usage", None)

    def tokens(nombre: str) -> int:
        return int(getattr(uso, nombre, 0) or 0)

    return Llamada(
        modelo=str(getattr(respuesta, "model", None) or MODELO),
        tokens_entrada=tokens("input_tokens"),
        tokens_salida=tokens("output_tokens"),
        tokens_cache_lectura=tokens("cache_read_input_tokens"),
        tokens_cache_escritura=tokens("cache_creation_input_tokens"),
        stop_reason=getattr(respuesta, "stop_reason", None),
        id_solicitud=getattr(respuesta, "id", None) if isinstance(getattr(respuesta, "id", None), str) else None,
    )


class ClaudeNoDisponibleError(Exception):
    """Claude no respondió. `motivo` es un texto para la persona; nunca lleva la clave ni el detalle del proveedor."""

    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


def hay_clave() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY", "").strip())


def crear_cliente() -> ClienteClaude:
    return anthropic.AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"].strip())


def _texto(contenido: Sequence[Any]) -> str:
    return "\n\n".join(b.text for b in contenido if b.type == "text").strip()


async def _pedir(cliente: ClienteClaude, sistema: str, herramientas: list[dict[str, Any]], mensajes: list[dict[str, Any]]) -> Any:
    try:
        return await cliente.messages.create(
            model=MODELO,
            max_tokens=MAX_TOKENS,
            system=sistema,
            tools=herramientas,
            messages=mensajes,
            output_config={"effort": "medium"},
        )
    except anthropic.AuthenticationError as error:
        raise ClaudeNoDisponibleError("La clave de Claude no es válida. Revisa ANTHROPIC_API_KEY.") from error
    except anthropic.RateLimitError as error:
        raise ClaudeNoDisponibleError("Abastin está con mucha demanda. Prueba de nuevo en un rato.") from error
    except anthropic.APIConnectionError as error:
        raise ClaudeNoDisponibleError("No pude conectarme con Claude. Prueba de nuevo en un rato.") from error
    except anthropic.APIStatusError as error:
        raise ClaudeNoDisponibleError("Claude no pudo responder esta vez. Prueba de nuevo en un rato.") from error


async def conversar(
    cliente: ClienteClaude,
    sistema: str,
    herramientas: list[dict[str, Any]],
    mensajes: list[dict[str, Any]],
    ejecutar: Ejecutar,
) -> Respuesta:
    """Corre el bucle de herramientas hasta que Claude termina. Devuelve el texto final y las herramientas que usó."""
    historia = list(mensajes)
    usadas: list[str] = []
    llamadas: list[Llamada] = []
    for _ in range(MAX_VUELTAS):
        respuesta = await _pedir(cliente, sistema, herramientas, historia)
        llamadas.append(_llamada(respuesta))
        if respuesta.stop_reason == "refusal":
            texto = "No puedo ayudarte con eso. Pregúntame por tus sugerencias, productos u órdenes."
            return Respuesta(texto, tuple(usadas), tuple(llamadas))
        if respuesta.stop_reason != "tool_use":
            return Respuesta(_texto(respuesta.content), tuple(usadas), tuple(llamadas))
        # El contenido vuelve completo: los bloques de razonamiento deben viajar sin cambios entre vueltas.
        historia.append({"role": "assistant", "content": respuesta.content})
        resultados = []
        for bloque in respuesta.content:
            if bloque.type != "tool_use":
                continue
            usadas.append(bloque.name)
            resultado = await ejecutar(bloque.name, dict(bloque.input))
            contenido = json.dumps(resultado, ensure_ascii=False, default=str)
            resultados.append({"type": "tool_result", "tool_use_id": bloque.id, "content": contenido})
        historia.append({"role": "user", "content": resultados})
    return Respuesta("Me enredé revisando tus datos. ¿Me lo preguntas de otra forma?", tuple(usadas), tuple(llamadas))
