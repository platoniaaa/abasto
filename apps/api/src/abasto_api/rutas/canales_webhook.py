"""Webhooks de WhatsApp Cloud (Meta) y de Teams (Bot Framework) (05 §3.15.2; B10).

Rutas "Público (token)": no hay sesión; el control es la firma de Meta (`X-Hub-Signature-256`) o el JWT de Bot Framework. Sin sus
variables responden 404, como si no existieran (local, ci y pruebas sin canal real).

- `GET /api/v1/canales/whatsapp/webhook`: suscripción de Meta (`hub.verify_token` = `WHATSAPP_TOKEN_VERIFICACION`).
- `POST /api/v1/canales/whatsapp/webhook`: mensajes entrantes, con firma HMAC del cuerpo crudo (`WHATSAPP_SECRETO_APP`).
- `POST /api/v1/canales/teams/mensajes`: actividades de Teams con JWT firmado por Bot Framework para `TEAMS_APP_ID`.

Hoy solo se verifica, se cuenta y se responde 200 (Meta y Bot Framework reintentan ante cualquier otra respuesta). Nada del
mensaje va al registro: ni el número ni el texto.
TODO(definitiva): pasar «dale»/«no» a `aprobacion.responder`; necesita el número verificado de cada persona y su conversación de
Teams en la base (migración pendiente).
"""

import json
import os
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse

from abasto_api.autenticacion.contexto import registrar_ruta_publica_con_token
from abasto_api.canales import teams, whatsapp_cloud
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.registros import obtener_registrador

enrutador = APIRouter(tags=["canales"])

RUTA_WHATSAPP = "/api/v1/canales/whatsapp/webhook"
RUTA_TEAMS = "/api/v1/canales/teams/mensajes"
LARGO_MAX_CUERPO = 1_000_000
registrar_ruta_publica_con_token("GET", RUTA_WHATSAPP)
registrar_ruta_publica_con_token("POST", RUTA_WHATSAPP)
registrar_ruta_publica_con_token("POST", RUTA_TEAMS)


def _variable(nombre: str) -> str:
    return os.environ.get(nombre, "").strip()


async def _cuerpo(solicitud: Request) -> bytes:
    cuerpo = await solicitud.body()
    if len(cuerpo) > LARGO_MAX_CUERPO:
        raise ErrorAbasto(CodigoError.VALIDACION)
    return cuerpo


def _json(cuerpo: bytes) -> dict[str, Any]:
    try:
        datos = json.loads(cuerpo)
    except ValueError:
        raise ErrorAbasto(CodigoError.VALIDACION) from None
    if not isinstance(datos, dict):
        raise ErrorAbasto(CodigoError.VALIDACION)
    return datos


@enrutador.get(RUTA_WHATSAPP.removeprefix("/api/v1"), response_class=PlainTextResponse, include_in_schema=False)
async def suscribir_whatsapp(solicitud: Request) -> PlainTextResponse:
    token = _variable("WHATSAPP_TOKEN_VERIFICACION")
    if not token:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    reto = whatsapp_cloud.reto_de_suscripcion(dict(solicitud.query_params), token)
    if reto is None:
        raise ErrorAbasto(CodigoError.SIN_PERMISO, mensaje="El token de verificación no coincide.")
    return PlainTextResponse(reto)


@enrutador.post(RUTA_WHATSAPP.removeprefix("/api/v1"), include_in_schema=False)
async def recibir_whatsapp(solicitud: Request) -> dict[str, int]:
    secreto = _variable("WHATSAPP_SECRETO_APP")
    if not secreto:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    cuerpo = await _cuerpo(solicitud)
    if not whatsapp_cloud.firma_valida(cuerpo, solicitud.headers.get("x-hub-signature-256"), secreto):
        raise ErrorAbasto(CodigoError.NO_AUTENTICADO)
    recibidos = len(whatsapp_cloud.respuestas_del_webhook(_json(cuerpo)))
    if recibidos:
        obtener_registrador("api").info(f"webhook de WhatsApp: {recibidos} mensaje(s) recibidos")
    return {"recibidos": recibidos}


@enrutador.post(RUTA_TEAMS.removeprefix("/api/v1"), include_in_schema=False)
async def recibir_teams(solicitud: Request) -> dict[str, int]:
    app_id = _variable("TEAMS_APP_ID")
    if not app_id:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    datos = _json(await _cuerpo(solicitud))
    resolver = getattr(solicitud.app.state, "resolver_clave_teams", None)
    if resolver is None:
        resolver = teams.resolver_de_bot_framework()
        solicitud.app.state.resolver_clave_teams = resolver
    service_url = datos.get("serviceUrl") if isinstance(datos.get("serviceUrl"), str) else None
    if teams.verificar_token_entrante(solicitud.headers.get("authorization"), app_id, service_url, resolver) is None:
        raise ErrorAbasto(CodigoError.NO_AUTENTICADO)
    return {"recibidos": 1 if datos.get("type") == "message" else 0}
