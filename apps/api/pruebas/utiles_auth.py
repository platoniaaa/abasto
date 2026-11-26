"""Ayudantes de las pruebas de autenticación, contexto, permisos y tasa de la API (Tarea 8 de B1).

Las Tareas 9 a 13 los reusan para llamar a sus rutas con una sesión, un token y un contexto reales. Todos los datos son
sintéticos (`@abasto.test`, "Ferretería Prueba Uno SpA"). `conexion_admin` (`postgres`) solo prepara datos; lo que cada prueba
comprueba pasa por la API, que se conecta con `abasto_api`.
"""

import base64
import json
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cached_property
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import count
from types import SimpleNamespace
from typing import Any, Literal
from uuid import UUID, uuid4

import jwt
import psycopg
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.routing import APIRoute, RouteContext, iter_route_contexts
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from starlette.testclient import TestClient
from utiles_api import cliente_de
from utiles_bd import UrlsBase
from utiles_puerta import (
    INSTANTE_TERMINOS,
    TERMINOS_VIGENTES,
    auditoria_de,
    desactivar_membresia,
    fijar_contexto,
    insertar_sesion_ba,
    insertar_usuario_ba,
    marcar_super_admin,
)

from abasto_api.aplicacion import PREFIJO_API, crear_aplicacion
from abasto_api.auditoria.acciones import Accion as AccionAuditoria
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.autenticacion.alcance import sucursal_permitida
from abasto_api.autenticacion.contexto import (
    EstadoEmpresa,
    abrir_transaccion,
    contexto_de_sesion,
)
from abasto_api.autenticacion.reautenticacion import detalle_reautenticacion
from abasto_api.autenticacion.tasa import exigir_tasa
from abasto_api.autenticacion.token import AUDIENCIA_API
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto
from abasto_api.config import Configuracion
from abasto_api.controles import dependencias_de_empresa, dependencias_de_usuario
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada, rechazar_parametros_de_contexto
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.modelos.equipo import Sucursal
from abasto_api.permisos import Accion
from abasto_api.rutas.plataforma import enrutador_de_plataforma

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


def rutas_efectivas(app: FastAPI) -> list[RouteContext]:
    """Las rutas de operación de la aplicación con su ruta completa y su `dependant`, también las de los enrutadores incluidos.

    FastAPI 0.146 no copia las rutas de un enrutador incluido a `app.routes`: las resuelve al vuelo (`_IncludedRouter`), y
    `iter_route_contexts` las entrega con el prefijo y las dependencias del enrutador ya aplicados.
    """
    return [ruta for ruta in iter_route_contexts(app.routes) if isinstance(ruta.original_route, APIRoute)]


def _rutas_con_metodo(app: FastAPI) -> list[tuple[RouteContext, str]]:
    return [(ruta, metodo) for ruta in rutas_efectivas(app) for metodo in sorted(ruta.methods or ())]


def rutas_de(app: FastAPI) -> list[tuple[str, str]]:
    """`(método, plantilla)` de cada `APIRoute` de la aplicación, sin `HEAD`."""
    return [(metodo, ruta.path or "") for ruta, metodo in _rutas_con_metodo(app) if metodo != "HEAD"]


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


