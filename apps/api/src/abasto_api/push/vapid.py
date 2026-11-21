"""Claves VAPID (RFC 8292) y cifrado del mensaje de Web Push (RFC 8291, `aes128gcm`), con `cryptography` y PyJWT.

Las claves vienen del entorno: `ABASTO_VAPID_PUBLICA` (punto P-256 sin comprimir, base64url), `ABASTO_VAPID_PRIVADA` (escalar
de 32 bytes, base64url) y `ABASTO_VAPID_CONTACTO` (`mailto:` o `https:` que el servicio de push puede usar para avisar de un
problema). En local se generan con `python -m abasto_api.push.vapid --generar`; en producción se generan una vez y van al gestor
de secretos (docs/operacion/app-instalable.md). Nunca al repositorio ni a la base.
"""

import argparse
import base64
import os
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit

import jwt
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

CONTACTO_DEFECTO = "mailto:push@abasto.invalid"  # relleno; fuera de local se exige ABASTO_VAPID_CONTACTO
TAMANO_REGISTRO = 4096
VIGENCIA_JWT_SEGUNDOS = 12 * 3600


def b64url(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def de_b64url(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def _publica_en_bytes(clave: ec.EllipticCurvePublicKey) -> bytes:
    return clave.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


@dataclass(frozen=True)
class ClavesVapid:
    publica: str
    privada: str
    contacto: str = CONTACTO_DEFECTO

    def clave_privada(self) -> ec.EllipticCurvePrivateKey:
        return ec.derive_private_key(int.from_bytes(de_b64url(self.privada), "big"), ec.SECP256R1())

    def validar(self) -> None:
        """La pública tiene que ser la de la privada: un par cruzado haría que ningún servicio acepte los envíos."""
        if b64url(_publica_en_bytes(self.clave_privada().public_key())) != self.publica:
            raise ValueError("ABASTO_VAPID_PUBLICA no corresponde a ABASTO_VAPID_PRIVADA")


def generar_claves(contacto: str = CONTACTO_DEFECTO) -> ClavesVapid:
    privada = ec.generate_private_key(ec.SECP256R1())
    escalar = privada.private_numbers().private_value.to_bytes(32, "big")
    return ClavesVapid(b64url(_publica_en_bytes(privada.public_key())), b64url(escalar), contacto)


def claves_del_entorno(entorno: Mapping[str, str] = os.environ) -> ClavesVapid | None:
    publica = entorno.get("ABASTO_VAPID_PUBLICA", "").strip()
    privada = entorno.get("ABASTO_VAPID_PRIVADA", "").strip()
    if not publica or not privada:
        return None
    claves = ClavesVapid(publica, privada, entorno.get("ABASTO_VAPID_CONTACTO", "").strip() or CONTACTO_DEFECTO)
    claves.validar()
    return claves


def cabecera_autorizacion(claves: ClavesVapid, endpoint: str, ahora: float | None = None) -> str:
    """`Authorization: vapid t=<JWT ES256>, k=<pública>` para el origen del `endpoint` (RFC 8292 §2 y §3)."""
    partes = urlsplit(endpoint)
    reclamos = {
        "aud": f"{partes.scheme}://{partes.netloc}",
        "exp": int((ahora or time.time()) + VIGENCIA_JWT_SEGUNDOS),
        "sub": claves.contacto,
    }
    token = jwt.encode(reclamos, claves.clave_privada(), algorithm="ES256")
    return f"vapid t={token}, k={claves.publica}"


def _hkdf(sal: bytes, info: bytes, largo: int, material: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=largo, salt=sal, info=info).derive(material)


def cifrar(p256dh: str, auth: str, carga: bytes, *, sal: bytes | None = None) -> bytes:
    """El cuerpo `aes128gcm` de RFC 8291 §4 para la suscripción (`p256dh`, `auth`): un solo registro."""
    if len(carga) > TAMANO_REGISTRO - 103:
        raise ValueError("el mensaje push es demasiado largo")
    publica_ua = de_b64url(p256dh)
    secreto = de_b64url(auth)
    clave_ua = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), publica_ua)
    efimera = ec.generate_private_key(ec.SECP256R1())
    publica_as = _publica_en_bytes(efimera.public_key())
    compartido = efimera.exchange(ec.ECDH(), clave_ua)
    ikm = _hkdf(secreto, b"WebPush: info\x00" + publica_ua + publica_as, 32, compartido)
    sal = sal or os.urandom(16)
    cek = _hkdf(sal, b"Content-Encoding: aes128gcm\x00", 16, ikm)
    nonce = _hkdf(sal, b"Content-Encoding: nonce\x00", 12, ikm)
    cifrado = AESGCM(cek).encrypt(nonce, carga + b"\x02", None)
    return sal + TAMANO_REGISTRO.to_bytes(4, "big") + bytes([len(publica_as)]) + publica_as + cifrado


def descifrar(privada_ua: ec.EllipticCurvePrivateKey, auth: str, cuerpo: bytes) -> bytes:
    """Lo que hace el navegador al recibir (solo para las pruebas del cifrado)."""
    sal, largo = cuerpo[:16], cuerpo[20]
    publica_as = cuerpo[21 : 21 + largo]
    cifrado = cuerpo[21 + largo :]
    publica_ua = _publica_en_bytes(privada_ua.public_key())
    compartido = privada_ua.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), publica_as))
    ikm = _hkdf(de_b64url(auth), b"WebPush: info\x00" + publica_ua + publica_as, 32, compartido)
    cek = _hkdf(sal, b"Content-Encoding: aes128gcm\x00", 16, ikm)
    nonce = _hkdf(sal, b"Content-Encoding: nonce\x00", 12, ikm)
    claro = AESGCM(cek).decrypt(nonce, cifrado, None)
    return claro.rstrip(b"\x00")[:-1]


def main(argv: list[str] | None = None) -> int:
    lector = argparse.ArgumentParser(description="Claves VAPID de las notificaciones push de Abasto")
    lector.add_argument("--generar", action="store_true", help="imprime un par nuevo como líneas de .env")
    lector.add_argument("--contacto", default=CONTACTO_DEFECTO)
    args = lector.parse_args(argv)
    if not args.generar:
        lector.print_help()
        return 1
    claves = generar_claves(args.contacto)
    sys.stdout.write(
        f"ABASTO_VAPID_PUBLICA={claves.publica}\nABASTO_VAPID_PRIVADA={claves.privada}\nABASTO_VAPID_CONTACTO={claves.contacto}\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
