"""Microsoft Teams por Azure Bot Framework (05 §3.15.2; B10): mensaje proactivo y verificación del token entrante.

Variables (gestor de secretos del proveedor de nube):

- `TEAMS_APP_ID`: el «Microsoft App ID» del recurso Azure Bot (Entra ID).
- `TEAMS_APP_SECRETO`: el secreto de cliente de esa app.
- `TEAMS_TENANT`: el inquilino para un bot de un solo inquilino; por defecto `botframework.com` (multiinquilino).

El destino de un mensaje es `service_url|conversacion_id|aad_object_id|tenant_id`. Se guarda por persona en `canal_persona`
cuando ella le escribe al bot, en su chat personal, el código que le muestra la app (`canales/personas.py`); el webhook lo
reconoce con `app.canal_por_codigo`. Solo vale la conversación personal de Teams (`channelId` `msteams`, `conversationType`
`personal`), y cada respuesta debe venir de la misma persona (`from.aadObjectId`) y del mismo inquilino.

La `serviceUrl` solo puede ser de Bot Framework (`service_url_permitida`): ahí va el token de acceso del bot.
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final
from urllib.parse import quote, urlsplit

import httpx
import jwt
from pydantic import SecretStr

from abasto_api.canales.mensajeria import CanalNoDisponible, ErrorCanal, MensajeCanal

URL_TOKEN: Final = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"
ALCANCE: Final = "https://api.botframework.com/.default"
EMISOR_BOT_FRAMEWORK: Final = "https://api.botframework.com"
URL_CLAVES: Final = "https://login.botframework.com/v1/.well-known/keys"
SEGUNDOS_ESPERA: Final = 15.0
MARGEN_TOKEN_SEGUNDOS: Final = 300


HOSTS_SERVICE_URL: Final = frozenset(
    {
        "smba.trafficmanager.net",
        "smba.infra.gcc.teams.microsoft.com",
        "smba.infra.gov.teams.microsoft.us",
        "smba.infra.dod.teams.microsoft.us",
    }
)
"""Los hosts de la `serviceUrl` de Teams (nube comercial y de gobierno); además, cualquier `*.botframework.com`."""
SUFIJO_SERVICE_URL: Final = ".botframework.com"


def service_url_permitida(url: str) -> bool:
    """`https` a un host de Bot Framework, sin usuario, clave ni otro puerto que el 443: ahí se manda el token del bot."""
    try:
        partes = urlsplit(url)
        puerto = partes.port
    except ValueError:
        return False
    host = (partes.hostname or "").lower()
    if partes.scheme != "https" or partes.username or partes.password or puerto not in (None, 443):
        return False
    return host in HOSTS_SERVICE_URL or (host.endswith(SUFIJO_SERVICE_URL) and len(host) > len(SUFIJO_SERVICE_URL))


def separar_destino(destino: str) -> tuple[str, str]:
    """`service_url|conversacion[|aad|tenant]` → `(service_url, conversacion)`; la `service_url` debe ser de Bot Framework."""
    url, _, resto = destino.partition("|")
    conversacion = resto.partition("|")[0]
    if not conversacion or not service_url_permitida(url):
        raise CanalNoDisponible("el destino de Teams no es válido")
    return url.rstrip("/"), conversacion


class TeamsBot:
    def __init__(
        self,
        app_id: str,
        secreto: SecretStr,
        tenant: str = "botframework.com",
        *,
        transporte: httpx.AsyncBaseTransport | None = None,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        self.app_id = app_id
        self._secreto = secreto
        self.tenant = tenant
        self._transporte = transporte
        self._reloj = reloj
        self._token: tuple[str, float] | None = None

    @classmethod
    def del_entorno(cls, entorno: Mapping[str, str]) -> TeamsBot | None:
        app_id = entorno.get("TEAMS_APP_ID", "").strip()
        secreto = entorno.get("TEAMS_APP_SECRETO", "").strip()
        if not (app_id and secreto):
            return None
        return cls(app_id, SecretStr(secreto), entorno.get("TEAMS_TENANT", "").strip() or "botframework.com")

    async def _token_de_acceso(self, cliente: httpx.AsyncClient) -> str:
        ahora = self._reloj()
        if self._token is not None and self._token[1] > ahora:
            return self._token[0]
        respuesta = await cliente.post(
            URL_TOKEN.format(tenant=quote(self.tenant, safe="")),
            data={
                "grant_type": "client_credentials",
                "client_id": self.app_id,
                "client_secret": self._secreto.get_secret_value(),
                "scope": ALCANCE,
            },
        )
        if respuesta.status_code >= 400:  # noqa: PLR2004
            raise ErrorCanal(f"TEAMS_TOKEN_{respuesta.status_code}")
        datos = respuesta.json()
        token = str(datos["access_token"])
        self._token = (token, ahora + max(0, int(datos.get("expires_in", 3600)) - MARGEN_TOKEN_SEGUNDOS))
        return token

    async def enviar(self, mensaje: MensajeCanal) -> None:
        if not mensaje.destino:
            raise CanalNoDisponible("el mensaje no tiene destino")
        url, conversacion = separar_destino(mensaje.destino)
        actividad: dict[str, Any] = {"type": "message", "text": mensaje.texto, "textFormat": "plain"}
        if mensaje.referencia:
            # Botones de la conversación personal: cada uno devuelve su palabra y la referencia de un solo uso en `value`.
            actividad["suggestedActions"] = {
                "actions": [
                    {
                        "type": "messageBack",
                        "title": titulo,
                        "text": palabra,
                        "displayText": titulo,
                        "value": {"abasto_ref": mensaje.referencia, "respuesta": palabra},
                    }
                    for palabra, titulo in (("dale", "Dale"), ("no", "No"))
                ]
            }
        try:
            async with httpx.AsyncClient(transport=self._transporte, timeout=SEGUNDOS_ESPERA) as cliente:
                token = await self._token_de_acceso(cliente)
                respuesta = await cliente.post(
                    f"{url}/v3/conversations/{quote(conversacion, safe='')}/activities",
                    json=actividad,
                    headers={"Authorization": f"Bearer {token}"},
                )
        except httpx.HTTPError as error:
            raise ErrorCanal("TEAMS_SIN_RESPUESTA") from error
        if respuesta.status_code >= 400:  # noqa: PLR2004
            raise ErrorCanal(f"TEAMS_{respuesta.status_code}")


ResolverClave = Callable[[str], Any]
"""Del token JWT a su clave pública. En la nube: `PyJWKClient(URL_CLAVES).get_signing_key_from_jwt(token).key`."""


def resolver_de_bot_framework() -> ResolverClave:
    cliente = jwt.PyJWKClient(URL_CLAVES, cache_keys=True, lifespan=86400)
    return lambda token: cliente.get_signing_key_from_jwt(token).key


def verificar_token_entrante(
    autorizacion: str | None, app_id: str, service_url: str | None, resolver: ResolverClave
) -> dict[str, Any] | None:
    """Los reclamos del token de Bot Framework si es válido para este bot y esta `serviceUrl`; `None` si no (401).

    El token debe traer el reclamo `serviceurl`, igual a la `serviceUrl` de la actividad, y esa URL debe ser de Bot Framework:
    si no, una actividad podría dejar guardada una URL ajena que después recibiría el token de acceso del bot.
    """
    if not autorizacion or not autorizacion.startswith("Bearer ") or not app_id or not service_url:
        return None
    if not service_url_permitida(service_url):
        return None
    token = autorizacion.removeprefix("Bearer ").strip()
    try:
        reclamos: dict[str, Any] = jwt.decode(
            token,
            resolver(token),
            algorithms=["RS256"],
            audience=app_id,
            issuer=EMISOR_BOT_FRAMEWORK,
            options={"require": ["exp", "iss", "aud"]},
            leeway=300,
        )
    except jwt.PyJWTError, KeyError, ValueError:
        return None
    reclamada = reclamos.get("serviceurl")
    if not isinstance(reclamada, str) or reclamada.rstrip("/") != service_url.rstrip("/"):
        return None
    return reclamos


@dataclass(frozen=True)
class ActividadEntrante:
    """Lo que Abasto usa de un mensaje de Teams: su id, la conversación, quién lo manda, el texto y el botón (`value`)."""

    id: str
    service_url: str
    conversacion_id: str
    texto: str
    referencia: str | None
    respuesta: str | None
    remitente: str
    """`from.aadObjectId`: la persona en Entra ID."""
    tenant: str
    """`channelData.tenant.id` (o `conversation.tenantId`)."""

    @property
    def clave(self) -> str:
        """La conversación personal, la persona y el inquilino: lo que identifica a la persona en Teams (`destino_hash`)."""
        return f"{self.conversacion_id}|{self.remitente}|{self.tenant}"


def _identificador(valor: object) -> str | None:
    return valor if isinstance(valor, str) and valor.strip() and "|" not in valor else None


def _objeto(valor: object) -> Mapping[str, Any]:
    return valor if isinstance(valor, dict) else {}


def actividad_de(datos: Mapping[str, Any]) -> ActividadEntrante | None:
    """La actividad `message` de una conversación personal de Teams, con su remitente y su inquilino.

    Cualquier otra (instalación, escritura, reacciones; chats grupales o canales, donde cualquier miembro podría responder por
    el dueño; Web Chat o Direct Line del mismo bot) da `None`.
    """
    if datos.get("type") != "message" or datos.get("channelId") != "msteams":
        return None
    conversacion = _objeto(datos.get("conversation"))
    if conversacion.get("conversationType") != "personal" or conversacion.get("isGroup") is True:
        return None
    remitente = _identificador(_objeto(datos.get("from")).get("aadObjectId"))
    del_canal = _identificador(_objeto(_objeto(datos.get("channelData")).get("tenant")).get("id"))
    de_conversacion = _identificador(conversacion.get("tenantId"))
    tenant = del_canal or de_conversacion
    if del_canal and de_conversacion and del_canal != de_conversacion:
        return None
    service_url, conversacion_id, actividad_id = datos.get("serviceUrl"), _identificador(conversacion.get("id")), datos.get("id")
    if not (isinstance(service_url, str) and conversacion_id and isinstance(actividad_id, str) and remitente and tenant):
        return None
    crudo = datos.get("value")
    valor: Mapping[str, Any] = crudo if isinstance(crudo, dict) else {}
    referencia = valor.get("abasto_ref") if isinstance(valor.get("abasto_ref"), str) else None
    respuesta = valor.get("respuesta") if isinstance(valor.get("respuesta"), str) else None
    escrito = datos.get("text")
    texto = escrito if isinstance(escrito, str) else ""
    return ActividadEntrante(actividad_id, service_url, conversacion_id, texto.strip(), referencia, respuesta, remitente, tenant)
