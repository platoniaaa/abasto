"""Rutas de salud: `GET /api/v1/salud` (viva) y `GET /api/v1/salud/lista` (lista para recibir tráfico)."""

import pytest
from fastapi.testclient import TestClient

from abasto_api.bd.revision import cabeza_esperada
from abasto_api.config import Configuracion


@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-ARQ-012.CA5")
def test_salud_responde_version_y_esquema(cliente_migrado: TestClient, config_migrada: Configuracion) -> None:
    assert cliente_migrado.get("/api/v1/salud").json() == {
        "estado": "ok",
        "version": config_migrada.version,
        "esquema": cabeza_esperada(),
    }


@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-027.CA5", "RF-ARQ-012.CA5")
def test_lista_con_base_al_dia(cliente_migrado: TestClient) -> None:
    assert cliente_migrado.get("/api/v1/salud/lista").json() == {"estado": "lista", "esquema": cabeza_esperada()}


@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-027.CA5")
def test_lista_con_base_atrasada(cliente_atrasado: TestClient) -> None:
    r = cliente_atrasado.get("/api/v1/salud/lista")
    assert (r.status_code, r.headers["Retry-After"], r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        503,
        "30",
        "SERVICIO_NO_DISPONIBLE",
        {"servicio": "base"},
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA5", "RF-ARQ-012.CA7")
def test_lista_con_base_adelantada(cliente_adelantado: TestClient) -> None:
    r = cliente_adelantado.get("/api/v1/salud/lista")
    assert (r.status_code, r.json()) == (200, {"estado": "lista", "esquema": "ffffffffffff"})
