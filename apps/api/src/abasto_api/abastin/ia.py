"""El turno de Abastín, igual para cualquier proveedor de IA: bucle de herramientas, filtro de cifras y límite de vueltas.

Cada proveedor (`adaptadores/claude`, `adaptadores/gemini`) solo traduce su formato: abre una charla, pide un turno y recibe los
resultados de las herramientas. Las reglas viven aquí, una sola vez, y nadie puede saltárselas. Cada herramienta la corre
quien llama, en su propia transacción: aquí no se toca la base.
"""

import asyncio
import json
import re
from collections.abc import Awaitable, Callable, Coroutine, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Literal, Protocol

MAX_VUELTAS: Final = 6
"""Vueltas de herramientas por pregunta: acota el gasto si el modelo no termina."""
MAX_HERRAMIENTAS_VUELTA: Final = 4
MAX_HERRAMIENTAS: Final = 12
"""Herramientas que corren por vuelta y por pregunta; las que sobran vuelven al modelo con un error, sin correr."""
ESPERAS_REINTENTO: Sequence[float] = (1, 3)
"""Segundos antes de cada reintento de una falla pasajera y no cobrada (sin conexión, proveedor ocupado), dentro del plazo."""
PLAZO_SEGUNDOS: float = 180
"""Todo el turno: proveedor y herramientas. Menor que la vigencia de la reserva del tope (`conversaciones`), con margen para
guardar."""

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
    sin_presupuesto: bool = False
    """No quedaba tope para la vuelta siguiente: no se llamó y no hay texto."""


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
    def maxima(self) -> Llamada:
        """Lo más que puede costar la próxima llamada: un token por byte que se enviará y toda la salida permitida."""
        ...

    async def pedir(self) -> Turno: ...

    def entregar(self, resultados: Sequence[tuple[Pedido, str]]) -> None:
        """Los resultados del último turno, cada uno en JSON, en el orden en que se pidieron."""
        ...


class ProveedorIA(Protocol):
    def abrir(self, sistema: str, herramientas: list[dict[str, Any]], mensajes: list[dict[str, Any]]) -> Charla: ...


class Libreta(Protocol):
    """El tope de la empresa, visto por el turno."""

    async def apartar(self, maxima: Llamada) -> bool:
        """Reserva el costo de `maxima` antes de llamar; `False` = no cabe en el tope y no se llama."""
        ...

    async def anotar(self, llamada: Llamada) -> None:
        """Guarda lo que costó la llamada y devuelve lo apartado. Termina aunque cancelen el turno."""
        ...


class IANoDisponibleError(Exception):
    """La IA no respondió. `motivo` es un texto para la persona; nunca lleva la clave ni el detalle del proveedor.

    `cobrada`: la llamada que falló, cuando el proveedor pudo cobrarla (se envió y no se sabe qué pasó). `llamadas`: todas las
    que cuentan en el tope, con esa al final (05 RF-ABA-090.CA1). `reintentable`: pasajera; se reintenta si no pudo cobrarse.
    """

    def __init__(self, motivo: str, cobrada: Llamada | None = None, *, reintentable: bool = False) -> None:
        super().__init__(motivo)
        self.motivo = motivo
        self.cobrada = cobrada
        self.reintentable = reintentable and cobrada is None
        self.llamadas: tuple[Llamada, ...] = ()


CON_DEMANDA: Final = "Abastín está con mucha demanda. Prueba de nuevo en un rato."
SIN_CONEXION: Final = "Abastín no pudo responder ahora. Prueba de nuevo en un rato."
FALLO: Final = "Abastín no pudo responder esta vez. Prueba de nuevo en un rato."
NEGATIVA: Final = "No puedo ayudarte con eso. Pregúntame por tus sugerencias, productos u órdenes."
VACIA: Final = "No pude armar una respuesta completa. ¿Me lo preguntas de otra forma?"
TARDE: Final = "Abastín se demoró demasiado en responder. Prueba de nuevo en un rato."
DEMASIADAS: Final = "Pediste demasiadas herramientas. Responde con lo que ya tienes."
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


_UUID: Final = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
"""Los identificadores no son cifras: sus tramos de dígitos darían respaldo a números inventados (RF-ABA-002)."""


def _es_clave_de_id(clave: Any) -> bool:
    return isinstance(clave, str) and (clave == "id" or clave.endswith("_id") or clave.endswith("_ids"))


def _cifras_de_datos(valor: Any, salida: set[float]) -> None:
    if isinstance(valor, bool) or valor is None:
        return
    if isinstance(valor, int | float):
        salida.add(float(valor))
    elif isinstance(valor, dict):
        for k, v in valor.items():
            if not _es_clave_de_id(k):
                _cifras_de_datos(v, salida)
        salida.add(float(len(valor)))
    elif isinstance(valor, list | tuple):
        for v in valor:
            _cifras_de_datos(v, salida)
        salida.add(float(len(valor)))
    else:
        salida |= cifras(_UUID.sub(" ", str(valor)))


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
    # Un id citado en la respuesta tampoco es una cifra: sus tramos de dígitos no se comprueban.
    return [t for t in _CIFRA.findall(_UUID.sub(" ", texto)) if not any(_comprobada(n, permitidas) for n in _a_numero(t))]


