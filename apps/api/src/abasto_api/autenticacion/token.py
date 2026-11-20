"""Verificación del token que la web emite para la API (06 RF-ARQ-005.CA3, CA4 y CA6; 07 RF-API-002.CA1).

El token viaja en `Authorization: Bearer <token>` y nunca en una cookie. Se firma con EdDSA (Ed25519); las claves públicas salen
del JWKS de la web (`/api/auth/jwks`) y se guardan en memoria a lo más `JWKS_EN_MEMORIA_MAX_SEGUNDOS`. Cualquier falla de la
verificación responde 401 `SESION_INVALIDA` con `detalle = {}` (D34): el mensaje no dice cuál falló, y el motivo queda en el
registro, sin el token. Este módulo no abre transacciones: la comprobación de la sesión en la base la hace `contexto.py`.
"""

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
import jwt
from fastapi import Request

from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.monitoreo import capturar_excepcion

AUDIENCIA_API = "abasto-api"
ALGORITMO = "EdDSA"
TOLERANCIA_RELOJ_SEGUNDOS = 30
"""Tolerancia de reloj para `exp` e `iat` (06 RF-ARQ-005.CA3)."""
JWKS_EN_MEMORIA_MAX_SEGUNDOS = 600
"""Lo más que se guarda el JWKS en memoria (06 RF-ARQ-005.CA3)."""
JWKS_REFRESCO_MIN_SEGUNDOS = 30
"""Un `kid` desconocido vuelve a pedir el JWKS a lo más una vez cada 30 s: un token inventado no hace golpear a la web."""
ESPERA_JWKS_SEGUNDOS = 5
"""Tiempo técnico: lo que se espera la respuesta del JWKS."""
DATOS_OBLIGATORIOS = ("iss", "aud", "sub", "sid", "emp", "sa", "iat", "exp", "jti")

_REGISTRO = logging.getLogger("abasto_api.autenticacion.token")
_ESQUEMA = "bearer"


@dataclass(frozen=True)
class ClaimsToken:
    """Los datos del token ya verificado. Los instantes llevan zona UTC."""

    sub: str
    sid: str
    emp: UUID | None
    sa: bool
    reauth_en: datetime | None
    iat: datetime
    exp: datetime
    jti: str
    mfa: bool = False
    """B10 (06 RF-SEG-011.CA9): la sesión verificó el segundo factor. Sin el dato, falso."""
    mfa_en: datetime | None = None
    """Instante del último código verificado en la sesión: la reautenticación con código de las acciones delicadas."""


def _sesion_invalida(motivo: str) -> ErrorAbasto:
    """El 401 `SESION_INVALIDA` sin detalle; el motivo (nunca el token) va al registro con nivel aviso."""
    _REGISTRO.warning("Token rechazado: %s", motivo)
    return ErrorAbasto(CodigoError.SESION_INVALIDA)


def _como_instante(valor: object, dato: str) -> datetime:
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        raise ValueError(f"{dato} no es un instante")
    return datetime.fromtimestamp(valor, UTC)


def _texto(cuerpo: dict[str, Any], dato: str) -> str:
    valor = cuerpo.get(dato)
    if not isinstance(valor, str) or not valor:
        raise ValueError(f"{dato} no es un texto")
    return valor


def _claims_de(cuerpo: dict[str, Any]) -> ClaimsToken:
    """Los `ClaimsToken` del cuerpo ya firmado; `ValueError` si un dato no tiene la forma esperada."""
    emp = cuerpo["emp"]
    sa = cuerpo["sa"]
    if not isinstance(sa, bool):
        raise ValueError("sa no es booleano")
    if emp is not None and not isinstance(emp, str):
        raise ValueError("emp no es un texto")
    reauth = cuerpo.get("reauth_en")
    mfa = cuerpo.get("mfa", False)
    if not isinstance(mfa, bool):
        raise ValueError("mfa no es booleano")
    mfa_en = cuerpo.get("mfa_en")
    return ClaimsToken(
        sub=_texto(cuerpo, "sub"),
        sid=_texto(cuerpo, "sid"),
        emp=None if emp is None else UUID(emp),
        sa=sa,
        reauth_en=None if reauth is None else _como_instante(reauth, "reauth_en"),
        iat=_como_instante(cuerpo["iat"], "iat"),
        exp=_como_instante(cuerpo["exp"], "exp"),
        jti=_texto(cuerpo, "jti"),
        mfa=mfa,
        mfa_en=None if mfa_en is None else _como_instante(mfa_en, "mfa_en"),
    )


