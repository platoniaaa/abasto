"""Leer una planilla en un proceso hijo con topes duros (revisión 12-12-2026, cuarta vuelta).

Tres vueltas de topes dentro del lector no convergieron: openpyxl y el lector arman estructuras (estilos, textos, filas, CONTINUE
del .xls…) antes de que un tope las vea, y un archivo de 10 KB a 1 MB podía pasar los 300 MB o congelar la API para todas las
empresas. Ahora cada lectura corre en un intérprete nuevo (`hijo_lector`), no un fork de la API, que se pone él mismo los
topes del sistema operativo antes de abrir el archivo:

- memoria: `ABASTO_LECTURA_MEMORIA_MB` (200 por omisión), con `RLIMIT_AS` en Linux o un Job Object en Windows;
- CPU: `ABASTO_LECTURA_CPU_S` (180 s), con `RLIMIT_CPU` o el tiempo de CPU del Job Object;
- tiempo de pared: `ABASTO_LECTURA_PARED_S` (600 s); al pasarlo, la API mata al hijo.

Un hijo a la vez por proceso: usa el turno de lectura de siempre (`hilos.en_hilo("cargas")`). El archivo va al hijo por disco
(`ruta`), no por memoria. Si el hijo se pasa o muere, la persona ve `ARCHIVO_DEMASIADO_GRANDE` con el consejo para dividir, y
la API sigue atendiendo. Los topes del lector quedan como primera barrera barata (rechazan rápido lo que ya se sabe grande).

El hijo devuelve su resultado en un pickle que la API abre con `_Desempaque`, que solo arma clases del lector y tipos de
datos simples: aunque el hijo procesó un archivo hostil, no puede hacer que la API construya otra cosa.
"""

import contextlib
import io
import logging
import os
import pickle
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Final

from abasto_api.compras import hilos, lector, xls
from abasto_api.compras.planillas import TipoPlanilla

_log = logging.getLogger(__name__)

MEMORIA_MB_POR_OMISION: Final = 200
CPU_S_POR_OMISION: Final = 180
PARED_S_POR_OMISION: Final = 600

CAUSA_DEMASIADO_PESADO: Final = "revisarlo pide más memoria o tiempo de los que podemos usar para un solo archivo"


@dataclass(frozen=True)
class Topes:
    memoria_mb: int
    cpu_s: int
    pared_s: int

    @classmethod
    def del_entorno(cls, entorno: dict[str, str] | None = None) -> Topes:
        valores = os.environ if entorno is None else entorno

        def numero(nombre: str, omision: int) -> int:
            texto = valores.get(nombre, "").strip()
            return int(texto) if texto.isdigit() and int(texto) > 0 else omision

        return cls(
            numero("ABASTO_LECTURA_MEMORIA_MB", MEMORIA_MB_POR_OMISION),
            numero("ABASTO_LECTURA_CPU_S", CPU_S_POR_OMISION),
            numero("ABASTO_LECTURA_PARED_S", PARED_S_POR_OMISION),
        )


def demasiado_pesado(tipo: str | None) -> lector.ArchivoInvalido:
    return lector.ArchivoInvalido("ARCHIVO_DEMASIADO_GRANDE", xls.mensaje_libro_grande(tipo, CAUSA_DEMASIADO_PESADO))


_PERMITIDOS: Final = {
    "builtins": {"list", "dict", "tuple", "set", "frozenset", "str", "bytes", "int", "float", "bool", "complex", "slice"},
    "datetime": {"date", "datetime", "time", "timedelta", "timezone"},
    "decimal": {"Decimal"},
    "collections": {"OrderedDict", "Counter"},
}
_MODULOS_PROPIOS: Final = {"abasto_api.compras.lector", "abasto_api.compras.planillas"}


class _Desempaque(pickle.Unpickler):
    """Solo arma lo que puede traer un `Analisis`: clases del lector y tipos de datos simples. Nunca funciones: un pickle
    puede llamar lo que nombra, y el hijo acaba de procesar un archivo hostil."""

    def find_class(self, module: str, name: str) -> Any:
        if module in _MODULOS_PROPIOS and not name.startswith("_"):
            clase = super().find_class(module, name)
            if isinstance(clase, type):
                return clase
        elif name in _PERMITIDOS.get(module, set()):
            return super().find_class(module, name)
        raise pickle.UnpicklingError(f"clase no permitida en el resultado de la lectura: {module}.{name}")


def _entorno_minimo() -> dict[str, str]:
    """El hijo no necesita secretos (base, claves, correo): solo lo mínimo para que el intérprete arranque."""
    nombres = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL")
    return {n: os.environ[n] for n in nombres if n in os.environ}


