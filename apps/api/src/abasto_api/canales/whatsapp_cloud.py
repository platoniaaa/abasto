"""WhatsApp Business Cloud API de Meta (05 §3.15.2; B10): envío por plantilla y verificación del webhook.

Un solo número de WhatsApp Business de Abasto (Abastín) conversa con las personas de todas las empresas cliente; ellas no
necesitan cuenta de Meta. Variables (todas en el gestor de secretos del proveedor de nube):

- `WHATSAPP_TOKEN`: token de acceso permanente del usuario de sistema de Meta Business.
- `WHATSAPP_NUMERO_ID`: el `phone_number_id` del número de Abasto en WhatsApp Manager.
- `WHATSAPP_NUMERO_PUBLICO`: ese mismo número en dígitos (`56912345678`), para el enlace `wa.me` de «Conectar mi WhatsApp».
- `WHATSAPP_IDIOMA` (por defecto `es`): el idioma con que se aprobaron las plantillas.
- `WHATSAPP_SECRETO_APP`: secreto de la app de Meta, con el que Meta firma el webhook (`X-Hub-Signature-256`).
- `WHATSAPP_TOKEN_VERIFICACION`: texto que elige el fundador y pega en Meta al suscribir el webhook (`hub.verify_token`).

Un mensaje que inicia Abasto solo va por una plantilla aprobada de `infra/whatsapp/plantillas.json`, con su nombre exacto
(`canales/plantillas.py`) y sus variables. Sin plantilla (`MensajeCanal.plantilla is None`) sale como texto libre: solo sirve
para responder dentro de las 24 horas siguientes a un mensaje de la persona.
"""

import hashlib
import hmac
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

import httpx
from pydantic import SecretStr

from abasto_api.canales import plantillas
from abasto_api.canales.estado import ESTADO
from abasto_api.canales.mensajeria import CanalNoDisponible, ErrorCanal, MensajeCanal

VERSION_GRAPH: Final = "v21.0"
URL_GRAPH: Final = "https://graph.facebook.com"
SEGUNDOS_ESPERA: Final = 15.0
LARGO_MAX_PARAMETRO: Final = 1024
LARGO_MAX_TEXTO: Final = 4096
"""Meta corta las variables de plantilla largas; el enlace va al final del texto, así que se recorta el principio del detalle."""
_E164 = re.compile(r"\+?[1-9]\d{7,14}")
_SALTOS = re.compile(r"[\r\n\t]+| {4,}")
"""Meta rechaza variables de plantilla con saltos de línea, tabulaciones o más de 4 espacios seguidos."""


def numero_e164(texto: str) -> str:
    """Solo dígitos, sin `+` (como lo pide Graph). Lanza `CanalNoDisponible` si no parece un número internacional."""
    limpio = re.sub(r"[\s\-().]", "", texto)
    if not _E164.fullmatch(limpio):
        raise CanalNoDisponible("el destino no es un número internacional")
    return limpio.lstrip("+")


def parametro_de(texto: str) -> str:
    limpio = _SALTOS.sub(" ", texto).strip()
    return limpio if len(limpio) <= LARGO_MAX_PARAMETRO else "…" + limpio[-(LARGO_MAX_PARAMETRO - 1) :]


