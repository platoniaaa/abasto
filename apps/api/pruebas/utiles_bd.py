"""Utilidades de las pruebas con base de datos: las URL de cada rol contra una base del clúster y las migraciones."""

import os
import re
import shutil
import tomllib
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from urllib.parse import unquote, urlsplit
from uuid import UUID

import procrastinate
import psycopg
import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from abasto_api.config import Configuracion
from abasto_api.ubicaciones import RUTA_ALEMBIC_INI, RUTA_MIGRACIONES
from abasto_api.url_conexion import url_sqlalchemy
from infra.ci.fijacion import version_en_package_lock as _version_en_package_lock
from infra.local.bd_local import config_de_alembic, url_de_rol

# Usuario sintético fijo de las pruebas (por ejemplo, el de `app.usuario_id` en las pruebas de `app.marcar_actualizacion`).
USUARIO: UUID = UUID("5d2c6b8e-0a3f-4c2e-9a41-7b1e3f9d8a10")


@dataclass(frozen=True)
class UrlsBase:
    """Una URL libpq por rol contra la base `nombre`.

    `admin` conecta como `postgres`, el superusuario del clúster, y salta toda RLS: es solo para preparar fixtures y leer el
    catálogo (crear bases y roles, `pg_authid`). Nunca sirve para comprobar lo que ve la aplicación ni una prueba de aislamiento
    entre empresas: esas usan `api`, `trabajador` o `auth`, que no saltan RLS.
    """

    nombre: str
    admin: str
    migraciones: str
    api: str
    trabajador: str
    auth: str


@dataclass(frozen=True)
class RolTemporal:
    """Un rol de inicio de sesión creado solo para una prueba: su nombre y su URL libpq contra la base de la prueba."""

    nombre: str
    url: str


def motor_de(rol: RolTemporal) -> AsyncEngine:
    """Un motor asíncrono con el rol temporal. Quien lo pide lo cierra con `await motor.dispose()`."""
    return create_async_engine(url_sqlalchemy(rol.url))


def config_hacia(config: Configuracion, base: UrlsBase) -> Configuracion:
    """`config` con las URL de la API y del trabajador apuntando a `base`."""
    return config.model_copy(update={"bd_api_url": SecretStr(base.api), "bd_trabajador_url": SecretStr(base.trabajador)})


def urls_base(nombre: str, entorno: Mapping[str, str] = os.environ) -> UrlsBase:
    """Una URL libpq por rol contra la base `nombre`. Lanza `KeyError` con el nombre de la variable que falte en `entorno`.

    Ver `UrlsBase.admin` para el alcance de la URL de administración.
    """
    host, puerto = entorno["BD_HOST"], entorno["BD_PUERTO"]

    def url(usuario: str, variable: str) -> str:
        return url_de_rol(usuario, entorno[variable], host, puerto, nombre)

    return UrlsBase(
        nombre=nombre,
        admin=url("postgres", "BD_CLAVE_POSTGRES"),
        migraciones=url("abasto_migraciones", "BD_CLAVE_ABASTO_MIGRACIONES"),
        api=url("abasto_api", "BD_CLAVE_ABASTO_API"),
        trabajador=url("abasto_worker", "BD_CLAVE_ABASTO_WORKER"),
        auth=url("abasto_auth", "BD_CLAVE_ABASTO_AUTH"),
    )


def revision_de(url: str) -> str | None:
    """Revisión de Alembic de la base de `url` (`abasto.alembic_version`), o `None` si no hay tabla de versión o está vacía."""
    with psycopg.connect(url, autocommit=True) as conexion:
        existe = conexion.execute("SELECT to_regclass('abasto.alembic_version') IS NOT NULL").fetchone()
        if existe is None or not existe[0]:
            return None
        fila = conexion.execute("SELECT version_num FROM abasto.alembic_version").fetchone()
    return None if fila is None else str(fila[0])


def config_alembic(url: str, ubicacion: Path = RUTA_MIGRACIONES) -> Config:
    """`Config` de Alembic para la base de `url` (la URL libpq de `abasto_migraciones`), con las migraciones de `ubicacion`."""
    return config_de_alembic(url, ubicacion)


