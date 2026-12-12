"""Conector genérico por archivo (02 RF-DAT-201): la exportación diaria del sistema del cliente en una carpeta o en una URL.

Cada fuente dice qué trae (`tipo`: productos, proveedores, stock o ventas) y dónde está:

- `carpeta`: una subcarpeta de `ABASTO_CONECTORES_CARPETA/<empresa>` (por omisión `.local/conectores/<empresa>`). Abasto lee
  los archivos que calzan con `patron` sin borrarlos ni moverlos (RF-DAT-201.CA1). Una ruta que sale de esa carpeta se rechaza.
  TODO(definitiva): Google Drive y OneDrive (RF-DAT-201, [PROPUESTA]) en vez de una carpeta del servidor.
- `url`: un HTTPS que el sistema del cliente deja publicado (un enlace de exportación programada). Si pide un encabezado de
  autorización, va cifrado en las credenciales del conector.

Cada archivo se toma una sola vez, por su huella SHA-256 (RF-DAT-201.CA2); la lectura, el mapeo recordado y la validación son
los de la carga de Excel (`conectores.normalizar.cargar_archivo`).
"""

import asyncio
import fnmatch
import hashlib
import os
import tempfile
import weakref
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any, Final
from uuid import UUID

from abasto_api.compras import lector
from abasto_api.conectores.base import ErrorConector
from abasto_api.conectores.http import RESPUESTA_MAX_BYTES, ClienteHttp, Dormir, con_reintentos, revisar_url_publica
from abasto_api.ubicaciones import RAIZ_REPO

VARIABLE_CARPETA: Final = "ABASTO_CONECTORES_CARPETA"
TIPOS_DE_ARCHIVO: Final = ("proveedores", "productos", "stock", "ventas")
MAX_ARCHIVOS_POR_FUENTE: Final = 50
URLS_MAX_BYTES: Final = 2 * RESPUESTA_MAX_BYTES
"""Tope de lo que traen juntas las fuentes por URL de un conector (tercera vuelta, 12-12-2026). Desde la cuarta vuelta cada
descarga va a un temporal en disco apenas llega, así que el tope ya no cuida la memoria sino el disco y el tiempo."""
PLAZO_DESCARGA_SEGUNDOS: Final = 120.0
"""Plazo total de una descarga, con sus reintentos: la espera de httpx es por lectura, y un servidor que gotea un byte cada
25 s retenía la descarga (y su memoria) sin fin (cuarta vuelta, T1)."""

_turnos: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = weakref.WeakKeyDictionary()


def _turno_de_descarga() -> asyncio.Semaphore:
    """Una descarga por URL a la vez en todo el proceso (cuarta vuelta, T1): cada `/probar` tenía su propio tope de 40 MB, y 8
    llamadas a la vez retenían 320 MB. Un semáforo por bucle, como en `compras.hilos` (las pruebas abren uno por prueba)."""
    turno = _turnos.get(asyncio.get_running_loop())
    if turno is None:
        turno = _turnos[asyncio.get_running_loop()] = asyncio.Semaphore(1)
    return turno


@dataclass(frozen=True)
class ArchivoRecibido:
    """Un archivo de una fuente. El de una carpeta se lee del disco recién al guardarlo (`leer`), de a uno: antes se leían
    todos los de todas las fuentes juntos (hasta 20 × 50 archivos de 20 MB)."""

    tipo: str
    nombre: str
    contenido: bytes = b""
    ruta: Path | None = None
    carpeta: object = field(default=None, compare=False, repr=False)
    """La carpeta temporal de una descarga: mientras el archivo exista, la carpeta no se borra."""

    @property
    def tamano(self) -> int:
        return len(self.contenido) if self.ruta is None else self.ruta.stat().st_size

    def leer(self) -> bytes:
        return self.contenido if self.ruta is None else self.ruta.read_bytes()

    @cached_property
    def huella(self) -> str:
        if self.ruta is None:
            return hashlib.sha256(self.contenido).hexdigest()
        with self.ruta.open("rb") as archivo:
            return hashlib.file_digest(archivo, "sha256").hexdigest()


def carpeta_base(empresa_id: UUID) -> Path:
    raiz = os.environ.get(VARIABLE_CARPETA, "").strip()
    return (Path(raiz) if raiz else RAIZ_REPO / ".local" / "conectores") / str(empresa_id)


