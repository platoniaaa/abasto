"""Protección de la API: sin CORS, cuerpo de hasta 1 MB, contrato publicado y todas las rutas bajo `/api/v1`."""

import pytest
from fastapi.testclient import TestClient
from utiles_api import cliente_de

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.config import Configuracion
from abasto_api.errores.manejadores import CUERPO_MAX_MB
from abasto_api.limites import CUERPO_MAX_BYTES


@pytest.mark.criterio("RF-SEG-018.CA3")
def test_sin_cabeceras_cors(cliente_migrado: TestClient) -> None:
    origen = {"Origin": "https://malo.example"}
    respuestas = (
        cliente_migrado.get("/api/v1/salud", headers=origen),
        cliente_migrado.options("/api/v1/salud", headers={**origen, "Access-Control-Request-Method": "GET"}),
    )
    for r in respuestas:
        assert not any(h.lower().startswith("access-control-") for h in r.headers)


def test_el_maximo_en_bytes_coincide_con_el_maximo_en_mb() -> None:
    assert CUERPO_MAX_BYTES == CUERPO_MAX_MB * 1024 * 1024


@pytest.mark.criterio("RF-SEG-018.CA4")
def test_cuerpo_mayor_a_1_mb(cliente_migrado: TestClient) -> None:
    r = cliente_migrado.post("/api/v1/salud", content=b"x" * (CUERPO_MAX_BYTES + 1))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        413,
        "ARCHIVO_DEMASIADO_GRANDE",
        {"maximo_mb": 1},
    )


@pytest.mark.criterio("RF-SEG-018.CA4")
def test_cuerpo_de_exactamente_1_mb_pasa(cliente_migrado: TestClient) -> None:
    """Con el cuerpo justo en el límite no responde 413: sigue el camino normal (la ruta no admite POST, decisión 13)."""
    r = cliente_migrado.post("/api/v1/salud", content=b"x" * CUERPO_MAX_BYTES)
    assert (r.status_code, r.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO")


@pytest.mark.criterio("RF-SEG-018.CA4")
def test_cuerpo_sin_largo_mayor_a_1_mb(cliente_migrado: TestClient) -> None:
    trozos = (b"x" * 65_536 for _ in range(17))
    r = cliente_migrado.post("/api/v1/salud", content=trozos)
    assert (r.status_code, r.json()["error"]["codigo"]) == (413, "ARCHIVO_DEMASIADO_GRANDE")
    assert "detail" not in r.json()


@pytest.mark.criterio("RF-SEG-018.CA4")
def test_cuerpo_sin_largo_de_hasta_1_mb_pasa(cliente_migrado: TestClient) -> None:
    trozos = (b"x" * 65_536 for _ in range(16))
    r = cliente_migrado.post("/api/v1/salud", content=trozos)
    assert (r.status_code, r.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO")


@pytest.mark.criterio("RF-SEG-018.CA4")
def test_el_rechazo_por_tamano_lleva_la_cabecera_de_solicitud(cliente_migrado: TestClient) -> None:
    r = cliente_migrado.post("/api/v1/salud", content=b"x" * (CUERPO_MAX_BYTES + 1))
    assert r.headers["X-Abasto-Solicitud"] == r.json()["error"]["traza_id"]


@pytest.mark.criterio("RF-API-001.CA6", "RF-SEG-018.CA7")
def test_contrato_publicado_solo_en_local(config_migrada: Configuracion) -> None:
    """El mapa de la API solo se publica en local (revisión de seguridad B1); el archivo `openapi.json` sigue en el repo."""
    with cliente_de(crear_aplicacion(config_migrada.model_copy(update={"ambiente": "local"}))) as c:
        assert (c.get("/api/v1/openapi.json").status_code, c.get("/api/v1/docs").status_code) == (200, 200)
    for ambiente in ("ci", "pruebas", "produccion"):
        with cliente_de(crear_aplicacion(config_migrada.model_copy(update={"ambiente": ambiente}))) as c:
            assert (c.get("/api/v1/openapi.json").status_code, c.get("/api/v1/docs").status_code) == (404, 404)


@pytest.mark.criterio("RF-API-001.CA1")
def test_todas_las_rutas_bajo_api_v1(config_migrada: Configuracion) -> None:
    """Revisa las rutas planas de la aplicación (contrato y documentación) y las del contrato, donde están las incluidas."""
    app = crear_aplicacion(config_migrada.model_copy(update={"ambiente": "local"}))
    planas = [ruta.path for ruta in app.routes if hasattr(ruta, "path")]
    del_contrato = list(app.openapi()["paths"])
    assert "/api/v1/salud" in del_contrato and "/api/v1/openapi.json" in planas
    assert all(ruta.startswith("/api/v1/") for ruta in [*planas, *del_contrato])
