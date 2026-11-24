"""El turno de Abastín, igual para cualquier proveedor de IA: bucle de herramientas, filtro de cifras y límite de vueltas.

Cada proveedor (`adaptadores/claude`, `adaptadores/gemini`) solo traduce su formato: abre una charla, pide un turno y recibe los
resultados de las herramientas. Las reglas viven aquí, una sola vez, y nadie puede saltárselas. Cada herramienta la corre
quien llama, en su propia transacción: aquí no se toca la base.
"""

import json
import re
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Literal, Protocol

MAX_VUELTAS: Final = 6
"""Vueltas de herramientas por pregunta: acota el gasto si el modelo no termina."""

Ejecutar = Callable[[str, dict[str, Any]], Awaitable[Any]]


@dataclass(frozen=True)
class Llamada:
    """Lo que costó una llamada al modelo, para `consumo_ia` (07 RF-BD-016). `tokens_entrada` no incluye los de caché."""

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


@dataclass(frozen=True)
class Pedido:
    """Una herramienta que pide el modelo. Con `error` no se ejecuta: el modelo recibe el error y puede corregirse."""

    id: str | None
    nombre: str
    entrada: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


@dataclass(frozen=True)
class Turno:
    """Lo que respondió el modelo en una llamada, ya sin el formato del proveedor."""

    tipo: Literal["final", "herramientas", "bloqueada", "vacia"]
    llamada: Llamada
    texto: str = ""
    pedidos: tuple[Pedido, ...] = ()


class Charla(Protocol):
    async def pedir(self) -> Turno: ...

    def entregar(self, resultados: Sequence[tuple[Pedido, str]]) -> None:
        """Los resultados del último turno, cada uno en JSON, en el orden en que se pidieron."""
        ...


class ProveedorIA(Protocol):
    def abrir(self, sistema: str, herramientas: list[dict[str, Any]], mensajes: list[dict[str, Any]]) -> Charla: ...


class IANoDisponibleError(Exception):
    """La IA no respondió. `motivo` es un texto para la persona; nunca lleva la clave ni el detalle del proveedor.

    `llamadas`: las que sí respondieron antes de la falla; ya se pagaron, así que cuentan en el tope (05 RF-ABA-090.CA1).
    """

    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo
        self.llamadas: tuple[Llamada, ...] = ()


CON_DEMANDA: Final = "Abastín está con mucha demanda. Prueba de nuevo en un rato."
SIN_CONEXION: Final = "Abastín no pudo responder ahora. Prueba de nuevo en un rato."
FALLO: Final = "Abastín no pudo responder esta vez. Prueba de nuevo en un rato."
NEGATIVA: Final = "No puedo ayudarte con eso. Pregúntame por tus sugerencias, productos u órdenes."
VACIA: Final = "No pude armar una respuesta completa. ¿Me lo preguntas de otra forma?"
ENREDADO: Final = "Me enredé revisando tus datos. ¿Me lo preguntas de otra forma?"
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


async def conversar(
    proveedor: ProveedorIA,
    sistema: str,
    herramientas: list[dict[str, Any]],
    mensajes: list[dict[str, Any]],
    ejecutar: Ejecutar,
) -> Respuesta:
    """Corre el bucle de herramientas hasta que el modelo termina. Devuelve el texto final y las herramientas que usó.

    Si el texto final trae una cifra que no vino de una herramienta ni de la persona, se reemplaza por `RESPUESTA_SEGURA`.
    """
    charla = proveedor.abrir(sistema, herramientas, mensajes)
    usadas: list[str] = []
    llamadas: list[Llamada] = []
    datos: list[Any] = []
    for _ in range(MAX_VUELTAS):
        try:
            turno = await charla.pedir()
        except IANoDisponibleError as error:
            error.llamadas = tuple(llamadas)
            raise
        llamadas.append(turno.llamada)
        if turno.tipo != "herramientas":
            texto = {"bloqueada": NEGATIVA, "vacia": VACIA}.get(turno.tipo, turno.texto)
            if turno.tipo == "final" and cifras_sin_respaldo(texto, datos, mensajes):
                texto = RESPUESTA_SEGURA
            return Respuesta(texto, tuple(usadas), tuple(llamadas))
        resultados: list[tuple[Pedido, str]] = []
        for pedido in turno.pedidos:
            if pedido.error is not None:
                # No entra en `datos`: lo que inventa el modelo en una llamada inválida nunca respalda una cifra.
                resultados.append((pedido, json.dumps({"error": pedido.error}, ensure_ascii=False)))
                continue
            usadas.append(pedido.nombre)
            contenido = json.dumps(await ejecutar(pedido.nombre, pedido.entrada), ensure_ascii=False, default=str)
            datos.append(json.loads(contenido))
            resultados.append((pedido, contenido))
        charla.entregar(resultados)
    return Respuesta(ENREDADO, tuple(usadas), tuple(llamadas))
