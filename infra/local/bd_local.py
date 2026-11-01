"""Base de datos local: lectura del `.env`, psql sin claves en la línea de comandos, roles, bases y migraciones.

Todo `subprocess` de `infra/local` usa `env={**os.environ, **entorno}` (psql necesita `SYSTEMROOT` y `PATH` en Windows) y
`stdin=subprocess.DEVNULL`. Del entorno del hijo se sacan las claves (`BD_CLAVE_*`) y las URL con clave (`BD_*_URL`): a psql
solo llegan los verificadores SCRAM (`BD_VERIFICADOR_<ROL>`) y los datos de conexión en variables `PG*`, no en los argumentos.
"""

import io
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl, quote, unquote, urlsplit, urlunsplit

from abasto_api.ubicaciones import RUTA_ALEMBIC_INI, RUTA_MIGRACIONES
from infra.local.binarios import destino_postgres_windows
from infra.local.scram import verificador_scram
from infra.rutas import RAIZ_REPO

if TYPE_CHECKING:
    from alembic.config import Config

RUTA_ROLES_SQL: Path = RAIZ_REPO / "infra" / "sql" / "roles.sql"
RUTA_ROLES_SUPABASE_SQL: Path = RAIZ_REPO / "infra" / "sql" / "roles_supabase_simulados.sql"

# Roles con inicio de sesión (06 RF-SEG-002): cada uno recibe la clave de BD_CLAVE_<ROL> como verificador BD_VERIFICADOR_<ROL>.
ROLES_CON_SESION: tuple[str, ...] = ("abasto_migraciones", "abasto_api", "abasto_worker", "abasto_auth", "abasto_respaldo")

PLAZO_PSQL_SEGUNDOS = 120
_NOMBRE_DE_BASE = re.compile(r"[a-z_][a-z0-9_]{0,62}")
_VERIFICADOR_EN_TEXTO = re.compile(r"SCRAM-SHA-256\$[0-9]+:[A-Za-z0-9+/=]+\$[A-Za-z0-9+/=]+:[A-Za-z0-9+/=]+")
_VARIABLES_DE_URL = {
    "sslmode": "PGSSLMODE",
    "sslrootcert": "PGSSLROOTCERT",
    "connect_timeout": "PGCONNECT_TIMEOUT",
    "application_name": "PGAPPNAME",
}


class ErrorBdLocal(Exception):  # noqa: N818 -- los errores del proyecto llevan el prefijo `Error`, como `ErrorRoles`
    """Falla de una herramienta de la base local (psql, pg_ctl, initdb)."""


class ErrorRoles(ErrorBdLocal):
    """No se pudieron aplicar los roles: falta una clave o `roles.sql` falló."""


def salida_en_utf8() -> None:
    """Fuerza UTF-8 en la salida estándar y la de errores: con una tubería, Python en Windows usa cp1252 y las tildes fallan."""
    for flujo in (sys.stdout, sys.stderr):
        if isinstance(flujo, io.TextIOWrapper):
            flujo.reconfigure(encoding="utf-8")


def leer_env(ruta: Path) -> dict[str, str]:
    """Lee un archivo `.env`: `CLAVE=valor` por línea; ignora vacías y comentarios y quita comillas que rodeen el valor."""
    valores: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        nombre, igual, valor = linea.partition("=")
        if not igual:
            continue
        nombre = nombre.strip().removeprefix("export ").strip()
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        valores[nombre] = valor
    return valores


def url_de_rol(usuario: str, clave: str, host: str, puerto: int | str, base: str) -> str:
    """URL libpq `postgresql://usuario:clave@host:puerto/base`, con usuario y clave codificados."""
    return f"postgresql://{quote(usuario, safe='')}:{quote(clave, safe='')}@{host}:{puerto}/{quote(base, safe='')}"


def url_con_base(url: str, base: str) -> str:
    """La misma URL apuntando a otra base del clúster (por ejemplo `postgres`, para crear la base principal)."""
    partes = urlsplit(url)
    return urlunsplit(partes._replace(path="/" + quote(base, safe="")))


def url_con_puerto(url: str, puerto: int) -> str:
    """La misma URL con otro puerto; usuario, clave, host, base y parámetros quedan como estaban."""
    partes = urlsplit(url)
    credenciales, arroba, _ = partes.netloc.rpartition("@")
    host = partes.hostname or ""
    if ":" in host:  # IPv6
        host = f"[{host}]"
    return urlunsplit(partes._replace(netloc=f"{credenciales}{arroba}{host}:{puerto}"))