def validar_fuentes(fuentes: Any) -> list[dict[str, str]]:
    """Las fuentes de `configuracion.fuentes`, revisadas: tipo conocido, una sola ubicación y rutas sin `..`."""
    if not isinstance(fuentes, list) or not fuentes:
        raise ErrorConector("Agrega al menos una fuente: qué archivo trae y dónde está.")
    salida = []
    for f in fuentes[:20]:
        if not isinstance(f, dict) or f.get("tipo") not in TIPOS_DE_ARCHIVO:
            raise ErrorConector("Cada fuente dice si trae productos, proveedores, stock o ventas.")
        if f.get("url"):
            url = str(f["url"]).strip()
            if not url.startswith("https://"):
                raise ErrorConector("La URL de la exportación debe empezar con https://.")
            revisar_url_publica(url)  # sin DNS; `ClienteHttpx` revisa también la dirección resuelta al pedir
            salida.append({"tipo": f["tipo"], "url": url})
        else:
            sub = str(f.get("carpeta") or "").strip().strip("/\\")
            if ".." in Path(sub).parts or Path(sub).is_absolute():
                raise ErrorConector("La carpeta debe ser un nombre dentro de la carpeta de la empresa, sin «..».")
            salida.append({"tipo": f["tipo"], "carpeta": sub, "patron": str(f.get("patron") or "*")[:80]})
    return salida


class ConectorArchivo:
    def __init__(
        self,
        http: ClienteHttp,
        empresa_id: UUID,
        fuentes: list[dict[str, str]],
        *,
        autorizacion: str | None = None,
        dormir: Dormir | None = None,
    ) -> None:
        self._http = http
        self._base = carpeta_base(empresa_id)
        self._fuentes = fuentes
        self._autorizacion = autorizacion
        self._dormir = dormir

    async def probar(self) -> str:
        archivos = await self.archivos()
        return f"Encontramos {len(archivos)} archivo{'s' if len(archivos) != 1 else ''} en las fuentes."

    async def archivos(self) -> list[ArchivoRecibido]:
        salida: list[ArchivoRecibido] = []
        traido = 0
        for fuente in self._fuentes:
            if "url" in fuente:
                recibido = await self._de_url(fuente)
                traido += recibido.tamano
                if traido > URLS_MAX_BYTES:
                    raise ErrorConector(
                        f"Las exportaciones de las URLs suman más de {URLS_MAX_BYTES // (1024 * 1024)} MB juntas. Deja menos "
                        "fuentes por conector o que cada exportación traiga menos días."
                    )
                salida.append(recibido)
            else:
                salida.extend(self._de_carpeta(fuente))
        return salida

    async def _de_url(self, fuente: dict[str, str]) -> ArchivoRecibido:
        encabezados = {"Authorization": self._autorizacion} if self._autorizacion else {}

        async def llamada() -> Any:
            return await self._http.pedir("GET", fuente["url"], encabezados=encabezados)

        nombre = fuente["url"].rsplit("/", 1)[-1].split("?", 1)[0] or "exportacion.csv"
        if lector.extension(nombre) not in lector.EXTENSIONES:
            nombre += ".csv"
        carpeta = tempfile.TemporaryDirectory(prefix="abasto-descarga-", ignore_cleanup_errors=True)
        ruta = Path(carpeta.name) / "archivo"
        async with _turno_de_descarga():
            try:
                async with asyncio.timeout(PLAZO_DESCARGA_SEGUNDOS):
                    respuesta = await con_reintentos(llamada, dormir=self._dormir)
            except TimeoutError:
                carpeta.cleanup()
                raise ErrorConector(
                    f"La exportación de {fuente['url'][:120]} tardó más de {int(PLAZO_DESCARGA_SEGUNDOS)} s en llegar.",
                    transitorio=True,
                ) from None
            ruta.write_bytes(respuesta.cuerpo)  # a disco apenas llega: la memoria se suelta antes de soltar el turno
            del respuesta
        return ArchivoRecibido(fuente["tipo"], nombre[:255], ruta=ruta, carpeta=carpeta)

    def _de_carpeta(self, fuente: dict[str, str]) -> list[ArchivoRecibido]:
        carpeta = (self._base / fuente["carpeta"]).resolve()
        if not carpeta.is_relative_to(self._base.resolve()):
            raise ErrorConector("La carpeta debe estar dentro de la carpeta de la empresa.")
        if not carpeta.is_dir():
            raise ErrorConector(f"No encontramos la carpeta «{fuente['carpeta'] or '.'}»: el conector quedó desconectado.")
        archivos = sorted(
            (p for p in carpeta.iterdir() if p.is_file() and fnmatch.fnmatch(p.name.lower(), fuente["patron"].lower())),
            key=lambda p: p.stat().st_mtime,
        )[-MAX_ARCHIVOS_POR_FUENTE:]
        salida = []
        for p in archivos:
            if lector.extension(p.name) not in lector.EXTENSIONES or p.stat().st_size > RESPUESTA_MAX_BYTES:
                continue
            salida.append(ArchivoRecibido(fuente["tipo"], p.name[:255], ruta=p))
        if fuente["tipo"] == "stock":
            # El stock es una foto: vale solo la más reciente, no las de días anteriores que quedan en la carpeta.
            return salida[-1:]
        return salida
