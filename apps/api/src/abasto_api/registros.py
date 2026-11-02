"""Registros en JSON, una línea por evento, con los mismos campos en la API y en el trabajador (06 RF-OPS-004).

Cada línea lleva `CAMPOS_REGISTRO` y, aparte, un `mensaje` corto con los datos personales enmascarados. Nunca lleva la consulta de
la petición, cuerpos, cabeceras ni correos: la petición se describe por la plantilla de su ruta (`/api/v1/salud`), no por la
dirección que pidió la persona. Salen por la salida estándar, que es de donde Render los recoge.
"""

import functools
import inspect
import json
import logging
import sys
from collections.abc import Callable
from contextvars import ContextVar
from datetime import datetime
from time import perf_counter
from typing import Any, Literal, TypeVar, cast
from uuid import UUID
from zoneinfo import ZoneInfo

from abasto_api.config import Configuracion
from abasto_api.privacidad import enmascarar_texto
from abasto_api.solicitud import solicitud_actual, solicitud_o_nueva

CAMPOS_REGISTRO = (
    "instante",
    "nivel",
    "pieza",
    "ambiente",
    "version",
    "solicitud_id",
    "empresa_id",
    "usuario_id",
    "ruta",
    "trabajo",
    "duracion_ms",
    "resultado",
)
"""Los campos de cada línea, en orden (06 RF-OPS-004.CA1). `trabajo` solo está en las líneas de un trabajo."""

empresa_actual: ContextVar[str | None] = ContextVar("empresa_actual", default=None)
usuario_actual: ContextVar[str | None] = ContextVar("usuario_actual", default=None)
"""Empresa y persona de la solicitud en curso; los fija quien resuelve el contexto (B1) y los lee el registro."""

F = TypeVar("F", bound=Callable[..., Any])

Pieza = Literal["api", "trabajador"]

_ZONA = ZoneInfo("America/Santiago")
_NIVELES = {
    logging.DEBUG: "debug",
    logging.INFO: "info",
    logging.WARNING: "aviso",
    logging.ERROR: "error",
    logging.CRITICAL: "error",
}
_ESPACIOS_DE_NOMBRES = ("abasto", "abasto_api")
"""Los registradores que configura `configurar_registros`: `abasto` (los de `obtener_registrador`) y los del paquete."""
_MARCA = "_registro_abasto"

_ambiente = "local"
_version = ""


class _FormatoJson(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        linea: dict[str, Any] = {
            "instante": datetime.fromtimestamp(record.created, _ZONA).isoformat(timespec="milliseconds"),
            "nivel": _NIVELES.get(record.levelno, "info"),
            "pieza": getattr(record, "pieza", "api"),
            "ambiente": _ambiente,
            "version": _version,
            "solicitud_id": getattr(record, "solicitud_id", None) or solicitud_actual.get(None),
            "empresa_id": getattr(record, "empresa_id", None) or empresa_actual.get(),
            "usuario_id": getattr(record, "usuario_id", None) or usuario_actual.get(),
            "ruta": getattr(record, "ruta", None),
            "trabajo": getattr(record, "trabajo", None),
            "duracion_ms": getattr(record, "duracion_ms", None),
            "resultado": getattr(record, "resultado", None),
        }
        if linea["trabajo"] is None:
            del linea["trabajo"]
        linea["mensaje"] = enmascarar_texto(record.getMessage())
        return json.dumps(linea, ensure_ascii=False, default=str)


class _SalidaEstandar(logging.StreamHandler):  # type: ignore[type-arg]
    """Escribe en la `sys.stdout` de cada momento, no en la que había al crear el manejador (las pruebas la reemplazan)."""

    def __init__(self) -> None:
        super().__init__()
        setattr(self, _MARCA, True)

    @property
    def stream(self) -> Any:
        return sys.stdout

    @stream.setter
    def stream(self, _valor: Any) -> None:
        pass


def configurar_registros(config: Configuracion) -> None:
    """Deja los registradores de Abasto escribiendo líneas JSON en la salida estándar. Se puede llamar más de una vez."""
    global _ambiente, _version  # noqa: PLW0603 -- el formato lee el ambiente y la versión del proceso
    _ambiente, _version = config.ambiente, config.version
    nivel = logging.DEBUG if config.ambiente in ("local", "ci") else logging.INFO
    manejador = _SalidaEstandar()
    manejador.setFormatter(_FormatoJson())
    for nombre in _ESPACIOS_DE_NOMBRES:
        registrador = logging.getLogger(nombre)
        for anterior in [h for h in registrador.handlers if getattr(h, _MARCA, False)]:
            registrador.removeHandler(anterior)
        registrador.addHandler(manejador)
        registrador.setLevel(nivel)


def obtener_registrador(pieza: Pieza) -> logging.LoggerAdapter[logging.Logger]:
    """El registrador de una pieza: cada línea sale con `pieza`; los demás campos se pasan en `extra=`."""
    return logging.LoggerAdapter(logging.getLogger("abasto"), {"pieza": pieza}, merge_extra=True)


def _linea_de_trabajo(nombre: str, nivel: int, mensaje: str, **campos: object) -> None:
    obtener_registrador("trabajador").log(nivel, mensaje, extra={"trabajo": nombre, **campos})


def envolver_trabajo(nombre: str) -> Callable[[F], F]:
    """Decorador de un trabajo (corrutina o función): una línea al empezar y otra al terminar, con su duración y su resultado."""

    def decorar(funcion: F) -> F:
        def terminar(inicio: float, resultado: str) -> None:
            nivel = logging.ERROR if resultado == "error" else logging.INFO
            _linea_de_trabajo(
                nombre, nivel, "trabajo terminado", duracion_ms=int((perf_counter() - inicio) * 1000), resultado=resultado
            )

        if inspect.iscoroutinefunction(funcion):

            @functools.wraps(funcion)
            async def asincrona(*args: Any, **kwargs: Any) -> Any:
                _linea_de_trabajo(nombre, logging.INFO, "trabajo iniciado")
                inicio = perf_counter()
                try:
                    valor = await funcion(*args, **kwargs)
                except BaseException:
                    terminar(inicio, "error")
                    raise
                terminar(inicio, "ok")
                return valor

            return cast(F, asincrona)

        @functools.wraps(funcion)
        def sincrona(*args: Any, **kwargs: Any) -> Any:
            _linea_de_trabajo(nombre, logging.INFO, "trabajo iniciado")
            inicio = perf_counter()
            try:
                valor = funcion(*args, **kwargs)
            except BaseException:
                terminar(inicio, "error")
                raise
            terminar(inicio, "ok")
            return valor

        return cast(F, sincrona)

    return decorar


def argumentos_de_trabajo(entidad: str, entidad_id: UUID, empresa_id: UUID, disparado_por: UUID | None) -> dict[str, object]:
    """Argumentos de un trabajo (07 RF-API-018.CA2): la versión, la empresa, la entidad, quién lo disparó y la traza."""
    return {
        "v": 1,
        "empresa_id": str(empresa_id),
        f"{entidad}_id": str(entidad_id),
        "disparado_por": str(disparado_por) if disparado_por is not None else None,
        "traza_id": solicitud_o_nueva(),
    }
