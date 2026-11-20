"""Microsoft Teams por Azure Bot Framework (05 §3.15.2; B10): mensaje proactivo y verificación del token entrante.

Variables (gestor de secretos del proveedor de nube):

- `TEAMS_APP_ID`: el «Microsoft App ID» del recurso Azure Bot (Entra ID).
- `TEAMS_APP_SECRETO`: el secreto de cliente de esa app.
- `TEAMS_TENANT`: el inquilino para un bot de un solo inquilino; por defecto `botframework.com` (multiinquilino).

El destino de un mensaje es `service_url|conversacion_id`, que Teams entrega en la primera actividad que recibe el bot cuando la
persona lo instala (`conversationUpdate`). Guardarlo por persona necesita una migración (ver `canales/mensajeria.py`).
"""

import time
from collections.abc import Callable, Mapping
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


def separar_destino(destino: str) -> tuple[str, str]:
    url, _, conversacion = destino.partition("|")
    partes = urlsplit(url)
    if partes.scheme != "https" or not partes.netloc or not conversacion:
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
        actividad = {"type": "message", "text": mensaje.texto, "textFormat": "plain"}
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
    """Los reclamos del token de Bot Framework si es válido para este bot y esta `serviceUrl`; `None` si no (401)."""
    if not autorizacion or not autorizacion.startswith("Bearer ") or not app_id:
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
    if service_url is not None and reclamos.get("serviceurl", service_url).rstrip("/") != service_url.rstrip("/"):
        return None
    return reclamos
