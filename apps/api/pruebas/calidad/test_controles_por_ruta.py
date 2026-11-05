"""Cada ruta de escritura exige `If-Match` y cada ruta "Idem" o "Rev" de 07 exige sus encabezados (07 RF-API-005, RF-API-006)."""

from collections.abc import Callable

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from utiles_auth import rutas_efectivas
from utiles_especificacion import controles_de_07, excepciones_de_if_match_en_07, normalizar_ruta
from utiles_rutas_c6 import enrutador_de_prueba

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.config import Configuracion
from abasto_api.revision_fila import SIN_IF_MATCH, ModeloEditable, RespuestaEditable, exigir_if_match
from infra.rutas import RUTAS_CAPITULOS


@pytest.fixture
def app_con_pruebas(config_pruebas: Configuracion) -> FastAPI:
    """La aplicación completa con el enrutador de prueba de C6."""
    app = crear_aplicacion(config_pruebas)
    app.include_router(enrutador_de_prueba)
    return app


def _dependencias_en_orden(dependiente: object) -> list[Callable[..., object]]:
    encontradas: list[Callable[..., object]] = []
    for hija in dependiente.dependencies:  # type: ignore[attr-defined]
        if hija.call is not None:
            encontradas.append(hija.call)
        encontradas.extend(_dependencias_en_orden(hija))
    return encontradas


def rutas_de(app: FastAPI) -> list[tuple[str, str, list[Callable[..., object]]]]:
    """`(método, ruta, dependencias en orden)` de cada `APIRoute`, con el árbol de dependencias aplanado."""
    return [
        (metodo, ruta.path or "", _dependencias_en_orden(ruta.dependant))
        for ruta in rutas_efectivas(app)
        for metodo in sorted(ruta.methods or ())
        if metodo != "HEAD"
    ]


def _es_control_de_idempotencia(dependencia: Callable[..., object]) -> bool:
    return bool(getattr(dependencia, "es_control_idempotencia", False))


@pytest.mark.criterio("RF-API-006.CA2")
def test_rutas_de_escritura_exigen_if_match_salvo_preferencias(app_con_pruebas: FastAPI) -> None:
    assert excepciones_de_if_match_en_07(RUTAS_CAPITULOS["07"]) == SIN_IF_MATCH == {("PUT", "/api/v1/preferencias_aviso")}
    faltan = [
        (m, r)
        for m, r, deps in rutas_de(app_con_pruebas)
        if m in {"PATCH", "PUT", "DELETE"} and (m, r) not in SIN_IF_MATCH and exigir_if_match not in deps
    ]
    assert faltan == []


@pytest.mark.criterio("RF-API-005.CA1", "RF-API-006.CA2")
def test_rutas_marcadas_idem_y_rev_en_07_las_exigen(app_con_pruebas: FastAPI) -> None:
    mapa = controles_de_07(RUTAS_CAPITULOS["07"])
    assert len(mapa) >= 40 and mapa[("POST", "/api/v1/membresias/{}/activar")] == {"Idem", "Rev"}
    for metodo, ruta, deps in rutas_de(app_con_pruebas):
        pedidos = mapa.get((metodo, normalizar_ruta(ruta)), set())
        assert "Idem" not in pedidos or any(_es_control_de_idempotencia(d) for d in deps), (metodo, ruta)
        assert "Rev" not in pedidos or exigir_if_match in deps, (metodo, ruta)


@pytest.mark.criterio("RF-API-006.CA1")
def test_salidas_editables_usan_respuesta_editable(app_con_pruebas: FastAPI) -> None:
    editables = [
        r.original_route
        for r in rutas_efectivas(app_con_pruebas)
        if isinstance(r.original_route, APIRoute)
        and isinstance(r.original_route.response_model, type)
        and issubclass(r.original_route.response_model, ModeloEditable)
    ]
    assert editables and all(r.response_class is RespuestaEditable for r in editables)


@pytest.mark.criterio("RF-API-005.CA1")
def test_if_match_va_antes_que_la_idempotencia(
    app_con_pruebas: FastAPI,
) -> None:  # una 428 de If-Match no deja una clave guardada
    con_ambos = 0
    for _metodo, ruta, deps in rutas_de(app_con_pruebas):
        if exigir_if_match in deps and any(_es_control_de_idempotencia(d) for d in deps):
            con_ambos += 1
            primero_idem = next(i for i, d in enumerate(deps) if _es_control_de_idempotencia(d))
            assert deps.index(exigir_if_match) < primero_idem, ruta
    assert con_ambos >= 1
