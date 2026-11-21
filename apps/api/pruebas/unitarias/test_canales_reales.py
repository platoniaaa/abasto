"""Adaptadores reales de WhatsApp Cloud y Teams contra servicios simulados, y verificación de sus webhooks (B10)."""

import hashlib
import hmac
import json
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import SecretStr

from abasto_api.canales import plantillas
from abasto_api.canales.estado import ESTADO
from abasto_api.canales.mensajeria import (
    CanalNoDisponible,
    CanalReal,
    ErrorCanal,
    MensajeCanal,
    WhatsAppSimulado,
    crear_canal_whatsapp,
)
from abasto_api.canales.teams import (
    EMISOR_BOT_FRAMEWORK,
    TeamsBot,
    actividad_de,
    separar_destino,
    service_url_permitida,
    verificar_token_entrante,
)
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


def _aviso(referencia: str | None = "ref-1") -> MensajeCanal:
    return replace(
        _mensaje(),
        referencia=referencia,
        plantilla=plantillas.APROBACION_OC.nombre,
        variables=("Ana", "5", "Proveedor\nUno", "$1.190"),
    )


@pytest.mark.criterio(CRITERIO)
async def test_whatsapp_cloud_envia_la_plantilla_al_numero() -> None:
    vistas: list[httpx.Request] = []
    canal = WhatsAppCloud(SecretStr("token-simulado"), "123456", transporte=_transporte(vistas))
    await canal.enviar(_aviso())
    (peticion,) = vistas
    assert str(peticion.url) == "https://graph.facebook.com/v21.0/123456/messages"
    assert peticion.headers["Authorization"] == "Bearer token-simulado"
    cuerpo = json.loads(peticion.content)
    assert cuerpo["to"] == "56912345678"
    # El nombre exacto de infra/whatsapp/plantillas.json, cada variable en orden y sin saltos de línea.
    assert cuerpo["template"]["name"] == "abastin_aprobacion_oc"
    assert cuerpo["template"]["language"] == {"code": "es"}
    cuerpo_plantilla, dale, no = cuerpo["template"]["components"]
    assert [p["text"] for p in cuerpo_plantilla["parameters"]] == ["Ana", "5", "Proveedor Uno", "$1.190"]
    assert (dale["parameters"][0]["payload"], no["parameters"][0]["payload"]) == ("dale:ref-1", "no:ref-1")
    # Sin referencia no van botones con payload.
    await canal.enviar(_aviso(None))
    assert len(json.loads(vistas[-1].content)["template"]["components"]) == 1


@pytest.mark.criterio(CRITERIO)
async def test_whatsapp_cloud_codigo_texto_libre_y_plantillas_desconocidas() -> None:
    vistas: list[httpx.Request] = []
    canal = WhatsAppCloud(SecretStr("t"), "1", transporte=_transporte(vistas))
    codigo = replace(_mensaje(), plantilla=plantillas.CODIGO_VINCULACION.nombre, variables=("123456",))
    await canal.enviar(codigo)
    componentes = json.loads(vistas[-1].content)["template"]["components"]
    assert componentes[0]["parameters"] == [{"type": "text", "text": "123456"}]
    assert componentes[1] == {
        "type": "button",
        "sub_type": "url",
        "index": "0",
        "parameters": [{"type": "text", "text": "123456"}],
    }
    # Sin plantilla: texto libre (la bienvenida, que responde dentro de las 24 horas).
    await canal.enviar(_mensaje(texto="Hola, soy Abastín"))
    libre = json.loads(vistas[-1].content)
    assert (libre["type"], libre["text"]["body"]) == ("text", "Hola, soy Abastín")
    for malo in (replace(_mensaje(), plantilla="otra_plantilla"), replace(_aviso(), variables=("solo una",))):
        with pytest.raises(CanalNoDisponible):
            await canal.enviar(malo)


@pytest.mark.criterio(CRITERIO)
async def test_whatsapp_cloud_errores_sin_datos() -> None:
    ESTADO.reiniciar()
    canal = WhatsAppCloud(
        SecretStr("t"), "1", transporte=_transporte([], 400, {"error": {"code": 131047, "message": "+56912345678"}})
    )
    with pytest.raises(ErrorCanal) as error:
        await canal.enviar(_aviso())
    assert str(error.value) == "WHATSAPP_400"
    # El panel del fundador ve el código de Meta, nunca el mensaje (que puede traer el número).
    assert [codigo for _, codigo in ESTADO.errores] == ["WHATSAPP_400 (Meta 131047)"]
    assert "5691234" not in repr(ESTADO)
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
    url = "https://smba.trafficmanager.net/amer/"
    reclamos = {"iss": EMISOR_BOT_FRAMEWORK, "aud": "app-id", "exp": ahora + 600, "serviceurl": url}
    bueno = jwt.encode(reclamos, clave, algorithm="RS256")
    otro_aud = jwt.encode(reclamos | {"aud": "otra-app"}, clave, algorithm="RS256")
    vencido = jwt.encode(reclamos | {"exp": ahora - 3600}, clave, algorithm="RS256")
    otra_clave = jwt.encode(reclamos, rsa.generate_private_key(public_exponent=65537, key_size=2048), algorithm="RS256")
    sin_reclamo = jwt.encode({k: v for k, v in reclamos.items() if k != "serviceurl"}, clave, algorithm="RS256")
    ajeno = jwt.encode(reclamos | {"serviceurl": "https://malo.test/"}, clave, algorithm="RS256")

    def resolver(_: str) -> object:
        return publica

    assert verificar_token_entrante(f"Bearer {bueno}", "app-id", url.rstrip("/"), resolver) is not None
    assert verificar_token_entrante(f"Bearer {bueno}", "app-id", "https://smba.trafficmanager.net/emea", resolver) is None
    # Revisión A4: sin el reclamo `serviceurl` no se acepta cualquier URL, ni una URL fuera de Bot Framework aunque calce.
    assert verificar_token_entrante(f"Bearer {sin_reclamo}", "app-id", url, resolver) is None
    assert verificar_token_entrante(f"Bearer {ajeno}", "app-id", "https://malo.test/", resolver) is None
    for malo in (otro_aud, vencido, otra_clave):
        assert verificar_token_entrante(f"Bearer {malo}", "app-id", url, resolver) is None
    assert verificar_token_entrante(f"Bearer {bueno}", "app-id", None, resolver) is None
    assert verificar_token_entrante(None, "app-id", url, resolver) is None


