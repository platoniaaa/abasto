"""Fixtures de base de datos de las pruebas de la API (06 RF-ARQ-011: el ambiente local trae su propio PostgreSQL).

También corre como `xfail` las pruebas en cuarentena vigente (06 RF-PRU-006.CA5).

Con `BD_OBJETIVO_URL` (una URL de `abasto_migraciones`, que arma `infra/ci/compatibilidad_anterior.py`; 06 RF-PRU-008.CA3 y
RF-ARQ-012.CA3), `base_migrada` es esa base: no la crea, no la migra ni la borra, y se deseleccionan las pruebas `objetos_rotos`.
Si la URL no es del clúster local (`127.0.0.1`), `conexion_migrada` se conecta directo a ella y solo corren las pruebas
`esquema_vigente`, que únicamente la leen.
"""

import asyncio
import contextlib
import json
import os
import secrets
import uuid
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import ExitStack
from datetime import date
from typing import Any, LiteralString

import httpx
import psycopg
import psycopg.sql
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from utiles_api import cliente_de
from utiles_auth import ORIGEN_PRUEBA, EmisorDeTokens, MundoAuth, RelojFalso, ServidorJwks, montar_mundo
from utiles_bd import (  # noqa: F401 -- la fixture `migraciones_con_revision_que_falla` se registra al importarla
    RolTemporal,
    UrlsBase,
    config_hacia,
    es_url_local,
    migraciones_con_revision_que_falla,
    urls_base,
    urls_de_base_objetivo,
)
from utiles_contexto import EMPRESA_A, EMPRESA_B, sembrar_raices
from utiles_monitoreo import (
    DSN_DE_PRUEBA,
    DSN_INALCANZABLE,
    ClienteCapturado,
    apagar_sentry,
    cliente_sin_relanzar,
    iniciar_con_transporte_en_memoria,
)
from utiles_planes import ClienteC6, EntornoC6

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.autenticacion.token import ESPERA_JWKS_SEGUNDOS, VerificadorToken
from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import Motores, crear_motores
from abasto_api.claves import ClavesPlataforma
from abasto_api.config import Configuracion, cargar_configuracion
from abasto_api.registros import configurar_registros
from infra.ci.cuarentena import marcar_cuarentenas_vigentes
from infra.local.bd_local import (
    aplicar_migraciones,
    bajar_migraciones,
    borrar_base,
    crear_base,
    url_con_puerto,
    url_de_rol,
)
from infra.local.scram import verificador_scram
from infra.rutas import RAIZ_REPO


def _url_objetivo() -> str | None:
    """`BD_OBJETIVO_URL` si está definida y no vacía."""
    return os.environ.get("BD_OBJETIVO_URL") or None


