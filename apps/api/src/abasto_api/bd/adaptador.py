"""Adaptador único de base de datos (06 RF-ARQ-002.CA3, RF-ARQ-006, RF-SEG-003.CA4).

Es el único módulo de `abasto_api` que crea motores, sesiones o conexiones (`infra.ci.importaciones` lo vigila). Aquí viven la
fábrica de bucle de asyncio, los motores de la API y del trabajador con sus pools y tiempos de espera, la comprobación de rol,
la lectura de la revisión y la lectura de las claves de plataforma, y las sesiones con contexto C7 (`sesion_de_empresa` y
`sesion_de_plataforma`; 06 RF-SEG-003, 07 RF-BD-004). El contexto de empresa se fija por transacción y nunca por sesión: cada
transacción de una sesión parte con `app.fijar_contexto` (evento `after_begin`), con los ocho valores como parámetros enlazados, y
solo este módulo nombra `app.fijar_contexto`. Los tiempos de espera no son datos de contexto (RF-ARQ-006.CA3).

Las funciones de B0 que viven aquí (`verificar_rol`, `revision_actual`, `base_responde`, `leer_claves_plataforma`) abren
conexiones sin fijar contexto porque solo leen catálogos y tablas sin empresa (decisión T2-14).
"""

import asyncio
import re
import sys
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any, Final, Literal
from uuid import UUID

import procrastinate
import psycopg
import psycopg_pool
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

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


ENCOLADO_POOL_MAX = 2
"""Conexiones del pool con que la API encola trabajos: un tamaño técnico del pool, no un umbral de negocio."""


class _PoolQueNoEspera(psycopg_pool.AsyncConnectionPool):
    """Un pool que se abre sin esperar a que haya una conexión.

    `PsycopgConnector.open_async` abre su pool con `wait=True`, y con la base inalcanzable eso bloquea el arranque de la API hasta
    el plazo del pool (30 s) y lo aborta. La API arranca aunque la base no responda (06 RF-BD-027.CA5): el primer encolado es el
    que espera una conexión, y se rinde a los `ESPERA_CONEXION_SEGUNDOS`.
    """

    async def open(self, wait: bool = False, timeout: float = 30.0) -> None:  # noqa: ASYNC109 -- la firma es la de psycopg_pool
        await super().open(wait=False, timeout=timeout)