@pytest.mark.criterio(CRITERIO)
def test_service_url_de_teams_solo_de_bot_framework() -> None:
    for buena in (
        "https://smba.trafficmanager.net/amer/",
        "https://smba.trafficmanager.net:443/emea",
        "https://europe.webchat.botframework.com/",
        "https://smba.infra.gov.teams.microsoft.us/",
    ):
        assert service_url_permitida(buena), buena
    for mala in (
        "http://smba.trafficmanager.net/amer/",
        "https://smba.trafficmanager.net.malo.test/",
        "https://malo.test/?x=smba.trafficmanager.net",
        "https://usuario@smba.trafficmanager.net/",
        "https://smba.trafficmanager.net:8443/",
        "https://botframework.com.malo.test/",
        "https://.botframework.com/",
        "https://169.254.169.254/",
    ):
        assert not service_url_permitida(mala), mala
    assert separar_destino("https://smba.trafficmanager.net/amer/|a:conv|aad|tenant") == (
        "https://smba.trafficmanager.net/amer",
        "a:conv",
    )
    with pytest.raises(CanalNoDisponible):
        separar_destino("https://malo.test/|a:conv|aad|tenant")


@pytest.mark.criterio(CRITERIO)
def test_actividad_de_teams_solo_del_chat_personal() -> None:
    base: dict[str, Any] = {
        "type": "message",
        "id": "act-1",
        "channelId": "msteams",
        "serviceUrl": "https://smba.trafficmanager.net/amer/",
        "conversation": {"id": "a:conv", "conversationType": "personal", "tenantId": "t1"},
        "from": {"id": "29:x", "aadObjectId": "aad-1"},
        "channelData": {"tenant": {"id": "t1"}},
        "text": " dale ",
    }
    actividad = actividad_de(base)
    assert actividad is not None and (actividad.clave, actividad.texto) == ("a:conv|aad-1|t1", "dale")
    for cambio in (
        {"channelId": "webchat"},
        {"channelId": "directline"},
        {"conversation": base["conversation"] | {"conversationType": "groupChat"}},
        {"conversation": base["conversation"] | {"conversationType": "channel"}},
        {"conversation": base["conversation"] | {"isGroup": True}},
        {"conversation": base["conversation"] | {"tenantId": "t2"}},  # inquilinos que no calzan
        {"conversation": base["conversation"] | {"id": "a:conv|otro"}},
        {"from": {"id": "29:x"}},
        {"channelData": {}, "conversation": {"id": "a:conv", "conversationType": "personal"}},
        {"type": "conversationUpdate"},
    ):
        assert actividad_de(base | cambio) is None, cambio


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
        {"ABASTO_CANALES_PROVEEDOR": "real", "WHATSAPP_TOKEN": "t", "WHATSAPP_NUMERO_ID": "1"},
    )
    assert isinstance(real, CanalReal)
    assert real.teams is None
    with pytest.raises(CanalNoDisponible):
        await real.enviar(_mensaje("teams", "https://x|y"))
    with pytest.raises(CanalNoDisponible):
        await real.enviar(_mensaje("whatsapp", None))


@pytest.mark.criterio(CRITERIO)
def test_respuesta_escrita_pide_el_numero_de_la_oc() -> None:
    """Revisión A3: «ok», «sí» o un «dale» suelto no aprueban; escrito a mano vale solo con el número de la OC."""
    from abasto_api.compras.aprobacion import palabra_de, respuesta_escrita  # noqa: PLC0415

    for casual in ("ok", "sí", "si", "dale", "Dale!", "no", "ok 12", "sí 12", "dale a la 12 y la 13", ""):
        assert respuesta_escrita(casual) is None, casual
    assert respuesta_escrita("dale 12") == ("dale", 12)
    assert respuesta_escrita(" Dale OC 12. ") == ("dale", 12)
    assert respuesta_escrita("dale la OC N° 7") == ("dale", 7)
    assert respuesta_escrita("no n°12") == ("no", 12)
    assert respuesta_escrita("NO #3") == ("no", 3)
    assert [palabra_de(p) for p in ("dale", "no", "ok", "sí", "")] == ["dale", "no", None, None, None]
