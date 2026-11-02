"""Formato único de error de la API (07 RF-API-003): catálogo, excepción, traducción de la base y manejadores."""

from abasto_api.errores.base_datos import traducir_error_bd
from abasto_api.errores.catalogo import (
    ESTADO_HTTP,
    EXCLUIDOS_C3,
    MENSAJE_POR_DEFECTO,
    CodigoCampo,
    CodigoError,
)
from abasto_api.errores.excepciones import CampoInvalido, ErrorAbasto
from abasto_api.errores.manejadores import campo_de_ubicacion, cuerpo_de_error, registrar_manejadores

__all__ = [
    "ESTADO_HTTP",
    "EXCLUIDOS_C3",
    "MENSAJE_POR_DEFECTO",
    "CampoInvalido",
    "CodigoCampo",
    "CodigoError",
    "ErrorAbasto",
    "campo_de_ubicacion",
    "cuerpo_de_error",
    "registrar_manejadores",
    "traducir_error_bd",
]
