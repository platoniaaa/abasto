"""Adaptador único de base de datos (06 RF-ARQ-002.CA3, RF-ARQ-006, RF-SEG-003.CA4).

Es el único módulo de `abasto_api` que crea motores, sesiones o conexiones (`infra.ci.importaciones` lo vigila). Aquí viven la
fábrica de bucle de asyncio, los motores de la API y del trabajador con sus pools y tiempos de espera, la comprobación de rol,
la lectura de la revisión y la lectura de las claves de plataforma. El contexto de empresa no se fija en la sesión: los tiempos de
espera no son datos de contexto (RF-ARQ-006.CA3).
"""

import asyncio
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import procrastinate
import psycopg
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from abasto_api.claves import ClavesPlataforma
from abasto_api.config import Configuracion
from abasto_api.url_conexion import url_sqlalchemy as url_sqlalchemy  # una sola copia, en url_conexion; se reexporta tal cual

ESPERA_EN_TRANSACCION = "60s"
"""`idle_in_transaction_session_timeout` de ambos motores: un tiempo de espera, no un umbral de negocio."""
ESPERA_CONEXION_SEGUNDOS = 5
"""`connect_timeout` de ambos motores: sin él psycopg espera 130 s a un host que no contesta."""

_FALLAS_DE_CONEXION = (OSError, OperationalError, InterfaceError, psycopg.OperationalError)

_CLASE_AUTENTICACION = "28"
_BASE_INEXISTENTE = "3D000"
_MENSAJES_DE_CONFIGURACION = re.compile(
    r"authentication failed|role \"[^\"]*\" does not exist|database \"[^\"]*\" does not exist|no pg_hba\.conf entry",
    re.IGNORECASE,
)


def _es_configuracion(error: BaseException) -> bool:
    """`True` si el servidor rechazó la conexión por configuración (autenticación, rol o base inexistentes).

    psycopg no trae el sqlstate cuando la conexión falla al conectar (solo el mensaje del servidor), así que sin sqlstate se
    reconoce por el texto del rechazo. Una falla de red, un plazo vencido o un servidor que arranca no coinciden:
    son reintentables.
    """
    causa = getattr(error, "orig", error)
    sqlstate = getattr(causa, "sqlstate", None)
    if isinstance(sqlstate, str):
        return sqlstate.startswith(_CLASE_AUTENTICACION) or sqlstate == _BASE_INEXISTENTE
    return _MENSAJES_DE_CONFIGURACION.search(str(causa)) is not None


def _traducir_falla(error: BaseException) -> Exception:
    """`ErrorConfiguracionBase` (con el mensaje de la causa) si es configuración; si no, `ErrorBaseInalcanzable`."""
    causa = getattr(error, "orig", error)
    if _es_configuracion(error):
        return ErrorConfiguracionBase(f"La base rechazó la conexión por configuración: {causa}")
    return ErrorBaseInalcanzable(f"La base no responde: {causa}")


def fabrica_de_bucle() -> asyncio.AbstractEventLoop:
    """`SelectorEventLoop` en Windows (psycopg async no funciona con el `ProactorEventLoop`) y el bucle normal en el resto.

    Todo `asyncio.run` del proyecto usa `loop_factory=fabrica_de_bucle`, y todo `TestClient` se crea con
    `backend_options={"loop_factory": fabrica_de_bucle}`.
    """
    if sys.platform == "win32":
        return asyncio.SelectorEventLoop()
    return asyncio.new_event_loop()


