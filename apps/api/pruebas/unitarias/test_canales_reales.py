"""Adaptadores reales de WhatsApp Cloud y Teams contra servicios simulados, y verificación de sus webhooks (B10)."""

import hashlib
import hmac
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import SecretStr

from abasto_api.canales.mensajeria import (
    CanalNoDisponible,
    CanalReal,
    ErrorCanal,
    MensajeCanal,
    WhatsAppSimulado,
    crear_canal_whatsapp,
)
from abasto_api.canales.teams import EMISOR_BOT_FRAMEWORK, TeamsBot, verificar_token_entrante
from abasto_api.canales.whatsapp_cloud import (
    WhatsAppCloud,
    firma_valida,
    respuestas_del_webhook,
    reto_de_suscripcion,
)

CRITERIO = "RF-ARQ-010.CA2"


def _mensaje(canal: str = "whatsapp", destino: str | None = "+56 9 1234 5678", texto: str = "Hola\nOC N° 5") -> MensajeCanal:
    return MensajeCanal(uuid4(), datetime.now(UTC), uuid4(), uuid4(), "Ana", texto, "https://x/y", None, canal, destino)


def _transporte(vistas: list[httpx.Request], estado: int = 200, cuerpo: dict[str, object] | None = None) -> httpx.MockTransport:
    def responder(peticion: httpx.Request) -> httpx.Response:
        vistas.append(peticion)
        return httpx.Response(estado, json=cuerpo or {})

    return httpx.MockTransport(responder)


@pytest.mark.criterio(CRITERIO)
async def test_whatsapp_cloud_envia_la_plantilla_al_numero() -> None:
    vistas: list[httpx.Request] = []
    canal = WhatsAppCloud(SecretStr("token-simulado"), "123456", "abastin_aviso", transporte=_transporte(vistas))
    await canal.enviar(_mensaje())
    (peticion,) = vistas
    assert str(peticion.url) == "https://graph.facebook.com/v21.0/123456/messages"
    assert peticion.headers["Authorization"] == "Bearer token-simulado"
    cuerpo = json.loads(peticion.content)
    assert cuerpo["to"] == "56912345678"
    assert cuerpo["template"]["name"] == "abastin_aviso"
    assert cuerpo["template"]["components"][0]["parameters"][0]["text"] == "Hola OC N° 5"  # sin saltos de línea


@pytest.mark.criterio(CRITERIO)
async def test_whatsapp_cloud_errores_sin_datos() -> None:
    canal = WhatsAppCloud(SecretStr("t"), "1", "p", transporte=_transporte([], 400, {"error": "+56912345678"}))
    with pytest.raises(ErrorCanal) as error:
        await canal.enviar(_mensaje())
    assert str(error.value) == "WHATSAPP_400"
    with pytest.raises(CanalNoDisponible):
        await canal.enviar(_mensaje(destino="no-es-numero"))


@pytest.mark.criterio(CRITERIO)
def test_webhook_de_meta_firma_y_suscripcion() -> None:
    cuerpo = json.dumps(
        {"entry": [{"changes": [{"value": {"messages": [{"from": "56912345678", "text": {"body": "dale"}}]}}]}]}
    ).encode()
    firma = "sha256=" + hmac.new(b"secreto-app", cuerpo, hashlib.sha256).hexdigest()
    assert firma_valida(cuerpo, firma, "secreto-app")
    assert not firma_valida(cuerpo + b" ", firma, "secreto-app")
    assert not firma_valida(cuerpo, None, "secreto-app")
    assert not firma_valida(cuerpo, firma, "")
    assert respuestas_del_webhook(json.loads(cuerpo)) == [("56912345678", "dale")]
    pedido = {"hub.mode": "subscribe", "hub.verify_token": "elegido", "hub.challenge": "42"}
    assert reto_de_suscripcion(pedido, "elegido") == "42"
    assert reto_de_suscripcion(pedido | {"hub.verify_token": "otro"}, "elegido") is None
    assert reto_de_suscripcion(pedido, "") is None


