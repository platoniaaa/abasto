"""Rutas de los webhooks de WhatsApp Cloud y Teams (B10): 404 sin configurar, firma o JWT obligatorios."""

import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

RUTA_WA = "/api/v1/canales/whatsapp/webhook"
RUTA_TEAMS = "/api/v1/canales/teams/mensajes"


@pytest.mark.criterio("RF-ARQ-010.CA2")
def test_sin_variables_no_existen(cliente_migrado: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    for nombre in ("WHATSAPP_TOKEN_VERIFICACION", "WHATSAPP_SECRETO_APP", "TEAMS_APP_ID"):
        monkeypatch.delenv(nombre, raising=False)
    assert cliente_migrado.get(RUTA_WA, params={"hub.mode": "subscribe"}).status_code == 404
    assert cliente_migrado.post(RUTA_WA, content=b"{}").status_code == 404
    assert cliente_migrado.post(RUTA_TEAMS, json={}).status_code == 404


@pytest.mark.criterio("RF-ARQ-010.CA2")
def test_whatsapp_verifica_suscripcion_y_firma(cliente_migrado: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WHATSAPP_TOKEN_VERIFICACION", "elegido-por-el-fundador")
    monkeypatch.setenv("WHATSAPP_SECRETO_APP", "secreto-simulado")
    reto = {"hub.mode": "subscribe", "hub.verify_token": "elegido-por-el-fundador", "hub.challenge": "1234"}
    r = cliente_migrado.get(RUTA_WA, params=reto)
    assert (r.status_code, r.text) == (200, "1234")
    assert cliente_migrado.get(RUTA_WA, params=reto | {"hub.verify_token": "x"}).status_code == 403
    cuerpo = json.dumps(
        {"entry": [{"changes": [{"value": {"messages": [{"from": "569", "id": "wamid.1", "text": {"body": "dale"}}]}}]}]}
    )
    firma = "sha256=" + hmac.new(b"secreto-simulado", cuerpo.encode(), hashlib.sha256).hexdigest()
    sin_firma = cliente_migrado.post(RUTA_WA, content=cuerpo, headers={"Content-Type": "application/json"})
    assert sin_firma.status_code == 401
    con_firma = cliente_migrado.post(
        RUTA_WA, content=cuerpo, headers={"Content-Type": "application/json", "X-Hub-Signature-256": firma}
    )
    assert (con_firma.status_code, con_firma.json()) == (200, {"recibidos": 1, "aplicados": 0})


@pytest.mark.criterio("RF-ARQ-010.CA2")
def test_teams_sin_token_valido_es_401(cliente_migrado: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TEAMS_APP_ID", "app-id")
    cliente_migrado.app.state.resolver_clave_teams = lambda _token: "no-es-clave"  # type: ignore[attr-defined]
    assert cliente_migrado.post(RUTA_TEAMS, json={"type": "message"}).status_code == 401
    r = cliente_migrado.post(RUTA_TEAMS, json={"type": "message"}, headers={"Authorization": "Bearer x.y.z"})
    assert r.status_code == 401
