"""Ninguna entrada de la API acepta empresa, persona, rol ni sucursales del cliente (Tarea 8 de B1; 06 RF-SEG-003.CA2)."""

from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from pydantic import BaseModel
from utiles_auth import montar_ruta_con_cuerpo, rutas_efectivas
from utiles_especificacion import criterio_de

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.esquemas.base import CAMPOS_DE_CONTEXTO, PARAMETROS_DE_NEGOCIO, PREFIJO_PLATAFORMA, ModeloEntrada
from abasto_api.esquemas.equipo import CambiarMembresia, CrearInvitacion
from abasto_api.esquemas.sucursales import CrearSucursal
from infra.rutas import RUTA_06


def _campos_de_contexto_en(modelo: type[BaseModel], vistos: frozenset[type] = frozenset()) -> bool:
    """`True` si el modelo, a cualquier profundidad, tiene un campo con nombre de `CAMPOS_DE_CONTEXTO`."""
    if modelo in vistos:
        return False
    for nombre, campo in modelo.model_fields.items():
        if nombre in CAMPOS_DE_CONTEXTO and not (issubclass(modelo, ModeloEntrada) and nombre in modelo.CAMPOS_DE_NEGOCIO):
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


def _parametros_de(dependiente: Any) -> list[Any]:
    """Los parámetros de ruta, consulta y cabecera de la ruta y de todas sus dependencias, a cualquier nivel."""
    encontrados = [*dependiente.path_params, *dependiente.query_params, *dependiente.header_params]
    for hija in dependiente.dependencies:
        encontrados.extend(_parametros_de(hija))
    return encontrados


def modelos_que_aceptan_contexto(app: FastAPI) -> list[tuple[str, str, str]]:
    """`(método, ruta, nombre)` de cada entrada que acepta datos de contexto, fuera de `/api/v1/plataforma/`.

    Un modelo de cuerpo se marca si no hereda de `ModeloEntrada` o si sus campos, a cualquier profundidad, incluyen
    `CAMPOS_DE_CONTEXTO`; un parámetro de ruta, consulta o cabecera se marca si se llama como un campo de contexto.
    """
    marcadas: list[tuple[str, str, str]] = []
    for ruta in rutas_efectivas(app):
        camino = ruta.path or ""
        if camino.startswith(PREFIJO_PLATAFORMA):
            continue
        modelo = ruta.body_field.field_info.annotation if ruta.body_field is not None else None
        for metodo in sorted(m for m in ruta.methods or () if m != "HEAD"):
            if isinstance(modelo, type) and issubclass(modelo, BaseModel):
                if not issubclass(modelo, ModeloEntrada) or _campos_de_contexto_en(modelo):
                    marcadas.append((metodo, camino, modelo.__name__))
            marcadas.extend((metodo, camino, p.name) for p in _parametros_de(ruta.dependant) if p.name in CAMPOS_DE_CONTEXTO)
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


def _subclases(base: type[ModeloEntrada]) -> list[type[ModeloEntrada]]:
    return [hija for directa in base.__subclasses__() for hija in (directa, *_subclases(directa))]


@pytest.mark.criterio("RF-SEG-003.CA2")
def test_la_excepcion_de_campos_de_negocio_es_la_que_dice_06() -> None:
    """La excepción del código es la lista cerrada de 06 CA2 (D46): ni un modelo ni un filtro más, ni uno menos."""
    declarados = {hija: hija.CAMPOS_DE_NEGOCIO for hija in _subclases(ModeloEntrada) if hija.CAMPOS_DE_NEGOCIO}
    assert declarados == {
        CrearInvitacion: {"rol", "sucursal_ids"},
        CambiarMembresia: {"rol", "sucursal_ids"},
        CrearSucursal: {"rol"},
    }
    assert dict(PARAMETROS_DE_NEGOCIO) == {("GET", "/api/v1/membresias"): {"rol"}, ("GET", "/api/v1/invitaciones"): {"rol"}}
    texto = criterio_de(RUTA_06, "RF-SEG-003", "CA2")
    for dato in (
        "POST /api/v1/invitaciones",
        "PATCH /api/v1/membresias/{id}",
        "GET /api/v1/membresias",
        "GET /api/v1/invitaciones",
        "POST /api/v1/sucursales",
    ):
        assert dato in texto
