"""Ayudantes de las pruebas de autenticación, contexto, permisos y tasa de la API (Tarea 8 de B1).

Las Tareas 9 a 13 los reusan para llamar a sus rutas con una sesión, un token y un contexto reales. Todos los datos son
sintéticos (`@abasto.test`, "Ferretería Prueba Uno SpA"). `conexion_admin` (`postgres`) solo prepara datos; lo que cada prueba
comprueba pasa por la API, que se conecta con `abasto_api`.
"""

import base64
import json
import threading
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from uuid import UUID, uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import FastAPI, Request
from fastapi.routing import APIRoute
from pydantic import BaseModel

from abasto_api.autenticacion.token import AUDIENCIA_API
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto

ORIGEN_PRUEBA = "http://localhost:3000"
KID_INICIAL = "prueba-1"


def bearer(token: str) -> dict[str, str]:
    """La cabecera `Authorization` con ese token."""
    return {"Authorization": f"Bearer {token}"}


def ahora() -> datetime:
    """El instante actual en UTC, truncado al segundo (como los instantes de un token)."""
    return datetime.now(UTC).replace(microsecond=0)


class RelojFalso:
    """Un reloj monótono que solo avanza cuando la prueba lo pide."""

    def __init__(self, inicio: float = 0.0) -> None:
        self._ahora = inicio

    def __call__(self) -> float:
        return self._ahora

    def avanzar(self, segundos: float) -> None:
        self._ahora += segundos


def solicitud_con(cabeceras: Mapping[str, str]) -> Request:
    """Un `Request` de Starlette sin cuerpo y con esas cabeceras."""
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "query_string": b"",
            "headers": [(nombre.lower().encode("latin-1"), valor.encode("latin-1")) for nombre, valor in cabeceras.items()],
        }
    )


def contexto_c7_de_prueba(*, rol: str, empresa_id: UUID | None = None) -> ContextoC7:
    """Un `ContextoC7` con ese rol: `plataforma` es de plataforma y sin empresa; los demás, de la empresa dada (o una nueva)."""
    if rol == RolContexto.PLATAFORMA:
        return ContextoC7(None, uuid4(), RolContexto.PLATAFORMA, TODAS, None, True, ActorTipo.SUPER_ADMIN, "sol-prueba")
    return ContextoC7(
        empresa_id=empresa_id or uuid4(),
        usuario_id=uuid4(),
        rol=RolContexto(rol),
        sucursal_ids=() if rol == RolContexto.ENCARGADO_SUCURSAL else TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
        actor_tipo=ActorTipo.USUARIO,
        solicitud_id="sol-prueba",
    )


def _rutas_con_metodo(app: FastAPI) -> list[tuple[APIRoute, str]]:
    return [(ruta, metodo) for ruta in app.routes if isinstance(ruta, APIRoute) for metodo in sorted(ruta.methods or ())]


def rutas_de(app: FastAPI) -> list[tuple[str, str]]:
    """`(método, plantilla)` de cada `APIRoute` de la aplicación, sin `HEAD`."""
    return [(metodo, ruta.path) for ruta, metodo in _rutas_con_metodo(app) if metodo != "HEAD"]


def _dependencias_de(dependiente: Any) -> list[Callable[..., object]]:
    encontradas: list[Callable[..., object]] = []
    for hija in dependiente.dependencies:
        if hija.call is not None:
            encontradas.append(hija.call)
        encontradas.extend(_dependencias_de(hija))
    return encontradas


def usa_dependencia(app: FastAPI, metodo: str, ruta: str, *dependencias: Callable[..., object]) -> bool:
    """`True` si la ruta usa alguna de esas dependencias, en cualquier nivel del árbol `dependant`."""
    for objeto, verbo in _rutas_con_metodo(app):
        if (verbo, objeto.path) == (metodo, ruta):
            usadas = _dependencias_de(objeto.dependant)
            return any(dependencia in usadas for dependencia in dependencias)
    raise LookupError(f"no hay ruta {metodo} {ruta}")


def montar_ruta_con_cuerpo(app: FastAPI, ruta: str, modelo: type[BaseModel]) -> None:
    """Agrega a `app` un `POST` en `ruta` cuyo cuerpo es `modelo` (para probar el detector de entradas con contexto)."""

    async def punto(cuerpo: Any) -> None:
        return None

    punto.__annotations__["cuerpo"] = modelo
    app.add_api_route(ruta, punto, methods=["POST"])


# ------------------------------------------------------------------------------------------------ claves y servidor JWKS


