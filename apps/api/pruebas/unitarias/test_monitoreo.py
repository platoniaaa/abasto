"""Monitoreo con Sentry: opciones del SDK, filtro de datos personales y monitoreo caído que no detiene la API (06 RF-OPS-003)."""

import re
from typing import Any

import pytest
from utiles_api import cliente_de
from utiles_monitoreo import ClienteCapturado, capturar_init

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.bd.adaptador import ErrorRolIndebido
from abasto_api.config import Configuracion
from abasto_api.monitoreo import limpiar_evento, limpiar_transaccion

ID_USUARIO = "7c9e6679-7425-40de-944b-e07fc1f90ae7"


@pytest.mark.criterio("RF-OPS-003.CA2")
def test_limpiar_evento() -> None:
    evento: dict[str, Any] = {
        "message": "falló para ana@abasto.test, RUT 12.345.678-5, fono +56 9 1234 5678",
        "request": {
            "url": "https://x/api/v1/a?b=1",
            "method": "GET",
            "cookies": {"s": "1"},
            "headers": {"Authorization": "Bearer t", "Cookie": "s=1"},
            "query_string": "b=1",
            "data": "{}",
        },
        "tags": {"solicitud_id": "s", "correo": "x"},
        "user": {"id": ID_USUARIO, "email": "ana@abasto.test"},
        "extra": {"a": 1},
    }
    limpio = limpiar_evento(evento, {})
    assert limpio is not None
    assert limpio["request"] == {"url": "https://x/api/v1/a", "method": "GET"}
    assert limpio["tags"] == {"solicitud_id": "s"} and limpio["user"] == {"id": ID_USUARIO} and "extra" not in limpio
    assert not re.search(r"@|\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]|\+?56", limpio["message"])


@pytest.mark.criterio("RF-OPS-003.CA2")
def test_excepcion_de_validacion_sin_texto() -> None:
    evento: dict[str, Any] = {"exception": {"values": [{"type": "RequestValidationError", "value": "ana@abasto.test no válido"}]}}
    limpio = limpiar_evento(evento, {})
    assert limpio is not None
    assert limpio["exception"]["values"][0]["value"] == "VALIDACION · RequestValidationError"


@pytest.mark.criterio("RF-OPS-003.CA2")
def test_una_clave_de_ia_no_sale_en_variables_ni_cabeceras() -> None:
    clave = "clave-falsa-de-prueba-123"
    marco = {"function": "_publicar", "lineno": 1, "vars": {"headers": {"x-goog-api-key": clave}, "self": {"_clave": clave}}}
    evento: dict[str, Any] = {
        "request": {"url": "https://x/a", "method": "POST", "headers": {"x-goog-api-key": clave}},
        "exception": {"values": [{"type": "ReadTimeout", "value": clave, "stacktrace": {"frames": [marco]}}]},
        "threads": {"values": [{"stacktrace": {"frames": [marco]}}]},
        "breadcrumbs": {"values": [{"data": {"X-Api-Key": clave, "url": "https://x/a"}}]},
        "contexts": {"pedido": {"x-goog-api-key": clave}},
    }
    for limpio in (limpiar_evento(evento, {}), limpiar_transaccion(evento, {})):
        assert limpio is not None and clave not in repr(limpio)
        assert limpio["exception"]["values"][0]["stacktrace"]["frames"] == [{"function": "_publicar", "lineno": 1}]


@pytest.mark.criterio("RF-OPS-003.CA1", "RF-OPS-003.CA2", "RF-OPS-003.CA3")
def test_opciones_del_sdk(monkeypatch: pytest.MonkeyPatch, config_pruebas: Configuracion) -> None:
    opciones = capturar_init(monkeypatch, config_pruebas)
    claves = (
        "send_default_pii",
        "include_local_variables",
        "max_request_body_size",
        "traces_sample_rate",
        "environment",
        "release",
    )
    assert {k: opciones[k] for k in claves} == {
        "send_default_pii": False,
        "include_local_variables": False,
        "max_request_body_size": "never",
        "traces_sample_rate": 1.0,
        "environment": "pruebas",
        "release": config_pruebas.version,
    }
    recoleccion = opciones["data_collection"]
    assert recoleccion["stack_frame_variables"] is False and recoleccion["http_headers"] == {"request": {"mode": "off"}}
    assert opciones["before_send"] is limpiar_evento and opciones["before_send_transaction"] is limpiar_transaccion
    assert capturar_init(monkeypatch, config_pruebas.model_copy(update={"ambiente": "produccion"}))["traces_sample_rate"] == 0.1


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-003.CA4")
def test_error_interno_y_evento_comparten_id(cliente_con_sentry_capturado: ClienteCapturado) -> None:
    r = cliente_con_sentry_capturado.get("/prueba/explota")
    assert r.status_code == 500
    assert cliente_con_sentry_capturado.eventos[-1]["tags"]["solicitud_id"] == r.json()["error"]["traza_id"]


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-001.CA6")
def test_monitoreo_caido_no_detiene_la_api(config_dsn_inalcanzable: Configuracion) -> None:
    with cliente_de(crear_aplicacion(config_dsn_inalcanzable)) as c:
        assert c.get("/api/v1/salud").status_code == 200


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
def test_rol_equivocado_queda_en_monitoreo(
    config_api_con_rol_worker: Configuracion, eventos_sentry: list[dict[str, Any]]
) -> None:
    with pytest.raises(ErrorRolIndebido), cliente_de(crear_aplicacion(config_api_con_rol_worker)):
        pass
    assert eventos_sentry[-1]["exception"]["values"][0]["type"] == "ErrorRolIndebido"
