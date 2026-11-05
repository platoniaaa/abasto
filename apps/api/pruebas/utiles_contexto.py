"""Utilidades de las pruebas del contexto C7 y de las tablas raíz (Tarea 2 de B1).

Las Tareas 3 y 4 le suman funciones sin cambiar las de aquí. Todos los datos son sintéticos.
"""

import hashlib
import re
import secrets
import time
from collections.abc import Iterator, Sequence
from contextlib import AbstractAsyncContextManager, contextmanager
from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from datos.minimos import EmpresaMinima
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from utiles_bd import UrlsBase

from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, sesion_de_empresa, sesion_de_plataforma
from infra.seeds.sinteticos import correo_sintetico

EMPRESA_A = UUID("0a0a0a0a-0000-4000-8000-00000000000a")
EMPRESA_B = UUID("0b0b0b0b-0000-4000-8000-00000000000b")
EMPRESA_NUEVA = UUID("0c0c0c0c-0000-4000-8000-00000000000c")
USUARIO_A = UUID("1a1a1a1a-0000-4000-8000-0000000000a1")
USUARIO_B = UUID("1b1b1b1b-0000-4000-8000-0000000000b1")
SUPER_ADMIN = UUID("5a5a5a5a-0000-4000-8000-0000000000aa")
SUCURSAL_1 = UUID("2a2a2a2a-0000-4000-8000-000000000001")
SUCURSAL_2 = UUID("2a2a2a2a-0000-4000-8000-000000000002")
ACCESO = UUID("3a3a3a3a-0000-4000-8000-000000000001")
SOLICITUD = "sol-prueba-1"
NOMBRE_A = "Ferretería Prueba Uno SpA"
NOMBRE_B = "Distribuidora Prueba Dos SpA"

VALORES_ADMIN_A: dict[str, object] = {
    "empresa_id": EMPRESA_A,
    "usuario_id": USUARIO_A,
    "rol": "administrador",
    "sucursal_ids": "todas",
    "acceso_soporte_id": None,
    "es_plataforma": False,
    "actor_tipo": "usuario",
    "solicitud_id": SOLICITUD,
}

PLATAFORMA: dict[str, object] = {
    "empresa_id": None,
    "usuario_id": SUPER_ADMIN,
    "rol": "plataforma",
    "es_plataforma": True,
    "actor_tipo": "super_admin",
}
SOPORTE_LECTURA: dict[str, object] = {
    "usuario_id": SUPER_ADMIN,
    "rol": "soporte_lectura",
    "acceso_soporte_id": ACCESO,
    "actor_tipo": "super_admin",
}
SIN_EMPRESA: dict[str, object] = {"empresa_id": None, "rol": "usuario"}

_INSERTAR_USUARIO = "INSERT INTO abasto.usuario (id, auth_user_id, correo, nombre, es_super_admin) VALUES (%s, %s, %s, %s, %s)"
_INSERTAR_EMPRESA = "INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, %s)"
_FIJAR = (
    "SELECT app.fijar_contexto(%(empresa_id)s::uuid, %(usuario_id)s::uuid, %(rol)s::text, %(sucursal_ids)s::text, "
    "%(acceso_soporte_id)s::uuid, %(es_plataforma)s::boolean, %(actor_tipo)s::text, %(solicitud_id)s::text)"
)


def sembrar_raices(url_admin: str) -> None:
    """Los tres usuarios y las empresas A y B, como `postgres` (salta la RLS; los disparadores corren igual)."""
    with psycopg.connect(url_admin, autocommit=True) as con:
        for numero, (id_, es_super) in enumerate(((USUARIO_A, False), (USUARIO_B, False), (SUPER_ADMIN, True)), start=1):
            con.execute(_INSERTAR_USUARIO, (id_, f"ba-{numero:04d}", correo_sintetico(numero), f"Usuario {numero:04d}", es_super))
        con.execute(_INSERTAR_EMPRESA, (EMPRESA_A, NOMBRE_A))
        con.execute(_INSERTAR_EMPRESA, (EMPRESA_B, NOMBRE_B))


