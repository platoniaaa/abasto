"""El cliente HTTP de los conectores: inyectable, con reintentos, y simulado en local y en CI.

Los conectores nunca crean su propio cliente: reciben un `ClienteHttp`. En `local` y `ci` es un `ClienteGrabado` con las
respuestas sintéticas de `simulaciones/` (nada sale a internet ni se crea una cuenta); en `pruebas` y `produccion`,
`ClienteHttpx`.
`con_reintentos` repite lo transitorio (red, 429 y 5xx) con espera creciente (06 RF-ARQ-007; 02 RF-DAT-202.CA3).
"""

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, Protocol
from urllib.parse import urlsplit

import httpx

from abasto_api.conectores.base import ErrorConector

TIEMPO_ESPERA_SEGUNDOS: Final = 30.0
INTENTOS: Final = 3
ESPERA_BASE_SEGUNDOS: Final = 1.0
RESPUESTA_MAX_BYTES: Final = 20 * 1024 * 1024
"""Una respuesta o un archivo más grande se rechaza: protege la memoria de la API."""
CARPETA_SIMULACIONES: Final = Path(__file__).resolve().parent / "simulaciones"
AMBIENTES_SIMULADOS: Final = ("local", "ci")
_SENSIBLES: Final = frozenset({"password", "user", "client", "company", "access_token"})
"""Parámetros que no se guardan en `ClienteGrabado.pedidos`: llevan credenciales."""


@dataclass(frozen=True)
class Respuesta:
    estado: int
    cuerpo: bytes
    encabezados: Mapping[str, str] = field(default_factory=dict)

    def json(self) -> Any:
        try:
            return json.loads(self.cuerpo or b"null")
        except ValueError:
            raise ErrorConector("El sistema respondió algo que no es JSON.", transitorio=True) from None


class ClienteHttp(Protocol):
    async def pedir(
        self,
        metodo: str,
        url: str,
        *,
        params: Mapping[str, str] | None = None,
        encabezados: Mapping[str, str] | None = None,
    ) -> Respuesta: ...


Dormir = Callable[[float], Awaitable[None]]


async def con_reintentos(
    llamada: Callable[[], Awaitable[Respuesta]], *, intentos: int = INTENTOS, dormir: Dormir | None = None
) -> Respuesta:
    """La respuesta de `llamada`, repitiendo lo transitorio hasta `intentos` veces (1 s, 2 s, 4 s...).

    401 y 403 son `ErrorConector` no transitorio con `credenciales=True`: no se reintentan. Otro 4xx tampoco.
    """
    ultimo: ErrorConector | None = None
    for intento in range(intentos):
        try:
            respuesta = await llamada()
        except httpx.HTTPError:
            ultimo = ErrorConector("No pudimos conectarnos con el sistema (red o tiempo de espera).", transitorio=True)
        else:
            if respuesta.estado in (401, 403):
                raise ErrorConector("El sistema rechazó las credenciales. Revísalas y pégalas de nuevo.", credenciales=True)
            if respuesta.estado == 429 or respuesta.estado >= 500:
                ultimo = ErrorConector(f"El sistema respondió {respuesta.estado}; lo intentaremos de nuevo.", transitorio=True)
            elif respuesta.estado >= 400:
                raise ErrorConector(f"El sistema respondió {respuesta.estado} a la consulta.")
            else:
                return respuesta
        if intento + 1 < intentos:
            await (dormir or asyncio.sleep)(ESPERA_BASE_SEGUNDOS * 2**intento)
    assert ultimo is not None
    raise ultimo


class ClienteHttpx:
    """El cliente real. Solo HTTPS; sin redirecciones a otro dominio; tope de tamaño de la respuesta."""

    def __init__(self, cliente: httpx.AsyncClient | None = None) -> None:
        self._cliente = cliente or httpx.AsyncClient(timeout=TIEMPO_ESPERA_SEGUNDOS, follow_redirects=False)

    async def pedir(
        self,
        metodo: str,
        url: str,
        *,
        params: Mapping[str, str] | None = None,
        encabezados: Mapping[str, str] | None = None,
    ) -> Respuesta:
        if urlsplit(url).scheme != "https":
            raise ErrorConector("Solo nos conectamos por https.")
        r = await self._cliente.request(metodo, url, params=dict(params or {}), headers=dict(encabezados or {}))
        if len(r.content) > RESPUESTA_MAX_BYTES:
            raise ErrorConector("La respuesta del sistema es demasiado grande.")
        return Respuesta(r.status_code, r.content, dict(r.headers))


@dataclass
class Grabada:
    metodo: str
    ruta: str
    consulta: dict[str, str]
    estado: int
    cuerpo: Any
    """Un objeto JSON, o un texto (para un archivo CSV)."""


@dataclass
class ClienteGrabado:
    """Responde con lo grabado: el mismo método, la misma ruta y, de la consulta, lo que la grabación fija.

    Con varias que calzan gana la que fija más parámetros. Sin ninguna, responde 404. Guarda cada pedido (sin encabezados, que
    llevan credenciales) para que las pruebas vean qué se pidió.
    """

    grabadas: list[Grabada]
    pedidos: list[tuple[str, str, dict[str, str]]] = field(default_factory=list)
    fallas: dict[str, list[int]] = field(default_factory=dict)
    """Ruta → estados que responde antes de lo grabado (para probar reintentos): `{"/v1/offices.json": [503]}`."""

    @classmethod
    def desde_archivos(cls, *nombres: str, carpeta: Path = CARPETA_SIMULACIONES) -> ClienteGrabado:
        grabadas: list[Grabada] = []
        for nombre in nombres:
            for g in json.loads((carpeta / nombre).read_text(encoding="utf-8"))["respuestas"]:
                grabadas.append(Grabada(g["metodo"], g["ruta"], g.get("consulta", {}), g.get("estado", 200), g["cuerpo"]))
        return cls(grabadas)

    async def pedir(
        self,
        metodo: str,
        url: str,
        *,
        params: Mapping[str, str] | None = None,
        encabezados: Mapping[str, str] | None = None,
    ) -> Respuesta:
        del encabezados
        consulta = {k: str(v) for k, v in (params or {}).items()}
        ruta = urlsplit(url).path
        self.pedidos.append((metodo, ruta, {k: v for k, v in consulta.items() if k not in _SENSIBLES}))
        pendientes = self.fallas.get(ruta)
        if pendientes:
            return Respuesta(pendientes.pop(0), b"{}")
        candidatas = [
            g for g in self.grabadas if g.metodo == metodo and g.ruta == ruta and g.consulta.items() <= consulta.items()
        ]
        if not candidatas:
            return Respuesta(404, b'{"error": "sin grabacion"}')
        g = max(candidatas, key=lambda x: len(x.consulta))
        cuerpo = g.cuerpo.encode() if isinstance(g.cuerpo, str) else json.dumps(g.cuerpo).encode()
        return Respuesta(g.estado, cuerpo)


def cliente_para_ambiente(ambiente: str) -> ClienteHttp:
    """Simulado en `local` y `ci` (Bsale, Defontana y un archivo de ejemplo, todo sintético); real en los demás."""
    if ambiente in AMBIENTES_SIMULADOS:
        return ClienteGrabado.desde_archivos("bsale.json", "defontana.json", "archivo.json")
    return ClienteHttpx()