def _b64url(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


class EmisorDeTokens:
    """Claves Ed25519 de prueba por `kid` y el emisor de tokens como los emite la web (06 RF-ARQ-005.CA1)."""

    def __init__(self) -> None:
        self._claves: dict[str, Ed25519PrivateKey] = {KID_INICIAL: Ed25519PrivateKey.generate()}
        self.kid_activo = KID_INICIAL
        self.publicadas: list[str] = [KID_INICIAL]
        self._numero = 1

    @staticmethod
    def _publica(clave: Ed25519PrivateKey) -> bytes:
        return clave.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)

    def emitir(
        self,
        *,
        sub: str,
        sid: str,
        emp: UUID | None,
        sa: bool = False,
        reauth_en: datetime | None = None,
        iat: datetime | None = None,
        vigencia: timedelta = timedelta(minutes=5),
        kid: str | None = None,
        iss: str = ORIGEN_PRUEBA,
        aud: str = AUDIENCIA_API,
        quitar: Sequence[str] = (),
        alg: str = "EdDSA",
        firmar_con_otra_clave: bool = False,
    ) -> str:
        """Un token firmado. `quitar` borra datos del cuerpo y, con `"kid"`, el `kid` del encabezado."""
        emitido = iat or ahora()
        cuerpo: dict[str, object] = {
            "iss": iss,
            "aud": aud,
            "sub": sub,
            "sid": sid,
            "emp": None if emp is None else str(emp),
            "sa": sa,
            "reauth_en": None if reauth_en is None else int(reauth_en.timestamp()),
            "iat": int(emitido.timestamp()),
            "exp": int((emitido + vigencia).timestamp()),
            "jti": uuid4().hex,
        }
        for dato in quitar:
            cuerpo.pop(dato, None)
        kid_usado = kid or self.kid_activo
        encabezado: dict[str, str] | None = None if "kid" in quitar else {"kid": kid_usado}
        propia = self._claves.get(kid_usado, self._claves[self.kid_activo])
        clave = Ed25519PrivateKey.generate() if firmar_con_otra_clave else propia
        if alg == "none":
            return jwt.encode(cuerpo, "", algorithm="none", headers=encabezado)
        if alg == "HS256":
            return jwt.encode(cuerpo, self._publica(propia), algorithm="HS256", headers=encabezado)
        return jwt.encode(cuerpo, clave, algorithm=alg, headers=encabezado)

    def jwks(self) -> dict[str, list[dict[str, str]]]:
        """El JWKS que publicaría la web: una clave OKP Ed25519 por `kid` publicado."""
        return {
            "keys": [
                {"kty": "OKP", "crv": "Ed25519", "alg": "EdDSA", "kid": kid, "x": _b64url(self._publica(self._claves[kid]))}
                for kid in self.publicadas
            ]
        }

    def rotar(self) -> str:
        """Crea la clave `prueba-<n>`, la deja activa y conserva publicada la anterior. Devuelve su `kid`."""
        self._numero += 1
        kid = f"prueba-{self._numero}"
        self._claves[kid] = Ed25519PrivateKey.generate()
        self.kid_activo = kid
        self.publicadas.append(kid)
        return kid

    def retirar(self, kid: str) -> None:
        """Deja de publicar esa clave (los tokens firmados con ella siguen existiendo)."""
        self.publicadas.remove(kid)


class ServidorJwks:
    """Un servidor HTTP local en `127.0.0.1:0` que sirve `GET /api/auth/jwks` con el JWKS del emisor (503 si `caido`)."""

    def __init__(self, emisor: EmisorDeTokens) -> None:
        servidor = self
        self.pedidos = 0
        self.caido = False

        class Manejador(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 -- nombre que fija http.server
                servidor.pedidos += 1
                if servidor.caido or self.path != "/api/auth/jwks":
                    self.send_response(503 if servidor.caido else 404)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                cuerpo = json.dumps(emisor.jwks()).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

            def log_message(self, formato: str, *argumentos: Any) -> None:
                return None

        self._http = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
        self._hilo = threading.Thread(target=self._http.serve_forever, daemon=True)
        self._hilo.start()
        self.url = f"http://127.0.0.1:{self._http.server_address[1]}/api/auth/jwks"

    def cerrar(self) -> None:
        self._http.shutdown()
        self._http.server_close()
        self._hilo.join(timeout=5)


__all__ = [
    "KID_INICIAL",
    "ORIGEN_PRUEBA",
    "EmisorDeTokens",
    "RelojFalso",
    "ServidorJwks",
    "ahora",
    "bearer",
    "contexto_c7_de_prueba",
    "montar_ruta_con_cuerpo",
    "rutas_de",
    "solicitud_con",
    "usa_dependencia",
]
