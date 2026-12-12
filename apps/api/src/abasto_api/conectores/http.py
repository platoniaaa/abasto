"""El cliente HTTP de los conectores: inyectable, con reintentos, y simulado en local y en CI.

Los conectores nunca crean su propio cliente: reciben un `ClienteHttp`. En `local` y `ci` es un `ClienteGrabado` con las
respuestas sintéticas de `simulaciones/` (nada sale a internet ni se crea una cuenta); en `pruebas` y `produccion`,
`ClienteHttpx`.
`con_reintentos` repite lo transitorio (red, 429 y 5xx) con espera creciente (06 RF-ARQ-007; 02 RF-DAT-202.CA3).
"""

import asyncio
import ipaddress
import json
import socket
import zlib
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, Protocol
from urllib.parse import urlsplit, urlunsplit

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

    401 y 403 son `ErrorConector` no transitorio con `credenciales=True`: no se reintentan. Otro 4xx tampoco, ni un 3xx (no
    se siguen redirecciones).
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
            elif respuesta.estado >= 300:
                # No se siguen redirecciones (podrían llevar a otro servidor): la página de redirección no es el dato.
                raise ErrorConector(f"El sistema respondió una redirección ({respuesta.estado}); usa la dirección final.")
            else:
                return respuesta
        if intento + 1 < intentos:
            await (dormir or asyncio.sleep)(ESPERA_BASE_SEGUNDOS * 2**intento)
    assert ultimo is not None
    raise ultimo


_SUFIJOS_INTERNOS: Final = (".localhost", ".local", ".internal", ".intranet", ".lan", ".home", ".corp", ".home.arpa")
_NO_PUBLICA: Final = "La dirección debe ser un servidor público de internet (https, puerto 443), no una red interna."

Resolver = Callable[[str], Awaitable[list[str]]]


def revisar_url_publica(url: str) -> str:
    """El host de `url` si a primera vista es público: https, puerto 443, sin usuario ni contraseña, y ni una IP interna
    (privada, loopback, link-local, reservada, CGNAT) ni un nombre local. Sin DNS: sirve al guardar la configuración; la
    resolución se revisa en `ClienteHttpx` al pedir."""
    partes = urlsplit(url)
    if partes.scheme != "https":
        raise ErrorConector("Solo nos conectamos por https.")
    try:
        puerto = partes.port
    except ValueError:
        raise ErrorConector(_NO_PUBLICA) from None
    host = (partes.hostname or "").rstrip(".").lower()
    if puerto not in (None, 443) or partes.username or partes.password or not host:
        raise ErrorConector(_NO_PUBLICA)
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        if host == "localhost" or host.endswith(_SUFIJOS_INTERNOS) or "." not in host:
            raise ErrorConector(_NO_PUBLICA) from None
        return host
    if not ip.is_global:
        raise ErrorConector(_NO_PUBLICA)
    return host


async def resolver_dns(host: str) -> list[str]:
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        raise ErrorConector(f"No encontramos el servidor {host}.", transitorio=True) from None
    return [str(i[4][0]) for i in infos]


def _es_publica(direccion: str) -> bool:
    try:
        return ipaddress.ip_address(direccion.split("%", 1)[0]).is_global
    except ValueError:
        return False


_DEMASIADO_GRANDE = "La respuesta del sistema es demasiado grande."
_CODIFICACION = "La respuesta del sistema viene comprimida de una forma que Abasto no lee (solo gzip)."


