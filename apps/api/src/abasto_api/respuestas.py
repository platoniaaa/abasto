"""Respuestas de creación y de operación en segundo plano (07 RF-API-001.CA5)."""

from fastapi.responses import JSONResponse

from abasto_api.esquemas.base import ModeloSalida


def _con_ubicacion(recurso: ModeloSalida, ubicacion: str, estado: int) -> JSONResponse:
    return JSONResponse(recurso.model_dump(mode="json"), status_code=estado, headers={"Location": ubicacion})


def respuesta_creada(recurso: ModeloSalida, ubicacion: str) -> JSONResponse:
    """201 con el recurso creado y `Location` hacia él."""
    return _con_ubicacion(recurso, ubicacion, 201)


def respuesta_aceptada(recurso: ModeloSalida, ubicacion: str) -> JSONResponse:
    """202 con el recurso en su estado inicial y `Location` hacia donde seguirlo."""
    return _con_ubicacion(recurso, ubicacion, 202)
