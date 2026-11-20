"""Las credenciales de los conectores, cifradas por empresa (02 RF-DAT-202.CA2, RF-DAT-203.CA2; 06 RF-SEG-014).

AES-256-GCM con nonce aleatorio. Los datos asociados son `empresa_id:conector_id`: el texto cifrado de una empresa no se abre
pegado en la fila de otra. Formato: `0x01 || nonce (12 bytes) || cifrado con su etiqueta`.

La clave es `CONECTORES_CLAVE_CIFRADO` (32 bytes en base64). En `local` y `ci`, si falta, se deriva de `CURSOR_CLAVE_HMAC`
con HKDF, así el ambiente de desarrollo no necesita otro secreto; en `pruebas` y `produccion` es obligatoria. Las credenciales
nunca se escriben en registros ni vuelven a la web: solo su pista (los últimos 4 caracteres).
TODO(definitiva): rotación de la clave con un `0x02` y recifrado en el trabajador (docs/runbooks/rotar-secreto.md).
"""

import base64
import binascii
import json
import os
import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from abasto_api.config import Configuracion, ErrorConfiguracion

VARIABLE_CLAVE: Final = "CONECTORES_CLAVE_CIFRADO"
AMBIENTES_CON_CLAVE_DERIVADA: Final = ("local", "ci")
_VERSION: Final = b"\x01"
_INFO_HKDF: Final = b"abasto/conectores/credenciales/v1"


class CredencialesIlegibles(Exception):  # noqa: N818 -- el nombre dice lo que pasó
    """El texto cifrado no corresponde a esta empresa, a este conector o a esta clave."""


@dataclass(frozen=True, repr=False)
class ClaveCifrado:
    _clave: bytes

    def __repr__(self) -> str:
        return "ClaveCifrado(***)"

    @classmethod
    def desde_config(cls, config: Configuracion, entorno: Mapping[str, str] = os.environ) -> ClaveCifrado:
        valor = entorno.get(VARIABLE_CLAVE, "").strip()
        if valor:
            try:
                clave = base64.b64decode(valor, validate=True)
            except binascii.Error, ValueError:
                raise ErrorConfiguracion(VARIABLE_CLAVE, f"{VARIABLE_CLAVE} debe ser base64.") from None
            if len(clave) != 32:
                raise ErrorConfiguracion(VARIABLE_CLAVE, f"{VARIABLE_CLAVE} debe tener 32 bytes.")
            return cls(clave)
        if config.ambiente not in AMBIENTES_CON_CLAVE_DERIVADA:
            raise ErrorConfiguracion(VARIABLE_CLAVE, f"Falta la variable de entorno {VARIABLE_CLAVE} en {config.ambiente}.")
        derivada = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=_INFO_HKDF).derive(
            config.cursor_clave_hmac.get_secret_value().encode()
        )
        return cls(derivada)

    @staticmethod
    def _asociados(empresa_id: UUID, conector_id: UUID) -> bytes:
        return f"{empresa_id}:{conector_id}".encode()

    def cifrar(self, empresa_id: UUID, conector_id: UUID, datos: Mapping[str, Any]) -> bytes:
        nonce = secrets.token_bytes(12)
        texto = json.dumps(dict(datos), ensure_ascii=False, sort_keys=True).encode()
        return _VERSION + nonce + AESGCM(self._clave).encrypt(nonce, texto, self._asociados(empresa_id, conector_id))

    def descifrar(self, empresa_id: UUID, conector_id: UUID, cifrado: bytes) -> dict[str, Any]:
        if len(cifrado) < 29 or cifrado[:1] != _VERSION:
            raise CredencialesIlegibles
        try:
            texto = AESGCM(self._clave).decrypt(cifrado[1:13], cifrado[13:], self._asociados(empresa_id, conector_id))
        except InvalidTag:
            raise CredencialesIlegibles from None
        datos: dict[str, Any] = json.loads(texto)
        return datos


def pista(valor: str) -> str:
    """`…a3f9`: lo justo para reconocer la credencial sin poder usarla."""
    valor = valor.strip()
    return "…" + valor[-4:] if len(valor) >= 8 else "…"