class _Acumulador:
    """Junta la respuesta ya descomprimida y corta apenas pasa `RESPUESTA_MAX_BYTES` (revisión 12-12-2026 #9). Descomprime con
    `max_length`: nunca pide más memoria que el tope, aunque unos KB en el cable sean GB descomprimidos."""

    def __init__(self, codificacion: str) -> None:
        codificacion = codificacion.strip().lower()
        if codificacion in ("", "identity"):
            self._zlib = None
        elif codificacion in ("gzip", "x-gzip"):
            self._zlib = zlib.decompressobj(zlib.MAX_WBITS | 16)
        elif codificacion == "deflate":
            self._zlib = zlib.decompressobj()
        else:  # br, zstd o encadenadas («gzip, gzip»): cada capa multiplica la razón de compresión
            raise ErrorConector(_CODIFICACION)
        self.partes: list[bytes] = []
        self._leidos = 0

    def _sumar(self, trozo: bytes) -> None:
        self._leidos += len(trozo)
        if self._leidos > RESPUESTA_MAX_BYTES:
            raise ErrorConector(_DEMASIADO_GRANDE)
        if trozo:
            self.partes.append(trozo)

    def agregar(self, crudo: bytes) -> None:
        if self._zlib is None:
            self._sumar(crudo)
            return
        try:
            while crudo and not self._zlib.eof:
                self._sumar(self._zlib.decompress(crudo, RESPUESTA_MAX_BYTES - self._leidos + 1))
                crudo = self._zlib.unconsumed_tail
        except zlib.error:
            raise ErrorConector(_CODIFICACION) from None

    def cuerpo(self) -> bytes:
        return b"".join(self.partes)


class ClienteHttpx:
    """El cliente real. Solo HTTPS al puerto 443 de un servidor público; sin redirecciones; tope de tamaño de la respuesta.

    Contra SSRF: resuelve el nombre, rechaza si alguna dirección no es pública y se conecta a esa IP ya revisada (con el
    nombre en `Host` y en el SNI, así el certificado se valida contra el nombre): un DNS que cambia entre la revisión y la
    conexión no lleva a la red interna.
    """

    def __init__(self, cliente: httpx.AsyncClient | None = None, resolver: Resolver = resolver_dns) -> None:
        self._cliente = cliente or httpx.AsyncClient(timeout=TIEMPO_ESPERA_SEGUNDOS, follow_redirects=False)
        self._resolver = resolver

    async def pedir(
        self,
        metodo: str,
        url: str,
        *,
        params: Mapping[str, str] | None = None,
        encabezados: Mapping[str, str] | None = None,
    ) -> Respuesta:
        host = revisar_url_publica(url)
        direcciones = [host] if _es_publica(host) else await self._resolver(host)
        if not direcciones or not all(_es_publica(d) for d in direcciones):
            raise ErrorConector(_NO_PUBLICA)
        ip = direcciones[0].split("%", 1)[0]
        fija = urlunsplit(urlsplit(url)._replace(netloc=f"[{ip}]" if ":" in ip else ip))
        # Por partes (revisión 12-12-2026 #6 y #9): se lee lo crudo y se descomprime aquí con tope, así se corta apenas lo
        # descomprimido pasa el máximo. httpx descomprime cada trozo entero y encadena capas: 600 bytes podían ser 300 MB.
        async with self._cliente.stream(
            metodo,
            fija,
            params=dict(params or {}),
            # Solo gzip: la API lo descomprime por partes con tope (revisión #9). Nunca br, zstd ni capas encadenadas.
            headers={**dict(encabezados or {}), "Host": host, "Accept-Encoding": "gzip"},
            extensions={"sni_hostname": host},
        ) as r:
            declarado = r.headers.get("content-length", "")
            if declarado.isdigit() and int(declarado) > RESPUESTA_MAX_BYTES:
                raise ErrorConector(_DEMASIADO_GRANDE)
            acumulado = _Acumulador(r.headers.get("content-encoding", ""))
            crudos = 0
            async for crudo in r.aiter_raw():
                crudos += len(crudo)
                if crudos > RESPUESTA_MAX_BYTES:
                    raise ErrorConector(_DEMASIADO_GRANDE)
                acumulado.agregar(crudo)
            # El cuerpo ya va descomprimido: sin `content-encoding`, nadie lo vuelve a descomprimir.
            cabeceras = {k: v for k, v in r.headers.items() if k.lower() not in ("content-encoding", "content-length")}
            return Respuesta(r.status_code, acumulado.cuerpo(), cabeceras)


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
