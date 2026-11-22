"""El enlace firmado que recibe el proveedor con la OC: confirma la fecha y después marca «despachado» (decisión del 18-11-2026).

El proveedor no tiene cuenta. El enlace lleva la empresa, la OC, el vencimiento y un nonce, firmados con HMAC-SHA256; la API
comprueba la firma antes de tocar la base y recién entonces abre la transacción con la empresa que dice el enlace (rol
`sistema`, la RLS sigue aislando). En la OC se guarda solo el SHA-256 del nonce vigente: reenviar la OC deja sin efecto el enlace
anterior, y anular la OC o cerrarla lo apaga. Cada acción (confirmar, despachar) se puede hacer una sola vez: la segunda vez la
columna ya tiene valor y la respuesta es 409.

La página pública muestra lo mismo que la OC que el proveedor ya recibió (número, empresa, sucursal de destino, productos y
cantidades), nada más: ni montos de otras OC, ni correos, ni ids internos.

La clave es `ABASTO_ENLACES_CLAVE` (obligatoria y distinta de `CURSOR_CLAVE_HMAC` en pruebas y producción, `config.py`); en
local y CI, si falta, se usa la del cursor. En los dos casos se deriva con una etiqueta propia. Las rutas públicas ya limitan la
tasa por IP (`rutas/proveedor_publico._limitar`). TODO(definitiva): vigencia en `configuracion_plataforma`.
"""

import base64
import hashlib
import hmac
import secrets
import struct
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Final
from uuid import UUID

from pydantic import SecretStr

VIGENCIA: Final = timedelta(days=30)
_ETIQUETA: Final = b"abasto:enlace-proveedor:v1"
_FORMATO: Final = ">16s16sq16s"
_LARGO_FIRMA: Final = 32


class EnlaceInvalido(Exception):  # noqa: N818 -- se lee como estado del enlace
    """La firma no calza, el formato no es el del enlace o ya venció. No dice cuál de las tres: la página muestra lo mismo."""


def clave_de(clave_base: SecretStr) -> bytes:
    """La clave del enlace (`Configuracion.clave_enlaces_proveedor`), derivada con una etiqueta propia."""
    return hmac.new(clave_base.get_secret_value().encode("utf-8"), _ETIQUETA, hashlib.sha256).digest()


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).decode("ascii").rstrip("=")


def _desde_b64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def hash_de_nonce(nonce: bytes) -> str:
    return hashlib.sha256(nonce).hexdigest()


@dataclass(frozen=True)
class Enlace:
    empresa_id: UUID
    orden_id: UUID
    vence_en: datetime
    nonce: bytes

    @property
    def nonce_hash(self) -> str:
        return hash_de_nonce(self.nonce)


def emitir(clave: bytes, empresa_id: UUID, orden_id: UUID, ahora: datetime | None = None) -> tuple[str, Enlace]:
    """Un enlace nuevo: el token (para la URL) y lo que lleva adentro (para guardar el hash del nonce)."""
    vence = (ahora or datetime.now(UTC)) + VIGENCIA
    enlace = Enlace(empresa_id, orden_id, vence.replace(microsecond=0), secrets.token_bytes(16))
    cuerpo = struct.pack(_FORMATO, empresa_id.bytes, orden_id.bytes, int(enlace.vence_en.timestamp()), enlace.nonce)
    firma = hmac.new(clave, cuerpo, hashlib.sha256).digest()
    return f"{_b64(cuerpo)}.{_b64(firma)}", enlace


def verificar(clave: bytes, token: str, ahora: datetime | None = None) -> Enlace:
    """Lo que dice un enlace con firma válida y vigente; `EnlaceInvalido` si no."""
    try:
        parte_cuerpo, parte_firma = token.split(".")
        cuerpo, firma = _desde_b64(parte_cuerpo), _desde_b64(parte_firma)
    except ValueError:
        raise EnlaceInvalido from None
    if len(cuerpo) != struct.calcsize(_FORMATO) or len(firma) != _LARGO_FIRMA:
        raise EnlaceInvalido
    if not hmac.compare_digest(firma, hmac.new(clave, cuerpo, hashlib.sha256).digest()):
        raise EnlaceInvalido
    empresa, orden, vence, nonce = struct.unpack(_FORMATO, cuerpo)
    vence_en = datetime.fromtimestamp(vence, UTC)
    if vence_en <= (ahora or datetime.now(UTC)):
        raise EnlaceInvalido
    return Enlace(UUID(bytes=empresa), UUID(bytes=orden), vence_en, nonce)


def url_de(web_url_base: str, token: str) -> str:
    return f"{web_url_base.rstrip('/')}/proveedor/{token}"


def estado_proveedor(confirmada_en: datetime | None, despachada_en: datetime | None) -> str | None:
    """`en_camino` si el proveedor marcó despachado, `confirmada` si confirmó la fecha, nula si no ha respondido."""
    if despachada_en is not None:
        return "en_camino"
    if confirmada_en is not None:
        return "confirmada"
    return None


def fecha_texto(valor: date | None) -> str:
    return "" if valor is None else valor.strftime("%d-%m-%Y")
