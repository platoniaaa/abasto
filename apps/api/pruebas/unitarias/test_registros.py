"""Registros JSON: una línea por petición y por trabajo, con el id de la solicitud y sin datos personales (06 RF-OPS-004)."""

import json
from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from abasto_api.registros import CAMPOS_REGISTRO, argumentos_de_trabajo, envolver_trabajo
from abasto_api.solicitud import solicitud_actual

SOLICITUD = "3f2a9c1e-5b7d-4e21-8a6f-0c9d1e2f3a4b"
UUID_CARGA = UUID("11111111-1111-4111-8111-111111111111")
UUID_EMPRESA = UUID("22222222-2222-4222-8222-222222222222")


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-004.CA1", "RF-OPS-004.CA3")
def test_una_linea_json_por_peticion(cliente_migrado: TestClient, capturar_lineas: Callable[[], list[dict[str, Any]]]) -> None:
    cliente_migrado.get("/api/v1/salud?correo=ana@abasto.test")
    [linea] = [item for item in capturar_lineas() if item.get("ruta")]
    assert tuple(k for k in CAMPOS_REGISTRO if k in linea) == tuple(k for k in CAMPOS_REGISTRO if k != "trabajo")
    assert (linea["pieza"], linea["nivel"], linea["ruta"], linea["resultado"]) == ("api", "info", "/api/v1/salud", "ok")
    assert isinstance(linea["duracion_ms"], int)
    assert "ana@abasto.test" not in json.dumps(linea)


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-004.CA2")
def test_solicitud_id_viaja(cliente_migrado: TestClient, capturar_lineas: Callable[[], list[dict[str, Any]]]) -> None:
    r = cliente_migrado.get("/api/v1/no_existe", headers={"X-Abasto-Solicitud": SOLICITUD})
    assert r.headers["X-Abasto-Solicitud"] == SOLICITUD == r.json()["error"]["traza_id"] == capturar_lineas()[-1]["solicitud_id"]
    sin_formato = cliente_migrado.get("/api/v1/salud", headers={"X-Abasto-Solicitud": "no-es-uuid"})
    assert UUID(sin_formato.headers["X-Abasto-Solicitud"]).version == 4


@pytest.mark.criterio("RF-OPS-004.CA2")
def test_argumentos_de_trabajo_llevan_la_traza() -> None:
    solicitud_actual.set(SOLICITUD)
    assert argumentos_de_trabajo("carga", UUID_CARGA, UUID_EMPRESA, None) == {
        "v": 1,
        "empresa_id": str(UUID_EMPRESA),
        "carga_id": str(UUID_CARGA),
        "disparado_por": None,
        "traza_id": SOLICITUD,
    }


@pytest.mark.criterio("RF-OPS-004.CA3")
async def test_trabajo_con_inicio_y_fin(capturar_lineas: Callable[[], list[dict[str, Any]]]) -> None:
    @envolver_trabajo("prueba.eco")
    async def eco() -> None: ...

    await eco()
    assert [(item["trabajo"], item["resultado"]) for item in capturar_lineas()] == [("prueba.eco", None), ("prueba.eco", "ok")]


@pytest.mark.criterio("RF-OPS-004.CA3")
def test_trabajo_sincrono_con_inicio_y_fin(capturar_lineas: Callable[[], list[dict[str, Any]]]) -> None:
    @envolver_trabajo("prueba.suma")
    def suma(a: int, b: int) -> int:
        return a + b

    assert suma(1, 2) == 3
    assert suma.__name__ == "suma"
    lineas = capturar_lineas()
    assert [(item["trabajo"], item["resultado"], item["nivel"]) for item in lineas] == [
        ("prueba.suma", None, "info"),
        ("prueba.suma", "ok", "info"),
    ]
    assert isinstance(lineas[-1]["duracion_ms"], int)


@pytest.mark.criterio("RF-OPS-004.CA3")
def test_trabajo_sincrono_que_falla_registra_error_y_propaga(capturar_lineas: Callable[[], list[dict[str, Any]]]) -> None:
    @envolver_trabajo("prueba.falla")
    def falla() -> None:
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        falla()
    assert [(item["resultado"], item["nivel"]) for item in capturar_lineas()] == [(None, "info"), ("error", "error")]