def fijar_sql(con: psycopg.Connection[Any], **cambios: object) -> None:
    """Ejecuta `app.fijar_contexto` con el Administrador de A y los `cambios`, todo como parámetros enlazados."""
    con.execute(_FIJAR, {**VALORES_ADMIN_A, **cambios})


@contextmanager
def en_contexto(con: psycopg.Connection[Any], **cambios: object) -> Iterator[psycopg.Connection[Any]]:
    """Abre una transacción en `con` y fija en ella el contexto (Administrador de A con los `cambios`)."""
    with con.transaction():
        fijar_sql(con, **cambios)
        yield con


def contexto(**cambios: object) -> ContextoC7:
    """El contexto del Administrador de A con los `cambios` (`rol` y `actor_tipo` pueden venir como texto)."""
    base = ContextoC7(
        empresa_id=EMPRESA_A,
        usuario_id=USUARIO_A,
        rol=RolContexto.ADMINISTRADOR,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
        actor_tipo=ActorTipo.USUARIO,
        solicitud_id=SOLICITUD,
    )
    if isinstance(cambios.get("rol"), str):
        cambios["rol"] = RolContexto(str(cambios["rol"]))
    if isinstance(cambios.get("actor_tipo"), str):
        cambios["actor_tipo"] = ActorTipo(str(cambios["actor_tipo"]))
    return replace(base, **cambios)  # type: ignore[arg-type]


def ids(con: psycopg.Connection[Any], consulta: str = "SELECT id FROM abasto.empresa ORDER BY id") -> list[UUID]:
    """La primera columna de cada fila de `consulta`."""
    return [fila[0] for fila in con.execute(consulta).fetchall()]


# ---------------------------------------------------------------- Tarea 3: dos empresas sembradas y ayudantes de concurrencia


@contextmanager
def en_contexto_url(
    url: str,
    *,
    empresa_id: UUID | None,
    usuario_id: UUID | None,
    rol: str,
    sucursal_ids: str | Sequence[UUID] = TODAS,
    acceso_soporte_id: UUID | None = None,
    es_plataforma: bool = False,
    actor_tipo: str = "usuario",
) -> Iterator[psycopg.Connection[Any]]:
    """Abre una conexión con `url` (sin autocommit), fija el contexto C7 como primera sentencia y la cede.

    Al salir confirma si no hubo error (un disparador diferido falla ahí) y, si lo hubo, revierte. `sucursal_ids` es `"todas"` o
    la lista de sucursales del Encargado (decisión 3l del plan). La solicitud se llama `prueba`.
    """
    lista = sucursal_ids if isinstance(sucursal_ids, str) else "{" + ",".join(str(s) for s in sucursal_ids) + "}"
    con = psycopg.connect(url)
    try:
        con.execute(
            _FIJAR,
            {
                "empresa_id": empresa_id,
                "usuario_id": usuario_id,
                "rol": rol,
                "sucursal_ids": lista,
                "acceso_soporte_id": acceso_soporte_id,
                "es_plataforma": es_plataforma,
                "actor_tipo": actor_tipo,
                "solicitud_id": "prueba",
            },
        )
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


def con_tabla(sentencia: str, de: str, a: str) -> str:
    """Reemplaza `abasto.<de>` por `abasto.<a>` y el calificador `<de>.` por `<a>.`, sin tocar los nombres de las políticas."""
    cambiada = re.sub(rf"\babasto\.{re.escape(de)}\b", f"abasto.{a}", sentencia)
    return re.sub(rf"(?<![\w.]){re.escape(de)}\.", f"{a}.", cambiada)