def _deseleccionar(items: list[pytest.Item], descartar: Callable[[pytest.Item], bool]) -> None:
    descartadas = [item for item in items if descartar(item)]
    if descartadas:
        descartadas[0].config.hook.pytest_deselected(items=descartadas)
        items[:] = [item for item in items if not descartar(item)]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Una prueba en `cuarentena` vigente se corre como `xfail(strict=False)`; vencida, corre y falla de verdad.

    Con `BD_OBJETIVO_URL` se deseleccionan las pruebas `objetos_rotos` y, si la base no es local, todas las que no sean
    `esquema_vigente`.
    """
    marcar_cuarentenas_vigentes(items, date.today())
    objetivo = _url_objetivo()
    if objetivo is not None:
        solo_esquema_vigente = not es_url_local(objetivo)
        _deseleccionar(
            items,
            lambda item: (
                item.get_closest_marker("objetos_rotos") is not None
                or (solo_esquema_vigente and item.get_closest_marker("esquema_vigente") is None)
            ),
        )


@pytest.fixture
def base_vacia(conexion_admin: psycopg.Connection[Any]) -> Iterator[UrlsBase]:
    """Una base `abasto_prueba_<hex8>` nueva y vacía, con los roles del clúster; se borra al terminar la prueba."""
    nombre = f"abasto_prueba_{uuid.uuid4().hex[:8]}"
    url_admin = os.environ["BD_ADMIN_URL"]
    crear_base(url_admin, nombre)
    try:
        yield urls_base(nombre)
    finally:
        borrar_base(url_admin, nombre)


def _nombre_nuevo(prefijo: str) -> str:
    return f"{prefijo}_{uuid.uuid4().hex[:8]}"


_OBJETIVO = _url_objetivo()
_OBJETIVO_REMOTO = _OBJETIVO is not None and not es_url_local(_OBJETIVO)
"""Con `BD_OBJETIVO_URL` de un ambiente remoto no hay clúster local: las bases de sesión no piden `conexion_admin`."""

if _OBJETIVO_REMOTO:

    @pytest.fixture(scope="session")
    def base_migrada() -> UrlsBase:
        """La base remota de `BD_OBJETIVO_URL`, ya migrada por quien la preparó: aquí no se crea, no se migra y no se borra."""
        assert _OBJETIVO is not None
        return urls_de_base_objetivo(_OBJETIVO)

    @pytest.fixture(scope="session")
    def base_de_lectura(base_migrada: UrlsBase) -> UrlsBase:
        """Con `BD_OBJETIVO_URL` remota no hay copia: es esa misma base, que solo se lee."""
        return base_migrada

else:

    @pytest.fixture(scope="session")
    def base_migrada(conexion_admin: psycopg.Connection[Any]) -> Iterator[UrlsBase]:
        """Plantilla `abasto_plantilla_<hex8>`, migrada a la cabeza una sola vez por sesión, y sus URL.

        Nadie vuelve a conectarse a ella: PostgreSQL no copia una base con conexiones abiertas, y de ella salen
        `base_desechable` y `conexion_migrada`. Para leer o escribir, usa esas dos. Declara `conexion_admin` para que pytest la
        borre antes de cerrar esa conexión (y de detener el clúster, si lo levantó).

        Con `BD_OBJETIVO_URL` local la plantilla es esa base, ya migrada por quien la preparó: aquí no se crea, no se migra y
        no se borra.
        """
        if _OBJETIVO is not None:
            yield urls_de_base_objetivo(_OBJETIVO)
            return
        nombre = _nombre_nuevo("abasto_plantilla")
        url_admin = os.environ["BD_ADMIN_URL"]
        crear_base(url_admin, nombre)
        try:
            urls = urls_base(nombre)
            aplicar_migraciones(urls.migraciones)
            yield urls
        finally:
            borrar_base(url_admin, nombre)

    @pytest.fixture(scope="session")
    def base_de_lectura(base_migrada: UrlsBase, conexion_admin: psycopg.Connection[Any]) -> Iterator[UrlsBase]:
        """Una copia `abasto_lectura_<hex8>` de la plantilla migrada, compartida por toda la sesión, para conectarse a ella.

        Las conexiones a la plantilla impedirían copiarla, así que `conexion_migrada` y `motores_migrados` usan esta copia.
        Declara `conexion_admin` por la misma razón que `base_migrada`.
        """
        nombre = _nombre_nuevo("abasto_lectura")
        url_admin = os.environ["BD_ADMIN_URL"]
        crear_base(url_admin, nombre, plantilla=base_migrada.nombre)
        try:
            yield urls_base(nombre)
        finally:
            borrar_base(url_admin, nombre)


@pytest.fixture
def base_desechable(base_migrada: UrlsBase, conexion_admin: psycopg.Connection[Any]) -> Iterator[UrlsBase]:
    """Una copia `abasto_prueba_<hex8>` de la plantilla migrada, para la prueba que la modifica; se borra al terminar."""
    nombre = _nombre_nuevo("abasto_prueba")
    url_admin = os.environ["BD_ADMIN_URL"]
    crear_base(url_admin, nombre, plantilla=base_migrada.nombre)
    try:
        yield urls_base(nombre)
    finally:
        borrar_base(url_admin, nombre)


@pytest.fixture(scope="session")
def conexion_migrada(base_de_lectura: UrlsBase) -> Iterator[psycopg.Connection[Any]]:
    """Conexión de lectura al esquema migrado: `abasto_migraciones`, en autocommit y con `default_transaction_read_only = on`.

    Es la base `base_de_lectura`. En autocommit, un error esperado (una violación de CHECK, por ejemplo) no deja abortada la
    transacción de las pruebas que vienen después; y en solo lectura, una prueba que escriba falla en vez de contaminar a las
    demás. Las pruebas que escriben usan `conexion_desechable`. Con `BD_OBJETIVO_URL` remota se conecta directo a esa base,
    también en solo lectura.
    """
    with psycopg.connect(base_de_lectura.migraciones, autocommit=True) as conexion:
        conexion.execute("SET default_transaction_read_only = on")
        yield conexion


@pytest.fixture(scope="session")
def config_migrada(base_de_lectura: UrlsBase) -> Configuracion:
    """Una `Configuracion` local cuyas URL de la API y del trabajador apuntan a la base migrada de lectura."""
    return cargar_configuracion(
        {
            "ABASTO_AMBIENTE": "local",
            "ABASTO_VERSION": "prueba",
            "BD_API_URL": base_de_lectura.api,
            "BD_TRABAJADOR_URL": base_de_lectura.trabajador,
            "CURSOR_CLAVE_HMAC": secrets.token_urlsafe(32),
            "ABASTO_WEB_ORIGEN": ORIGEN_PRUEBA,
            "ABASTO_WEB_JWKS_URL": f"{ORIGEN_PRUEBA}/api/auth/jwks",
        }
    )


@pytest.fixture(scope="session")
async def motores_migrados(config_migrada: Configuracion) -> AsyncIterator[Motores]:
    """Los motores de la API y del trabajador hacia la base migrada; al terminar se cierran los dos pools."""
    motores = crear_motores(config_migrada, ClavesPlataforma.por_defecto())
    try:
        yield motores
    finally:
        await motores.api.dispose()
        await motores.trabajador.dispose()


@pytest.fixture
async def motores_desechables(config_migrada: Configuracion, base_desechable: UrlsBase) -> AsyncIterator[Motores]:
    """Los motores de la API y del trabajador hacia `base_desechable`; al terminar la prueba se cierran los dos pools.

    Es por prueba y distinta de `motores_de_una_conexion` (Tarea 2). La base desechable se puede modificar: sirve para pruebas que
    revocan un privilegio o siembran con `conexion_desechable` y luego miran lo que ve cada rol.
    """
    motores = crear_motores(config_hacia(config_migrada, base_desechable), ClavesPlataforma.por_defecto())
    try:
        yield motores
    finally:
        await motores.api.dispose()
        await motores.trabajador.dispose()


@pytest.fixture
def rol_temporal_dueno(base_desechable: UrlsBase, conexion_admin: psycopg.Connection[Any]) -> Iterator[RolTemporal]:
    """Un rol de inicio de sesión temporal, dueño de `abasto.demo` en `base_desechable`; se borra al terminar la prueba."""
    nombre = _nombre_nuevo("abasto_dueno_prueba")
    clave = secrets.token_urlsafe(24)
    # A PostgreSQL solo llega el verificador SCRAM, nunca la clave en claro.
    conexion_admin.execute(
        psycopg.sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
            psycopg.sql.Identifier(nombre), psycopg.sql.Literal(verificador_scram(clave))
        )
    )
    try:
        with psycopg.connect(base_desechable.admin, autocommit=True) as conexion:
            rol = psycopg.sql.Identifier(nombre)
            conexion.execute(psycopg.sql.SQL("GRANT USAGE, CREATE ON SCHEMA abasto TO {}").format(rol))
            conexion.execute("CREATE TABLE abasto.demo (id integer)")
            conexion.execute(psycopg.sql.SQL("ALTER TABLE abasto.demo OWNER TO {}").format(rol))
        yield RolTemporal(
            nombre=nombre, url=url_de_rol(nombre, clave, os.environ["BD_HOST"], os.environ["BD_PUERTO"], base_desechable.nombre)
        )
    finally:
        with psycopg.connect(base_desechable.admin, autocommit=True) as conexion:
            conexion.execute(psycopg.sql.SQL("DROP OWNED BY {}").format(psycopg.sql.Identifier(nombre)))
        conexion_admin.execute(psycopg.sql.SQL("DROP ROLE {}").format(psycopg.sql.Identifier(nombre)))


@pytest.fixture
def rol_con_sesion(base_desechable: UrlsBase, conexion_admin: psycopg.Connection[Any]) -> Iterator[Callable[..., RolTemporal]]:
    """Fábrica de roles temporales: `crear("LOGIN SUPERUSER", miembro_de=("abasto_owner",))`.

    Cada rol nace con las `opciones` (atributos de `CREATE ROLE`, fijos en la prueba) y con membresía en los roles de
    `miembro_de`; su URL apunta a `base_desechable`. Al terminar la prueba se borran todos, con lo que posean.
    """
    creados: list[str] = []

    def crear(opciones: LiteralString = "LOGIN", *, miembro_de: tuple[str, ...] = ()) -> RolTemporal:
        nombre = _nombre_nuevo("abasto_rol_prueba")
        clave = secrets.token_urlsafe(24)
        rol = psycopg.sql.Identifier(nombre)
        creados.append(nombre)
        conexion_admin.execute(
            psycopg.sql.SQL("CREATE ROLE {} " + opciones + " PASSWORD {}").format(
                rol, psycopg.sql.Literal(verificador_scram(clave))
            )
        )
        for grupo in miembro_de:
            conexion_admin.execute(psycopg.sql.SQL("GRANT {} TO {}").format(psycopg.sql.Identifier(grupo), rol))
        return RolTemporal(
            nombre=nombre, url=url_de_rol(nombre, clave, os.environ["BD_HOST"], os.environ["BD_PUERTO"], base_desechable.nombre)
        )

    try:
        yield crear
    finally:
        for nombre in reversed(creados):
            rol = psycopg.sql.Identifier(nombre)
            with psycopg.connect(base_desechable.admin, autocommit=True) as conexion:
                conexion.execute(psycopg.sql.SQL("DROP OWNED BY {}").format(rol))
            conexion_admin.execute(psycopg.sql.SQL("DROP ROLE {}").format(rol))


@pytest.fixture
def conexion_desechable(base_desechable: UrlsBase) -> Iterator[psycopg.Connection[Any]]:
    """Conexión de `postgres` (superusuario, en autocommit) a `base_desechable`: para crear tablas y modificar el esquema."""
    with psycopg.connect(base_desechable.admin, autocommit=True) as conexion:
        yield conexion


@pytest.fixture
def cliente_migrado(config_migrada: Configuracion) -> Iterator[TestClient]:
    """Un cliente de pruebas (con lifespan) de la aplicación contra la base migrada a la cabeza."""
    with cliente_de(crear_aplicacion(config_migrada)) as cliente:
        yield cliente


@pytest.fixture
def cliente_atrasado(config_migrada: Configuracion, base_desechable: UrlsBase) -> Iterator[TestClient]:
    """Un cliente cuya base desechable quedó una revisión por debajo de la cabeza (el código es más nuevo que la base)."""
    bajar_migraciones(base_desechable.migraciones, "-1")
    with cliente_de(crear_aplicacion(config_hacia(config_migrada, base_desechable))) as cliente:
        yield cliente


@pytest.fixture
def cliente_adelantado(
    config_migrada: Configuracion, base_desechable: UrlsBase, conexion_desechable: psycopg.Connection[Any]
) -> Iterator[TestClient]:
    """Un cliente cuya base desechable tiene una revisión que el código no conoce (`ffffffffffff`): el código es más antiguo."""
    conexion_desechable.execute("UPDATE abasto.alembic_version SET version_num = 'ffffffffffff'")
    with cliente_de(crear_aplicacion(config_hacia(config_migrada, base_desechable))) as cliente:
        yield cliente


@pytest.fixture
def config_puerto_cerrado(config_migrada: Configuracion) -> Configuracion:
    """Una `Configuracion` cuyas URL apuntan a `127.0.0.1:1`, donde nadie escucha: la base está inalcanzable."""
    return config_migrada.model_copy(
        update={
            "bd_api_url": SecretStr(url_con_puerto(config_migrada.bd_api_url.get_secret_value(), 1)),
            "bd_trabajador_url": SecretStr(url_con_puerto(config_migrada.bd_trabajador_url.get_secret_value(), 1)),
        }
    )


@pytest.fixture
def config_api_con_rol_worker(config_migrada: Configuracion) -> Configuracion:
    """Una `Configuracion` cuya URL de la API se conecta con `abasto_worker`: el rol equivocado para esa pieza."""
    return config_migrada.model_copy(update={"bd_api_url": config_migrada.bd_trabajador_url})


@pytest.fixture
def config_trabajador_con_rol_api(config_migrada: Configuracion) -> Configuracion:
    """Una `Configuracion` cuya URL del trabajador se conecta con `abasto_api` (rol equivocado) y con el trabajador en proceso."""
    return config_migrada.model_copy(update={"bd_trabajador_url": config_migrada.bd_api_url, "trabajador_en_proceso": True})


_URL_VERIFICADA = "?sslmode=verify-full&sslrootcert=infra/certificados/supabase-pruebas.crt"


@pytest.fixture
def config_pruebas() -> Configuracion:
    """Una `Configuracion` del ambiente `pruebas` con DSN de Sentry, sin base: para probar el registro y el monitoreo."""
    return cargar_configuracion(
        {
            "ABASTO_AMBIENTE": "pruebas",
            "ABASTO_VERSION": "1a2b3c4d",
            "BD_API_URL": f"postgresql://abasto_api:x@127.0.0.1:5432/abasto{_URL_VERIFICADA}",
            "BD_TRABAJADOR_URL": f"postgresql://abasto_worker:x@127.0.0.1:5432/abasto{_URL_VERIFICADA}",
            "CURSOR_CLAVE_HMAC": secrets.token_urlsafe(32),
            "ABASTO_ENLACES_CLAVE": secrets.token_urlsafe(32),
            "SENTRY_DSN_API": DSN_DE_PRUEBA,
            "ABASTO_WEB_ORIGEN": "https://web.abasto.test",
            "ABASTO_WEB_JWKS_URL": "https://web.abasto.test/api/auth/jwks",
        },
        ruta_ejemplo=RAIZ_REPO / "no-existe.env",
    )


@pytest.fixture
def config_dsn_inalcanzable(config_migrada: Configuracion) -> Iterator[Configuracion]:
    """`config_migrada` con un DSN de Sentry cuyo servidor no responde (`127.0.0.1:1`); apaga el SDK al terminar."""
    yield config_migrada.model_copy(update={"sentry_dsn": SecretStr(DSN_INALCANZABLE)})
    apagar_sentry()


@pytest.fixture
def capturar_lineas(capsys: pytest.CaptureFixture[str], config_pruebas: Configuracion) -> Callable[[], list[dict[str, Any]]]:
    """Función que devuelve, ya interpretadas, todas las líneas JSON de registro emitidas desde que corre la prueba."""
    configurar_registros(config_pruebas)
    emitidas: list[dict[str, Any]] = []

    def lineas() -> list[dict[str, Any]]:
        emitidas.extend(json.loads(linea) for linea in capsys.readouterr().out.splitlines() if linea.startswith("{"))
        return emitidas

    return lineas


@pytest.fixture
def eventos_sentry(monkeypatch: pytest.MonkeyPatch, config_pruebas: Configuracion) -> Iterator[list[dict[str, Any]]]:
    """Inicia el monitoreo con un transporte en memoria (los eventos ya limpios) y lo apaga al terminar."""
    try:
        yield iniciar_con_transporte_en_memoria(monkeypatch, config_pruebas)
    finally:
        apagar_sentry()


@pytest.fixture
def cliente_con_sentry_capturado(monkeypatch: pytest.MonkeyPatch, config_migrada: Configuracion) -> Iterator[ClienteCapturado]:
    """Un `cliente_migrado` con Sentry en memoria (`.eventos`) y la ruta `/prueba/explota`, que lanza un error no previsto."""
    config = config_migrada.model_copy(update={"sentry_dsn": SecretStr(DSN_DE_PRUEBA)})
    eventos = iniciar_con_transporte_en_memoria(monkeypatch, config)
    app = crear_aplicacion(config)

    @app.get("/prueba/explota")
    async def explota() -> None:
        raise RuntimeError("falla con ana@abasto.test")

    try:
        with cliente_sin_relanzar(app) as cliente:
            cliente.eventos = eventos
            yield cliente
    finally:
        apagar_sentry()


@pytest.fixture
def raices(base_desechable: UrlsBase) -> None:
    """Siembra, como `postgres`, los tres usuarios y las empresas A y B de `utiles_contexto` en `base_desechable`."""
    sembrar_raices(base_desechable.admin)


@pytest.fixture
def conexion_api(base_desechable: UrlsBase, raices: None) -> Iterator[psycopg.Connection[Any]]:
    """Conexión psycopg como `abasto_api` a `base_desechable`, en autocommit, con las raíces ya sembradas."""
    with psycopg.connect(base_desechable.api, autocommit=True) as conexion:
        yield conexion


@pytest.fixture
def conexion_worker(base_desechable: UrlsBase, raices: None) -> Iterator[psycopg.Connection[Any]]:
    """Conexión psycopg como `abasto_worker` a `base_desechable`, en autocommit, con las raíces ya sembradas."""
    with psycopg.connect(base_desechable.trabajador, autocommit=True) as conexion:
        yield conexion


@pytest.fixture
async def motores_de_una_conexion(config_migrada: Configuracion, base_desechable: UrlsBase) -> AsyncIterator[Motores]:
    """Los motores hacia `base_desechable` con un pool de una sola conexión cada uno; al terminar se cierran los dos pools.

    Con una conexión, la transacción siguiente de una prueba reutiliza la del contexto anterior: así se ve si algo sobrevivió.
    """
    claves = ClavesPlataforma.por_defecto().con_valores({"bd_pool_api_max": 1, "bd_pool_trabajador_max": 1})
    motores = crear_motores(config_hacia(config_migrada, base_desechable), claves)
    try:
        yield motores
    finally:
        await motores.api.dispose()
        await motores.trabajador.dispose()


@pytest.fixture
def tabla_demo_de_empresa(conexion_desechable: psycopg.Connection[Any], raices: None) -> None:
    """La tabla [T] `abasto.demo_t`, con una fila de la empresa A y una de la B."""
    conexion_desechable.execute(
        """
        CREATE TABLE abasto.demo_t (id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL DEFAULT app.empresa_actual() REFERENCES abasto.empresa (id), nota text);
        ALTER TABLE abasto.demo_t ENABLE ROW LEVEL SECURITY;
        ALTER TABLE abasto.demo_t FORCE ROW LEVEL SECURITY;
        CREATE POLICY demo_t_empresa ON abasto.demo_t FOR ALL TO abasto_api, abasto_worker
            USING (empresa_id = (SELECT app.empresa_actual())) WITH CHECK (empresa_id = (SELECT app.empresa_actual()));
        GRANT SELECT, INSERT, UPDATE, DELETE ON abasto.demo_t TO abasto_api, abasto_worker
        """
    )
    conexion_desechable.execute(
        "INSERT INTO abasto.demo_t (empresa_id, nota) VALUES (%s, 'a'), (%s, 'b')", (EMPRESA_A, EMPRESA_B)
    )


@pytest.fixture
def reloj_falso() -> RelojFalso:
    """Un reloj monótono que avanza solo cuando la prueba lo pide (Tarea 8 de B1)."""
    return RelojFalso()


@pytest.fixture
def emisor_de_tokens() -> EmisorDeTokens:
    """Claves Ed25519 de prueba y el emisor de tokens como los emite la web."""
    return EmisorDeTokens()


@pytest.fixture
def servidor_jwks(emisor_de_tokens: EmisorDeTokens) -> Iterator[ServidorJwks]:
    """Un servidor local que sirve el JWKS del emisor en `127.0.0.1` (puerto libre)."""
    servidor = ServidorJwks(emisor_de_tokens)
    try:
        yield servidor
    finally:
        servidor.cerrar()


@pytest.fixture
async def verificador(servidor_jwks: ServidorJwks, reloj_falso: RelojFalso) -> AsyncIterator[VerificadorToken]:
    """Un `VerificadorToken` hacia `servidor_jwks`, con `reloj_falso` y el emisor de las pruebas (`http://localhost:3000`)."""
    async with httpx.AsyncClient(timeout=ESPERA_JWKS_SEGUNDOS) as cliente:
        yield VerificadorToken(servidor_jwks.url, ORIGEN_PRUEBA, cliente, reloj_falso)


@pytest.fixture
def mundo_auth(
    base_desechable: UrlsBase,
    config_migrada: Configuracion,
    emisor_de_tokens: EmisorDeTokens,
    servidor_jwks: ServidorJwks,
    reloj_falso: RelojFalso,
) -> Iterator[MundoAuth]:
    """Una base desechable, la API hacia ella con el JWKS local y el reloj falso, y la empresa "Ferretería Prueba Uno SpA" con sus
    actores (se crean al usarlos). Las rutas de prueba (`/api/v1/pruebas_auth` y `/api/v1/plataforma/pruebas`) están montadas."""
    with ExitStack() as pila:
        admin, auth, migraciones = (
            pila.enter_context(psycopg.connect(url, autocommit=True))
            for url in (base_desechable.admin, base_desechable.auth, base_desechable.migraciones)
        )
        app, cliente = montar_mundo(config_hacia(config_migrada, base_desechable), emisor_de_tokens, servidor_jwks, reloj_falso)
        cliente = pila.enter_context(cliente)
        yield MundoAuth(
            base=base_desechable,
            app=app,
            cliente=cliente,
            emisor=emisor_de_tokens,
            reloj=reloj_falso,
            admin=admin,
            auth=auth,
            migraciones=migraciones,
        )


@pytest.fixture
def transacciones(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, uuid.UUID | None]]:
    """Anota `(rol, empresa_id)` de cada transacción que abren `sesion_de_empresa` y `sesion_de_plataforma` mientras corre la
    prueba (el adaptador se espía como atributo del módulo)."""
    abiertas: list[tuple[str, uuid.UUID | None]] = []
    de_empresa, de_plataforma = adaptador.sesion_de_empresa, adaptador.sesion_de_plataforma

    def espia_de_empresa(motor: Any, contexto: Any) -> Any:
        abiertas.append((contexto.rol.value, contexto.empresa_id))
        return de_empresa(motor, contexto)

    def espia_de_plataforma(motor: Any, contexto: Any) -> Any:
        abiertas.append((contexto.rol.value, contexto.empresa_id))
        return de_plataforma(motor, contexto)

    monkeypatch.setattr(adaptador, "sesion_de_empresa", espia_de_empresa)
    monkeypatch.setattr(adaptador, "sesion_de_plataforma", espia_de_plataforma)
    return abiertas


def _cerrar_motores(motores: Motores) -> None:
    """Cierra los pools de los dos motores en un bucle nuevo; si el bucle de la prueba ya terminó, no es un error."""

    async def cerrar() -> None:
        await motores.api.dispose()
        await motores.trabajador.dispose()

    with contextlib.suppress(Exception), asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
        ejecutor.run(cerrar())


@pytest.fixture
def entorno_c6(config_migrada: Configuracion, base_desechable: UrlsBase) -> Iterator[EntornoC6]:
    """Una base desechable por prueba y los motores hacia ella (`.base`, `.motores`, `.pids`); se cierran al terminar.

    Es síncrona para que sirva a pruebas síncronas (con `TestClient`) y asíncronas (que usan `.motores` en su bucle).
    """
    motores = crear_motores(config_hacia(config_migrada, base_desechable), ClavesPlataforma.por_defecto())
    try:
        yield EntornoC6(base=base_desechable, motores=motores, pids=[])
    finally:
        _cerrar_motores(motores)


def _aplicacion_c6(config_migrada: Configuracion, entorno: EntornoC6, servidor: ServidorJwks, reloj: RelojFalso) -> FastAPI:
    configuracion = config_hacia(config_migrada, entorno.base).model_copy(
        update={"web_origen": ORIGEN_PRUEBA, "web_jwks_url": servidor.url}
    )
    from utiles_rutas_c6 import enrutador_de_prueba  # aquí y no arriba: importa C6, la idempotencia y la revisión de filas

    app = crear_aplicacion(configuracion, reloj=reloj)
    app.include_router(enrutador_de_prueba)
    return app


@pytest.fixture
def cliente_c6(
    config_migrada: Configuracion,
    entorno_c6: EntornoC6,
    emisor_de_tokens: EmisorDeTokens,
    servidor_jwks: ServidorJwks,
    reloj_falso: RelojFalso,
) -> Iterator[ClienteC6]:
    """Un cliente (con lifespan) de la API hacia `entorno_c6`, con el JWKS de `servidor_jwks`, `reloj_falso` y las rutas de
    prueba de C6. `.emisor` es el emisor de los tokens que acepta."""
    app = _aplicacion_c6(config_migrada, entorno_c6, servidor_jwks, reloj_falso)
    with ClienteC6(app, backend_options={"loop_factory": adaptador.fabrica_de_bucle}) as cliente:
        cliente.emisor = emisor_de_tokens
        yield cliente


@pytest.fixture
def cliente_c6_sin_relanzar(
    config_migrada: Configuracion,
    entorno_c6: EntornoC6,
    emisor_de_tokens: EmisorDeTokens,
    servidor_jwks: ServidorJwks,
    reloj_falso: RelojFalso,
) -> Iterator[ClienteC6]:
    """Como `cliente_c6`, pero un error no previsto responde 500 en vez de relanzarse en la prueba."""
    app = _aplicacion_c6(config_migrada, entorno_c6, servidor_jwks, reloj_falso)
    with ClienteC6(app, backend_options={"loop_factory": adaptador.fabrica_de_bucle}, raise_server_exceptions=False) as cliente:
        cliente.emisor = emisor_de_tokens
        yield cliente
