"""Modelos base de entrada y salida (07 RF-API-001.CA2; 06 RF-SEG-003.CA2).

La empresa, la persona, el rol y las sucursales de la solicitud salen de la sesión, nunca de lo que envía el cliente: un modelo
de entrada rechaza esos campos, y `rechazar_parametros_de_contexto` los rechaza en los parámetros de la ruta.
"""

from collections.abc import Mapping
from typing import Any, ClassVar

from fastapi import Request
from pydantic import BaseModel, ConfigDict, ValidationError, model_validator
from pydantic_core import InitErrorDetails, PydanticCustomError

from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_CAMPO

CAMPOS_DE_CONTEXTO = frozenset({"empresa_id", "usuario_id", "rol", "sucursal_ids"})
"""Campos que solo fija el servidor desde la sesión (06 RF-SEG-003.CA2)."""

PARAMETROS_DE_NEGOCIO: Mapping[tuple[str, str], frozenset[str]] = {
    ("GET", "/api/v1/membresias"): frozenset({"rol"}),
    ("GET", "/api/v1/invitaciones"): frozenset({"rol"}),
}
"""Las rutas donde un parámetro con nombre de contexto es un filtro de la lista (el rol de las membresías o de las invitaciones
que se piden, Tarea 12) y no el contexto de quien llama."""

PREFIJO_PLATAFORMA = "/api/v1/plataforma/"
"""Las rutas del panel del fundador (07 RF-API-001.CA1) sí reciben una empresa como dato."""

TIPO_CAMPO_NO_PERMITIDO = "campo_no_permitido"


def _prohibidos(
    valor: Any, ruta: tuple[str | int, ...] = (), permitidos: frozenset[str] = frozenset()
) -> list[tuple[str | int, ...]]:
    """Las rutas de cada campo de contexto que hay en `valor`, a cualquier nivel de objetos y listas.

    `permitidos` son los campos con nombre de contexto que el propio modelo declara como datos de negocio; valen solo en su
    primer nivel (`ruta` vacía).
    """
    hallados: list[tuple[str | int, ...]] = []
    if isinstance(valor, dict):
        for clave, hijo in valor.items():
            if clave in CAMPOS_DE_CONTEXTO:
                if ruta or clave not in permitidos:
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

    CAMPOS_DE_NEGOCIO: ClassVar[frozenset[str]] = frozenset()
    """Campos con nombre de `CAMPOS_DE_CONTEXTO` que en este modelo son datos de negocio y no el contexto de quien llama: el
    `rol` y las `sucursal_ids` de la persona que se invita o cuya membresía se cambia (Tarea 12 de B1; 07 RF-API-008). Ningún
    otro modelo los declara."""

    @model_validator(mode="before")
    @classmethod
    def _rechazar_campos_de_contexto(cls, datos: Any) -> Any:
        rutas = _prohibidos(datos, permitidos=cls.CAMPOS_DE_NEGOCIO)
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
    permitidos = PARAMETROS_DE_NEGOCIO.get((request.method, request.url.path), frozenset())
    prohibidos = [nombre for nombre in request.query_params if nombre in CAMPOS_DE_CONTEXTO and nombre not in permitidos]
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