def esperar_bloqueo(url_admin: str, pid: int, segundos: float = 10.0) -> None:
    """Espera hasta que `pg_stat_activity` muestre el `pid` esperando un bloqueo; lanza `TimeoutError` si no ocurre."""
    limite = time.monotonic() + segundos
    with psycopg.connect(url_admin, autocommit=True) as con:
        while time.monotonic() < limite:
            fila = con.execute("SELECT 1 FROM pg_stat_activity WHERE pid = %s AND wait_event_type = 'Lock'", (pid,)).fetchone()
            if fila is not None:
                return
            time.sleep(0.05)
    raise TimeoutError(f"El proceso {pid} no llegó a esperar un bloqueo en {segundos} s")


@dataclass(frozen=True)
class SemillaAB:
    """Los ids de la siembra de dos empresas (A y B) de `sembrar_dos_empresas`."""

    empresa_a: UUID
    empresa_b: UUID
    sucursal_a1: UUID
    sucursal_a2: UUID
    sucursal_b1: UUID
    admin_a: UUID
    encargado_a1: UUID
    encargado_a2: UUID
    admin_b: UUID
    encargado_b1: UUID
    super_admin: UUID
    membresia_admin_a: UUID
    membresia_encargado_a1: UUID
    membresia_encargado_a2: UUID
    membresia_admin_b: UUID
    membresia_encargado_b1: UUID
    plan_gratis: UUID
    invitacion_a: UUID
    invitacion_b: UUID
    solicitud_a: UUID
    solicitud_b: UUID
    acceso_a: UUID
    acceso_b: UUID


_SEMBRAR_MEMBRESIA = "INSERT INTO abasto.membresia (id, empresa_id, usuario_id, rol) VALUES (%s, %s, %s, %s)"


def _hash_de_token() -> str:
    """El SHA-256 en hexadecimal de 32 bytes aleatorios: un `token_hash` sintético."""
    return hashlib.sha256(secrets.token_bytes(32)).hexdigest()