class VerificadorToken:
    """Comprueba firma, `kid`, algoritmo, `iss`, `aud`, `exp` y datos obligatorios con las claves del JWKS de la web."""

    def __init__(
        self,
        jwks_url: str,
        emisor: str,
        cliente: httpx.AsyncClient,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        self._jwks_url = jwks_url
        self._emisor = emisor
        self._cliente = cliente
        self._reloj = reloj
        self._claves: dict[str, jwt.PyJWK] = {}
        self._cargadas_en: float | None = None
        self._ultimo_pedido: float | None = None
        self._cerrojo = asyncio.Lock()  # un solo pedido del JWKS a la vez: las demás peticiones esperan su resultado

    def _claves_vigentes(self, ahora: float) -> bool:
        return self._cargadas_en is not None and ahora - self._cargadas_en < JWKS_EN_MEMORIA_MAX_SEGUNDOS

    def _puede_pedir(self, ahora: float) -> bool:
        return self._ultimo_pedido is None or ahora - self._ultimo_pedido >= JWKS_REFRESCO_MIN_SEGUNDOS

    async def _pedir_jwks(self, ahora: float) -> None:
        """Vuelve a pedir el JWKS. Si falla, las claves en memoria se conservan hasta que vencen y el error va al monitoreo."""
        self._ultimo_pedido = ahora
        try:
            respuesta = await self._cliente.get(self._jwks_url)
            respuesta.raise_for_status()
            claves: dict[str, jwt.PyJWK] = {}
            for jwk in respuesta.json()["keys"]:
                if jwk.get("kty") == "OKP" and jwk.get("crv") == "Ed25519" and isinstance(jwk.get("kid"), str):
                    claves[jwk["kid"]] = jwt.PyJWK(jwk, algorithm=ALGORITMO)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError, jwt.PyJWTError) as error:
            _REGISTRO.warning("No se pudo leer el JWKS de la web: %s", type(error).__name__)
            capturar_excepcion(error)
            return
        self._claves = claves
        self._cargadas_en = ahora

    def _hay_que_refrescar(self, kid: str, ahora: float) -> bool:
        return not self._claves_vigentes(ahora) or kid not in self._claves

    async def _clave_de(self, kid: str) -> jwt.PyJWK:
        ahora = self._reloj()
        if self._hay_que_refrescar(kid, ahora):
            async with self._cerrojo:
                ahora = self._reloj()  # se vuelve a comprobar dentro: quien esperaba ya encuentra las claves recién cargadas
                if self._hay_que_refrescar(kid, ahora) and self._puede_pedir(ahora):
                    await self._pedir_jwks(ahora)
            ahora = self._reloj()
        if not self._claves_vigentes(ahora):
            raise _sesion_invalida("no hay claves vigentes del JWKS")
        if kid not in self._claves:
            raise _sesion_invalida("el kid no está en el JWKS")
        return self._claves[kid]

    async def verificar(self, token: str) -> ClaimsToken:
        """Los `ClaimsToken` del token, o `ErrorAbasto(SESION_INVALIDA)` con `detalle = {}` si algo falla."""
        try:
            encabezado = jwt.get_unverified_header(token)
        except jwt.PyJWTError:
            raise _sesion_invalida("el token no se puede leer") from None
        if encabezado.get("alg") != ALGORITMO:
            raise _sesion_invalida("algoritmo no admitido")
        kid = encabezado.get("kid")
        if not isinstance(kid, str) or not kid:
            raise _sesion_invalida("el token no trae kid")
        clave = await self._clave_de(kid)
        try:
            cuerpo = jwt.decode(
                token,
                clave.key,
                algorithms=[ALGORITMO],
                audience=AUDIENCIA_API,
                issuer=self._emisor,
                leeway=TOLERANCIA_RELOJ_SEGUNDOS,
                options={"require": [dato for dato in DATOS_OBLIGATORIOS if dato != "emp"]},
            )
            if "emp" not in cuerpo:  # `emp` puede ser nulo y PyJWT cuenta un nulo como ausente: la presencia se mira aquí
                raise ValueError("falta emp")
            return _claims_de(cuerpo)
        except (jwt.PyJWTError, ValueError, KeyError) as error:
            raise _sesion_invalida(f"la verificación falló ({type(error).__name__})") from None


def token_de_la_solicitud(solicitud: Request) -> str:
    """El valor de `Authorization: Bearer <token>`. Sin cabecera, con otro esquema o vacío: 401 `NO_AUTENTICADO`.

    Nunca lee cookies: la cookie de Better Auth no autentica ante la API (06 RF-ARQ-005.CA2).
    """
    esquema, _, valor = solicitud.headers.get("authorization", "").partition(" ")
    token = valor.strip()
    if esquema.lower() != _ESQUEMA or not token:
        raise ErrorAbasto(CodigoError.NO_AUTENTICADO)
    return token