def admite_terminos_pendientes(app: FastAPI, metodo: str, ruta: str) -> bool:
    """`True` si la ruta es de empresa y su contexto no exige los términos (`contexto_de_empresa_admitiendo`)."""
    for objeto, verbo in _rutas_con_metodo(app):
        if (verbo, objeto.path) == (metodo, ruta):
            return any(getattr(d, "admite_terminos_pendientes", False) for d in _dependencias_de(objeto.dependant))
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
        mfa: bool | None = None,
        mfa_en: datetime | None = None,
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
            **({} if mfa is None else {"mfa": mfa, "mfa_en": None if mfa_en is None else int(mfa_en.timestamp())}),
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
        self.demora = 0.0  # segundos que tarda en responder: mantiene el pedido "en vuelo"

        class Manejador(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 -- nombre que fija http.server
                servidor.pedidos += 1
                time.sleep(servidor.demora)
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


# ------------------------------------------------------------------------------------------------ datos de la base


@dataclass(frozen=True)
class UsuarioBA:
    """Una cuenta de Better Auth y su fila espejo en `abasto.usuario`."""

    auth_user_id: str
    usuario_id: UUID
    correo: str


@dataclass(frozen=True)
class SesionBA:
    """Una fila de `better_auth.session`."""

    sid: str
    usuario: UsuarioBA
    empresa_id: UUID | None
    expira_en: datetime
    reautenticado_en: datetime | None


@dataclass(frozen=True)
class ActorPrueba:
    """Quien llama en una prueba: su cuenta, su sesión y su membresía (si tiene)."""

    usuario: UsuarioBA
    sesion: SesionBA
    membresia_id: UUID | None
    es_super_admin: bool = False


def crear_usuario_ba(
    conexion_auth: psycopg.Connection[Any],
    correo: str,
    *,
    nombre: str = "Persona Prueba",
    es_super_admin: bool = False,
    terminos_version: str | None = TERMINOS_VIGENTES,
    conexion_admin: psycopg.Connection[Any],
    conexion_migraciones: psycopg.Connection[Any] | None = None,
) -> UsuarioBA:
    """Inserta la cuenta en `better_auth."user"` con `abasto_auth`; el espejo crea `abasto.usuario`, cuyo `id` se lee con la
    conexión de administración.

    La marca de super-admin solo la fija `abasto_migraciones` (`conexion_migraciones`), como el comando de administración.
    Sin `terminos_version` la persona tiene los términos pendientes.
    """
    auth_user_id = insertar_usuario_ba(
        conexion_auth,
        correo,
        nombre=nombre,
        terminos_version=terminos_version,
        terminos_aceptados_en=INSTANTE_TERMINOS if terminos_version is not None else None,
    )
    if es_super_admin:
        assert conexion_migraciones is not None, "un super-admin se marca con la conexión de abasto_migraciones"
        marcar_super_admin(conexion_migraciones, auth_user_id)
    fila = conexion_admin.execute("SELECT id FROM abasto.usuario WHERE auth_user_id = %s", (auth_user_id,)).fetchone()
    assert fila is not None
    return UsuarioBA(auth_user_id=auth_user_id, usuario_id=UUID(str(fila[0])), correo=correo)


def crear_sesion_ba(
    conexion_auth: psycopg.Connection[Any],
    usuario: UsuarioBA,
    empresa_id: UUID | None,
    *,
    vigencia: timedelta = timedelta(days=7),
    reautenticado_en: datetime | None = None,
) -> SesionBA:
    """Inserta la sesión en `better_auth.session` con `activeOrganizationId = str(empresa_id)` o nulo, como Better Auth."""
    expira_en = datetime.now(UTC) + vigencia
    sid = insertar_sesion_ba(
        conexion_auth, usuario.auth_user_id, organizacion=empresa_id, expira_en=expira_en, reautenticado_en=reautenticado_en
    )
    return SesionBA(sid=sid, usuario=usuario, empresa_id=empresa_id, expira_en=expira_en, reautenticado_en=reautenticado_en)


def llevar_empresa_a_estado(conexion_admin: psycopg.Connection[Any], empresa_id: UUID, estado: EstadoEmpresa) -> None:
    """Lleva una empresa `activa` a `suspendida`, `por_eliminar` o `eliminada` con las transiciones de 00 §6.7.

    Llena lo que exige el CHECK de 07 RF-BD-010.CA8: `motivo_suspension = 'otro'` y su texto, `estado_antes_de_eliminar =
    'activa'` y `eliminacion_programada_en = now() + 30 días`.
    """
    if estado == "activa":
        return
    if estado == "suspendida":
        with conexion_admin.transaction():
            fijar_contexto(conexion_admin, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
            conexion_admin.execute(
                "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'otro', "
                "motivo_suspension_texto = 'Suspensión de prueba', suspendida_en = now() WHERE id = %s",
                (empresa_id,),
            )
        return
    with conexion_admin.transaction():
        fijar_contexto(conexion_admin, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
        conexion_admin.execute(
            "UPDATE abasto.empresa SET estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', "
            "eliminacion_programada_en = now() + interval '30 days' WHERE id = %s",
            (empresa_id,),
        )
    if estado == "eliminada":
        with conexion_admin.transaction():
            fijar_contexto(conexion_admin, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
            conexion_admin.execute(
                "UPDATE abasto.empresa SET estado = 'eliminada', eliminacion_programada_en = NULL, eliminada_en = now() "
                "WHERE id = %s",
                (empresa_id,),
            )


def crear_empresa_prueba(conexion_admin: psycopg.Connection[Any], nombre: str, *, estado: EstadoEmpresa = "activa") -> UUID:
    """Inserta la empresa `activa` y la lleva a `estado` (`llevar_empresa_a_estado`). No crea ninguna membresía."""
    empresa_id = uuid4()
    with conexion_admin.transaction():
        fijar_contexto(conexion_admin, empresa_id=empresa_id)
        conexion_admin.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, %s)", (empresa_id, nombre))
    llevar_empresa_a_estado(conexion_admin, empresa_id, estado)
    return empresa_id


def crear_sucursal_prueba(conexion_admin: psycopg.Connection[Any], empresa_id: UUID, codigo: str, *, activa: bool = True) -> UUID:
    """Una sucursal de la empresa con ese código; devuelve su id."""
    with conexion_admin.transaction():
        fijar_contexto(conexion_admin, empresa_id=empresa_id)
        fila = conexion_admin.execute(
            "INSERT INTO abasto.sucursal (empresa_id, codigo, nombre, activa) VALUES (%s, %s, %s, %s) RETURNING id",
            (empresa_id, codigo, f"Sucursal {codigo}", activa),
        ).fetchone()
    assert fila is not None
    return UUID(str(fila[0]))


_RELLENOS = count(1)


def _asegurar_administrador(conexion_admin: psycopg.Connection[Any], empresa_id: UUID) -> None:
    """Si la empresa no tiene un Administrador activo le agrega uno de relleno: el disparador diferido
    `app.exigir_administrador` lo exige al cambiar o desactivar otra membresía."""
    hay = conexion_admin.execute(
        "SELECT 1 FROM abasto.membresia WHERE empresa_id = %s AND rol = 'administrador' AND estado = 'activa'", (empresa_id,)
    ).fetchone()
    if hay is not None:
        return
    numero = next(_RELLENOS)
    usuario = conexion_admin.execute(
        "INSERT INTO abasto.usuario (auth_user_id, correo, nombre) VALUES (%s, %s, 'Relleno Prueba') RETURNING id",
        (f"relleno-{numero}-{uuid4().hex}", f"relleno{numero}@abasto.test"),
    ).fetchone()
    assert usuario is not None
    with conexion_admin.transaction():
        fijar_contexto(conexion_admin, empresa_id=empresa_id)
        conexion_admin.execute(
            "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol) VALUES (%s, %s, 'administrador')",
            (empresa_id, usuario[0]),
        )


def crear_membresia_prueba(
    conexion_admin: psycopg.Connection[Any],
    empresa_id: UUID,
    usuario: UsuarioBA,
    rol: str,
    *,
    estado: Literal["activa", "desactivada"] = "activa",
    sucursal_ids: Sequence[UUID] = (),
) -> UUID:
    """La membresía de `usuario` con ese rol (con sus sucursales, si es Encargado); devuelve su id.

    Si la empresa no tiene Administrador y el rol es otro, agrega antes uno de relleno (disparador diferido
    `app.exigir_administrador`). Una membresía `desactivada` se inserta activa y se desactiva.
    """
    if rol != "administrador":
        _asegurar_administrador(conexion_admin, empresa_id)
    with conexion_admin.transaction():
        fijar_contexto(conexion_admin, empresa_id=empresa_id)
        fila = conexion_admin.execute(
            "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol) VALUES (%s, %s, %s) RETURNING id",
            (empresa_id, usuario.usuario_id, rol),
        ).fetchone()
        assert fila is not None
        membresia_id = UUID(str(fila[0]))
        for sucursal_id in sucursal_ids:
            conexion_admin.execute(
                "INSERT INTO abasto.membresia_sucursal (empresa_id, membresia_id, sucursal_id) VALUES (%s, %s, %s)",
                (empresa_id, membresia_id, sucursal_id),
            )
    if estado == "desactivada":
        desactivar_membresia(conexion_admin, membresia_id)
    return membresia_id


# ------------------------------------------------------------------------------------------------ rutas de prueba


class Nombre(ModeloEntrada):
    """Cuerpo de las rutas de prueba que reciben un nombre (2 a 80 caracteres)."""

    nombre: str = Field(min_length=2, max_length=80)


async def _existe(destino: str) -> None:
    if destino != "existe":
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)


async def _c7_como_json(solicitud: Request) -> dict[str, Any]:
    """C7 de la solicitud y lo que la base ve como empresa actual dentro de la transacción de la ruta."""
    resuelto = solicitud.state.contexto_solicitud
    c7 = resuelto.contexto
    async with abrir_transaccion(solicitud, resuelto) as sesion:
        en_bd = (await sesion.execute(text("SELECT app.empresa_actual()"))).scalar_one()
    return {
        "empresa_id": None if c7.empresa_id is None else str(c7.empresa_id),
        "usuario_id": None if c7.usuario_id is None else str(c7.usuario_id),
        "rol": c7.rol.value,
        "sucursal_ids": c7.sucursal_ids if c7.sucursal_ids == TODAS else [str(s) for s in c7.sucursal_ids],
        "acceso_soporte_id": None if c7.acceso_soporte_id is None else str(c7.acceso_soporte_id),
        "es_plataforma": c7.es_plataforma,
        "actor_tipo": c7.actor_tipo.value,
        "empresa_en_bd": None if en_bd is None else str(en_bd),
    }


def enrutador_de_pruebas() -> APIRouter:
    """Las rutas de prueba bajo `/api/v1/pruebas_auth`: solo existen en las pruebas.

    `GET /empresa` usa `sucursales.ver` y no `empresa.ver` (que el Encargado no tiene): la prueba de contexto por rol también
    debe poder llamarla con un Encargado.
    """
    r = APIRouter(prefix=f"{PREFIJO_API}/pruebas_auth", dependencies=[Depends(rechazar_parametros_de_contexto)])

    @r.get("/usuario", dependencies=dependencias_de_usuario())
    async def usuario_leer() -> dict[str, bool]:
        return {"ok": True}

    @r.post("/usuario", dependencies=dependencias_de_usuario())
    async def usuario_escribir() -> dict[str, bool]:
        return {"ok": True}

    @r.post("/terminos", dependencies=dependencias_de_usuario(terminos_pendientes=True))
    async def terminos() -> dict[str, bool]:
        return {"ok": True}

    @r.get("/sesion", dependencies=[Depends(contexto_de_sesion)])
    async def sesion(solicitud: Request) -> dict[str, Any]:
        resuelto = solicitud.state.contexto_solicitud
        return {"empresa_estado": resuelto.empresa_estado, "terminos_pendientes": resuelto.terminos_pendientes}

    @r.get("/empresa", dependencies=dependencias_de_empresa(Accion.SUCURSALES_VER))
    async def empresa(solicitud: Request) -> dict[str, Any]:
        return await _c7_como_json(solicitud)

    @r.get(
        "/empresa_por_eliminar",
        dependencies=dependencias_de_empresa(Accion.SUCURSALES_VER, admitir={"por_eliminar": frozenset({"administrador"})}),
    )
    async def empresa_por_eliminar(solicitud: Request) -> dict[str, Any]:
        return await _c7_como_json(solicitud)

    @r.post("/empresa/editar", dependencies=dependencias_de_empresa(Accion.EMPRESA_EDITAR))
    async def editar(cuerpo: Nombre) -> dict[str, bool]:
        return {"ok": True}

    @r.post("/orden/{destino}", dependencies=dependencias_de_empresa(Accion.EMPRESA_EDITAR, existencia=_existe))
    async def orden(destino: str, cuerpo: Nombre) -> dict[str, bool]:
        return {"ok": True}

    @r.get("/sucursales/{sucursal_id}", dependencies=dependencias_de_empresa(Accion.SUCURSALES_VER))
    async def sucursal(sucursal_id: UUID, solicitud: Request) -> dict[str, str]:
        async with abrir_transaccion(solicitud, solicitud.state.contexto_solicitud) as conexion:
            consulta = select(Sucursal.id).where(Sucursal.id == sucursal_id, sucursal_permitida(Sucursal.__table__.c.id))
            fila = (await conexion.execute(consulta)).first()
        if fila is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        return {"id": str(fila[0])}

    @r.post("/accion_sensible", dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR, reautenticar=True))
    async def accion_sensible(solicitud: Request) -> dict[str, bool]:
        resuelto = solicitud.state.contexto_solicitud
        async with abrir_transaccion(solicitud, resuelto) as conexion:
            await registrar_auditoria(
                conexion,
                AccionAuditoria.MEMBRESIA_ROL_CAMBIADO,
                "membresia",
                resuelto.membresia_id,
                detalle=detalle_reautenticacion(solicitud.state.reautenticado_en),
            )
        return {"ok": True}

    @r.post(
        "/invitar",
        dependencies=[*dependencias_de_empresa(Accion.USUARIOS_GESTIONAR), Depends(exigir_tasa("tasa_invitaciones_por_dia"))],
    )
    async def invitar() -> dict[str, bool]:
        return {"ok": True}

    return r


def enrutador_de_plataforma_de_pruebas() -> APIRouter:
    """`enrutador_de_plataforma()` con `GET /pruebas`, que devuelve C7 de la solicitud."""
    r = enrutador_de_plataforma()

    @r.get("/pruebas")
    async def pruebas(solicitud: Request) -> dict[str, Any]:
        return await _c7_como_json(solicitud)

    return r


# ------------------------------------------------------------------------------------------------ el mundo de las pruebas


class MundoAuth:
    """Una base desechable con la empresa "Ferretería Prueba Uno SpA", sus actores y la API con un JWKS local y un reloj falso.

    Los actores y las empresas auxiliares se crean al usarlos por primera vez (cada prueba usa pocos).
    """

    def __init__(
        self,
        *,
        base: UrlsBase,
        app: FastAPI,
        cliente: TestClient,
        emisor: EmisorDeTokens,
        reloj: RelojFalso,
        admin: psycopg.Connection[Any],
        auth: psycopg.Connection[Any],
        migraciones: psycopg.Connection[Any],
    ) -> None:
        self.base = base
        self.app = app
        self.cliente = cliente
        self.emisor = emisor
        self.reloj = reloj
        self._admin = admin
        self._auth = auth
        self._migraciones = migraciones
        self._numero = count(1)

    # --- empresas y sucursales
    @cached_property
    def empresa_a(self) -> UUID:
        return crear_empresa_prueba(self._admin, "Ferretería Prueba Uno SpA")

    @cached_property
    def a1(self) -> UUID:
        return crear_sucursal_prueba(self._admin, self.empresa_a, "A1")

    @cached_property
    def a2(self) -> UUID:
        return crear_sucursal_prueba(self._admin, self.empresa_a, "A2")

    @cached_property
    def a3(self) -> UUID:
        return crear_sucursal_prueba(self._admin, self.empresa_a, "A3", activa=False)

    @cached_property
    def empresa_ajena(self) -> UUID:
        return crear_empresa_prueba(self._admin, "Distribuidora Prueba Dos SpA")

    @cached_property
    def empresa_suspendida(self) -> UUID:
        return self._empresa_en_estado("Comercial Prueba Suspendida SpA", "suspendida")

    @cached_property
    def empresa_por_eliminar(self) -> UUID:
        return self._empresa_en_estado("Comercial Prueba Por Eliminar SpA", "por_eliminar")

    @cached_property
    def _eliminada(self) -> tuple[UUID, ActorPrueba]:
        """La empresa eliminada y su Administrador: la membresía se crea antes, porque a una empresa eliminada ya no se le
        puede espejar un miembro (su organización de Better Auth desaparece)."""
        empresa_id = crear_empresa_prueba(self._admin, "Comercial Prueba Eliminada SpA")
        actor = self._actor(empresa_id, "administrador")
        llevar_empresa_a_estado(self._admin, empresa_id, "eliminada")
        return empresa_id, actor

    @property
    def empresa_eliminada(self) -> UUID:
        return self._eliminada[0]

    def _empresa_en_estado(self, nombre: str, estado: EstadoEmpresa) -> UUID:
        """Crea la empresa con un Administrador de relleno y la lleva a `estado` (los actores se agregan después)."""
        empresa_id = crear_empresa_prueba(self._admin, nombre)
        _asegurar_administrador(self._admin, empresa_id)
        llevar_empresa_a_estado(self._admin, empresa_id, estado)
        return empresa_id

    @cached_property
    def eliminacion_programada_en_texto(self) -> str:
        fila = self._admin.execute(
            "SELECT eliminacion_programada_en FROM abasto.empresa WHERE id = %s", (self.empresa_por_eliminar,)
        ).fetchone()
        assert fila is not None
        return str(fila[0].astimezone(ZONA_SANTIAGO).isoformat(timespec="seconds"))

    # --- actores
    def _correo(self) -> str:
        return f"persona{next(self._numero)}.{uuid4().hex[:6]}@abasto.test"

    def _actor(
        self,
        empresa_id: UUID | None,
        rol: str | None,
        *,
        sesion_empresa: UUID | None | Literal["la_misma"] = "la_misma",
        terminos: Literal["al_dia", "pendientes"] = "al_dia",
        estado: Literal["activa", "desactivada"] = "activa",
        sucursal_ids: Sequence[UUID] = (),
        es_super_admin: bool = False,
    ) -> ActorPrueba:
        usuario = crear_usuario_ba(
            self._auth,
            self._correo(),
            es_super_admin=es_super_admin,
            terminos_version=TERMINOS_VIGENTES if terminos == "al_dia" else None,
            conexion_admin=self._admin,
            conexion_migraciones=self._migraciones,
        )
        membresia_id = (
            None
            if rol is None or empresa_id is None
            else crear_membresia_prueba(self._admin, empresa_id, usuario, rol, estado=estado, sucursal_ids=sucursal_ids)
        )
        activa = empresa_id if sesion_empresa == "la_misma" else sesion_empresa
        sesion = crear_sesion_ba(self._auth, usuario, activa)
        return ActorPrueba(usuario=usuario, sesion=sesion, membresia_id=membresia_id, es_super_admin=es_super_admin)

    def crear_actor(
        self, *, terminos: Literal["al_dia", "pendientes"], empresa: Literal["activa", "suspendida", "ajena"], rol: str
    ) -> ActorPrueba:
        """Un actor nuevo con membresía activa en la empresa A, la suspendida o una ajena; términos al día o pendientes."""
        destino = {"activa": self.empresa_a, "suspendida": self.empresa_suspendida, "ajena": self.empresa_ajena}[empresa]
        return self._actor(destino, rol, terminos=terminos)

    def crear_actor_sin_membresia(
        self, *, terminos: Literal["al_dia", "pendientes"], emp_en_el_token: bool, super_admin: bool = False
    ) -> ActorPrueba:
        """Un actor sin membresía; su sesión (y su token) lleva `emp = A` o no lleva `emp`, y es o no super-admin."""
        return self._actor(
            None,
            None,
            sesion_empresa=self.empresa_a if emp_en_el_token else None,
            terminos=terminos,
            es_super_admin=super_admin,
        )

    @cached_property
    def administrador(self) -> ActorPrueba:
        return self._actor(self.empresa_a, "administrador")

    @cached_property
    def comprador(self) -> ActorPrueba:
        return self._actor(self.empresa_a, "comprador")

    @cached_property
    def encargado(self) -> ActorPrueba:
        return self._actor(self.empresa_a, "encargado_sucursal", sucursal_ids=(self.a1, self.a3))

    @cached_property
    def encargado_sin_sucursales(self) -> ActorPrueba:
        return self._actor(self.empresa_a, "encargado_sucursal")

    @cached_property
    def desactivado(self) -> ActorPrueba:
        return self._actor(self.empresa_a, "comprador", estado="desactivada")

    @cached_property
    def sin_empresa(self) -> ActorPrueba:
        return self._actor(None, None, sesion_empresa=self.empresa_a)

    @cached_property
    def super_admin(self) -> ActorPrueba:
        return self._actor(None, None, sesion_empresa=None, es_super_admin=True)

    @cached_property
    def super_admin_con_empresa(self) -> ActorPrueba:
        return self._actor(None, None, sesion_empresa=self.empresa_a, es_super_admin=True)

    @cached_property
    def admin_suspendida(self) -> ActorPrueba:
        return self._actor(self.empresa_suspendida, "administrador")

    @cached_property
    def admin_por_eliminar(self) -> ActorPrueba:
        return self._actor(self.empresa_por_eliminar, "administrador")

    @cached_property
    def comprador_por_eliminar(self) -> ActorPrueba:
        return self._actor(self.empresa_por_eliminar, "comprador")

    @property
    def admin_eliminada(self) -> ActorPrueba:
        return self._eliminada[1]

    # --- llamadas
    def token(self, actor: ActorPrueba, **cambios: Any) -> str:
        """El token del actor, como lo emitiría la web para su sesión; `cambios` reemplaza datos (`emp=`, `sub=`, `aud=`...)."""
        datos: dict[str, Any] = {
            "sub": actor.usuario.auth_user_id,
            "sid": actor.sesion.sid,
            "emp": actor.sesion.empresa_id,
            "sa": actor.es_super_admin,
            "reauth_en": actor.sesion.reautenticado_en,
        }
        return self.emisor.emitir(**{**datos, **cambios})

    def _cabeceras(self, actor: ActorPrueba | None, token: str | None) -> dict[str, str]:
        if token is None and actor is not None:
            token = self.token(actor)
        return {} if token is None else bearer(token)

    def get(self, ruta: str, actor: ActorPrueba | None = None, token: str | None = None, **kw: Any) -> Any:
        respuesta: Any = self.cliente.get(ruta, headers=self._cabeceras(actor, token), **kw)
        return respuesta

    def post(self, ruta: str, actor: ActorPrueba | None = None, token: str | None = None, **kw: Any) -> Any:
        respuesta: Any = self.cliente.post(ruta, headers=self._cabeceras(actor, token), **kw)
        return respuesta

    def pedir_orden(self, fallas: set[str]) -> Any:
        """`POST /orden/{destino}` armado para que fallen exactamente esos controles (de `ORDEN_DE_CONTROLES`)."""
        token = None
        if "sesion" not in fallas:
            empresa = self.empresa_suspendida if "estado_empresa" in fallas else self.empresa_a
            actor = self._actor(
                empresa,
                None if "empresa_activa" in fallas else ("comprador" if "permiso" in fallas else "administrador"),
                terminos="pendientes" if "terminos" in fallas else "al_dia",
            )
            token = self.token(actor)
        destino = "no_existe" if "existencia" in fallas else "existe"
        cuerpo = {"nombre": "x"} if "cuerpo" in fallas else {"nombre": "Ferretería Prueba Uno SpA"}
        return self.post(f"{PREFIJO_API}/pruebas_auth/orden/{destino}", token=token, json=cuerpo)

    # --- cambios en la base
    def cerrar_sesion(self, actor: ActorPrueba) -> None:
        """Borra la fila de `better_auth.session`, como el cierre de sesión de Better Auth."""
        self._auth.execute("DELETE FROM better_auth.session WHERE id = %s", (actor.sesion.sid,))

    def revocar_sesiones(self, actor: ActorPrueba) -> None:
        """`app.revocar_sesiones_usuario`, como lo hace el super-admin."""
        with self._admin.transaction():
            fijar_contexto(self._admin, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
            self._admin.execute("SELECT app.revocar_sesiones_usuario(%s::uuid)", (actor.usuario.usuario_id,))

    def vencer_sesion(self, actor: ActorPrueba) -> None:
        self._auth.execute(
            "UPDATE better_auth.session SET \"expiresAt\" = now() - interval '1 minute' WHERE id = %s", (actor.sesion.sid,)
        )

    def desactivar(self, actor: ActorPrueba) -> None:
        assert actor.membresia_id is not None
        desactivar_membresia(self._admin, actor.membresia_id)

    def cambiar_rol(self, actor: ActorPrueba, rol: str) -> None:
        assert actor.membresia_id is not None and actor.sesion.empresa_id is not None
        with self._admin.transaction():
            fijar_contexto(self._admin, empresa_id=actor.sesion.empresa_id)
            self._admin.execute("UPDATE abasto.membresia SET rol = %s WHERE id = %s", (rol, actor.membresia_id))

    def fijar_configuracion(self, clave: str, valor: object) -> None:
        """Inserta la fila vigente de `configuracion_plataforma` (la tabla es de solo inserción)."""
        with self._admin.transaction():
            fijar_contexto(self._admin, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
            self._admin.execute(
                "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
                "VALUES (%s, %s, now(), 'Cambio de la prueba')",
                (clave, Jsonb(valor)),
            )

    def fijar_ultimo_acceso(self, actor: ActorPrueba, hace_minutos: int | None) -> datetime | None:
        """Deja `usuario.ultimo_acceso_en` en `now() - hace_minutos` (o nulo) y devuelve el valor."""
        fila = self._admin.execute(
            "UPDATE abasto.usuario SET ultimo_acceso_en = CASE WHEN %(m)s::int IS NULL THEN NULL "
            "ELSE now() - make_interval(mins => %(m)s::int) END WHERE id = %(id)s RETURNING ultimo_acceso_en",
            {"m": hace_minutos, "id": actor.usuario.usuario_id},
        ).fetchone()
        assert fila is not None
        valor: datetime | None = fila[0]
        return valor

    def ultimo_acceso(self, actor: ActorPrueba) -> datetime | None:
        fila = self._admin.execute(
            "SELECT ultimo_acceso_en FROM abasto.usuario WHERE id = %s", (actor.usuario.usuario_id,)
        ).fetchone()
        assert fila is not None
        valor: datetime | None = fila[0]
        return valor

    def auditoria(self, accion: str) -> list[SimpleNamespace]:
        """Las filas de `abasto.auditoria` con esa acción."""
        return auditoria_de(self._admin, accion)


def montar_mundo(
    config: Configuracion, emisor: EmisorDeTokens, servidor: ServidorJwks, reloj: RelojFalso
) -> tuple[FastAPI, TestClient]:
    """La aplicación con el JWKS local, el reloj falso y las rutas de prueba montadas, y su cliente (sin abrir)."""
    configuracion = config.model_copy(update={"web_origen": ORIGEN_PRUEBA, "web_jwks_url": servidor.url})
    app = crear_aplicacion(configuracion, reloj=reloj)
    app.include_router(enrutador_de_pruebas())
    app.include_router(enrutador_de_plataforma_de_pruebas(), prefix=PREFIJO_API)
    return app, cliente_de(app)


__all__ = [
    "KID_INICIAL",
    "ORIGEN_PRUEBA",
    "ActorPrueba",
    "EmisorDeTokens",
    "MundoAuth",
    "RelojFalso",
    "ServidorJwks",
    "SesionBA",
    "UsuarioBA",
    "ahora",
    "bearer",
    "contexto_c7_de_prueba",
    "crear_empresa_prueba",
    "crear_membresia_prueba",
    "crear_sesion_ba",
    "crear_sucursal_prueba",
    "crear_usuario_ba",
    "enrutador_de_plataforma_de_pruebas",
    "enrutador_de_pruebas",
    "llevar_empresa_a_estado",
    "montar_mundo",
    "montar_ruta_con_cuerpo",
    "rutas_de",
    "rutas_efectivas",
    "solicitud_con",
    "usa_dependencia",
]