class WhatsAppCloud:
    def __init__(
        self,
        token: SecretStr,
        numero_id: str,
        idioma: str = plantillas.IDIOMA,
        *,
        url_base: str = URL_GRAPH,
        transporte: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._token = token
        self.numero_id = numero_id
        self.idioma = idioma
        self._url = f"{url_base}/{VERSION_GRAPH}/{numero_id}/messages"
        self._transporte = transporte

    @classmethod
    def del_entorno(cls, entorno: Mapping[str, str]) -> WhatsAppCloud | None:
        """`None` si falta el token o el `phone_number_id`: sin claves, WhatsApp real queda apagado."""
        token = entorno.get("WHATSAPP_TOKEN", "").strip()
        numero = entorno.get("WHATSAPP_NUMERO_ID", "").strip()
        if not (token and numero):
            return None
        return cls(SecretStr(token), numero, entorno.get("WHATSAPP_IDIOMA", "").strip() or plantillas.IDIOMA)

    def cuerpo(self, mensaje: MensajeCanal) -> dict[str, Any]:
        if not mensaje.destino:
            raise CanalNoDisponible("el mensaje no tiene destino")
        destino = numero_e164(mensaje.destino)
        if mensaje.plantilla is None:
            return {
                "messaging_product": "whatsapp",
                "to": destino,
                "type": "text",
                "text": {"body": mensaje.texto[:LARGO_MAX_TEXTO], "preview_url": False},
            }
        plantilla = plantillas.TODAS.get(mensaje.plantilla)
        if plantilla is None:
            raise CanalNoDisponible("la plantilla no está en infra/whatsapp/plantillas.json")
        if len(mensaje.variables) != plantilla.variables:
            raise CanalNoDisponible("las variables no calzan con la plantilla")
        return {
            "messaging_product": "whatsapp",
            "to": destino,
            "type": "template",
            "template": {
                "name": plantilla.nombre,
                "language": {"code": self.idioma},
                "components": self._componentes(plantilla, mensaje),
            },
        }

    @staticmethod
    def _componentes(plantilla: plantillas.Plantilla, mensaje: MensajeCanal) -> list[dict[str, Any]]:
        """El cuerpo con cada variable en orden y, si la plantilla tiene botones de respuesta rápida («Dale» y «No») y el mensaje
        trae la referencia de un solo uso del aviso, esa referencia en el `payload` de cada botón."""
        componentes: list[dict[str, Any]] = [
            {"type": "body", "parameters": [{"type": "text", "text": parametro_de(v)} for v in mensaje.variables]}
        ]
        if plantilla.respuestas_rapidas and mensaje.referencia:
            for indice, palabra in enumerate(plantilla.respuestas_rapidas):
                componentes.append(
                    {
                        "type": "button",
                        "sub_type": "quick_reply",
                        "index": str(indice),
                        "parameters": [{"type": "payload", "payload": f"{palabra}:{mensaje.referencia}"}],
                    }
                )
        if plantilla.copiar_codigo:
            componentes.append(
                {
                    "type": "button",
                    "sub_type": "url",
                    "index": "0",
                    "parameters": [{"type": "text", "text": mensaje.variables[0]}],
                }
            )
        return componentes

    async def enviar(self, mensaje: MensajeCanal) -> None:
        cuerpo = self.cuerpo(mensaje)
        cabeceras = {"Authorization": f"Bearer {self._token.get_secret_value()}"}
        try:
            async with httpx.AsyncClient(transport=self._transporte, timeout=SEGUNDOS_ESPERA) as cliente:
                respuesta = await cliente.post(self._url, json=cuerpo, headers=cabeceras)
        except httpx.HTTPError as error:
            ESTADO.error("WHATSAPP_SIN_RESPUESTA")
            raise ErrorCanal("WHATSAPP_SIN_RESPUESTA") from error
        if respuesta.status_code >= 400:  # noqa: PLR2004
            codigo = f"WHATSAPP_{respuesta.status_code}"
            ESTADO.error(f"{codigo} (Meta {codigo_de_error_meta(respuesta)})")
            raise ErrorCanal(codigo)
        ESTADO.enviados += 1


def codigo_de_error_meta(respuesta: httpx.Response) -> str:
    """El `error.code` numérico de Meta (por ejemplo 131047, fuera de la ventana de 24 horas), sin el mensaje, que puede traer
    el número. Si no viene, `sin código`."""
    try:
        codigo = respuesta.json().get("error", {}).get("code")
    except ValueError, AttributeError:
        return "sin código"
    return str(codigo) if isinstance(codigo, int) else "sin código"


def firma_valida(cuerpo: bytes, cabecera: str | None, secreto: str) -> bool:
    """`X-Hub-Signature-256: sha256=<hex>` = HMAC-SHA256 del cuerpo crudo con el secreto de la app (tiempo constante)."""
    if not cabecera or not cabecera.startswith("sha256=") or not secreto:
        return False
    esperada = hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperada, cabecera.removeprefix("sha256="))


def reto_de_suscripcion(parametros: Mapping[str, str], token_verificacion: str) -> str | None:
    """La respuesta al `GET` de suscripción de Meta: el `hub.challenge` si el token coincide; si no, `None` (403)."""
    if not token_verificacion or parametros.get("hub.mode") != "subscribe":
        return None
    recibido = parametros.get("hub.verify_token", "")
    if not hmac.compare_digest(recibido.encode(), token_verificacion.encode()):
        return None
    return parametros.get("hub.challenge")


def respuestas_del_webhook(datos: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Los (número, texto) de los mensajes entrantes del webhook (texto o botón). Ignora estados de entrega y otros eventos."""
    salida: list[tuple[str, str]] = []
    for entrada in datos.get("entry", []) or []:
        for cambio in entrada.get("changes", []) or []:
            for m in (cambio.get("value") or {}).get("messages", []) or []:
                texto = (m.get("text") or {}).get("body") or (m.get("button") or {}).get("text") or ""
                if m.get("from") and texto:
                    salida.append((str(m["from"]), str(texto)))
    return salida


@dataclass(frozen=True)
class MensajeEntrante:
    """Un mensaje que llegó al webhook: su id de Meta (`wamid`), el número que lo mandó, el texto y el `payload` del botón."""

    id: str
    numero: str
    texto: str
    payload: str | None


def mensajes_del_webhook(datos: Mapping[str, Any]) -> list[MensajeEntrante]:
    """Los mensajes de texto, de botón de plantilla (`button.payload`) o interactivos (`button_reply.id`) del webhook."""
    salida: list[MensajeEntrante] = []
    for entrada in datos.get("entry", []) or []:
        for cambio in entrada.get("changes", []) or []:
            for m in (cambio.get("value") or {}).get("messages", []) or []:
                boton = m.get("button") or {}
                interactivo = (m.get("interactive") or {}).get("button_reply") or {}
                texto = (m.get("text") or {}).get("body") or boton.get("text") or interactivo.get("title") or ""
                payload = boton.get("payload") or interactivo.get("id")
                if m.get("from") and m.get("id") and (texto or payload):
                    salida.append(
                        MensajeEntrante(str(m["id"]), str(m["from"]), str(texto), None if payload is None else str(payload))
                    )
    return salida