def aplicar_migraciones_desde(ubicacion: Path, url: str) -> None:
    """`alembic upgrade head` con las migraciones de `ubicacion` (una copia de `migraciones/` con cambios, por ejemplo)."""
    command.upgrade(config_alembic(url, ubicacion), "head")


@pytest.fixture
def migraciones_con_revision_que_falla(tmp_path: Path) -> tuple[Path, str]:
    """Copia `migraciones/` a `tmp_path` y le agrega una revisión hija de la cabeza que divide por cero.

    Devuelve `(ubicacion, cabeza_original)`.
    """
    ubicacion = tmp_path / "migraciones"
    shutil.copytree(RUTA_MIGRACIONES, ubicacion, ignore=shutil.ignore_patterns("__pycache__"))
    cabeza = ScriptDirectory(ubicacion).get_current_head()
    assert cabeza is not None, "migraciones/ no tiene ninguna revisión"
    nueva = uuid.uuid4().hex[-12:]
    (ubicacion / "versions" / f"20261101_2359_{nueva}_revision_que_falla.py").write_text(
        f'''"""Revisión que falla a propósito: solo existe en las pruebas."""

from alembic import op

revision = "{nueva}"
down_revision = "{cabeza}"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SELECT 1/0")


def downgrade() -> None:
    pass
''',
        encoding="utf-8",
    )
    return ubicacion, cabeza


def plan_vigente(con: psycopg.Connection[Any], codigo: str) -> SimpleNamespace:
    """La fila vigente de `plan` para `codigo` (`app.plan_vigente`), con las columnas como atributos."""
    cursor = con.execute("SELECT * FROM app.plan_vigente(%s)", (codigo,))
    fila = cursor.fetchone()
    assert fila is not None, f"No hay ninguna versión del plan {codigo!r}"
    assert cursor.description is not None
    return SimpleNamespace(**{columna.name: valor for columna, valor in zip(cursor.description, fila, strict=True)})


def valores_vigentes(con: psycopg.Connection[Any]) -> dict[str, object]:
    """Clave → valor vigente de `configuracion_plataforma` (`app.configuracion_vigente`, 07 RF-BD-020.CA3)."""
    filas = con.execute(
        "SELECT c.clave, app.configuracion_vigente(c.clave) FROM (SELECT DISTINCT clave FROM abasto.configuracion_plataforma) c "
        "WHERE app.configuracion_vigente(c.clave) IS NOT NULL"
    ).fetchall()
    return dict(filas)


_INSERTAR_EN = re.compile(r"""insertar_si_no_existe\(\s*[A-Za-z_][A-Za-z0-9_.]*\s*,\s*["']([a-z][a-z0-9_]*)["']""")
_INSERT_INTO = re.compile(r"INSERT\s+INTO\s+abasto\.([a-z][a-z0-9_]*)", re.IGNORECASE)
_CUERPO_ENTRE_DOLARES = re.compile(r"(\$[A-Za-z_]*\$).*?\1", re.DOTALL)


def tablas_insertadas_por_revisiones(ruta: Path) -> set[str]:
    """Las tablas que nombran los `insertar_si_no_existe` y los `INSERT INTO abasto.<t>` de las revisiones de `ruta/versions`.

    No cuenta lo que está dentro de un cuerpo entre signos de dólar (`$cuerpo$ ... $cuerpo$`): una función que inserta al
    ejecutarse, como un disparador de puerta, no siembra datos.
    """
    tablas: set[str] = set()
    for archivo in (ruta / "versions").glob("*.py"):
        codigo = _CUERPO_ENTRE_DOLARES.sub("", archivo.read_text(encoding="utf-8"))
        tablas.update(_INSERTAR_EN.findall(codigo))
        tablas.update(t.lower() for t in _INSERT_INTO.findall(codigo))
    return tablas


def ultima_revision() -> ModuleType:
    """El módulo de la revisión cabeza de `migraciones/versions` (para leer, por ejemplo, su atributo `IRREVERSIBLE`)."""
    guion = ScriptDirectory.from_config(Config(str(RUTA_ALEMBIC_INI)))
    cabeza = guion.get_current_head()
    assert cabeza is not None, "migraciones/ no tiene ninguna revisión"
    revision = guion.get_revision(cabeza)
    assert revision is not None and revision.module is not None
    return revision.module


