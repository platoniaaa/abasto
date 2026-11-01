"""Utilidades de las pruebas con base de datos: las URL de cada rol contra una base del clúster y las migraciones."""

import os
import shutil
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from abasto_api.ubicaciones import RUTA_MIGRACIONES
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
