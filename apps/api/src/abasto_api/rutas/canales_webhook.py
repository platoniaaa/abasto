"""Webhooks de WhatsApp Cloud (Meta) y de Teams (Bot Framework) (05 §3.15.2; B10).

Rutas "Público (token)": no hay sesión; el control es la firma de Meta (`X-Hub-Signature-256`) o el JWT de Bot Framework. Sin sus
variables responden 404, como si no existieran (local, ci y pruebas sin canal real).

- `GET /api/v1/canales/whatsapp/webhook`: suscripción de Meta (`hub.verify_token` = `WHATSAPP_TOKEN_VERIFICACION`).
- `POST /api/v1/canales/whatsapp/webhook`: mensajes entrantes, con firma HMAC del cuerpo crudo (`WHATSAPP_SECRETO_APP`).
- `POST /api/v1/canales/teams/mensajes`: actividades de Teams con JWT firmado por Bot Framework para `TEAMS_APP_ID`.

Cada respuesta (el botón de la plantilla, o «dale»/«no» escrito con el número de la OC) pasa a `canales/entrante.py`, que busca
el aviso del número o de la conversación verificada y lo responde con `aprobacion.responder_por_aviso` en el contexto de esa
persona (una sola vez). En Teams, el código de la app vincula la conversación personal (`canal_persona`). Se responde 200 aunque
no se aplique nada (Meta y Bot Framework reintentan ante cualquier otra respuesta). Nada del mensaje va al registro.

Límites (revisión de seguridad A9): la IP de Meta o de Microsoft es compartida por todos, así que `tasa_webhooks_por_minuto` (por
IP) solo cuenta el tráfico **sin** firma o JWT válidos. Lo válido se limita después de verificar, por remitente (el número de
WhatsApp o `from.aadObjectId` de Teams, `tasa_webhooks_remitente_por_minuto`); el mensaje que lo supera se ignora con 200.
"""

import json
import os
import time
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse

from abasto_api.autenticacion.contexto import registrar_ruta_publica_con_token
from abasto_api.canales import entrante, personas, teams, whatsapp_cloud
from abasto_api.canales.estado import ESTADO
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.dependencias import adaptador_de_correo
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.ip_cliente import ip_del_cliente
from abasto_api.registros import obtener_registrador

enrutador = APIRouter(tags=["canales"])

RUTA_WHATSAPP = "/api/v1/canales/whatsapp/webhook"
RUTA_TEAMS = "/api/v1/canales/teams/mensajes"
LARGO_MAX_CUERPO = 1_000_000
registrar_ruta_publica_con_token("GET", RUTA_WHATSAPP)
registrar_ruta_publica_con_token("POST", RUTA_WHATSAPP)
registrar_ruta_publica_con_token("POST", RUTA_TEAMS)


VIGENCIA_WAMID_S = 24 * 3600
MAX_WAMID = 50_000
_wamid_vistos: dict[str, float] = {}
"""Revisión de seguridad (hallazgo 3): los `wamid` ya procesados (como hash), 24 horas, para que un reintento de Meta no vuelva a
vincular ni a responder «este enlace venció». Vive en el proceso: con varios procesos un reintento que cae en otro aún pasa,
pero las aprobaciones siguen protegidas por `ya_respondida` y el código de un solo uso."""


