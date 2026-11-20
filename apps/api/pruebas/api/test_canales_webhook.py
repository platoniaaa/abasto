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


def _con_tasas(cliente: TestClient, monkeypatch: pytest.MonkeyPatch, **tasas: int) -> None:
    from abasto_api.claves import ClavesSolicitud  # noqa: PLC0415

    base = ClavesSolicitud.por_defecto()
    claves = base.model_copy(update={"tasas": {**base.tasas, **tasas}})

    async def vigentes(_motor: object) -> ClavesSolicitud:
        return claves

    monkeypatch.setattr(cliente.app.state.claves_solicitud, "vigentes", vigentes)  # type: ignore[attr-defined]


@pytest.mark.criterio("RF-ARQ-010.CA2")
def test_el_cupo_por_ip_solo_cuenta_lo_que_no_trae_firma(cliente_migrado: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisión A9: la IP de Meta es de todos; el tráfico con firma válida no gasta el cupo por IP, y se limita por remitente."""
    monkeypatch.setenv("WHATSAPP_SECRETO_APP", "secreto-simulado")
    _con_tasas(cliente_migrado, monkeypatch, tasa_webhooks_por_minuto=2, tasa_webhooks_remitente_por_minuto=100)

    def firmado(numero: str) -> int:
        mensajes = [{"from": numero, "id": f"wamid.{numero}", "text": {"body": "hola"}}]
        cuerpo = json.dumps({"entry": [{"changes": [{"value": {"messages": mensajes}}]}]}).encode()
        firma = "sha256=" + hmac.new(b"secreto-simulado", cuerpo, hashlib.sha256).hexdigest()
        cabeceras = {"Content-Type": "application/json", "X-Hub-Signature-256": firma}
        return cliente_migrado.post(RUTA_WA, content=cuerpo, headers=cabeceras).status_code

    assert [firmado("56911110000") for _ in range(5)] == [200] * 5
    sin_firma = [cliente_migrado.post(RUTA_WA, content=b"{}").status_code for _ in range(3)]
    assert sin_firma == [401, 401, 429]
    assert firmado("56911110000") == 200  # el ataque sin firma no ahoga a los mensajes verdaderos
