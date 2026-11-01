"""Detector de nombres del prototipo en el repositorio (06 RF-PRU-010.CA2; RF-ARQ-002.CA4: nombre de la empresa ficticia).

Los nombres de la empresa ficticia del prototipo y sus marcas no pueden estar en ningún archivo, pero el detector tampoco
puede contenerlos: guarda solo sus huellas. La huella de un nombre es el SHA-256 del nombre normalizado (`normalizar`).
Para revisar un archivo se normaliza cada línea, se juntan las palabras de todo el archivo (cada una con su número de línea),
se toman todas las secuencias de 1 a `MAXIMO_PALABRAS` palabras seguidas y se comparan sus huellas con las prohibidas. Así un
nombre se encuentra aunque cambien las mayúsculas, las tildes o la puntuación, aunque lo parta un salto de línea (LF, CRLF o
CR solo: los docstrings, los comentarios y la prosa se cortan a ~120 columnas) y sin que el texto prohibido aparezca en
ningún lado. Un nombre partido se informa en la línea de su primera palabra. Las líneas vacías, la sangría y los signos como
`#` no separan un nombre: son los mismos espacios de `normalizar`. Por lo mismo, la última palabra de una línea y la primera
de la que sigue cuentan como seguidas, y pueden formar un nombre que nadie escribió (un falso positivo posible, que se
resuelve cambiando el texto). Cada archivo se revisa por separado: el final de uno no se junta con el comienzo de otro.

Uso:
- `uv run python -m infra.ci.sin_datos_prototipo --huella`, en una terminal de PowerShell (en la mintty de Git Bash,
  `getpass` no recibe el teclado): pide cada nombre sin mostrarlo y escribe las huellas separadas por comas. El fundador guarda
  ese valor como `HASHES_PROHIBIDOS` en su `.env` local (y, en la Tarea 24, como secreto de GitHub).
- `uv run --env-file .env python -m infra.ci.sin_datos_prototipo`: revisa los archivos que sigue git y sale con 1 si alguno
  contiene una huella de `HASHES_PROHIBIDOS`. Con `ABASTO_EXIGIR_HASHES=si` (CI), una variable vacía también es un error.

No revisa los nombres de los archivos ni el historial de git, solo el contenido de lo que git sigue hoy.
"""

import argparse
import getpass
import hashlib
import os
import re
import subprocess
import sys
import unicodedata
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path

from infra.local.bd_local import salida_en_utf8
from infra.rutas import RAIZ_REPO

MAXIMO_PALABRAS = 4  # un nombre de más palabras no se encontraría entero: `huellas_de` lo rechaza
_STD_INPUT_HANDLE = 0xFFFFFFF6  # STD_INPUT_HANDLE de Win32, (DWORD)-10
_SALTO_DE_LINEA = re.compile(r"\r\n|\r|\n")  # el `\r` solo (Mac antiguo) también termina una línea, como en un editor