def _wamid_repetido(wamid: str, ahora: float) -> bool:
    if not wamid:
        return False
    if len(_wamid_vistos) >= MAX_WAMID:
        viejos = [k for k, t in _wamid_vistos.items() if ahora - t > VIGENCIA_WAMID_S]
        for k in viejos or list(_wamid_vistos)[: MAX_WAMID // 10]:
            _wamid_vistos.pop(k, None)
    clave = personas.hash_de(f"wamid:{wamid}")
    visto = _wamid_vistos.get(clave)
    if visto is not None and ahora - visto <= VIGENCIA_WAMID_S:
        return True
    _wamid_vistos[clave] = ahora
    return False


def _olvidar_wamid(wamid: str) -> None:
    """Si procesar el mensaje falló por algo que no es del mensaje (base caída, sin conexiones), el reintento de Meta debe
    volver a procesarlo: si no, el «dale» se pierde sin rastro (revisión 12-12-2026 #47)."""
    if wamid:
        _wamid_vistos.pop(personas.hash_de(f"wamid:{wamid}"), None)


def _variable(nombre: str) -> str:
    return os.environ.get(nombre, "").strip()


async def _rechazar_sin_firma(solicitud: Request) -> ErrorAbasto:
    """Cuenta el intento sin firma o JWT válidos contra la IP (429 si se pasó) y devuelve el 401 que corresponde."""
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    solicitud.app.state.limitador.consumir(claves.limite("tasa_webhooks_por_minuto"), ip_del_cliente(solicitud))
    return ErrorAbasto(CodigoError.NO_AUTENTICADO)


async def _remitente_dentro_del_tope(solicitud: Request, canal: str, remitente: str) -> bool:
    """`False` si este número o esta persona de Teams ya mandó `tasa_webhooks_remitente_por_minuto` mensajes válidos."""
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    try:
        solicitud.app.state.limitador.consumir(
            claves.limite("tasa_webhooks_remitente_por_minuto"), personas.hash_de(f"{canal}-remitente:{remitente}")
        )
    except ErrorAbasto:
        return False
    return True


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
async def recibir_whatsapp(
    solicitud: Request, correo: Annotated[AdaptadorCorreo, Depends(adaptador_de_correo)]
) -> dict[str, int]:
    secreto = _variable("WHATSAPP_SECRETO_APP")
    if not secreto:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    cuerpo = await _cuerpo(solicitud)
    if not whatsapp_cloud.firma_valida(cuerpo, solicitud.headers.get("x-hub-signature-256"), secreto):
        ESTADO.webhook(valido=False)
        raise await _rechazar_sin_firma(solicitud)
    ESTADO.webhook(valido=True)
    return await procesar_whatsapp(solicitud, whatsapp_cloud.mensajes_del_webhook(_json(cuerpo)), correo)


_APLICADOS_WHATSAPP = ("aplicada", "vinculada", "desvinculada", "pendiente")
"""`pendiente`: llegó el código del enlace y el número espera el «Sí» en la app."""


async def procesar_whatsapp(
    solicitud: Request, mensajes: list[whatsapp_cloud.MensajeEntrante], correo: AdaptadorCorreo | None
) -> dict[str, int]:
    """Cada mensaje ya verificado (por la firma de Meta o, en local, por la bandeja simulada): respuesta a un aviso, código del
    enlace «Conectar mi WhatsApp» o «salir». `aplicados` cuenta las respuestas aplicadas, los vínculos y las bajas."""
    aplicados = 0
    for m in mensajes:
        if _wamid_repetido(m.id, time.monotonic()):
            continue
        numero = m.numero.lstrip("+")
        if not await _remitente_dentro_del_tope(solicitud, "whatsapp", numero):
            continue
        palabra, referencia = entrante.desde_payload(m.payload)
        respuesta = entrante.Respuesta("whatsapp", numero, m.texto, referencia, palabra, m.id)
        try:
            aplicados += await entrante.procesar(solicitud, respuesta, correo) in _APLICADOS_WHATSAPP
        except ErrorAbasto:
            raise  # un error del propio mensaje: repetirlo daría lo mismo
        except Exception:
            _olvidar_wamid(m.id)
            raise
    if mensajes:
        obtener_registrador("api").info(f"webhook de WhatsApp: {len(mensajes)} recibidos, {aplicados} aplicados")
    return {"recibidos": len(mensajes), "aplicados": aplicados}


@enrutador.post(RUTA_TEAMS.removeprefix("/api/v1"), include_in_schema=False)
async def recibir_teams(solicitud: Request, correo: Annotated[AdaptadorCorreo, Depends(adaptador_de_correo)]) -> dict[str, int]:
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
        raise await _rechazar_sin_firma(solicitud)
    actividad = teams.actividad_de(datos)  # solo la conversación personal de Teams, con su persona y su inquilino
    if actividad is None:
        return {"recibidos": 0, "aplicados": 0}
    if not await _remitente_dentro_del_tope(solicitud, "teams", actividad.remitente):
        return {"recibidos": 1, "aplicados": 0}
    palabra = actividad.respuesta if actividad.respuesta in ("dale", "no") else None
    respuesta = entrante.Respuesta(
        "teams",
        actividad.clave,
        actividad.texto,
        actividad.referencia,
        palabra,
        actividad.id,
        actividad.service_url,
        actividad.remitente,
    )
    resultado = await entrante.procesar(solicitud, respuesta, correo)
    return {"recibidos": 1, "aplicados": int(resultado in ("aplicada", "vinculada"))}