def validar_nombre_de_base(nombre: str) -> str:
    if not _NOMBRE_DE_BASE.fullmatch(nombre):
        raise ValueError(
            f"El nombre de base {nombre!r} no es válido: usa minúsculas, dígitos y _, sin empezar por dígito (máximo 63)."
        )
    return nombre


def _es_secreto(variable: str) -> bool:
    return variable.startswith("BD_CLAVE_") or (variable.startswith("BD_") and variable.endswith("_URL"))


def entorno_del_hijo(entorno: Mapping[str, str]) -> dict[str, str]:
    """`{**os.environ, **entorno}` sin claves ni URL con clave, para pasarlo a un proceso hijo."""
    return {k: v for k, v in {**os.environ, **entorno}.items() if not _es_secreto(k)} | {"PGCLIENTENCODING": "UTF8"}


def variables_de_conexion(url: str) -> dict[str, str]:
    """Datos de conexión de una URL libpq como variables `PG*`: así la clave no queda en la línea de comandos."""
    partes = urlsplit(url)
    if partes.scheme not in ("postgresql", "postgres"):
        raise ValueError("La URL de la base debe empezar por postgresql://")
    variables: dict[str, str] = {}
    if partes.hostname:
        variables["PGHOST"] = partes.hostname
    if partes.port:
        variables["PGPORT"] = str(partes.port)
    if partes.username:
        variables["PGUSER"] = unquote(partes.username)
    if partes.password:
        variables["PGPASSWORD"] = unquote(partes.password)
    if partes.path.lstrip("/"):
        variables["PGDATABASE"] = unquote(partes.path.lstrip("/"))
    for nombre, valor in parse_qsl(partes.query):
        if nombre == "options":
            variables["PGOPTIONS"] = valor
        elif nombre in _VARIABLES_DE_URL:
            variables[_VARIABLES_DE_URL[nombre]] = valor
        else:
            raise ValueError(f"El parámetro {nombre!r} de la URL de la base no está soportado.")
    return variables


def carpeta_binarios_pg(entorno: Mapping[str, str]) -> Path | None:
    """`ABASTO_PG_BIN` si está definido; si no, el PostgreSQL portátil de Windows; si no, el PATH (CI)."""
    indicada = {**os.environ, **entorno}.get("ABASTO_PG_BIN", "")
    if indicada:
        return Path(indicada)
    destino = destino_postgres_windows()
    if sys.platform == "win32" and (destino / "postgres.exe").is_file():
        return destino
    return None


def binario_pg(nombre: str, entorno: Mapping[str, str]) -> Path:
    carpeta = carpeta_binarios_pg(entorno)
    if carpeta is None:
        encontrado = shutil.which(nombre)
        if encontrado is None:
            raise ErrorBdLocal(f"No encuentro {nombre}: define ABASTO_PG_BIN o deja PostgreSQL en el PATH.")
        return Path(encontrado)
    for candidato in (carpeta / f"{nombre}.exe", carpeta / nombre):
        if candidato.is_file():
            return candidato
    raise ErrorBdLocal(f"No encuentro {nombre} en {carpeta} (ABASTO_PG_BIN).")


def sin_verificadores(texto: str) -> str:
    return _VERIFICADOR_EN_TEXTO.sub("SCRAM-SHA-256$***", texto)


