"""Ayudantes de las pruebas del correo, del trabajo `correo.enviar` y de los avisos (Tarea 7 de B1).

Todos los datos son sintéticos (`@abasto.test`). `url_admin` (`postgres`) solo siembra datos y comprueba que una fila ajena no
cambió; lo que ve la aplicación lo ven los motores de `Escenario`, con los roles `abasto_api` y `abasto_worker`.
"""

import secrets
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import UUID

import psycopg
import pytest
from datos.minimos import sembrar_super_admin
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from utiles_bd import UrlsBase
from utiles_puerta import (
    agregar_membresia,
    crear_empresa,
    desactivar_membresia,
    fijar_contexto,
    insertar_usuario_ba,
)

from abasto_api.bd.adaptador import (
    TODAS,
    ActorTipo,
    ContextoC7,
    Motores,
    RolContexto,
    crear_motores,
    sesion_de_empresa,
    sesion_de_plataforma,
)
from abasto_api.claves import ClavesPlataforma
from abasto_api.config import Configuracion, cargar_configuracion
from abasto_api.correo.buzon import BuzonArchivos
from abasto_api.correo.mensaje import MensajeCorreo, ResultadoEnvio
from abasto_api.correo.opciones import OpcionesCorreo

REMITENTE = "Abasto <no-responder@abasto.test>"
URL_WEB = "http://localhost:3000"
NOMBRE_EMPRESA_A = "Ferretería Prueba Uno SpA"
NOMBRE_EMPRESA_B = "Ferretería Prueba Dos SpA"
CORREO_COMPRADORA = "compradora@abasto.test"
TEXTO_AVISO_SEMBRADO = "Tu carga fue rechazada."


class AdaptadorFalso:
    """Implementa `AdaptadorCorreo`: guarda cada mensaje y responde lo que se le programó (o lanza si es una excepción)."""

    def __init__(self, resultados: Sequence[ResultadoEnvio | Exception | None] = ()) -> None:
        self._resultados = list(resultados)
        self.mensajes: list[MensajeCorreo] = []

    async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio:
        self.mensajes.append(mensaje)
        resultado = self._resultados.pop(0) if self._resultados else None
        if isinstance(resultado, Exception):
            raise resultado
        if resultado is None:
            return ResultadoEnvio("enviado", f"falso-{len(self.mensajes)}")
        return resultado


class EncoladorFalso:
    """Implementa `Encolador`: anota cada llamada y lanza `error` si lo tiene."""

    def __init__(self, error: Exception | None = None) -> None:
        self._error = error
        self.llamadas: list[dict[str, Any]] = []

    async def encolar_correo(
        self,
        *,
        tipo: str,
        referencia_id: UUID,
        empresa_id: UUID,
        disparado_por: UUID | None = None,
        revision: int | None = None,
    ) -> bool:
        self.llamadas.append(
            {
                "tipo": tipo,
                "referencia_id": referencia_id,
                "empresa_id": empresa_id,
                "disparado_por": disparado_por,
                "revision": revision,
            }
        )
        if self._error is not None:
            raise self._error
        return True


def fila(url: str, sql: str, *params: object) -> tuple[Any, ...]:
    """La primera fila de la consulta, con la URL de administración de `base_desechable`."""
    with psycopg.connect(url, autocommit=True) as conexion:
        resultado = conexion.execute(sql, params).fetchone()
    assert resultado is not None, "la consulta no devolvió ninguna fila"
    return tuple(resultado)


def filas(url: str, sql: str, *params: object) -> list[tuple[Any, ...]]:
    """Todas las filas de la consulta, con la URL de administración."""
    with psycopg.connect(url, autocommit=True) as conexion:
        return [tuple(f) for f in conexion.execute(sql, params).fetchall()]


def ejecutar_sql(url: str, sql: str, *params: object) -> None:
    """Ejecuta una sentencia con la URL de administración (confirma al terminar)."""
    with psycopg.connect(url, autocommit=True) as conexion:
        conexion.execute(sql, params)


