"""Modelos base de entrada y salida (07 RF-API-001.CA2; 06 RF-SEG-003.CA2).

La empresa, la persona, el rol y las sucursales de la solicitud salen de la sesión, nunca de lo que envía el cliente: un modelo
de entrada rechaza esos campos, y `rechazar_parametros_de_contexto` los rechaza en los parámetros de la ruta.
"""

from typing import Any

from fastapi import Request
from pydantic import BaseModel, ConfigDict, ValidationError, model_validator
from pydantic_core import InitErrorDetails, PydanticCustomError

from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_CAMPO

CAMPOS_DE_CONTEXTO = frozenset({"empresa_id", "usuario_id", "rol", "sucursal_ids"})
"""Campos que solo fija el servidor desde la sesión (06 RF-SEG-003.CA2)."""

PREFIJO_PLATAFORMA = "/api/v1/plataforma/"
"""Las rutas del panel del fundador (07 RF-API-001.CA1) sí reciben una empresa como dato."""

TIPO_CAMPO_NO_PERMITIDO = "campo_no_permitido"


def _prohibidos(valor: Any, ruta: tuple[str | int, ...] = ()) -> list[tuple[str | int, ...]]:
    """Las rutas de cada campo de contexto que hay en `valor`, a cualquier nivel de objetos y listas."""
    hallados: list[tuple[str | int, ...]] = []
    if isinstance(valor, dict):
        for clave, hijo in valor.items():
            if clave in CAMPOS_DE_CONTEXTO:
                hallados.append((*ruta, clave))
            else:
                hallados.extend(_prohibidos(hijo, (*ruta, str(clave))))
    elif isinstance(valor, list | tuple):
        for posicion, hijo in enumerate(valor):
            hallados.extend(_prohibidos(hijo, (*ruta, posicion)))
    return hallados


class ModeloEntrada(BaseModel):
    """Base de todo cuerpo de entrada: rechaza campos desconocidos y campos de contexto, en cualquier nivel."""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _rechazar_campos_de_contexto(cls, datos: Any) -> Any:
        rutas = _prohibidos(datos)
        if rutas:
            detalles = [
                InitErrorDetails(
                    type=PydanticCustomError(TIPO_CAMPO_NO_PERMITIDO, "Este dato no se puede enviar."), loc=ruta, input=None
                )
                for ruta in rutas
            ]
            raise ValidationError.from_exception_data(cls.__name__, detalles)
        return datos


class ModeloSalida(BaseModel):
    """Base de todo cuerpo de salida. Se arma desde atributos (filas y objetos) además de diccionarios."""

    model_config = ConfigDict(from_attributes=True)


def rechazar_parametros_de_contexto(request: Request) -> None:
    """Dependencia de FastAPI: 422 `VALIDACION` si los parámetros traen un campo de contexto. No mira las rutas de plataforma."""
    if request.url.path.startswith(PREFIJO_PLATAFORMA):
        return
    prohibidos = [nombre for nombre in request.query_params if nombre in CAMPOS_DE_CONTEXTO]
    if prohibidos:
        raise ErrorAbasto(
            CodigoError.VALIDACION,
            campos=[
                CampoInvalido(
                    campo=nombre,
                    codigo=CodigoCampo.CAMPO_NO_PERMITIDO,
                    mensaje=MENSAJE_POR_CAMPO[CodigoCampo.CAMPO_NO_PERMITIDO],
                )
                for nombre in prohibidos
            ],
        )