def campos_requeridos(ruta: Path) -> set[str]:
    """Los `tabla.columna` de `campos_requeridos.txt`: uno por línea, sin las líneas vacías ni los comentarios (`#`)."""
    campos: set[str] = set()
    for numero, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), start=1):
        texto = linea.split("#", 1)[0].strip()
        if not texto:
            continue
        if not re.fullmatch(r"[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*", texto):
            raise ValueError(f"{ruta.name}:{numero}: {texto!r} no tiene la forma tabla.columna")
        campos.add(texto)
    return campos


def columnas_de_abasto(con: psycopg.Connection[Any]) -> set[str]:
    """Todas las columnas de las tablas y particiones del esquema `abasto`, como `tabla.columna`."""
    filas = con.execute(
        "SELECT c.relname || '.' || a.attname FROM pg_attribute a "
        "JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'abasto' AND c.relkind IN ('r', 'p') AND a.attnum > 0 AND NOT a.attisdropped"
    ).fetchall()
    return {str(fila[0]) for fila in filas}


def es_url_local(url: str) -> bool:
    """`True` si la URL apunta al clúster local (`127.0.0.1`); cualquier otro host es un ambiente remoto (Tarea 22)."""
    return urlsplit(url).hostname == "127.0.0.1"


def nombre_de_base(url: str) -> str:
    """El nombre de la base de una URL libpq."""
    return unquote(urlsplit(url).path.lstrip("/"))


def urls_de_base_objetivo(url_migraciones: str, entorno: Mapping[str, str] = os.environ) -> UrlsBase:
    """Las URL de `BD_OBJETIVO_URL` (una URL de `abasto_migraciones`) como `UrlsBase`.

    En el clúster local arma las de los otros roles con las claves del entorno. En un ambiente remoto solo se conoce la de
    `abasto_migraciones` y las demás quedan vacías: ahí corren únicamente las pruebas `esquema_vigente`, que no las usan.
    """
    nombre = nombre_de_base(url_migraciones)
    if not es_url_local(url_migraciones):
        return UrlsBase(nombre=nombre, admin="", migraciones=url_migraciones, api="", trabajador="", auth="")
    return replace(urls_base(nombre, entorno), migraciones=url_migraciones)


def version_en_uv_lock(ruta: Path, paquete: str) -> str:
    """La versión fijada de `paquete` en el `uv.lock` de `ruta`. Lanza `LookupError` si el paquete no está."""
    bloqueo = tomllib.loads(ruta.read_text(encoding="utf-8"))
    for entrada in bloqueo.get("package", []):
        if entrada["name"] == paquete:
            return str(entrada["version"])
    raise LookupError(f"{paquete} no está en {ruta.name}")


def version_en_package_lock(ruta: Path, paquete: str) -> str:
    """La versión de `<paquete>` en el `package-lock.json` de `ruta` (raíz o workspace). Lanza `LookupError` si no está."""
    return _version_en_package_lock(ruta, paquete)


def ultima_revision_de_better_auth(ruta: Path) -> Path:
    """La revisión más nueva de `ruta/versions` que cita un `better_auth_*_esquema.sql`."""
    citan = [
        archivo
        for archivo in (ruta / "versions").glob("*.py")
        if re.search(r"better_auth_[0-9][0-9.]*_esquema\.sql", archivo.read_text(encoding="utf-8"))
    ]
    assert citan, "ninguna revisión cita el esquema de Better Auth"
    return max(citan, key=lambda archivo: archivo.name)


def ultima_revision_de_procrastinate(ruta: Path) -> Path:
    """La revisión más nueva de `ruta/versions` que cita un `procrastinate_*_esquema.sql`."""
    citan = [
        archivo
        for archivo in (ruta / "versions").glob("*.py")
        if re.search(r"procrastinate_[0-9][0-9.]*_esquema\.sql", archivo.read_text(encoding="utf-8"))
    ]
    assert citan, "ninguna revisión cita el esquema de Procrastinate"
    return max(citan, key=lambda archivo: archivo.name)