class ErrorRolIndebido(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 9
    """La conexión no usa el rol esperado, o el rol salta la RLS o es dueño de tablas."""


class ErrorBaseInalcanzable(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 9
    """No se pudo hablar con la base (pausada, red caída, pooler frío). No es un error de configuración: se reintenta."""


class ErrorConfiguracionBase(Exception):  # noqa: N818 -- no es un fallo transitorio: reintentar no lo arregla
    """La base respondió y rechazó la conexión por configuración: contraseña errónea, rol o base inexistentes, acceso denegado.

    No es reintentable. Conserva el mensaje del servidor para que quien opera vea qué corregir.
    """


@dataclass(frozen=True)
class Motores:
    """Un motor por pieza: cada una con su rol, su pool y su cadena de conexión."""

    api: AsyncEngine
    trabajador: AsyncEngine


def _con_tiempos(motor: AsyncEngine, sentencias: Sequence[str]) -> AsyncEngine:
    @event.listens_for(motor.sync_engine, "connect")
    def _al_conectar(conexion: Any, _registro: Any) -> None:
        cursor = conexion.cursor()
        try:
            for sentencia in sentencias:
                cursor.execute(sentencia)
        finally:
            cursor.close()
        conexion.commit()  # un SET dentro de una transacción abierta se perdería con el primer rollback del pool

    return motor


def crear_motores(config: Configuracion, claves: ClavesPlataforma) -> Motores:
    """Los motores de la API y del trabajador, con `pool_size` por pieza, sin sobrecupo y con sus tiempos de espera."""
    espera_api = f"SET statement_timeout = '{claves.bd_timeout_api_segundos}s'"
    espera_transaccion = f"SET idle_in_transaction_session_timeout = '{ESPERA_EN_TRANSACCION}'"
    api = create_async_engine(
        url_sqlalchemy(config.bd_api_url.get_secret_value()),
        pool_size=claves.bd_pool_api_max,
        max_overflow=0,
        pool_pre_ping=True,
        connect_args={"connect_timeout": ESPERA_CONEXION_SEGUNDOS},
    )
    trabajador = create_async_engine(
        url_sqlalchemy(config.bd_trabajador_url.get_secret_value()),
        pool_size=claves.bd_pool_trabajador_max,
        max_overflow=0,
        pool_pre_ping=True,
        connect_args={"connect_timeout": ESPERA_CONEXION_SEGUNDOS},
    )
    return Motores(
        api=_con_tiempos(api, [espera_api, espera_transaccion]),
        trabajador=_con_tiempos(trabajador, [espera_transaccion]),
    )


async def _fijar_ruta_de_procrastinate(conexion: psycopg.AsyncConnection[Any]) -> None:
    """`configure` del pool de Procrastinate: sus objetos viven en `procrastinate` y su SQL no los califica."""
    await conexion.execute("SET search_path TO procrastinate, pg_catalog")
    await conexion.commit()  # un SET dentro de una transacción abierta se perdería con el primer rollback del pool


def crear_conector_procrastinate(config: Configuracion, claves: ClavesPlataforma) -> procrastinate.PsycopgConnector:
    """El conector de Procrastinate con la URL de `abasto_worker` y un pool de `bd_pool_trabajador_max` conexiones.

    Es el único lugar de `abasto_api` que abre conexiones para la cola. El pool fija `search_path` a `procrastinate`, y las
    conexiones llevan los mismos tiempos de espera que las del motor del trabajador.
    """
    return procrastinate.PsycopgConnector(
        conninfo=config.bd_trabajador_url.get_secret_value(),
        max_size=claves.bd_pool_trabajador_max,
        kwargs={
            "connect_timeout": ESPERA_CONEXION_SEGUNDOS,
            "options": f"-c idle_in_transaction_session_timeout={ESPERA_EN_TRANSACCION}",
        },
        configure=_fijar_ruta_de_procrastinate,
    )


ROLES_PRIVILEGIADOS = ("abasto_owner", "abasto_migraciones", "abasto_puerta", "abasto_respaldo")
"""Roles de los que la API y el trabajador no pueden ser miembros: con `SET ROLE` tendrían su propiedad, bypass o lectura."""

_MEMBRESIAS_INDEBIDAS = text(
    """
    WITH RECURSIVE grupos (oid) AS (
        SELECT m.roleid FROM pg_auth_members m JOIN pg_roles yo ON yo.oid = m.member WHERE yo.rolname = current_user
        UNION
        SELECT m.roleid FROM pg_auth_members m JOIN grupos g ON g.oid = m.member
    )
    SELECT r.rolname FROM grupos g JOIN pg_roles r ON r.oid = g.oid
     WHERE r.rolname = ANY(:privilegiados) OR r.rolsuper OR r.rolbypassrls
     ORDER BY 1
    """
)


async def verificar_rol(motor: AsyncEngine, rol_esperado: str) -> None:
    """Comprueba que la conexión usa `rol_esperado`, que ese rol no salta la RLS, que no es dueño de tablas de `abasto` y que no
    es miembro, directo o indirecto, de un rol privilegiado (`ROLES_PRIVILEGIADOS`) ni de uno que salte la RLS.

    Salta la RLS un rol con `BYPASSRLS` y también un superusuario, aunque su `rolbypassrls` sea falso. Lanza `ErrorRolIndebido`
    si no, `ErrorConfiguracionBase` si la base rechaza la conexión por configuración y `ErrorBaseInalcanzable` si la base no
    responde.
    """
    try:
        async with motor.connect() as conexion:
            usuario, salta_rls = (
                await conexion.execute(
                    text("SELECT rolname, rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user")
                )
            ).one()
            tablas = (
                (
                    await conexion.execute(
                        text(
                            "SELECT tablename FROM pg_tables WHERE schemaname = 'abasto' AND tableowner = current_user ORDER BY 1"
                        )
                    )
                )
                .scalars()
                .all()
            )
            grupos = (await conexion.execute(_MEMBRESIAS_INDEBIDAS, {"privilegiados": list(ROLES_PRIVILEGIADOS)})).scalars().all()
    except _FALLAS_DE_CONEXION as error:
        raise _traducir_falla(error) from error
    if usuario != rol_esperado:
        raise ErrorRolIndebido(f"se esperaba {rol_esperado} y la conexión es {usuario}")
    if salta_rls:
        raise ErrorRolIndebido(f"el rol {usuario} salta la seguridad por filas (BYPASSRLS o superusuario)")
    if tablas:
        raise ErrorRolIndebido(f"el rol {usuario} es dueño de abasto.{tablas[0]}")
    if grupos:
        raise ErrorRolIndebido(f"el rol {usuario} es miembro de {grupos[0]}, que es privilegiado o salta la seguridad por filas")


async def revision_actual(motor: AsyncEngine) -> str | None:
    """La revisión de Alembic que tiene la base, o `None` si no hay tabla de versión o está vacía."""
    try:
        async with motor.connect() as conexion:
            existe = (await conexion.execute(text("SELECT to_regclass('abasto.alembic_version') IS NOT NULL"))).scalar_one()
            if not existe:
                return None
            fila = (await conexion.execute(text("SELECT version_num FROM abasto.alembic_version"))).first()
    except _FALLAS_DE_CONEXION as error:
        raise _traducir_falla(error) from error
    return None if fila is None else str(fila[0])


async def base_responde(motor: AsyncEngine) -> bool:
    """`True` si la base contesta un `SELECT 1`; cualquier falla de conexión o de consulta es `False`."""
    try:
        async with motor.connect() as conexion:
            await conexion.execute(text("SELECT 1"))
    except (*_FALLAS_DE_CONEXION, DBAPIError):
        return False
    return True


async def leer_claves_plataforma(motor: AsyncEngine, nombres: Sequence[str]) -> dict[str, object]:
    """Clave → valor vigente (la fila de mayor `vigente_desde` que no sea futura) de las `nombres` que existan."""
    try:
        async with motor.connect() as conexion:
            filas = await conexion.execute(
                text(
                    "SELECT DISTINCT ON (clave) clave, valor FROM abasto.configuracion_plataforma "
                    "WHERE clave = ANY(:nombres) AND vigente_desde <= now() ORDER BY clave, vigente_desde DESC"
                ),
                {"nombres": list(nombres)},
            )
            return dict(filas.all())
    except _FALLAS_DE_CONEXION as error:
        raise _traducir_falla(error) from error