def sembrar_dos_empresas(urls: UrlsBase) -> SemillaAB:
    """Siembra dos empresas completas con `abasto_migraciones` y el acceso de soporte de A con `abasto_api` (datos sintéticos).

    Seis usuarios (`correo_sintetico(1)` a `(6)`), las empresas A y B, tres sucursales, cinco membresías activas, las tres filas
    de `membresia_sucursal`, un plan Gratis vigente, una invitación pendiente de Comprador y una solicitud de plan por empresa,
    un acceso de soporte `solicitado` en B y uno `autorizado` en A (lo autoriza el Administrador de A en su contexto).
    """
    ids_ = {nombre: uuid4() for nombre in SemillaAB.__dataclass_fields__}
    s = SimpleNamespace(**ids_)
    usuarios = (s.admin_a, s.encargado_a1, s.encargado_a2, s.admin_b, s.encargado_b1, s.super_admin)
    with psycopg.connect(urls.migraciones, autocommit=False) as con:
        for numero, usuario in enumerate(usuarios, start=1):
            con.execute(
                _INSERTAR_USUARIO,
                (usuario, f"ba-{numero:04d}", correo_sintetico(numero), f"Usuario {numero:04d}", usuario == s.super_admin),
            )
        con.execute(_INSERTAR_EMPRESA, (s.empresa_a, NOMBRE_A))
        con.execute(_INSERTAR_EMPRESA, (s.empresa_b, NOMBRE_B))
        sucursales = (
            (s.sucursal_a1, s.empresa_a, "A1", "Casa matriz"),
            (s.sucursal_a2, s.empresa_a, "A2", "Sucursal Maipú"),
            (s.sucursal_b1, s.empresa_b, "B1", "Casa matriz"),
        )
        for sucursal in sucursales:
            con.execute("INSERT INTO abasto.sucursal (id, empresa_id, codigo, nombre) VALUES (%s, %s, %s, %s)", sucursal)
        membresias = (
            (s.membresia_admin_a, s.empresa_a, s.admin_a, "administrador"),
            (s.membresia_encargado_a1, s.empresa_a, s.encargado_a1, "encargado_sucursal"),
            (s.membresia_encargado_a2, s.empresa_a, s.encargado_a2, "encargado_sucursal"),
            (s.membresia_admin_b, s.empresa_b, s.admin_b, "administrador"),
            (s.membresia_encargado_b1, s.empresa_b, s.encargado_b1, "encargado_sucursal"),
        )
        for membresia in membresias:
            con.execute(_SEMBRAR_MEMBRESIA, membresia)
        for empresa, membresia, sucursal in (
            (s.empresa_a, s.membresia_encargado_a1, s.sucursal_a1),
            (s.empresa_a, s.membresia_encargado_a2, s.sucursal_a2),
            (s.empresa_b, s.membresia_encargado_b1, s.sucursal_b1),
        ):
            con.execute(
                "INSERT INTO abasto.membresia_sucursal (empresa_id, membresia_id, sucursal_id) VALUES (%s, %s, %s)",
                (empresa, membresia, sucursal),
            )
        fila = con.execute("SELECT id FROM app.plan_vigente('gratis')").fetchone()
        assert fila is not None
        plan_gratis: UUID = fila[0]
        for empresa in (s.empresa_a, s.empresa_b):
            con.execute(
                "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde) VALUES (%s, %s, now())", (empresa, plan_gratis)
            )
        for invitacion, empresa, invitada_por, numero in (
            (s.invitacion_a, s.empresa_a, s.admin_a, 101),
            (s.invitacion_b, s.empresa_b, s.admin_b, 102),
        ):
            con.execute(
                "INSERT INTO abasto.invitacion (id, empresa_id, correo, rol, estado, vence_en, token_hash, invitada_por) "
                "VALUES (%s, %s, %s, 'comprador', 'pendiente', now() + interval '7 days', %s, %s)",
                (invitacion, empresa, correo_sintetico(numero), _hash_de_token(), invitada_por),
            )
        for solicitud, empresa, contacto in ((s.solicitud_a, s.empresa_a, 1), (s.solicitud_b, s.empresa_b, 4)):
            con.execute(
                "INSERT INTO abasto.solicitud_plan_pago (id, empresa_id, estado, origen, contacto_nombre, contacto_correo) "
                "VALUES (%s, %s, 'solicitada', 'desde_abasto', %s, %s)",
                (solicitud, empresa, f"Usuario {contacto:04d}", correo_sintetico(contacto)),
            )
        con.execute(
            "INSERT INTO abasto.acceso_soporte (id, empresa_id, estado, alcance, motivo, duracion_horas, solicitado_por, "
            "solicitud_vence_en) VALUES (%s, %s, 'solicitado', 'lectura', 'Revisión de la carga de prueba', 1, %s, "
            "now() + interval '48 hours')",
            (s.acceso_b, s.empresa_b, s.super_admin),
        )
        con.commit()
    with en_contexto_url(urls.api, empresa_id=s.empresa_a, usuario_id=s.admin_a, rol="administrador") as con:
        con.execute(
            "INSERT INTO abasto.acceso_soporte (id, estado, alcance, motivo, duracion_horas, autorizado_por, autorizado_en, "
            "vence_en) VALUES (%s, 'autorizado', 'lectura', 'Revisión de la carga de prueba', 1, %s, now(), "
            "now() + interval '1 hour')",
            (s.acceso_a, s.admin_a),
        )
    return SemillaAB(plan_gratis=plan_gratis, **{k: v for k, v in ids_.items() if k != "plan_gratis"})


def crear_empresa_vacia(url_migraciones: str) -> tuple[UUID, UUID]:
    """Crea "Comercial Prueba Tres SpA" con un usuario `correo_sintetico(9)` sin membresía; devuelve `(empresa, usuario)`."""
    empresa, usuario = uuid4(), uuid4()
    with psycopg.connect(url_migraciones) as con:
        con.execute(_INSERTAR_USUARIO, (usuario, "ba-0009", correo_sintetico(9), "Usuario 0009", False))
        con.execute(_INSERTAR_EMPRESA, (empresa, "Comercial Prueba Tres SpA"))
    return empresa, usuario


