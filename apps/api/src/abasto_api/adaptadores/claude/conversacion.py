"""Conversación con Claude y bucle de herramientas, con el SDK oficial (`anthropic`).

La clave se lee de `ANTHROPIC_API_KEY` en el entorno y nunca se escribe en ningún lado. Cada herramienta la ejecuta quien llama,
en su propia transacción: aquí no se toca la base.
"""

import json
import os
import re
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


NO_DISPONIBLE: Final = "Abastín no está disponible por ahora. El resto de Abasto funciona igual; prueba de nuevo más tarde."
"""Para la persona: nunca nombra la clave, el proveedor ni el modelo (el detalle va al registro del servidor)."""

RESPUESTA_SEGURA: Final = (
    "Prefiero no darte una cifra que no pude comprobar con los datos de Abasto. "
    "Revisa el número en Sugerencias u Órdenes, o pregúntame de otra forma."
)
"""Reemplaza el texto del modelo con una cifra sin respaldo en las herramientas o la persona: Abasto calcula, Abastín conversa."""

_CIFRA: Final = re.compile(r"\d(?:[\d.,]*\d)?")
_LIBRES: Final = frozenset(float(n) for n in range(11))
"""Conteos y ordinales chicos («2 órdenes», «paso 3»): no son cifras del motor que se puedan inventar con daño."""


def _a_numero(token: str) -> set[float]:
    """Las lecturas posibles de una cifra escrita: chilena (12.500 y 12,5) o con punto decimal (12.5, la de JSON)."""
    lecturas: set[float] = set()
    for miles, decimal in ((".", ","), (",", ".")):
        try:
            lecturas.add(float(token.replace(miles, "").replace(decimal, ".")))
        except ValueError:
            continue
    return lecturas


def cifras(texto: str) -> set[float]:
    """Todas las cifras de un texto, en todas sus lecturas posibles."""
    return {n for token in _CIFRA.findall(texto) for n in _a_numero(token)}


def _cifras_de_datos(valor: Any, salida: set[float]) -> None:
    if isinstance(valor, bool) or valor is None:
        return
    if isinstance(valor, int | float):
        salida.add(float(valor))
    elif isinstance(valor, dict):
        for v in valor.values():
            _cifras_de_datos(v, salida)
        salida.add(float(len(valor)))
    elif isinstance(valor, list | tuple):
        for v in valor:
            _cifras_de_datos(v, salida)
        salida.add(float(len(valor)))
    else:
        salida |= cifras(str(valor))


def _comprobada(n: float, permitidas: set[float]) -> bool:
    if n in _LIBRES or n in permitidas:
        return True
    return any(abs(n - p) < 0.051 or abs(n - round(p)) < 0.001 for p in permitidas)


def cifras_sin_respaldo(texto: str, datos: Sequence[Any], mensajes: Sequence[dict[str, Any]]) -> list[str]:
    """Las cifras del texto que no salen de los datos de las herramientas ni de lo que escribió la persona."""
    permitidas: set[float] = set()
    for d in datos:
        _cifras_de_datos(d, permitidas)
    for m in mensajes:
        if m.get("role") == "user" and isinstance(m.get("content"), str):
            permitidas |= cifras(m["content"])
    return [t for t in _CIFRA.findall(texto) if not any(_comprobada(n, permitidas) for n in _a_numero(t))]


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
        raise ClaudeNoDisponibleError(NO_DISPONIBLE) from error
    except anthropic.RateLimitError as error:
        raise ClaudeNoDisponibleError("Abastín está con mucha demanda. Prueba de nuevo en un rato.") from error
    except anthropic.APIConnectionError as error:
        raise ClaudeNoDisponibleError("Abastín no pudo responder ahora. Prueba de nuevo en un rato.") from error
    except anthropic.APIStatusError as error:
        raise ClaudeNoDisponibleError("Abastín no pudo responder esta vez. Prueba de nuevo en un rato.") from error


async def conversar(
    cliente: ClienteClaude,
    sistema: str,
    herramientas: list[dict[str, Any]],
    mensajes: list[dict[str, Any]],
    ejecutar: Ejecutar,
) -> Respuesta:
    """Corre el bucle de herramientas hasta que Claude termina. Devuelve el texto final y las herramientas que usó.

    Si el texto final trae una cifra que no vino de una herramienta ni de la persona, se reemplaza por `RESPUESTA_SEGURA`.
    """
    historia = list(mensajes)
    usadas: list[str] = []
    llamadas: list[Llamada] = []
    datos: list[Any] = []
    for _ in range(MAX_VUELTAS):
        respuesta = await _pedir(cliente, sistema, herramientas, historia)
        llamadas.append(_llamada(respuesta))
        if respuesta.stop_reason == "refusal":
            texto = "No puedo ayudarte con eso. Pregúntame por tus sugerencias, productos u órdenes."
            return Respuesta(texto, tuple(usadas), tuple(llamadas))
        if respuesta.stop_reason != "tool_use":
            texto = _texto(respuesta.content)
            if cifras_sin_respaldo(texto, datos, mensajes):
                texto = RESPUESTA_SEGURA
            return Respuesta(texto, tuple(usadas), tuple(llamadas))
        # El contenido vuelve completo: los bloques de razonamiento deben viajar sin cambios entre vueltas.
        historia.append({"role": "assistant", "content": respuesta.content})
        resultados = []
        for bloque in respuesta.content:
            if bloque.type != "tool_use":
                continue
            usadas.append(bloque.name)
            resultado = await ejecutar(bloque.name, dict(bloque.input))
            datos.append(json.loads(json.dumps(resultado, ensure_ascii=False, default=str)))
            contenido = json.dumps(resultado, ensure_ascii=False, default=str)
            resultados.append({"type": "tool_result", "tool_use_id": bloque.id, "content": contenido})
        historia.append({"role": "user", "content": resultados})
    return Respuesta("Me enredé revisando tus datos. ¿Me lo preguntas de otra forma?", tuple(usadas), tuple(llamadas))