async def usuario_de_conexion(app: procrastinate.App) -> str:
    """El `current_user` de una conexión del conector de `app` (que debe estar abierta)."""
    async with app.connector.pool.connection() as conexion:  # type: ignore[attr-defined]
        fila = await (await conexion.execute("SELECT current_user")).fetchone()
    assert fila is not None
    return str(fila[0])


def estados_del_check(con: psycopg.Connection[Any], tabla: str) -> set[str]:
    """Los literales `'<estado>'::text` del CHECK `ck_<tabla>_estado_valido` de `abasto.<tabla>`."""
    fila = con.execute(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = to_regclass(%s) AND conname = %s",
        (f"abasto.{tabla}", f"ck_{tabla}_estado_valido"),
    ).fetchone()
    assert fila is not None, f"abasto.{tabla} no tiene el CHECK ck_{tabla}_estado_valido"
    return set(re.findall(r"'([^']*)'::text", str(fila[0])))


# ---------------------------------------------------------------- Tarea 4: columnas, índices y revisiones de datos

REVISIONES_DE_DATOS_ANTERIORES_A_LA_AUDITORIA = frozenset({"20261101_1220_7b2d4e6a8c10_datos_referencia.py"})
"""Las revisiones de datos anteriores a la auditoría de migraciones (07 RF-BD-028.CA3): no llaman a la auditoría."""

_ID_DE_REVISION_EN_NOMBRE = re.compile(r"^\d{8}_\d{4}_([0-9a-f]+)_")
_REVISION_DE_DATOS_EN_NOMBRE = re.compile(r"^\d{8}_\d{4}_[0-9a-f]+_datos_")


def columnas_de(con: psycopg.Connection[Any], tabla: str) -> dict[str, tuple[str, bool]]:
    """Columna → (`format_type`, admite nulos) de `abasto.<tabla>`."""
    filas = con.execute(
        "SELECT a.attname, format_type(a.atttypid, a.atttypmod), NOT a.attnotnull FROM pg_attribute a "
        "WHERE a.attrelid = to_regclass(%s) AND a.attnum > 0 AND NOT a.attisdropped",
        (f"abasto.{tabla}",),
    ).fetchall()
    return {str(nombre): (str(tipo), bool(nulo)) for nombre, tipo, nulo in filas}


def indices_de(con: psycopg.Connection[Any], tabla: str) -> set[str]:
    """Los índices de `abasto.<tabla>` como `indexdef` sin lo anterior a `USING btree `: `(empresa_id, instante DESC)`."""
    filas = con.execute("SELECT indexdef FROM pg_indexes WHERE schemaname = 'abasto' AND tablename = %s", (tabla,)).fetchall()
    return {re.sub(r"^.*? USING btree ", "", str(fila[0])) for fila in filas}


def revision_por_slug(slug: str) -> str:
    """El id de la revisión de `migraciones/versions` cuyo archivo termina en `_<slug>.py`."""
    coincidencias = sorted((RUTA_MIGRACIONES / "versions").glob(f"*_{slug}.py"))
    assert len(coincidencias) == 1, f"se esperaba una revisión «{slug}» y hay {len(coincidencias)}"
    encontrada = _ID_DE_REVISION_EN_NOMBRE.match(coincidencias[0].name)
    assert encontrada is not None, coincidencias[0].name
    return encontrada.group(1)


def revisiones_de_datos_sin_auditoria(versiones: Path, anteriores: frozenset[str]) -> list[str]:
    """Los archivos de `versiones` cuyo nombre empieza con `datos_` (tras la fecha y el id), fuera de `anteriores`, sin
    `registrar_migracion_datos(`. Una revisión de esquema que lleva «datos» más adelante en su nombre no es de datos."""
    return sorted(
        archivo.name
        for archivo in versiones.glob("*.py")
        if _REVISION_DE_DATOS_EN_NOMBRE.match(archivo.name)
        and archivo.name not in anteriores
        and "registrar_migracion_datos(" not in archivo.read_text(encoding="utf-8")
    )
