"""La firma del receptor genérico (webhook): HMAC-SHA256 con el secreto del conector, contra repeticiones viejas.

El sistema que envía firma `"{t}." + cuerpo` con el secreto y manda `X-Abasto-Firma: t=<unix>,v1=<hex>`. Abasto rechaza una
firma inválida, mal formada o con más de `TOLERANCIA_SEGUNDOS` de diferencia con su reloj (06 RF-SEG; el mismo trato que los
webhooks de los proveedores de correo y mensajería: 401 y nada cambia). Ejemplo para el integrador en
`docs/operacion/guia-integraciones.md`.
"""

import base64
import binascii
import hashlib
import hmac
import re
import secrets
import time
from typing import Final
from uuid import UUID

CABECERA_FIRMA: Final = "X-Abasto-Firma"
TOLERANCIA_SEGUNDOS: Final = 300
_FORMA: Final = re.compile(r"^t=(\d{1,12}),v1=([0-9a-f]{64})$")


def nuevo_secreto() -> str:
    return "whsec_" + secrets.token_urlsafe(32)


def firmar(secreto: str, cuerpo: bytes, momento: int | None = None) -> str:
    """El valor de `X-Abasto-Firma` para `cuerpo` (lo usan las pruebas y la guía del integrador)."""
    t = int(time.time()) if momento is None else momento
    firma = hmac.new(secreto.encode(), f"{t}.".encode() + cuerpo, hashlib.sha256).hexdigest()
    return f"t={t},v1={firma}"


def firma_valida(secreto: str, cuerpo: bytes, cabecera: str | None, ahora: float | None = None) -> bool:
    if not cabecera:
        return False
    forma = _FORMA.match(cabecera.strip())
    if forma is None:
        return False
    t = int(forma.group(1))
    if abs((time.time() if ahora is None else ahora) - t) > TOLERANCIA_SEGUNDOS:
        return False
    esperada = hmac.new(secreto.encode(), f"{t}.".encode() + cuerpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperada, forma.group(2))


def receptor(empresa_id: UUID, conector_id: UUID) -> str:
    """El identificador del receptor en su dirección: la empresa y el conector en base64url (43 caracteres).

    No es un secreto ni da acceso: lo que autoriza cada envío es la firma. Así la dirección no lleva `empresa_id` a la vista
    (06 RF-SEG-003.CA2: la empresa nunca sale de un parámetro del cliente; aquí sale de un identificador que solo vale con la
    firma del conector de esa misma empresa).
    """
    return base64.urlsafe_b64encode(empresa_id.bytes + conector_id.bytes).decode().rstrip("=")


def abrir_receptor(texto: str) -> tuple[UUID, UUID] | None:
    try:
        crudo = base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))
    except binascii.Error, ValueError:
        return None
    if len(crudo) != 32:
        return None
    return UUID(bytes=crudo[:16]), UUID(bytes=crudo[16:])