async def sin_interrupcion[T](corrutina: Coroutine[Any, Any, T]) -> T:
    """Termina `corrutina` aunque cancelen a quien la espera (persona que cierra la página, plazo, apagado); después propaga la
    cancelación."""
    tarea = asyncio.create_task(corrutina)
    cancelacion: asyncio.CancelledError | None = None
    while not tarea.done():
        try:
            await asyncio.shield(tarea)
        except asyncio.CancelledError as error:
            cancelacion = error
        except Exception:  # noqa: BLE001, S110 -- la falla de la tarea sale en `result`, abajo
            pass
    resultado = tarea.result()
    if cancelacion is not None:
        raise cancelacion
    return resultado


async def _vueltas(
    charla: Charla,
    mensajes: Sequence[dict[str, Any]],
    ejecutar: Ejecutar,
    libreta: Libreta | None,
    llamadas: list[Llamada],
) -> Respuesta:
    usadas: list[str] = []
    datos: list[Any] = []

    async def anotar(llamada: Llamada) -> None:
        llamadas.append(llamada)
        if libreta is not None:
            await sin_interrupcion(libreta.anotar(llamada))

    async def pedir() -> Turno | None:
        """El turno del modelo, o `None` si no cabe en el tope. Cada intento se vuelve a apartar."""
        for espera in (*ESPERAS_REINTENTO, None):
            maxima = charla.maxima()
            if libreta is not None and not await libreta.apartar(maxima):
                return None
            try:
                return await charla.pedir()
            except IANoDisponibleError as error:
                if error.cobrada is not None:
                    await anotar(error.cobrada)
                if espera is None or not error.reintentable:
                    raise
            except BaseException:  # cancelada o con una falla inesperada: pudo cobrarse
                await anotar(maxima)
                raise
            await asyncio.sleep(espera)
        raise AssertionError  # el último intento devuelve o lanza

    for _ in range(MAX_VUELTAS):
        turno = await pedir()
        if turno is None:
            return Respuesta("", tuple(usadas), tuple(llamadas), sin_presupuesto=True)
        await anotar(turno.llamada)
        if turno.tipo != "herramientas":
            texto = {"bloqueada": NEGATIVA, "vacia": VACIA}.get(turno.tipo, turno.texto)
            if turno.tipo == "final" and cifras_sin_respaldo(texto, datos, mensajes):
                texto = RESPUESTA_SEGURA
            return Respuesta(texto, tuple(usadas), tuple(llamadas))
        resultados: list[tuple[Pedido, str]] = []
        for n, pedido in enumerate(turno.pedidos):
            motivo = pedido.error
            if motivo is None and (n >= MAX_HERRAMIENTAS_VUELTA or len(usadas) >= MAX_HERRAMIENTAS):
                motivo = DEMASIADAS
            if motivo is not None:
                # No entra en `datos`: lo que inventa el modelo en una llamada inválida nunca respalda una cifra.
                resultados.append((pedido, json.dumps({"error": motivo}, ensure_ascii=False)))
                continue
            usadas.append(pedido.nombre)
            contenido = json.dumps(await ejecutar(pedido.nombre, pedido.entrada), ensure_ascii=False, default=str)
            datos.append(json.loads(contenido))
            resultados.append((pedido, contenido))
        charla.entregar(resultados)
    return Respuesta(ENREDADO, tuple(usadas), tuple(llamadas))


async def conversar(
    proveedor: ProveedorIA,
    sistema: str,
    herramientas: list[dict[str, Any]],
    mensajes: list[dict[str, Any]],
    ejecutar: Ejecutar,
    libreta: Libreta | None = None,
) -> Respuesta:
    """Corre el bucle de herramientas hasta que el modelo termina. Devuelve el texto final y las herramientas que usó.

    Si el texto final trae una cifra que no vino de una herramienta ni de la persona, se reemplaza por `RESPUESTA_SEGURA`.
    Con `libreta`, cada vuelta se aparta del tope antes de pedirla y se anota apenas vuelve, termine como termine el turno.
    Todo el turno, con sus herramientas, cabe en `PLAZO_SEGUNDOS`.
    """
    llamadas: list[Llamada] = []
    try:
        async with asyncio.timeout(PLAZO_SEGUNDOS) as plazo:
            return await _vueltas(proveedor.abrir(sistema, herramientas, mensajes), mensajes, ejecutar, libreta, llamadas)
    except TimeoutError:
        if not plazo.expired():
            raise
        tarde = IANoDisponibleError(TARDE)
    except IANoDisponibleError as error:
        error.llamadas = tuple(llamadas)
        raise
    tarde.llamadas = tuple(llamadas)
    raise tarde