def crear_conector_de_encolado(config: Configuracion, claves: ClavesPlataforma) -> procrastinate.PsycopgConnector:
    """El conector con que la API encola trabajos: la URL de `abasto_api` y un pool de `ENCOLADO_POOL_MAX` conexiones.

    La API solo encola (revisión `encolado_api`, T7-f): no toma, cierra ni borra trabajos. Los tiempos de espera son los del
    trabajador. `claves` queda en la firma para que el tamaño pueda pasar a una clave sin cambiar a quien lo llama. Abrirlo no
    espera a la base (`_PoolQueNoEspera`).
    """
    return procrastinate.PsycopgConnector(
        pool_factory=_PoolQueNoEspera,
        conninfo=config.bd_api_url.get_secret_value(),
        min_size=1,
        max_size=ENCOLADO_POOL_MAX,
        timeout=ESPERA_CONEXION_SEGUNDOS,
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


ROL_DE_COMANDO: Final = "abasto_migraciones"
"""El único rol con que corre el comando de administración (07 RF-BD-026.CA6): el que salta la RLS y el que la guarda de
`espejo_usuario` deja fijar la marca de super-admin."""


def crear_motor_de_comando(url_migraciones: str) -> AsyncEngine:
    """El motor del comando de administración: una conexión por uso (`NullPool`) con el rol de migraciones.

    Es el único lugar de `abasto_api` que abre esa conexión; la API y el trabajador no lo llaman.
    """
    return create_async_engine(
        url_sqlalchemy(url_migraciones),
        poolclass=NullPool,
        connect_args={"connect_timeout": ESPERA_CONEXION_SEGUNDOS},
    )


async def verificar_rol_de_comando(motor: AsyncEngine) -> None:
    """Lanza `ErrorRolIndebido` si el usuario de sesión de la conexión no es `abasto_migraciones`.

    Se mira `session_user` y no `current_user`: es el rol con que la persona inició la conexión, y el que juzga la guarda de
    la base (`app.espejo_usuario`). Lanza `ErrorConfiguracionBase` o `ErrorBaseInalcanzable` si la base no deja conectar.
    """
    try:
        async with motor.connect() as conexion:
            usuario = (await conexion.execute(text("SELECT session_user"))).scalar_one()
    except _FALLAS_DE_CONEXION as error:
        raise _traducir_falla(error) from error
    if usuario != ROL_DE_COMANDO:
        raise ErrorRolIndebido(f"se esperaba {ROL_DE_COMANDO} y la conexión es {usuario}")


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
    """Clave → valor vigente de las `nombres` que existan, leído con `app.configuracion_vigente` (07 RF-BD-020.CA3)."""
    try:
        async with motor.connect() as conexion:
            filas = await conexion.execute(
                text(
                    "SELECT n, app.configuracion_vigente(n) FROM unnest(CAST(:nombres AS text[])) AS n "
                    "WHERE app.configuracion_vigente(n) IS NOT NULL"
                ),
                {"nombres": list(nombres)},
            )
            return dict(filas.all())
    except _FALLAS_DE_CONEXION as error:
        raise _traducir_falla(error) from error


# --------------------------------------------------------------------------------------------------- contexto C7

TODAS: Final = "todas"
"""Valor de `sucursal_ids` para los roles que ven todas las sucursales (07 RF-BD-004.CA5)."""


class RolContexto(StrEnum):
    """Los ocho roles que admite `app.fijar_contexto` (07 RF-BD-004.CA4)."""

    ADMINISTRADOR = "administrador"
    COMPRADOR = "comprador"
    ENCARGADO_SUCURSAL = "encargado_sucursal"
    SOPORTE_LECTURA = "soporte_lectura"
    SOPORTE_ESCRITURA = "soporte_escritura"
    SISTEMA = "sistema"
    PLATAFORMA = "plataforma"
    USUARIO = "usuario"


class ActorTipo(StrEnum):
    """Quién actúa, para la auditoría (07 RF-BD-004.CA1)."""

    USUARIO = "usuario"
    SUPER_ADMIN = "super_admin"
    SISTEMA = "sistema"
    ABASTIN = "abastin"


class ErrorContexto(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 2 de B1
    """El código pidió una sesión con un contexto que no le corresponde. Error de programación: nunca llega a la persona (500)."""


@dataclass(frozen=True)
class ContextoC7:
    """El contrato C7 (00 §10.2) de una transacción. Las reglas de 07 RF-BD-004.CA4 las juzga solo la base."""

    empresa_id: UUID | None
    usuario_id: UUID | None
    rol: RolContexto
    sucursal_ids: Literal["todas"] | tuple[UUID, ...]
    acceso_soporte_id: UUID | None
    es_plataforma: bool
    actor_tipo: ActorTipo
    solicitud_id: str

    def __post_init__(self) -> None:
        if self.sucursal_ids != TODAS and not (
            isinstance(self.sucursal_ids, tuple) and all(isinstance(s, UUID) for s in self.sucursal_ids)
        ):
            raise ErrorContexto("sucursal_ids debe ser 'todas' o una tupla de UUID")
        if not self.solicitud_id:
            raise ErrorContexto("solicitud_id no puede estar vacío")

    def parametros(self) -> dict[str, object]:
        """Los ocho valores de `app.fijar_contexto`: `rol` y `actor_tipo` como texto y las sucursales como `todas` o `{a,b}`."""
        if self.sucursal_ids == TODAS:
            sucursales = TODAS
        else:
            sucursales = "{" + ",".join(str(s) for s in self.sucursal_ids) + "}"
        return {
            "empresa_id": self.empresa_id,
            "usuario_id": self.usuario_id,
            "rol": str(self.rol),
            "sucursal_ids": sucursales,
            "acceso_soporte_id": self.acceso_soporte_id,
            "es_plataforma": self.es_plataforma,
            "actor_tipo": str(self.actor_tipo),
            "solicitud_id": self.solicitud_id,
        }

    @classmethod
    def de_trabajo(cls, empresa_id: UUID, trabajo_id: int | str, disparado_por: UUID | None) -> ContextoC7:
        """El contexto de un trabajo de una empresa: rol `sistema`, todas las sucursales y actor `sistema` (07 RF-BD-004.CA6)."""
        return cls(
            empresa_id=empresa_id,
            usuario_id=disparado_por,
            rol=RolContexto.SISTEMA,
            sucursal_ids=TODAS,
            acceso_soporte_id=None,
            es_plataforma=False,
            actor_tipo=ActorTipo.SISTEMA,
            solicitud_id=str(trabajo_id),
        )


_FIJAR_CONTEXTO = text(
    "SELECT app.fijar_contexto(CAST(:empresa_id AS uuid), CAST(:usuario_id AS uuid), :rol, :sucursal_ids, "
    "CAST(:acceso_soporte_id AS uuid), :es_plataforma, :actor_tipo, :solicitud_id)"
)
_CONTEXTO_INICIAL = "_abasto_contexto_inicial"
_CONTEXTO_VIGENTE = "_abasto_contexto_vigente"
_ABIERTA_POR = "_abasto_abierta_por"


def _fijar_al_empezar(sesion_sync: Any, transaccion: Any, conexion: Any) -> None:
    """`after_begin`: la primera sentencia de cada transacción de la sesión es `app.fijar_contexto` (decisión T2-7).

    Un `SAVEPOINT` (transacción anidada) sigue en la transacción de la base que ya tiene su contexto: no lo vuelve a fijar, porque
    pisaría lo que `cambiar_contexto_a_sistema` fijó en esa transacción.
    """
    if transaccion.nested:
        return
    inicial: ContextoC7 = sesion_sync.info[_CONTEXTO_INICIAL]
    conexion.execute(_FIJAR_CONTEXTO, inicial.parametros())
    sesion_sync.info[_CONTEXTO_VIGENTE] = inicial


def _volver_al_contexto_inicial(sesion_sync: Any, *_ignorados: Any) -> None:
    """`after_commit` y `after_rollback`: lo que `cambiar_contexto_a_sistema` fijó termina con la transacción (decisión T2-7).

    El cierre o la reversión de un `SAVEPOINT` no termina la transacción de la base: el contexto vigente se conserva.
    """
    if sesion_sync.get_nested_transaction() is not None:
        return
    sesion_sync.info[_CONTEXTO_VIGENTE] = sesion_sync.info[_CONTEXTO_INICIAL]


@asynccontextmanager
async def _abrir(motor: AsyncEngine, contexto: ContextoC7, tipo: str) -> AsyncIterator[AsyncSession]:
    """Una sesión cuyas transacciones parten con el contexto. Admite `commit` intermedio: no usa `sesion.begin()`."""
    sesion = AsyncSession(motor, expire_on_commit=False)
    sesion.info[_CONTEXTO_INICIAL] = contexto
    sesion.info[_CONTEXTO_VIGENTE] = contexto
    sesion.info[_ABIERTA_POR] = tipo
    event.listen(sesion.sync_session, "after_begin", _fijar_al_empezar)
    event.listen(sesion.sync_session, "after_commit", _volver_al_contexto_inicial)
    event.listen(sesion.sync_session, "after_rollback", _volver_al_contexto_inicial)
    try:
        yield sesion
        await sesion.commit()
    except BaseException:
        await sesion.rollback()
        raise
    finally:
        await sesion.close()


@asynccontextmanager
async def sesion_de_empresa(motor: AsyncEngine, contexto: ContextoC7) -> AsyncIterator[AsyncSession]:
    """Sesión con el contexto de una empresa (o, sin empresa, el del rol `usuario`: rutas U de 07 RF-API-008; decisión T2-6)."""
    if contexto.es_plataforma:
        raise ErrorContexto("sesion_de_empresa no abre un contexto de plataforma")
    if contexto.empresa_id is None and contexto.rol is not RolContexto.USUARIO:
        raise ErrorContexto("sin empresa solo se abre el rol usuario")
    async with _abrir(motor, contexto, "empresa") as sesion:
        yield sesion


@asynccontextmanager
async def sesion_de_lectura(motor: AsyncEngine, contexto: ContextoC7) -> AsyncIterator[AsyncSession]:
    """`sesion_de_empresa` en `REPEATABLE READ`: la foto de la base es una sola desde la primera sentencia hasta el final.

    El nivel se fija en las opciones del motor, antes de `app.fijar_contexto`: después de una consulta ya no se puede cambiar.
    SQLAlchemy lo repone cuando la conexión vuelve al pool. Es para leer: una escritura podría fallar por serialización.
    """
    async with sesion_de_empresa(motor.execution_options(isolation_level="REPEATABLE READ"), contexto) as sesion:
        yield sesion


@asynccontextmanager
async def sesion_de_plataforma(motor: AsyncEngine, contexto: ContextoC7) -> AsyncIterator[AsyncSession]:
    """Sesión con el contexto de plataforma (`es_plataforma` y ninguna empresa)."""
    if not contexto.es_plataforma or contexto.empresa_id is not None:
        raise ErrorContexto("sesion_de_plataforma exige es_plataforma y ninguna empresa")
    async with _abrir(motor, contexto, "plataforma") as sesion:
        yield sesion


async def cambiar_contexto_a_sistema(sesion: AsyncSession, empresa_id: UUID) -> ContextoC7:
    """Vuelve a fijar el contexto en la transacción en curso con rol `sistema` y `empresa_id` (07 RF-BD-004.CA7, decisión T2-13).

    Conserva `usuario_id`, `actor_tipo` y `solicitud_id`. Vale hasta el fin de esa transacción: la siguiente vuelve al contexto
    con que se abrió la sesión. Solo `empresas/crear.py` y `equipo/invitaciones.py` (`aceptar_invitacion`) pueden llamarla.
    """
    if sesion.info.get(_ABIERTA_POR) != "empresa":
        raise ErrorContexto("la sesión no la abrió sesion_de_empresa")
    await sesion.connection()  # empieza la transacción si aún no había; el `after_begin` fija primero el contexto inicial
    actual: ContextoC7 = sesion.info[_CONTEXTO_VIGENTE]
    nuevo = replace(
        actual,
        empresa_id=empresa_id,
        rol=RolContexto.SISTEMA,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
    )
    await sesion.execute(_FIJAR_CONTEXTO, nuevo.parametros())
    sesion.info[_CONTEXTO_VIGENTE] = nuevo
    return nuevo


@asynccontextmanager
async def contexto_de_sistema_temporal(sesion: AsyncSession) -> AsyncIterator[ContextoC7]:
    """Escribe como `sistema` en la transacción en curso y, al salir, devuelve el contexto que regía (T9-5).

    Para quien debe dejar filas que la política del rol del emisor no permite (los avisos a otros usuarios) sin abrir una segunda
    transacción: la escritura queda en la del emisor, con sus bloqueos, y se confirma o se deshace con ella. El bloque corre
    dentro de un `SAVEPOINT`: si falla, la base vuelve a su punto, se restablece el contexto anterior y la falla se relanza.
    Solo `avisos/emision.py` la usa; a diferencia de `cambiar_contexto_a_sistema` no deja el rol puesto.
    """
    if sesion.info.get(_ABIERTA_POR) != "empresa":
        raise ErrorContexto("la sesión no la abrió sesion_de_empresa")
    await sesion.connection()
    anterior: ContextoC7 = sesion.info[_CONTEXTO_VIGENTE]
    if anterior.empresa_id is None:
        raise ErrorContexto("el contexto de sistema temporal exige una empresa")
    sistema = replace(
        anterior,
        rol=RolContexto.SISTEMA,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
    )
    await sesion.execute(_FIJAR_CONTEXTO, sistema.parametros())
    sesion.info[_CONTEXTO_VIGENTE] = sistema
    try:
        async with sesion.begin_nested():
            yield sistema
    finally:
        await sesion.execute(_FIJAR_CONTEXTO, anterior.parametros())
        sesion.info[_CONTEXTO_VIGENTE] = anterior


@asynccontextmanager
async def punto_de_guardado(sesion: AsyncSession) -> AsyncIterator[None]:
    """Un `SAVEPOINT` dentro de la transacción en curso: la única vía de `abasto_api` para `begin_nested`
    (`infra.ci.importaciones` marca `.begin_nested(` en cualquier otro módulo).

    No cambia el contexto: sigue rigiendo el de la transacción. Si el bloque falla, vuelve al punto de guardado y relanza.
    """
    async with sesion.begin_nested():
        yield


def contexto_vigente(sesion: AsyncSession) -> ContextoC7:
    """El contexto que rige la transacción en curso de la sesión."""
    if _CONTEXTO_VIGENTE not in sesion.info:
        raise ErrorContexto("la sesión no la abrió el adaptador")
    vigente: ContextoC7 = sesion.info[_CONTEXTO_VIGENTE]
    return vigente