def instantanea(url: str) -> list[tuple[Any, ...]]:
    """Todas las filas de `invitacion`, `notificacion` y `envio_correo`, por `id`, con sus columnas de estado."""
    consultas = {
        "invitacion": "SELECT id, estado, token_hash, correo_enviado_en, correo_error, revision FROM abasto.invitacion",
        "notificacion": "SELECT id, leida_en, enviada_por_correo_en, correo_intentos, cantidad_agrupada, texto "
        "FROM abasto.notificacion",
        "envio_correo": "SELECT id, estado, intentos, ultimo_error, proveedor_mensaje_id, revision FROM abasto.envio_correo",
    }
    resultado: list[tuple[Any, ...]] = []
    for tabla, consulta in consultas.items():
        resultado.extend((tabla, *f) for f in filas(url, consulta + " ORDER BY id"))
    return resultado


def token_de_enlace(enlace: str) -> str:
    """El último tramo de la ruta del enlace."""
    return enlace.rstrip("/").rsplit("/", 1)[-1]


@dataclass(frozen=True)
class EmpresaSembrada:
    """Los ids y datos de una empresa sembrada por `sembrar_empresa`."""

    id: UUID
    nombre: str
    nombre_admin1: str
    admin1: UUID
    admin2: UUID
    comprador: UUID
    encargado1: UUID
    encargado2: UUID
    desactivado: UUID
    sucursal1: UUID
    sucursal2: UUID
    invitacion: UUID
    correo_invitado: str
    notificacion: UUID
    correo_comprador: str


def _usuario(admin: psycopg.Connection[Any], correo: str, nombre: str) -> UUID:
    """Inserta la cuenta en `better_auth."user"` y devuelve su `abasto.usuario.id`; si el espejo no lo creó, lo inserta."""
    # Sin términos aceptados: el espejo no escribe auditoría, y estas pruebas comprueban lo que audita el trabajo.
    cuenta = insertar_usuario_ba(admin, correo, nombre=nombre, terminos_version=None, terminos_aceptados_en=None)
    encontrado = admin.execute("SELECT id FROM abasto.usuario WHERE auth_user_id = %s", (cuenta,)).fetchone()
    if encontrado is None:
        encontrado = admin.execute(
            "INSERT INTO abasto.usuario (auth_user_id, correo, nombre) VALUES (%s, %s, %s) RETURNING id", (cuenta, correo, nombre)
        ).fetchone()
    assert encontrado is not None
    return UUID(str(encontrado[0]))


def _invitacion(admin: psycopg.Connection[Any], empresa_id: UUID, invitada_por: UUID, correo: str, rol: str, vence: str) -> UUID:
    with admin.transaction():
        fijar_contexto(admin, empresa_id=empresa_id)
        resultado = admin.execute(
            "INSERT INTO abasto.invitacion (empresa_id, correo, rol, vence_en, token_hash, invitada_por) "
            "VALUES (%s, %s, %s, now() + %s::interval, %s, %s) RETURNING id",
            (empresa_id, correo, rol, vence, secrets.token_hex(32), invitada_por),
        ).fetchone()
    assert resultado is not None
    return UUID(str(resultado[0]))


def _notificacion(
    admin: psycopg.Connection[Any], empresa_id: UUID, usuario: UUID, evento: str, texto: str, requiere_correo: bool
) -> UUID:
    with admin.transaction():
        fijar_contexto(admin, empresa_id=empresa_id)
        resultado = admin.execute(
            "INSERT INTO abasto.notificacion (empresa_id, usuario_id, evento, texto, requiere_correo) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (empresa_id, usuario, evento, texto, requiere_correo),
        ).fetchone()
    assert resultado is not None
    return UUID(str(resultado[0]))


