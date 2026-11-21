"""El enlace firmado de «dejar de recibir este tipo de correo» (proto/correos; RFC 8058 para `List-Unsubscribe`).

El token dice a quién (usuario) y qué categoría opcional apaga; nada más. Va firmado con HMAC-SHA256 con una clave derivada de
`CURSOR_CLAVE_HMAC` y separada por propósito, así que no sirve para otra cosa y no hace falta iniciar sesión para usarlo. Solo
afecta esa categoría de esa persona: nunca las esenciales (cuenta, seguridad, pago, órdenes) ni a otra persona o empresa.
"""

import base64
import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from pydantic import SecretStr

from abasto_api.correo.plantillas import CATEGORIA_OPCIONAL, CATEGORIAS

VIGENCIA = timedelta(days=365)
"""Un enlace de baja sirve un año: un correo viejo en la bandeja sigue funcionando."""
_PROPOSITO = b"abasto/correo/baja/v1"


class ErrorTokenBaja(ValueError):  # noqa: N818 -- sigue la convención Error* del repo
    """El token no es válido: mal formado, firma distinta, vencido o de una categoría que no existe. No dice cuál."""


@dataclass(frozen=True)
class SolicitudBaja:
    usuario_id: UUID
    categoria: str
    emitido_en: datetime


def clave_de_baja(clave_hmac: SecretStr) -> bytes:
    """La clave del propósito «baja», derivada de la clave HMAC del ambiente."""
    return hmac.new(clave_hmac.get_secret_value().encode("utf-8"), _PROPOSITO, hashlib.sha256).digest()


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def _desb64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def firmar_baja(clave: bytes, usuario_id: UUID, plantilla: str, ahora: datetime) -> str:
    """El token de baja de la categoría de `plantilla` para `usuario_id`. Lanza `ValueError` si la plantilla es esencial.

    Recibe la plantilla y no la categoría suelta: la categoría sale de `CATEGORIA_OPCIONAL`, así que no se puede firmar una baja
    para un correo esencial por error.
    """
    categoria = CATEGORIA_OPCIONAL.get(plantilla)
    if categoria is None or categoria not in CATEGORIAS:
        raise ValueError(f"La plantilla {plantilla} es esencial.")
    carga = f"{usuario_id}|{categoria}|{int(ahora.timestamp())}".encode("ascii")
    firma = hmac.new(clave, carga, hashlib.sha256).digest()
    return f"{_b64(carga)}.{_b64(firma)}"


def leer_baja(clave: bytes, token: str, ahora: datetime) -> SolicitudBaja:
    """La solicitud del token, o `ErrorTokenBaja`. Compara la firma en tiempo constante."""
    try:
        carga_b64, firma_b64 = token.split(".")
        carga, firma = _desb64(carga_b64), _desb64(firma_b64)
        if not hmac.compare_digest(hmac.new(clave, carga, hashlib.sha256).digest(), firma):
            raise ErrorTokenBaja
        usuario, categoria, emitido = carga.decode("ascii").split("|")
        solicitud = SolicitudBaja(UUID(usuario), categoria, datetime.fromtimestamp(int(emitido), UTC))
    except ErrorTokenBaja:
        raise
    except (ValueError, UnicodeDecodeError) as error:
        raise ErrorTokenBaja from error
    if solicitud.categoria not in CATEGORIAS or not (solicitud.emitido_en <= ahora + timedelta(minutes=5)):
        raise ErrorTokenBaja
    if ahora - solicitud.emitido_en > VIGENCIA:
        raise ErrorTokenBaja
    return solicitud


def evento_de_preferencia(categoria: str) -> str:
    """El `evento` con que la categoría se guarda en `preferencia_aviso` (la misma tabla y RLS de los avisos)."""
    return f"correo.{categoria}"


def enlace_de_baja(web_url_base: str, token: str) -> str:
    """La página de la web que muestra la confirmación (GET) y aplica la baja con su botón."""
    return f"{web_url_base.rstrip('/')}/correo/baja?token={token}"


def enlace_de_baja_un_clic(web_url_base: str, token: str) -> str:
    """Para `List-Unsubscribe`: admite el POST `List-Unsubscribe=One-Click` (RFC 8058) sin sesión ni CSRF: el token es el control.

    La web lo reenvía a `POST /api/v1/correo/baja`, que escribe `preferencia_aviso` con `app.usuario_actual` fijado al usuario
    del token solo en esa transacción (la RLS no se relaja).
    """
    return f"{web_url_base.rstrip('/')}/correo/baja/un-clic?token={token}"
