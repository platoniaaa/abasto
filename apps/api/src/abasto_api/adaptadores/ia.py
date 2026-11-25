"""Qué IA usa Abastín, por variables de entorno: `ABASTO_IA_PROVEEDOR`, `ABASTO_IA_MODELO` y la clave propia de cada proveedor.

Vacías = Claude con su modelo de siempre. Un valor inválido o una clave ausente nunca detiene la API: `crear` devuelve `None` y
Abastín muestra el mensaje amable. Un modelo fuera de la lista del proveedor se rechaza: no tiene precio conocido y el tope no se
podría calcular. Los registros nombran la variable con el problema, nunca su valor (podría ser una clave pegada por error).
"""

import functools
import logging
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Final
from uuid import UUID

from abasto_api.abastin.ia import ProveedorIA
from abasto_api.adaptadores.claude import conversacion as claude
from abasto_api.adaptadores.gemini import conversacion as gemini

_REGISTRO = logging.getLogger("abasto_api.adaptadores.ia")

PROVEEDOR_DEFECTO: Final = "claude"
MODO_PAGADO: Final = "pagado"
MODO_SOLO_SIMULADOS: Final = "solo_simulados"
AMBIENTES_SIN_MODO: Final = frozenset({"local", "ci"})
"""Los únicos con datos inventados por definición: ahí el modo puede ir vacío. Cualquier otro, o ninguno, lo exige."""
_FORMA_EMPRESA: Final = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")


@dataclass(frozen=True)
class Opcion:
    variable_clave: str
    modelo_defecto: str
    modelos: frozenset[str]
    crear: Callable[[str, str], ProveedorIA]
    """Recibe la clave y el modelo."""
    variable_modo: str | None = None
    variable_empresas: str | None = None
    """Con `variable_modo`, quién puede usar el proveedor lo dice `_permitido`."""


PROVEEDORES: Final[Mapping[str, Opcion]] = {
    "claude": Opcion(
        "ANTHROPIC_API_KEY",
        claude.MODELO,
        claude.MODELOS,
        lambda clave, modelo: claude.ProveedorClaude(claude.crear_cliente(clave), modelo),
    ),
    "gemini": Opcion(
        "GEMINI_API_KEY",
        gemini.MODELO,
        gemini.MODELOS,
        lambda clave, modelo: gemini.ProveedorGemini(clave, modelo),
        "ABASTO_GEMINI_MODO",
        "ABASTO_GEMINI_EMPRESAS_SIMULADAS",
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


def empresas_simuladas(lista: str) -> frozenset[UUID]:
    """Los ids de la lista separada por comas; vacía si falta o si alguno no es un UUID (una lista a medias no se adivina)."""
    ids = [x.strip().lower() for x in lista.split(",")]
    return frozenset(UUID(x) for x in ids) if all(_FORMA_EMPRESA.fullmatch(x) for x in ids) else frozenset()


def _permitido(opcion: Opcion, entorno: Mapping[str, str], empresa_id: UUID | None) -> bool:
    """Si la empresa de la sesión puede mandar sus datos a este proveedor. Es el único control y está antes de crear el
    proveedor: sin él no se abre una charla, ni se lee la historia, ni se arma una petición.

    `pagado`: el fundador confirma que la clave es de un proyecto con facturación activa; todas las empresas.
    `solo_simulados`: cuota gratis; solo las empresas de la lista, que tienen datos inventados. Cualquier otro valor: ninguna.
    """
    if opcion.variable_modo is None or opcion.variable_empresas is None:
        return True
    modo = entorno.get(opcion.variable_modo, "").strip().lower()
    if not modo and entorno.get("ABASTO_AMBIENTE", "").strip().lower() in AMBIENTES_SIN_MODO:
        return True
    if modo == MODO_PAGADO:
        return True
    if modo != MODO_SOLO_SIMULADOS:
        _avisar(f"{opcion.variable_modo} debe valer {MODO_PAGADO} o {MODO_SOLO_SIMULADOS}")
        return False
    empresas = empresas_simuladas(entorno.get(opcion.variable_empresas, ""))
    if not empresas:
        _avisar(f"{opcion.variable_empresas} está vacía o tiene algo que no es el id de una empresa")
    return empresa_id in empresas


def crear(empresa_id: UUID | None, entorno: Mapping[str, str] | None = None) -> ProveedorIA | None:
    """El proveedor configurado para la empresa de la sesión (`None` = fuera de una empresa), o `None` si no puede usarse."""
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
    if not _permitido(opcion, entorno, empresa_id):
        return None
    return opcion.crear(clave, modelo)
