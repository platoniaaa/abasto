"""Ninguna entrada de la API acepta empresa, persona, rol ni sucursales del cliente (Tarea 8 de B1; 06 RF-SEG-003.CA2)."""

from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from pydantic import BaseModel
from utiles_auth import montar_ruta_con_cuerpo

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.esquemas.base import CAMPOS_DE_CONTEXTO, PREFIJO_PLATAFORMA, ModeloEntrada


def _campos_de_contexto_en(modelo: type[BaseModel], vistos: frozenset[type] = frozenset()) -> bool:
    """`True` si el modelo, a cualquier profundidad, tiene un campo con nombre de `CAMPOS_DE_CONTEXTO`."""
    if modelo in vistos:
        return False
    for nombre, campo in modelo.model_fields.items():
        if nombre in CAMPOS_DE_CONTEXTO:
            return True
        for hijo in _modelos_de(campo.annotation):
            if _campos_de_contexto_en(hijo, vistos | {modelo}):
                return True
    return False


def _modelos_de(anotacion: Any) -> list[type[BaseModel]]:
    """Los modelos de Pydantic que aparecen en una anotación (dentro de listas, uniones y opcionales)."""
    if isinstance(anotacion, type) and issubclass(anotacion, BaseModel):
        return [anotacion]
    encontrados: list[type[BaseModel]] = []
    for argumento in getattr(anotacion, "__args__", ()):
        encontrados.extend(_modelos_de(argumento))
    return encontrados


def modelos_que_aceptan_contexto(app: FastAPI) -> list[tuple[str, str, str]]:
    """`(método, ruta, nombre)` de cada entrada que acepta datos de contexto, fuera de `/api/v1/plataforma/`.

    Un modelo de cuerpo se marca si no hereda de `ModeloEntrada` o si sus campos, a cualquier profundidad, incluyen
    `CAMPOS_DE_CONTEXTO`; un parámetro de ruta, consulta o cabecera se marca si se llama como un campo de contexto.
    """
    marcadas: list[tuple[str, str, str]] = []
    for ruta in app.routes:
        if not isinstance(ruta, APIRoute) or ruta.path.startswith(PREFIJO_PLATAFORMA):
            continue
        metodos = sorted(m for m in ruta.methods or () if m != "HEAD")
        modelo = ruta.body_field.field_info.annotation if ruta.body_field is not None else None
        for metodo in metodos:
            if isinstance(modelo, type) and issubclass(modelo, BaseModel):
                if not issubclass(modelo, ModeloEntrada) or _campos_de_contexto_en(modelo):
                    marcadas.append((metodo, ruta.path, modelo.__name__))
            parametros = [*ruta.dependant.path_params, *ruta.dependant.query_params, *ruta.dependant.header_params]
            marcadas.extend((metodo, ruta.path, p.name) for p in parametros if p.name in CAMPOS_DE_CONTEXTO)
    return marcadas


@pytest.mark.criterio("RF-SEG-003.CA2")
def test_ninguna_entrada_acepta_campos_de_contexto(config_pruebas) -> None:
    assert modelos_que_aceptan_contexto(crear_aplicacion(config_pruebas)) == []


@pytest.mark.criterio("RF-SEG-003.CA2")
def test_el_detector_encuentra_una_entrada_indebida(config_pruebas) -> None:
    class Indebida(BaseModel):  # no hereda de ModeloEntrada y trae empresa_id
        empresa_id: UUID

    app = crear_aplicacion(config_pruebas)
    montar_ruta_con_cuerpo(app, "/api/v1/indebida", Indebida)  # ayudante de la prueba: un POST cuyo cuerpo es `Indebida`
    assert modelos_que_aceptan_contexto(app) == [("POST", "/api/v1/indebida", "Indebida")]