@pytest.mark.criterio(CRITERIO)
async def test_teams_pide_token_una_vez_y_envia_la_actividad() -> None:
    vistas: list[httpx.Request] = []

    def responder(peticion: httpx.Request) -> httpx.Response:
        vistas.append(peticion)
        if "login.microsoftonline.com" in str(peticion.url):
            return httpx.Response(200, json={"access_token": "acceso", "expires_in": 3600})
        return httpx.Response(201, json={"id": "1"})

    bot = TeamsBot("app-id", SecretStr("secreto"), transporte=httpx.MockTransport(responder))
    destino = "https://smba.trafficmanager.net/amer/|19:conv@thread"
    await bot.enviar(_mensaje("teams", destino))
    await bot.enviar(_mensaje("teams", destino))
    assert sum("oauth2" in str(v.url) for v in vistas) == 1
    envio = vistas[-1]
    assert str(envio.url).startswith("https://smba.trafficmanager.net/amer/v3/conversations/19%3Aconv%40thread/activities")
    assert envio.headers["Authorization"] == "Bearer acceso"
    with pytest.raises(CanalNoDisponible):
        await bot.enviar(_mensaje("teams", "http://inseguro|x"))


@pytest.mark.criterio(CRITERIO)
def test_token_entrante_de_teams() -> None:
    clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    publica = clave.public_key()
    ahora = int(time.time())
    reclamos = {"iss": EMISOR_BOT_FRAMEWORK, "aud": "app-id", "exp": ahora + 600, "serviceurl": "https://smba.test/"}
    bueno = jwt.encode(reclamos, clave, algorithm="RS256")
    otro_aud = jwt.encode(reclamos | {"aud": "otra-app"}, clave, algorithm="RS256")
    vencido = jwt.encode(reclamos | {"exp": ahora - 3600}, clave, algorithm="RS256")
    otra_clave = jwt.encode(reclamos, rsa.generate_private_key(public_exponent=65537, key_size=2048), algorithm="RS256")

    def resolver(_: str) -> object:
        return publica

    assert verificar_token_entrante(f"Bearer {bueno}", "app-id", "https://smba.test", resolver) is not None
    assert verificar_token_entrante(f"Bearer {bueno}", "app-id", "https://malo.test", resolver) is None
    for malo in (otro_aud, vencido, otra_clave):
        assert verificar_token_entrante(f"Bearer {malo}", "app-id", None, resolver) is None
    assert verificar_token_entrante(None, "app-id", None, resolver) is None


@pytest.mark.criterio(CRITERIO)
async def test_fabrica_y_reparto(tmp_path: Path) -> None:
    local = crear_canal_whatsapp("local", {"ABASTO_WHATSAPP_DIR": str(tmp_path), "ABASTO_CANALES_PROVEEDOR": "real"})
    assert isinstance(local, WhatsAppSimulado)
    assert isinstance(crear_canal_whatsapp("pruebas", {"ABASTO_WHATSAPP_DIR": str(tmp_path)}), WhatsAppSimulado)
    with pytest.raises(CanalNoDisponible):
        crear_canal_whatsapp("produccion", {})
    with pytest.raises(CanalNoDisponible):
        crear_canal_whatsapp("produccion", {"ABASTO_CANALES_PROVEEDOR": "real"})
    real = crear_canal_whatsapp(
        "produccion",
        {"ABASTO_CANALES_PROVEEDOR": "real", "WHATSAPP_TOKEN": "t", "WHATSAPP_NUMERO_ID": "1", "WHATSAPP_PLANTILLA": "p"},
    )
    assert isinstance(real, CanalReal)
    assert real.teams is None
    with pytest.raises(CanalNoDisponible):
        await real.enviar(_mensaje("teams", "https://x|y"))
    with pytest.raises(CanalNoDisponible):
        await real.enviar(_mensaje("whatsapp", None))