def sembrar_empresa(url_admin: str, etiqueta: str, nombre: str, comprador: UUID | None) -> EmpresaSembrada:
    """Una empresa `activa` con sus dos sucursales, sus personas, una invitación pendiente y un aviso para el comprador.

    La administradora va primero (`app.exigir_administrador`). `comprador` es el usuario compartido por las dos empresas; con
    `None` se crea (`compradora@abasto.test`).
    """
    nombre_admin1 = "Ana Prueba" if etiqueta == "a" else "Beto Prueba"
    with psycopg.connect(url_admin, autocommit=True) as admin:
        admin1 = _usuario(admin, f"admin1.{etiqueta}@abasto.test", nombre_admin1)
        empresa_id = crear_empresa(admin, nombre, admin1)
        admin2 = _usuario(admin, f"admin2.{etiqueta}@abasto.test", f"Segundo Administrador {etiqueta.upper()}")
        agregar_membresia(admin, empresa_id, admin2, "administrador")
        if comprador is None:
            comprador = _usuario(admin, CORREO_COMPRADORA, "Carla Compradora")
        agregar_membresia(admin, empresa_id, comprador, "comprador")
        with admin.transaction():
            fijar_contexto(admin, empresa_id=empresa_id)
            sucursales = []
            for codigo, nombre_sucursal in (("S1", "Sucursal Uno"), ("S2", "Sucursal Dos")):
                creada = admin.execute(
                    "INSERT INTO abasto.sucursal (empresa_id, codigo, nombre) VALUES (%s, %s, %s) RETURNING id",
                    (empresa_id, codigo, nombre_sucursal),
                ).fetchone()
                assert creada is not None
                sucursales.append(UUID(str(creada[0])))
        encargados: list[UUID] = []
        for numero, sucursal in enumerate(sucursales, start=1):
            encargado = _usuario(admin, f"encargado{numero}.{etiqueta}@abasto.test", f"Encargado {numero} {etiqueta.upper()}")
            membresia = agregar_membresia(admin, empresa_id, encargado, "encargado_sucursal")
            with admin.transaction():
                fijar_contexto(admin, empresa_id=empresa_id)
                admin.execute(
                    "INSERT INTO abasto.membresia_sucursal (empresa_id, membresia_id, sucursal_id) VALUES (%s, %s, %s)",
                    (empresa_id, membresia, sucursal),
                )
            encargados.append(encargado)
        desactivado = _usuario(admin, f"desactivado.{etiqueta}@abasto.test", f"Persona Desactivada {etiqueta.upper()}")
        desactivar_membresia(admin, agregar_membresia(admin, empresa_id, desactivado, "comprador"))
        correo_invitado = f"nueva.{etiqueta}@abasto.test"
        invitacion = _invitacion(admin, empresa_id, admin1, correo_invitado, "comprador", "7 days")
        notificacion = _notificacion(admin, empresa_id, comprador, "carga.rechazada", TEXTO_AVISO_SEMBRADO, True)
    return EmpresaSembrada(
        id=empresa_id,
        nombre=nombre,
        nombre_admin1=nombre_admin1,
        admin1=admin1,
        admin2=admin2,
        comprador=comprador,
        encargado1=encargados[0],
        encargado2=encargados[1],
        desactivado=desactivado,
        sucursal1=sucursales[0],
        sucursal2=sucursales[1],
        invitacion=invitacion,
        correo_invitado=correo_invitado,
        notificacion=notificacion,
        correo_comprador=CORREO_COMPRADORA,
    )


def sembrar_invitacion(
    url_admin: str, empresa: EmpresaSembrada, correo: str, rol: str = "comprador", vence: str = "7 days"
) -> UUID:
    """Una invitación `pendiente` de la empresa, hecha por su primera Administradora; `vence` es un intervalo de PostgreSQL."""
    with psycopg.connect(url_admin, autocommit=True) as admin:
        return _invitacion(admin, empresa.id, empresa.admin1, correo, rol, vence)


def sembrar_notificacion(
    url_admin: str, empresa: EmpresaSembrada, usuario: UUID, evento: str, texto: str, requiere_correo: bool = True
) -> UUID:
    """Un aviso de la empresa para `usuario`."""
    with psycopg.connect(url_admin, autocommit=True) as admin:
        return _notificacion(admin, empresa.id, usuario, evento, texto, requiere_correo)


@dataclass
class ContextosVistos:
    """Lo que `espiar_contexto` anota: cada `ContextoC7` y los ocho ajustes de la base leídos al abrir la sesión."""

    contextos: list[ContextoC7] = field(default_factory=list)
    ajustes: set[tuple[str, ...]] = field(default_factory=set)


