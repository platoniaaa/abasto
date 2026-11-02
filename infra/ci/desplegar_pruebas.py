"""Despliegue a pruebas con comprobación y vuelta atrás (Tarea 22; 06 RF-ARQ-012.CA2 a CA7, con D2, D6 y D7 del plan de B0).

El orden es migraciones, luego el servicio de Render (la API y el trabajador en proceso, D2) y al final la web. Cada pieza se
publica fijada al commit: Render recibe `&ref=<sha>` en su gancho y Vercel recibe el checkout del job ya construido, porque un
gancho de Vercel construiría la punta de `main`. Después de cada pieza se espera, hasta `PLAZO_COMPROBACION_SEGUNDOS`, a que
responda la versión nueva. La vuelta atrás vuelve a publicar el commit anterior y nunca baja migraciones (CA7): el código
anterior arranca igual con la base adelantada (Tarea 12).

Uso en los flujos (con `uv run`):

    python -m infra.ci.desplegar_pruebas --version <sha> --anterior <sha>               # publica y comprueba, de una vez
    python -m infra.ci.desplegar_pruebas --version <sha> --etapa publicar_api   # o esperar_version, publicar_web, esperar_web
    python -m infra.ci.desplegar_pruebas --revertir --anterior <sha> --piezas api[,web] [--directorio <checkout>]
    python -m infra.ci.desplegar_pruebas --piezas-de-fallo preparacion|migraciones|esquema|api|web   # piezas a revertir
    python -m infra.ci.desplegar_pruebas --estado-de-la-base preparacion|migraciones|esquema|api|web # texto para el aviso

Lee del entorno `RENDER_GANCHO_PRUEBAS`, `API_PRUEBAS_URL`, `WEB_PRUEBAS_URL`, `VERCEL_TOKEN`, `VERCEL_ORG_ID` y
`VERCEL_PROJECT_ID`. Ninguno se imprime: los mensajes de error nombran la variable o el estado HTTP, nunca el valor.
"""

import argparse
import asyncio
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import httpx

from abasto_api.bd.adaptador import fabrica_de_bucle
from abasto_api.semilla import valores_configuracion_semilla

PLAZO_COMPROBACION_SEGUNDOS = 300  # 06 RF-ARQ-012.CA5: "antes de 5 min"
PLAZO_PUBLICACION_SEGUNDOS = 30.0
PLAZO_NPX_SEGUNDOS = 1500
RUTA_SALUD = "/api/v1/salud"
RUTA_LISTA = "/api/v1/salud/lista"
LARGO_VERSION_VISIBLE = 7  # igual que `textoPie` de la web
VARIABLES_SECRETAS = ("VERCEL_TOKEN",)
ETAPAS = ("todo", "publicar_api", "esperar_version", "publicar_web", "esperar_web")
PIEZAS = ("api", "web")
_SHA = re.compile(r"^[0-9a-f]{40}$")

Correr = Callable[[Sequence[str]], str]
Reloj = Callable[[], float]
Dormir = Callable[[float], Awaitable[None]]


class ErrorDespliegue(Exception):  # noqa: N818 -- los errores del proyecto llevan el prefijo `Error`
    """Algo del despliegue falló: falta una variable, una orden terminó con error o Render rechazó el gancho."""


@dataclass(frozen=True)
class ResultadoComprobacion:
    exito: bool
    intentos: int
    motivo: str | None


def intervalo_de_comprobacion() -> float:
    """`api_reintento_despues_segundos` de la semilla (00 §8.6, decisión 9 del plan): el intervalo entre intentos."""
    return float(str(valores_configuracion_semilla()["api_reintento_despues_segundos"]))


Fallo = Literal["preparacion", "migraciones", "esquema", "api", "web"]
FALLOS = ("preparacion", "migraciones", "esquema", "api", "web")


def piezas_a_revertir(fallo_en: Fallo) -> list[str]:
    """Qué volver a publicar según dónde falló. Si falla algo antes de publicar (preparación o volcado, migraciones o
    comprobación de esquema) no se publicó nada y no hay código que revertir; si falla la web, la API también vuelve, porque la
    web nueva y la anterior hablan con la misma API (CA5)."""
    if fallo_en in ("preparacion", "migraciones", "esquema"):
        return []
    return ["api"] if fallo_en == "api" else ["api", "web"]


