"""Proveedor real de correo: Resend (06 RF-ARQ-010.CA2; B10, fase nube).

Se activa con `ABASTO_CORREO_PROVEEDOR=resend` fuera de `local` y `ci` (ahí manda siempre el buzón de archivos) y usa
`CORREO_CLAVE_TRABAJADOR` como clave de la API de Resend. La lista permitida de `pruebas` rige igual que en el buzón.

Ningún error lleva la dirección, el enlace ni el texto que devuelve Resend: solo su código (06 RF-API-021.CA6). Un 429 o un 5xx
es `ErrorEnvioTemporal` (el trabajo `correo.enviar` reintenta); cualquier otro 4xx es `ErrorEnvioPermanente`.
"""

import base64
from typing import Any, Final

import httpx
from pydantic import SecretStr

from abasto_api.correo.lista_permitida import destinatario_permitido, validar_destinatario
from abasto_api.correo.mensaje import (
    ErrorEnvioPermanente,
    ErrorEnvioTemporal,
    MensajeCorreo,
    ResultadoEnvio,
)
from abasto_api.correo.remitentes import Remitentes

URL_RESEND: Final = "https://api.resend.com/emails"
SEGUNDOS_ESPERA: Final = 15.0
LARGO_MAX_IDEMPOTENCIA: Final = 256


def cuerpo_resend(mensaje: MensajeCorreo, remitente: str | Remitentes, destinatario: str) -> dict[str, Any]:
    """El JSON de `POST /emails`. Las etiquetas solo llevan identificadores, nunca datos personales."""
    de, responder_a = (remitente if isinstance(remitente, Remitentes) else Remitentes.unico(remitente)).encabezados(mensaje)
    cuerpo: dict[str, Any] = {
        "from": de,
        "to": [destinatario],
        "subject": mensaje.asunto,
        "text": mensaje.texto,
        "html": mensaje.html,
        "tags": [{"name": "plantilla", "value": mensaje.plantilla}],
    }
    if responder_a:
        cuerpo["reply_to"] = responder_a
    if mensaje.adjuntos:
        cuerpo["attachments"] = [
            {"filename": a.nombre, "content": base64.b64encode(a.contenido).decode("ascii"), "content_type": a.tipo}
            for a in mensaje.adjuntos
        ]
    return cuerpo


class CorreoResend:
    """`AdaptadorCorreo` contra la API HTTP de Resend. `transporte` permite simular a Resend en las pruebas."""

    def __init__(
        self,
        clave: SecretStr,
        remitente: str | Remitentes,
        ambiente: str,
        *,
        url: str = URL_RESEND,
        transporte: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._clave = clave
        self.remitentes = remitente if isinstance(remitente, Remitentes) else Remitentes.unico(remitente)
        self.remitente = self.remitentes.cuenta
        self.ambiente = ambiente
        self._url = url
        self._transporte = transporte

    async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio:
        destinatario = validar_destinatario(mensaje.destinatario)
        if not destinatario_permitido(destinatario, self.ambiente):
            return ResultadoEnvio("suprimido_en_pruebas", None)
        cabeceras = {"Authorization": f"Bearer {self._clave.get_secret_value()}", "Content-Type": "application/json"}
        if mensaje.clave_idempotencia:
            cabeceras["Idempotency-Key"] = mensaje.clave_idempotencia[:LARGO_MAX_IDEMPOTENCIA]
        try:
            async with httpx.AsyncClient(transport=self._transporte, timeout=SEGUNDOS_ESPERA) as cliente:
                respuesta = await cliente.post(
                    self._url, json=cuerpo_resend(mensaje, self.remitentes, destinatario), headers=cabeceras
                )
        except httpx.HTTPError as error:
            raise ErrorEnvioTemporal("RESEND_SIN_RESPUESTA") from error
        if respuesta.status_code == 429 or respuesta.status_code >= 500:  # noqa: PLR2004 -- códigos HTTP
            raise ErrorEnvioTemporal(f"RESEND_{respuesta.status_code}")
        if respuesta.status_code >= 400:  # noqa: PLR2004
            raise ErrorEnvioPermanente(f"RESEND_{respuesta.status_code}")
        try:
            identificador = respuesta.json().get("id")
        except ValueError:
            identificador = None
        return ResultadoEnvio("enviado", str(identificador) if identificador else None)