def agregar_administrador(url_migraciones: str, empresa_id: UUID, correo: str) -> tuple[UUID, UUID]:
    """Crea un usuario y su membresía activa de Administrador en `empresa_id`; devuelve `(usuario_id, membresia_id)`."""
    usuario, membresia = uuid4(), uuid4()
    with psycopg.connect(url_migraciones) as con:
        con.execute(_INSERTAR_USUARIO, (usuario, f"ba-{usuario.hex[:8]}", correo, "Usuario Administrador", False))
        con.execute(_SEMBRAR_MEMBRESIA, (membresia, empresa_id, usuario, "administrador"))
    return usuario, membresia


# ---------------------------------------------------------------- Tarea 4: contextos para las pruebas de auditoría y avisos

SOLICITUD_A = "5f0c1d2e-3a4b-4c5d-8e6f-00000000000a"


def contexto_de(
    empresa: EmpresaMinima,
    usuario_id: UUID | None,
    rol: str = "administrador",
    *,
    actor_tipo: str = "usuario",
    acceso_soporte_id: UUID | None = None,
) -> ContextoC7:
    """El contexto de `usuario_id` con `rol` en `empresa`, con todas las sucursales."""
    return ContextoC7(
        empresa_id=empresa.empresa_id,
        usuario_id=usuario_id,
        rol=RolContexto(rol),
        sucursal_ids=TODAS,
        acceso_soporte_id=acceso_soporte_id,
        es_plataforma=False,
        actor_tipo=ActorTipo(actor_tipo),
        solicitud_id=SOLICITUD_A,
    )


def contexto_de_plataforma(super_admin_id: UUID) -> ContextoC7:
    """El contexto de plataforma del super-admin: rol `plataforma`, sin empresa y actor `super_admin`."""
    return ContextoC7(
        empresa_id=None,
        usuario_id=super_admin_id,
        rol=RolContexto.PLATAFORMA,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=True,
        actor_tipo=ActorTipo.SUPER_ADMIN,
        solicitud_id=SOLICITUD_A,
    )


def contexto_de_cuenta(usuario_id: UUID) -> ContextoC7:
    """El contexto de una cuenta sin empresa: rol `usuario` y actor `usuario` (rutas U de 07 RF-API-008)."""
    return ContextoC7(
        empresa_id=None,
        usuario_id=usuario_id,
        rol=RolContexto.USUARIO,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
        actor_tipo=ActorTipo.USUARIO,
        solicitud_id=SOLICITUD_A,
    )


def abrir(motor: AsyncEngine, contexto: ContextoC7) -> AbstractAsyncContextManager[AsyncSession]:
    """`sesion_de_plataforma` si el contexto es de plataforma; si no, `sesion_de_empresa`."""
    if contexto.es_plataforma:
        return sesion_de_plataforma(motor, contexto)
    return sesion_de_empresa(motor, contexto)


async def crear_acceso_soporte(motor: AsyncEngine, empresa: EmpresaMinima, alcance: str) -> UUID:
    """El Administrador de `empresa` autoriza directo un acceso de soporte (`_nueva` a `autorizado`, 2 horas); devuelve su id."""
    acceso = uuid4()
    async with abrir(motor, contexto_de(empresa, empresa.administrador_id)) as sesion:
        await sesion.execute(
            text(
                "INSERT INTO abasto.acceso_soporte (id, estado, alcance, motivo, duracion_horas, autorizado_por, autorizado_en, "
                "vence_en) VALUES (:id, 'autorizado', :alcance, 'Revisión de la carga de prueba', 2, :admin, now(), "
                "now() + interval '2 hours')"
            ),
            {"id": acceso, "alcance": alcance, "admin": empresa.administrador_id},
        )
    return acceso


def sqlstate_de(error: pytest.ExceptionInfo[Any]) -> str | None:
    """El SQLSTATE del error de base de datos que envuelve un `DBAPIError` de SQLAlchemy capturado con `pytest.raises`."""
    causa = getattr(error.value, "orig", None)
    estado = getattr(causa, "sqlstate", None)
    return estado if isinstance(estado, str) else None
