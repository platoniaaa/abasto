"""Qué IA usa Abastín, por variables de entorno: `ABASTO_IA_PROVEEDOR`, `ABASTO_IA_MODELO` y la clave propia de cada proveedor.

Vacías = Claude con su modelo de siempre. Un valor inválido o una clave ausente nunca detiene la API: `crear` devuelve `None` y
Abastín muestra el mensaje amable. Un modelo fuera de la lista del proveedor se rechaza: no tiene precio conocido y el tope no se
podría calcular. Los registros nombran la variable con el problema, nunca su valor (podría ser una clave pegada por error).
"""

import functools
import logging
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Final

from abasto_api.abastin.ia import ProveedorIA
from abasto_api.adaptadores.claude import conversacion as claude
from abasto_api.adaptadores.gemini import conversacion as gemini

_REGISTRO = logging.getLogger("abasto_api.adaptadores.ia")

PROVEEDOR_DEFECTO: Final = "claude"


@dataclass(frozen=True)
class Opcion:
    variable_clave: str
    modelo_defecto: str
    modelos: frozenset[str]
    crear: Callable[[str, str], ProveedorIA]
    """Recibe la clave y el modelo."""


PROVEEDORES: Final[Mapping[str, Opcion]] = {
    "claude": Opcion(
        "ANTHROPIC_API_KEY",
        claude.MODELO,
        claude.MODELOS,
        lambda clave, modelo: claude.ProveedorClaude(claude.crear_cliente(clave), modelo),
    ),
    "gemini": Opcion(
        "GEMINI_API_KEY", gemini.MODELO, gemini.MODELOS, lambda clave, modelo: gemini.ProveedorGemini(clave, modelo)
    ),
}


@functools.lru_cache(maxsize=16)
def _avisar(problema: str) -> None:
    """Una vez por proceso y por problema: el panel pregunta el estado a cada rato."""
    _REGISTRO.warning("Abastín sin IA: %s", problema)


def elegir(entorno: Mapping[str, str]) -> tuple[Opcion, str] | None:
    """El proveedor y el modelo del entorno, o `None` si alguno no es válido."""
    opcion = PROVEEDORES.get(entorno.get("ABASTO_IA_PROVEEDOR", "").strip().lower() or PROVEEDOR_DEFECTO)
    if opcion is None:
        _avisar("ABASTO_IA_PROVEEDOR no es uno de los proveedores conocidos")
        return None
    modelo = entorno.get("ABASTO_IA_MODELO", "").strip() or opcion.modelo_defecto
    if modelo not in opcion.modelos:
        _avisar("ABASTO_IA_MODELO no es un modelo con precio conocido del proveedor elegido")
        return None
    return opcion, modelo


def crear(entorno: Mapping[str, str] | None = None) -> ProveedorIA | None:
    entorno = os.environ if entorno is None else entorno
    elegido = elegir(entorno)
    if elegido is None:
        return None
    opcion, modelo = elegido
    clave = entorno.get(opcion.variable_clave, "").strip()
    if not clave:
        _avisar(f"falta {opcion.variable_clave}")
        return None
    if not (clave.isascii() and clave.isprintable()):
        # httpx la rechazaría con un error que la incluye.
        _avisar(f"{opcion.variable_clave} tiene caracteres que no van en una clave")
        return None
    return opcion.crear(clave, modelo)
