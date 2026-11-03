"""Utilidades de las pruebas del contexto C7 y de las tablas raíz (Tarea 2 de B1).

Las Tareas 3 y 4 le suman funciones sin cambiar las de aquí. Todos los datos son sintéticos.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from typing import Any
from uuid import UUID

import psycopg

from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto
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