def estado_de_la_base(fallo_en: Fallo) -> str:
    """Lo que el aviso al fundador (CA5) dice de la base según dónde falló, sin afirmar de más:

    - `preparacion` (checkout, instalación, volcado): la base no se tocó.
    - `migraciones`: cada migración corre en su transacción (CA6), así que la base quedó en la última revisión que migró bien.
    - `esquema`: las migraciones ya corrieron, la base está en la revisión nueva y no se baja (CA7).
    - `api` y `web`: la base está en la revisión nueva; el código anterior arranca igual con ella (Tarea 12).
    """
    if fallo_en == "preparacion":
        return "No se publicó nada y la base no se tocó: el fallo fue antes de migrar."
    if fallo_en == "migraciones":
        return (
            "No se publicó nada. La migración que falló no dejó cambios (cada migración corre en su propia transacción): "
            "la base quedó en la última revisión que migró bien."
        )
    if fallo_en == "esquema":
        return (
            "No se publicó nada, pero las migraciones ya corrieron: la base está en la revisión nueva y no se baja. "
            "La comprobación del esquema falló; se corrige con una migración nueva."
        )
    return "La base está en la revisión nueva; las migraciones no se bajan y el código anterior arranca igual con ella."


def _segundos(valor: float) -> str:
    return f"{valor:g}"


async def _esperar(
    intento: Callable[[], Awaitable[str | None]],
    plazo_segundos: float,
    intervalo_segundos: float,
    reloj: Reloj,
    dormir: Dormir,
) -> ResultadoComprobacion:
    """Repite `intento` (`None` si resultó, o el motivo de que todavía no) cada `intervalo_segundos`, sin pasarse del plazo."""
    inicio = reloj()
    intentos = 0
    while True:
        intentos += 1
        motivo = await intento()
        if motivo is None:
            return ResultadoComprobacion(True, intentos, None)
        if reloj() - inicio + intervalo_segundos > plazo_segundos:
            return ResultadoComprobacion(False, intentos, motivo)
        await dormir(intervalo_segundos)


async def esperar_version(
    cliente: httpx.AsyncClient,
    url_api: str,
    version: str,
    *,
    plazo_segundos: float,
    intervalo_segundos: float,
    reloj: Reloj = time.monotonic,
    dormir: Dormir = asyncio.sleep,
) -> ResultadoComprobacion:
    """Espera que `/api/v1/salud` informe `version` y que `/api/v1/salud/lista` responda 200.

    Un 5xx, un `httpx.TransportError` (tiempo agotado, conexión rechazada) o una respuesta que no es JSON cuentan como "todavía
    no": un arranque en frío de Render tarda minutos y no debe disparar la vuelta atrás (CA5).
    """
    base = url_api.rstrip("/")
    sin_version = f"La API no respondió la versión nueva antes de {_segundos(plazo_segundos)} s"
    sin_lista = f"{RUTA_LISTA} no respondió 200 antes de {_segundos(plazo_segundos)} s"

    async def intento() -> str | None:
        try:
            respuesta = await cliente.get(base + RUTA_SALUD)
            contenido = respuesta.json() if respuesta.status_code == 200 else None
        except httpx.TransportError, ValueError:
            return sin_version
        if not isinstance(contenido, dict) or contenido.get("version") != version:
            return sin_version
        try:
            lista = await cliente.get(base + RUTA_LISTA)
        except httpx.TransportError:
            return sin_lista
        return None if lista.status_code == 200 else sin_lista

    return await _esperar(intento, plazo_segundos, intervalo_segundos, reloj, dormir)


async def esperar_web(
    cliente: httpx.AsyncClient,
    url_web: str,
    version: str,
    *,
    plazo_segundos: float,
    intervalo_segundos: float,
    reloj: Reloj = time.monotonic,
    dormir: Dormir = asyncio.sleep,
) -> ResultadoComprobacion:
    """Espera que la portada de la web muestre `Versión <7 primeros caracteres de version>`, el pie de cada pantalla."""
    buscado = f"Versión {version[:LARGO_VERSION_VISIBLE]}"
    sin_version = f"La web no mostró la versión nueva antes de {_segundos(plazo_segundos)} s"

    async def intento() -> str | None:
        try:
            respuesta = await cliente.get(url_web.rstrip("/") + "/")
        except httpx.TransportError:
            return sin_version
        return None if respuesta.status_code == 200 and buscado in respuesta.text else sin_version

    return await _esperar(intento, plazo_segundos, intervalo_segundos, reloj, dormir)


async def publicar_api(cliente: httpx.AsyncClient, gancho: str, sha: str) -> None:
    """`POST <gancho>&ref=<sha>`: Render publica ese commit y no la punta de la rama. El gancho ya trae `?key=`.

    El mensaje de error lleva el estado HTTP y nunca la URL, porque la clave del gancho va en ella.
    """
    separador = "&" if "?" in gancho else "?"
    try:
        respuesta = await cliente.post(f"{gancho}{separador}ref={sha}")
    except httpx.HTTPError as error:
        raise ErrorDespliegue(f"No se pudo llamar al gancho de Render ({type(error).__name__}).") from None
    if respuesta.is_error:
        raise ErrorDespliegue(f"El gancho de Render respondió {respuesta.status_code}.")