def ejecutar_psql(url: str, argumentos: Sequence[str], entorno: Mapping[str, str] | None = None) -> str:
    """Corre psql contra `url` y devuelve su salida estándar; si falla, lanza `ErrorBdLocal` con el error (sin verificadores)."""
    hijo = entorno_del_hijo(entorno or {})
    conexion = variables_de_conexion(url)
    if "PGOPTIONS" in conexion and "PGOPTIONS" in hijo:
        conexion["PGOPTIONS"] = f"{hijo['PGOPTIONS']} {conexion['PGOPTIONS']}"
    hijo.update(conexion)
    orden = [str(binario_pg("psql", hijo)), "-X", "-q", "-w", "-v", "ON_ERROR_STOP=1", *argumentos]
    try:
        resultado = subprocess.run(
            orden,
            env=hijo,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=PLAZO_PSQL_SEGUNDOS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise ErrorBdLocal(f"psql no terminó en {PLAZO_PSQL_SEGUNDOS} s.") from error
    if resultado.returncode != 0:
        raise ErrorBdLocal(f"psql terminó con código {resultado.returncode}: {sin_verificadores(resultado.stderr.strip())}")
    return resultado.stdout


def aplicar_roles(url_admin: str, entorno: Mapping[str, str], simular_supabase: bool) -> None:
    """Aplica `infra/sql/roles.sql` (y los roles de Supabase simulados) en una sola transacción.

    Calcula aquí el verificador SCRAM de cada clave y se lo pasa a psql como `BD_VERIFICADOR_<ROL>`: la clave nunca sale de este
    proceso ni llega al servidor. Si falta una clave, falla antes de tocar la base.
    """
    verificadores: dict[str, str] = {}
    for rol in ROLES_CON_SESION:
        variable = f"BD_CLAVE_{rol.upper()}"
        clave = entorno.get(variable)
        if not clave:
            raise ErrorRoles(f"Falta la variable {variable}")
        try:
            verificadores[f"BD_VERIFICADOR_{rol.upper()}"] = verificador_scram(clave)
        except ValueError as error:
            raise ErrorRoles(f"La clave {variable} no sirve: {error}") from error
    archivos = [RUTA_ROLES_SQL, *([RUTA_ROLES_SUPABASE_SQL] if simular_supabase else [])]
    argumentos = ["--single-transaction", *(opcion for archivo in archivos for opcion in ("-f", str(archivo)))]
    try:
        ejecutar_psql(url_admin, argumentos, {**entorno, **verificadores})
    except ErrorBdLocal as error:
        raise ErrorRoles(str(error)) from error


def crear_base(url_admin: str, nombre: str, plantilla: str | None = None) -> None:
    """`CREATE DATABASE` y, justo después, `GRANT CREATE ON DATABASE ... TO abasto_owner`.

    Una base creada desde una plantilla no copia su ACL, así que el permiso se da siempre; los roles ya deben existir.
    """
    sentencia = f'CREATE DATABASE "{validar_nombre_de_base(nombre)}"'
    if plantilla is not None:
        sentencia += f' TEMPLATE "{validar_nombre_de_base(plantilla)}"'
    ejecutar_psql(url_admin, ["-c", sentencia, "-c", f'GRANT CREATE ON DATABASE "{nombre}" TO abasto_owner'])


def borrar_base(url_admin: str, nombre: str) -> None:
    """Borra la base aunque tenga conexiones abiertas (`WITH (FORCE)`); no falla si no existe."""
    ejecutar_psql(url_admin, ["-c", f'DROP DATABASE IF EXISTS "{validar_nombre_de_base(nombre)}" WITH (FORCE)'])


def url_sqlalchemy(url: str) -> str:
    """URL libpq (`postgresql://...`) como URL de SQLAlchemy con psycopg 3 (`postgresql+psycopg://...`).

    La Tarea 9 la mueve al adaptador de base de `abasto_api` sin cambiar su firma.
    """
    for prefijo in ("postgresql://", "postgres://"):
        if url.startswith(prefijo):
            return "postgresql+psycopg://" + url.removeprefix(prefijo)
    if url.startswith("postgresql+psycopg://"):
        return url
    raise ValueError("La URL de la base debe empezar por postgresql://")


def config_de_alembic(url_migraciones: str, ubicacion: Path = RUTA_MIGRACIONES) -> Config:
    """`Config` de Alembic sobre `apps/api/alembic.ini`, con la URL de `abasto_migraciones` en `attributes` (la lee env.py).

    `ubicacion` cambia la carpeta de migraciones: las pruebas apuntan a una copia con una revisión que falla a propósito.
    Alembic se importa dentro de las funciones que lo usan: tarda más de un segundo en cargar y casi ninguna prueba migra.
    """
    from alembic.config import Config

    config = Config(str(RUTA_ALEMBIC_INI))
    config.set_main_option("script_location", str(ubicacion).replace("%", "%%"))
    config.attributes["url"] = url_sqlalchemy(url_migraciones)
    return config


def aplicar_migraciones(url_migraciones: str, objetivo: str = "head") -> None:
    """`alembic upgrade <objetivo>` con el rol de migraciones; cada migración corre en su propia transacción."""
    from alembic import command

    command.upgrade(config_de_alembic(url_migraciones), objetivo)


def bajar_migraciones(url_migraciones: str, objetivo: str) -> None:
    """`alembic downgrade <objetivo>` (`base` las baja todas)."""
    from alembic import command

    command.downgrade(config_de_alembic(url_migraciones), objetivo)