def _correr_hijo(trabajo: dict[str, Any], topes: Topes, tipo: str) -> lector.Analisis:
    memoria = topes.memoria_mb * 1024 * 1024
    with tempfile.TemporaryDirectory(prefix="abasto-lectura-", ignore_cleanup_errors=True) as carpeta:
        salida = Path(carpeta) / "resultado.pickle"
        errores = Path(carpeta) / "errores.txt"
        trabajo = {**trabajo, "salida": str(salida)}
        orden = [sys.executable, "-I", "-m", "abasto_api.compras.hijo_lector", str(memoria), str(topes.cpu_s)]
        with errores.open("wb") as salida_errores:
            proceso = subprocess.Popen(  # noqa: S603 -- el intérprete propio y un módulo fijo
                orden, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=salida_errores, env=_entorno_minimo()
            )
            try:
                proceso.communicate(pickle.dumps(trabajo, protocol=pickle.HIGHEST_PROTOCOL), timeout=topes.pared_s)
            except subprocess.TimeoutExpired:
                proceso.kill()
                proceso.wait()
                _log.warning("lectura aislada: el hijo pasó %s s de tiempo de pared y se detuvo", topes.pared_s)
                raise demasiado_pesado(tipo) from None
        if not salida.exists() or salida.stat().st_size == 0:
            final = errores.read_bytes()[-2000:].decode("utf-8", "replace")
            _log.warning("lectura aislada: el hijo terminó con %s sin resultado. %s", proceso.returncode, final)
            raise demasiado_pesado(tipo)
        if salida.stat().st_size > memoria:
            raise demasiado_pesado(tipo)
        with salida.open("rb") as archivo:
            resultado = _Desempaque(archivo).load()
    match resultado:
        case ("ok", lector.Analisis() as analisis):
            return analisis
        case ("invalido", str(codigo), str(mensaje)):
            raise lector.ArchivoInvalido(codigo, mensaje)
        case ("memoria",):
            _log.warning("lectura aislada: el hijo se quedó sin memoria (%s MB)", topes.memoria_mb)
            raise demasiado_pesado(tipo)
        case ("error", str(texto)):
            raise RuntimeError(f"la lectura aislada falló: {texto}")
    raise RuntimeError("la lectura aislada devolvió algo inesperado")


def _opciones(
    hoja: str | None,
    fila_encabezado: int | None,
    elegido: dict[int, str | None] | None,
    recordado: dict[str, str] | None,
    fusiones: Iterable[lector.Fusion],
    existentes: Iterable[str],
    hoy: date | None,
    sin_cantidad: lector.SinCantidad,
) -> dict[str, Any]:
    return {
        "hoja": hoja,
        "fila_encabezado": fila_encabezado,
        "elegido": elegido,
        "recordado": recordado,
        "fusiones": list(fusiones),
        "existentes": list(existentes),
        "hoy": hoy,
        "sin_cantidad": sin_cantidad,
    }


async def analizar_archivo(
    tipo: TipoPlanilla,
    ruta: Path,
    nombre: str,
    *,
    hoja: str | None = None,
    fila_encabezado: int | None = None,
    elegido: dict[int, str | None] | None = None,
    recordado: dict[str, str] | None = None,
    fusiones: Iterable[lector.Fusion] = (),
    existentes: Iterable[str] = (),
    hoy: date | None = None,
    sin_cantidad: lector.SinCantidad = "error",
    topes: Topes | None = None,
) -> lector.Analisis:
    """`lector.analizar` del archivo en `ruta`, en un hijo con topes y con el turno de lectura del proceso."""
    trabajo = {
        "tipo": tipo,
        "ruta": str(ruta),
        "nombre": nombre,
        "opciones": _opciones(hoja, fila_encabezado, elegido, recordado, fusiones, existentes, hoy, sin_cantidad),
    }
    return await hilos.en_hilo("cargas", _correr_hijo, trabajo, topes or Topes.del_entorno(), tipo)


@contextlib.contextmanager
def archivo_temporal(escribir: Callable[[io.BufferedWriter], None] | bytes) -> Iterator[Path]:
    """Un archivo en disco para el hijo, que se borra al salir. `escribir` recibe el archivo abierto (escribe por partes)."""
    with tempfile.TemporaryDirectory(prefix="abasto-planilla-") as carpeta:
        ruta = Path(carpeta) / "archivo"
        with ruta.open("wb") as archivo:
            if isinstance(escribir, bytes):
                archivo.write(escribir)
            else:
                escribir(archivo)
        yield ruta


async def analizar_bytes(tipo: TipoPlanilla, contenido: bytes, nombre: str, **opciones: Any) -> lector.Analisis:
    """Igual que `analizar_archivo` para un contenido que ya está en memoria (subida directa, conectores)."""
    with archivo_temporal(contenido) as ruta:
        return await analizar_archivo(tipo, ruta, nombre, **opciones)