class ErrorSinDatosPrototipo(Exception):  # noqa: N818 -- los errores del proyecto llevan el prefijo `Error`
    """No se pudo revisar el repositorio (por ejemplo, `git ls-files` falló)."""


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes, y todo lo que no es alfanumérico pasa a un espacio (los espacios seguidos se juntan en uno)."""
    descompuesto = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(letra for letra in descompuesto if not unicodedata.combining(letra))
    return " ".join("".join(letra if letra.isalnum() else " " for letra in sin_tildes.casefold()).split())


def ngramas(texto: str, maximo: int = MAXIMO_PALABRAS) -> set[str]:
    """Todas las secuencias de 1 a `maximo` palabras seguidas del texto normalizado, separadas por un espacio."""
    if maximo < 1:
        raise ValueError(f"maximo debe ser al menos 1: {maximo}")
    return {secuencia for _, secuencia in _secuencias(normalizar(texto).split(), maximo)}


def _secuencias(palabras: Sequence[str], maximo: int) -> Iterator[tuple[int, str]]:
    """Cada secuencia de 1 a `maximo` palabras seguidas, con la posición de su primera palabra en `palabras`."""
    for inicio in range(len(palabras)):
        for largo in range(1, min(maximo, len(palabras) - inicio) + 1):
            yield inicio, " ".join(palabras[inicio : inicio + largo])


def _palabras_con_linea(texto: str) -> tuple[list[str], list[int]]:
    """Las palabras normalizadas de todo el texto y, en la misma posición, el número de línea (desde 1) de cada una."""
    palabras: list[str] = []
    lineas: list[int] = []
    for numero, linea in enumerate(_SALTO_DE_LINEA.split(texto), start=1):
        de_la_linea = normalizar(linea).split()
        palabras.extend(de_la_linea)
        lineas.extend([numero] * len(de_la_linea))
    return palabras, lineas


def _huella(texto_normalizado: str) -> str:
    return hashlib.sha256(texto_normalizado.encode("utf-8")).hexdigest()


def huellas_de(nombres: Iterable[str]) -> list[str]:
    """SHA-256 de cada nombre normalizado, sin repetir. Rechaza un nombre vacío o de más de `MAXIMO_PALABRAS` palabras.

    Los mensajes de error nunca repiten el nombre: es justo lo que no puede quedar escrito en ninguna parte.
    """
    huellas: dict[str, None] = {}
    for nombre in nombres:
        normal = normalizar(nombre)
        if not normal:
            raise ValueError("El nombre no tiene letras ni números.")
        if len(normal.split()) > MAXIMO_PALABRAS:
            raise ValueError(
                f"El nombre tiene más de {MAXIMO_PALABRAS} palabras y el detector no lo encontraría entero: "
                "escribe solo su parte más distintiva."
            )
        huellas[_huella(normal)] = None
    return list(huellas)


def _archivos_de_git(raiz: Path) -> list[Path]:
    try:
        resultado = subprocess.run(
            ["git", "ls-files", "-z"], cwd=raiz, stdin=subprocess.DEVNULL, capture_output=True, check=False
        )
    except OSError as error:
        raise ErrorSinDatosPrototipo(f"No se pudo correr git para listar los archivos: {error}") from error
    if resultado.returncode != 0:
        detalle = resultado.stderr.decode("utf-8", errors="replace").strip()
        raise ErrorSinDatosPrototipo(f"git ls-files falló ({resultado.returncode}) en {raiz}: {detalle}")
    return [raiz / nombre for nombre in resultado.stdout.decode("utf-8").split("\0") if nombre]


def _leer_texto(ruta: Path) -> str | None:
    """Texto del archivo, o `None` si no es un archivo o es binario (trae bytes nulos). Si no es UTF-8 se lee como latin-1."""
    if not ruta.is_file():
        return None
    datos = ruta.read_bytes()
    if b"\x00" in datos:
        return None
    try:
        return datos.decode("utf-8")
    except UnicodeDecodeError:
        return datos.decode("latin-1")


def coincidencias(raiz: Path, huellas: set[str], archivos: Iterable[Path] | None = None) -> list[tuple[str, int]]:
    """Pares (archivo relativo a `raiz`, en POSIX; número de línea desde 1) donde empieza un nombre de `huellas`.

    Un nombre puede seguir en las líneas siguientes: se informa la línea de su primera palabra (ver el docstring del módulo).
    Con `archivos=None` revisa los que sigue git (`git ls-files`); un archivo que git sigue pero ya no existe se salta, y
    también los binarios. Una ruta relativa de `archivos` se entiende desde `raiz`. Cada línea se informa una sola vez.
    """
    buscadas = {huella.strip().lower() for huella in huellas if huella.strip()}
    candidatos = _archivos_de_git(raiz) if archivos is None else list(archivos)
    encontradas: set[tuple[str, int]] = set()
    for archivo in candidatos:
        ruta = archivo if archivo.is_absolute() else raiz / archivo
        texto = _leer_texto(ruta)
        if texto is None:
            continue
        relativa = ruta.relative_to(raiz).as_posix()
        palabras, lineas = _palabras_con_linea(texto)
        for inicio, secuencia in _secuencias(palabras, MAXIMO_PALABRAS):
            if _huella(secuencia) in buscadas:
                encontradas.add((relativa, lineas[inicio]))
    return sorted(encontradas)


def hay_terminal() -> bool:
    """`True` si la entrada es una consola que `getpass` puede leer.

    En Windows `isatty` también responde que sí para `NUL` (lo que reciben los procesos sin teclado, como los de un agente), y
    ahí `getpass` se cuelga; `GetConsoleMode` solo funciona sobre una consola de verdad. En la mintty de Git Bash la entrada
    es una tubería y `isatty` ya responde que no.
    """
    if sys.stdin is None or not sys.stdin.isatty():
        return False
    if sys.platform != "win32":
        return True
    import ctypes  # solo en Windows
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetStdHandle.argtypes = [wintypes.DWORD]
    kernel32.GetStdHandle.restype = wintypes.HANDLE
    kernel32.GetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.LPDWORD]
    kernel32.GetConsoleMode.restype = wintypes.BOOL
    modo = wintypes.DWORD()
    return bool(kernel32.GetConsoleMode(kernel32.GetStdHandle(_STD_INPUT_HANDLE), ctypes.byref(modo)))


def _huellas_pedidas() -> int:
    if not hay_terminal():
        print(
            "Este comando necesita una terminal de PowerShell: sin teclado de consola (por ejemplo en la mintty de Git Bash), "
            "getpass se cuelga.",
            file=sys.stderr,
        )
        return 1
    print(
        "Escribe el nombre de la empresa ficticia del prototipo y cada una de sus marcas, uno por vez. No se ven al escribirlos "
        "ni se guardan. Enter en blanco para terminar.",
        file=sys.stderr,
    )
    nombres: list[str] = []
    while True:
        nombre = getpass.getpass(f"Nombre o marca {len(nombres) + 1}: ")
        if not nombre.strip():
            break
        try:
            huellas_de([nombre])
        except ValueError as error:
            print(f"{error} Vuelve a escribirlo.", file=sys.stderr)
            continue
        nombres.append(nombre)
    if not nombres:
        print("No escribiste ningún nombre.", file=sys.stderr)
        return 1
    print(",".join(huellas_de(nombres)))
    print(
        "Guarda esa línea en tu .env como HASHES_PROHIBIDOS (y, en la Tarea 24, como secreto de GitHub). "
        "No la pegues en el chat.",
        file=sys.stderr,
    )
    return 0


def _revisar(raiz: Path) -> int:
    huellas = {huella.strip().lower() for huella in os.environ.get("HASHES_PROHIBIDOS", "").split(",") if huella.strip()}
    if not huellas:
        exigidas = os.environ.get("ABASTO_EXIGIR_HASHES") == "si"
        print(
            "HASHES_PROHIBIDOS está vacío: no hay nombres del prototipo que buscar."
            + (" En CI es un error (ABASTO_EXIGIR_HASHES=si)." if exigidas else " Se salta la revisión en este equipo."),
            file=sys.stderr,
        )
        return 1 if exigidas else 0
    encontradas = coincidencias(raiz, huellas)
    for archivo, linea in encontradas:
        print(f"{archivo}:{linea}", file=sys.stderr)
    if encontradas:
        print(
            f"{len(encontradas)} línea(s) contienen un nombre prohibido (el listado muestra solo archivo y línea). "
            "Bórralo: el repositorio no puede traer nada del prototipo (06 RF-PRU-010.CA2).",
            file=sys.stderr,
        )
        return 1
    print(f"Sin nombres del prototipo ({len(huellas)} huellas revisadas).")
    return 0


def main(argv: Sequence[str] | None = None, *, raiz: Path = RAIZ_REPO) -> int:
    salida_en_utf8()
    analizador = argparse.ArgumentParser(description="Busca en el repositorio nombres del prototipo por su huella SHA-256.")
    analizador.add_argument("--huella", action="store_true", help="pide los nombres sin mostrarlos y muestra sus huellas")
    argumentos = analizador.parse_args(argv)
    try:
        return _huellas_pedidas() if argumentos.huella else _revisar(raiz)
    except ErrorSinDatosPrototipo as error:
        print(f"No se pudo revisar el repositorio: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