def _sin_secretos(texto: str, entorno: Mapping[str, str]) -> str:
    for nombre in VARIABLES_SECRETAS:
        if entorno.get(nombre):
            texto = texto.replace(entorno[nombre], "***")
    return texto


def correr_npx(args: Sequence[str], directorio: Path, entorno: Mapping[str, str]) -> str:
    """Corre `args` (una orden `npx --no-install ...`) en `directorio` y devuelve su salida estándar.

    Si termina con error lanza `ErrorDespliegue` con la salida de errores, sin el valor de los secretos de `entorno`.
    """
    orden = list(args)
    ejecutable = shutil.which(orden[0])
    if ejecutable:
        orden[0] = ejecutable
    nombre = " ".join(args[2:4])
    try:
        resultado = subprocess.run(
            orden,
            cwd=directorio,
            env=dict(entorno),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=PLAZO_NPX_SEGUNDOS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ErrorDespliegue(f"No se pudo correr {nombre}: {type(error).__name__}") from None
    if resultado.returncode != 0:
        cola = _sin_secretos((resultado.stderr or resultado.stdout).strip()[-1500:], entorno)
        raise ErrorDespliegue(f"{nombre} falló ({resultado.returncode}): {cola}")
    return resultado.stdout


def publicar_web(directorio: Path, correr: Correr | None = None, version: str | None = None) -> str:
    """Publica exactamente el checkout de `directorio` con la CLI de Vercel fijada en `package-lock.json`.

    `vercel pull`, `vercel build --prod` y `vercel deploy --prebuilt --prod`, con `VERCEL_TOKEN`, `VERCEL_ORG_ID` y
    `VERCEL_PROJECT_ID` del entorno (la CLI los lee sola; no van en la línea de órdenes). Devuelve la URL del despliegue. Un
    gancho de Vercel construiría la punta de `main` y no este commit. Sin `correr`, las órdenes salen con `correr_npx`.

    La web lee `ABASTO_VERSION` en cada petición (no se incrusta al construir), y `deploy --prebuilt` corre con las variables del
    proyecto de Vercel: por eso `version` se pasa al despliegue con `--env ABASTO_VERSION=<sha>`, que manda sobre el proyecto.
    """
    if correr is None:

        def correr(args: Sequence[str]) -> str:
            return correr_npx(args, directorio, os.environ)

    base = ("npx", "--no-install", "vercel")
    correr([*base, "pull", "--yes", "--environment=production"])
    correr([*base, "build", "--prod"])
    con_version = ["--env", f"ABASTO_VERSION={version}"] if version else []
    salida = correr([*base, "deploy", "--prebuilt", "--prod", *con_version])
    lineas = [linea.strip() for linea in salida.splitlines() if linea.strip()]
    if not lineas:
        raise ErrorDespliegue("vercel deploy no devolvió la URL del despliegue.")
    return lineas[-1]


def _requerir(entorno: Mapping[str, str], *nombres: str) -> dict[str, str]:
    faltan = [nombre for nombre in nombres if not entorno.get(nombre)]
    if faltan:
        raise ErrorDespliegue(f"Falta la variable de entorno {', '.join(faltan)}.")
    return {nombre: entorno[nombre] for nombre in nombres}


def _sha(valor: str) -> str:
    if not _SHA.match(valor):
        raise argparse.ArgumentTypeError("debe ser un SHA completo de 40 caracteres hexadecimales en minúscula")
    return valor


def _piezas(valor: str) -> list[str]:
    piezas = [pieza for pieza in valor.split(",") if pieza]
    desconocidas = [pieza for pieza in piezas if pieza not in PIEZAS]
    if not piezas or desconocidas:
        raise argparse.ArgumentTypeError(f"las piezas válidas son {', '.join(PIEZAS)}; se recibió {valor!r}")
    return piezas


def leer_argumentos(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="desplegar_pruebas", description="Despliegue a pruebas con comprobación y vuelta atrás."
    )
    parser.add_argument("--version", type=_sha, help="commit que se publica")
    parser.add_argument("--anterior", type=_sha, help="último commit desplegado en verde")
    parser.add_argument("--revertir", action="store_true", help="vuelve a publicar --anterior, sin migrar")
    parser.add_argument("--piezas", type=_piezas, help="con --revertir: api, web o api,web")
    parser.add_argument("--etapa", choices=ETAPAS, default="todo")
    parser.add_argument("--directorio", type=Path, default=Path("."), help="checkout que se publica en la web")
    parser.add_argument("--piezas-de-fallo", choices=FALLOS, help="imprime las piezas a revertir")
    parser.add_argument("--estado-de-la-base", choices=FALLOS, help="imprime lo que el aviso dice de la base")
    argumentos = parser.parse_args(argv)
    if argumentos.piezas_de_fallo or argumentos.estado_de_la_base:
        return argumentos
    if argumentos.revertir:
        if argumentos.anterior is None or argumentos.piezas is None:
            parser.error("--revertir necesita --anterior y --piezas")
    elif argumentos.version is None:
        parser.error("hace falta --version")
    elif argumentos.etapa == "todo" and argumentos.anterior is None:
        parser.error("hace falta --anterior")
    return argumentos


def _fallo(motivo: str | None, anterior: str | None) -> int:
    print(f"Despliegue fallido: {motivo}", file=sys.stderr)
    if anterior:
        print(f"Vuelta atrás: volver a publicar {anterior}.", file=sys.stderr)
    return 1


async def ejecutar(
    argumentos: argparse.Namespace,
    cliente: httpx.AsyncClient,
    entorno: Mapping[str, str],
    correr: Correr | None = None,
    *,
    reloj: Reloj = time.monotonic,
    dormir: Dormir = asyncio.sleep,
) -> int:
    """Corre lo que piden los argumentos y devuelve el código de salida: 0 si todo resultó, 1 si una comprobación no llegó.

    Una variable que falta o una orden que falla lanzan `ErrorDespliegue` (el `main` las vuelve un mensaje y el código 1).
    """
    sha: str = argumentos.anterior if argumentos.revertir else argumentos.version
    etapas = (
        {"publicar_api", "esperar_version", "publicar_web", "esperar_web"} if argumentos.etapa == "todo" else {argumentos.etapa}
    )
    piezas = argumentos.piezas if argumentos.revertir else list(PIEZAS)
    plazo, intervalo = float(PLAZO_COMPROBACION_SEGUNDOS), intervalo_de_comprobacion()
    anterior = None if argumentos.revertir else argumentos.anterior

    if "publicar_api" in etapas and "api" in piezas:
        gancho = _requerir(entorno, "RENDER_GANCHO_PRUEBAS")["RENDER_GANCHO_PRUEBAS"]
        await publicar_api(cliente, gancho, sha)
        print(f"API publicada en Render: {sha[:LARGO_VERSION_VISIBLE]}.")
    if "esperar_version" in etapas and not argumentos.revertir:
        url_api = _requerir(entorno, "API_PRUEBAS_URL")["API_PRUEBAS_URL"]
        resultado = await esperar_version(
            cliente, url_api, sha, plazo_segundos=plazo, intervalo_segundos=intervalo, reloj=reloj, dormir=dormir
        )
        if not resultado.exito:
            return _fallo(resultado.motivo, anterior)
        print(f"La API responde la versión nueva (intentos: {resultado.intentos}).")
    if "publicar_web" in etapas and "web" in piezas:
        _requerir(entorno, "VERCEL_TOKEN", "VERCEL_ORG_ID", "VERCEL_PROJECT_ID")
        directorio: Path = argumentos.directorio
        if correr is None:
            entorno_web = {**os.environ, **entorno, "ABASTO_VERSION": sha}

            def correr_vercel(args: Sequence[str]) -> str:
                return correr_npx(args, directorio, entorno_web)

            correr = correr_vercel
        url = publicar_web(directorio, correr, sha)
        print(f"Web publicada en Vercel: {url}")
    if "esperar_web" in etapas and not argumentos.revertir:
        url_web = _requerir(entorno, "WEB_PRUEBAS_URL")["WEB_PRUEBAS_URL"]
        resultado = await esperar_web(
            cliente, url_web, sha, plazo_segundos=plazo, intervalo_segundos=intervalo, reloj=reloj, dormir=dormir
        )
        if not resultado.exito:
            return _fallo(resultado.motivo, anterior)
        print(f"La web muestra la versión nueva (intentos: {resultado.intentos}).")
    return 0


async def _correr(argumentos: argparse.Namespace) -> int:
    async with httpx.AsyncClient(timeout=PLAZO_PUBLICACION_SEGUNDOS, follow_redirects=True) as cliente:
        return await ejecutar(argumentos, cliente, os.environ)


def main(argv: Sequence[str] | None = None) -> int:
    argumentos = leer_argumentos(argv)
    if argumentos.piezas_de_fallo:
        print(",".join(piezas_a_revertir(argumentos.piezas_de_fallo)))
        return 0
    if argumentos.estado_de_la_base:
        print(estado_de_la_base(argumentos.estado_de_la_base))
        return 0
    try:
        return asyncio.run(_correr(argumentos), loop_factory=fabrica_de_bucle)
    except ErrorDespliegue as error:
        print(f"Despliegue fallido: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