_LEER_AJUSTES = text(
    "SELECT current_setting('app.empresa_id', true), current_setting('app.usuario_id', true), "
    "current_setting('app.rol', true), current_setting('app.actor_tipo', true), current_setting('app.solicitud_id', true)"
)


def espiar_contexto(monkeypatch: pytest.MonkeyPatch) -> ContextosVistos:
    """Cambia las sesiones de `abasto_api.trabajos.correo` por envoltorios que anotan el contexto con que se abren."""
    vistos = ContextosVistos()

    def envolver(abrir: Callable[..., Any]) -> Callable[..., Any]:
        @asynccontextmanager
        async def espiada(motor: Any, contexto: ContextoC7) -> AsyncIterator[AsyncSession]:
            async with abrir(motor, contexto) as sesion:
                vistos.contextos.append(contexto)
                vistos.ajustes.add(tuple((await sesion.execute(_LEER_AJUSTES)).one()))
                yield sesion

        return espiada

    monkeypatch.setattr("abasto_api.trabajos.correo.sesion_de_empresa", envolver(sesion_de_empresa))
    monkeypatch.setattr("abasto_api.trabajos.correo.sesion_de_plataforma", envolver(sesion_de_plataforma))
    return vistos


def contexto_de_persona(empresa_id: UUID, usuario_id: UUID, rol: str) -> ContextoC7:
    """El contexto de una petición de una persona (`actor_tipo = "usuario"`, todas las sucursales)."""
    return ContextoC7(
        empresa_id=empresa_id,
        usuario_id=usuario_id,
        rol=RolContexto(rol),
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
        actor_tipo=ActorTipo.USUARIO,
        solicitud_id="peticion",
    )


@dataclass(frozen=True)
class Escenario:
    """Una base desechable con dos empresas, dos super-admin, los motores de la API y del trabajador y un buzón en una carpeta."""

    admin: str
    urls: UrlsBase
    config: Configuracion
    claves: ClavesPlataforma
    motores: Motores
    carpeta: Path
    buzon: BuzonArchivos
    opciones: OpcionesCorreo
    a: EmpresaSembrada
    b: EmpresaSembrada
    super_admins: list[UUID]


@pytest.fixture
async def escenario(base_desechable: UrlsBase, tmp_path: Path) -> AsyncIterator[Escenario]:
    """Sobre `base_desechable`: la empresa `a` y la `b`, dos super-admin sin membresía y los motores hacia esa base."""
    config = cargar_configuracion(
        {
            "ABASTO_AMBIENTE": "local",
            "ABASTO_VERSION": "prueba",
            "BD_API_URL": base_desechable.api,
            "BD_TRABAJADOR_URL": base_desechable.trabajador,
            "CURSOR_CLAVE_HMAC": secrets.token_urlsafe(32),
            "ABASTO_WEB_ORIGEN": "http://localhost:3000",
            "ABASTO_WEB_JWKS_URL": "http://localhost:3000/api/auth/jwks",
        }
    )
    claves = ClavesPlataforma.por_defecto()
    motores = crear_motores(config, claves)
    carpeta = tmp_path / "buzon"
    buzon = BuzonArchivos(carpeta, remitente=REMITENTE, ambiente="local")
    opciones = OpcionesCorreo(
        ambiente="local", carpeta_buzon=carpeta, web_url_base=URL_WEB, remitente=REMITENTE, clave_proveedor=None
    )
    try:
        a = sembrar_empresa(base_desechable.admin, "a", NOMBRE_EMPRESA_A, None)
        b = sembrar_empresa(base_desechable.admin, "b", NOMBRE_EMPRESA_B, a.comprador)
        with psycopg.connect(base_desechable.admin, autocommit=True) as admin:
            super_admins = [sembrar_super_admin(admin, f"super{n}@abasto.test") for n in (1, 2)]
        yield Escenario(
            admin=base_desechable.admin,
            urls=base_desechable,
            config=config,
            claves=claves,
            motores=motores,
            carpeta=carpeta,
            buzon=buzon,
            opciones=opciones,
            a=a,
            b=b,
            super_admins=super_admins,
        )
    finally:
        await motores.api.dispose()
        await motores.trabajador.dispose()
