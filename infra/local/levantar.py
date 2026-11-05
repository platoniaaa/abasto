"""Levanta el PostgreSQL 17 portátil de un worktree con un solo comando (06 RF-ARQ-011.CA3, D1).

Uso: `uv run python -m infra.local.levantar` (y `--detener` para pararlo). Es repetible: si el clúster de `raiz/.local/pg/` ya
existe lo reusa sin tocar sus datos; si no, lo inicializa. Siempre deja la base `abasto` con los roles aplicados y las migraciones
al día (`alembic upgrade head`). El comando (no la función `levantar`) termina cargando los datos sintéticos del conjunto `local`
de `infra/seeds` (06 RF-ARQ-011.CA3).

El puerto de `.env` se elige al crearlo y solo es una propuesta: dos worktrees con el clúster apagado pueden haber elegido
el mismo. Al arrancar un clúster apagado, si ese puerto está ocupado, `levantar` toma otro libre y reescribe `BD_PUERTO` y las
URL de `.env`.
"""

import argparse
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import psycopg

from infra.local.bd_local import (
    ErrorBdLocal,
    aplicar_migraciones,
    aplicar_roles,
    binario_pg,
    ejecutar_psql,
    entorno_del_hijo,
    leer_env,
    salida_en_utf8,
    url_con_base,
    validar_nombre_de_base,
)
from infra.local.preparar_env import completar_env, preparar_env, puerto_de_worktree, puerto_libre, reescribir_puerto
from infra.rutas import RAIZ_REPO
from infra.seeds.cargar import CONJUNTOS, cargar

SEMILLA_DATOS_LOCALES = 20261101  # fecha del plan de B0 (01-11-2026): el mismo conjunto sintético en cada worktree
PLAZO_ARRANQUE_SEGUNDOS = 60
PLAZO_ESPERA_SEGUNDOS = 10
PLAZO_PROCESO_SEGUNDOS = 120
LINEAS_DE_REGISTRO_EN_ERROR = 20


@dataclass(frozen=True)
class EstadoLocal:
    puerto: int
    inicializado: bool
    revision: str | None


def _carpeta_pg(raiz: Path) -> Path:
    return raiz / ".local" / "pg"


def _datos(raiz: Path) -> Path:
    return _carpeta_pg(raiz) / "datos"


def _registro(raiz: Path) -> Path:
    return _carpeta_pg(raiz) / "postgres.log"


def _entorno(raiz: Path) -> dict[str, str]:
    ruta = raiz / ".env"
    return leer_env(ruta) if ruta.is_file() else {}


def _cola_del_registro(raiz: Path) -> str:
    try:
        lineas = _registro(raiz).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "(sin registro)"
    return "\n".join(lineas[-LINEAS_DE_REGISTRO_EN_ERROR:])


def _ejecutar(orden: list[str], entorno: Mapping[str, str], *, aislado: bool = False) -> subprocess.CompletedProcess[str]:
    """Corre una herramienta de PostgreSQL; con `aislado` no hereda la salida (en Windows la retiene el postmaster)."""
    salida = subprocess.DEVNULL if aislado else subprocess.PIPE
    try:
        return subprocess.run(
            orden,
            env=entorno_del_hijo(entorno),
            stdin=subprocess.DEVNULL,
            stdout=salida,
            stderr=salida,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=PLAZO_PROCESO_SEGUNDOS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise ErrorBdLocal(f"{Path(orden[0]).stem} no terminó en {PLAZO_PROCESO_SEGUNDOS} s.") from error


def _en_ejecucion(datos: Path, entorno: Mapping[str, str]) -> bool:
    """`pg_ctl status` sale con 0 si hay un servidor vivo para ese directorio; un `postmaster.pid` huérfano da 3."""
    return _ejecutar([str(binario_pg("pg_ctl", entorno)), "status", "-D", str(datos)], entorno, aislado=True).returncode == 0


def _acepta_conexiones(puerto: int, entorno: Mapping[str, str], plazo_segundos: float) -> bool:
    limite = time.monotonic() + plazo_segundos
    while True:
        orden = [str(binario_pg("pg_isready", entorno)), "-q", "-h", "127.0.0.1", "-p", str(puerto), "-t", "2"]
        if _ejecutar(orden, entorno, aislado=True).returncode == 0:
            return True
        if time.monotonic() >= limite:
            return False
        time.sleep(0.25)


def _inicializar(raiz: Path, entorno: Mapping[str, str]) -> None:
    """`initdb` con autenticación SCRAM y la clave de `postgres` en un archivo temporal que se borra al terminar."""
    datos = _datos(raiz)
    datos.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as carpeta:
        archivo_de_clave = Path(carpeta) / "clave_postgres"
        archivo_de_clave.write_text(entorno["BD_CLAVE_POSTGRES"], encoding="ascii")
        orden = [
            str(binario_pg("initdb", entorno)),
            "-D",
            str(datos),
            "--auth=scram-sha-256",
            "--username=postgres",
            f"--pwfile={archivo_de_clave}",
            # Sin esto el clúster hereda la configuración regional de Windows y cambia de un equipo a otro.
            "--encoding=UTF8",
            "--locale=C",
            "--locale-provider=builtin",
            "--builtin-locale=C.UTF-8",
        ]
        resultado = _ejecutar(orden, entorno)
    if resultado.returncode != 0:
        raise ErrorBdLocal(f"initdb falló ({resultado.returncode}): {resultado.stderr.strip() or resultado.stdout.strip()}")


def _arrancar(raiz: Path, puerto: int, entorno: Mapping[str, str]) -> None:
    """`pg_ctl start -w` con registro en archivo y las tres salidas aisladas: sin `-l`, en Windows el postmaster hereda la salida
    de quien lo llama y el proceso que espera no termina nunca."""
    orden = [
        str(binario_pg("pg_ctl", entorno)),
        "start",
        "-w",
        "-t",
        str(PLAZO_ARRANQUE_SEGUNDOS),
        "-D",
        str(_datos(raiz)),
        "-l",
        str(_registro(raiz)),
        "-o",
        f"-p {puerto} -c listen_addresses=127.0.0.1",
    ]
    if _ejecutar(orden, entorno, aislado=True).returncode != 0:
        ocupado = (
            ""
            if puerto_libre(puerto)
            else f" El puerto {puerto} lo ocupó otro proceso mientras arrancaba: vuelve a correr el comando para que elija otro."
        )
        raise ErrorBdLocal(f"PostgreSQL no arrancó.{ocupado} Final de {_registro(raiz)}:\n{_cola_del_registro(raiz)}")


def _revision(url_admin: str, entorno: Mapping[str, str]) -> str | None:
    """Revisión de Alembic de la base (`abasto.alembic_version`), o `None` si todavía no hay migraciones."""
    existe = ejecutar_psql(url_admin, ["-tA", "-c", "SELECT to_regclass('abasto.alembic_version') IS NOT NULL"], entorno).strip()
    if existe != "t":
        return None
    revision = ejecutar_psql(url_admin, ["-tA", "-c", "SELECT version_num FROM abasto.alembic_version LIMIT 1"], entorno).strip()
    return revision or None


def bases_del_cluster(raiz: Path) -> set[str]:
    """Nombres de todas las bases del clúster de `raiz` (incluidas `postgres` y las plantillas)."""
    entorno = _entorno(raiz)
    salida = ejecutar_psql(
        url_con_base(entorno["BD_ADMIN_URL"], "postgres"), ["-tA", "-c", "SELECT datname FROM pg_database"], entorno
    )
    return {linea.strip() for linea in salida.splitlines() if linea.strip()}


def levantar(raiz: Path) -> EstadoLocal:
    """Deja corriendo el PostgreSQL de `raiz` con la base `abasto`, sus roles y sus migraciones al día; reusa el clúster."""
    preparar_env(raiz)
    agregadas = completar_env(raiz)  # un .env anterior recibe las variables nuevas (decisión 14.19)
    if agregadas:
        print(f"Variables agregadas al .env: {', '.join(agregadas)}")
    entorno = _entorno(raiz)
    base = validar_nombre_de_base(entorno["BD_NOMBRE"])
    datos = _datos(raiz)
    inicializado = not (datos / "PG_VERSION").is_file()
    if inicializado:
        _inicializar(raiz, entorno)
    corriendo = _en_ejecucion(datos, entorno)
    if not corriendo and not puerto_libre(int(entorno["BD_PUERTO"])):
        # Otro clúster (u otro proceso) tiene el puerto del .env: típico de dos worktrees que lo eligieron con ambos apagados.
        reescribir_puerto(raiz, puerto_de_worktree(raiz))
        entorno = _entorno(raiz)
    puerto = int(entorno["BD_PUERTO"])
    if not (corriendo and _acepta_conexiones(puerto, entorno, PLAZO_ESPERA_SEGUNDOS)):
        _arrancar(raiz, puerto, entorno)
    if base not in bases_del_cluster(raiz):
        # Sin GRANT: los roles se crean después y `roles.sql` les da CREATE sobre la base actual.
        ejecutar_psql(url_con_base(entorno["BD_ADMIN_URL"], "postgres"), ["-c", f'CREATE DATABASE "{base}"'], entorno)
    aplicar_roles(entorno["BD_ADMIN_URL"], entorno, simular_supabase=True)
    # Las migraciones corren con abasto_migraciones, no con el superusuario (07 RF-BD-027.CA1), como en el despliegue.
    aplicar_migraciones(entorno["BD_MIGRACIONES_URL"])
    return EstadoLocal(puerto=puerto, inicializado=inicializado, revision=_revision(entorno["BD_ADMIN_URL"], entorno))


def cargar_datos_sinteticos(raiz: Path) -> int:
    """Carga el conjunto sintético `local` en la base de `raiz` con la URL de migraciones; devuelve las filas escritas.

    Corre después de `levantar` (roles y migraciones aplicados). Es un paso aparte de `levantar` a propósito: las fixtures de
    pruebas llaman a `levantar` en cada sesión y no deben escribir datos en la base `abasto`.
    """
    url = _entorno(raiz).get("BD_MIGRACIONES_URL", "")
    if not url:
        raise ErrorBdLocal("Falta BD_MIGRACIONES_URL en .env: corre `uv run python -m infra.local.preparar_env`.")
    try:
        return cargar(url, "local", SEMILLA_DATOS_LOCALES)
    except psycopg.Error as error:
        raise ErrorBdLocal(f"No se pudieron cargar los datos sintéticos: {error}") from error


def detener(raiz: Path) -> None:
    """Detiene el PostgreSQL de `raiz` si está corriendo; no hace nada si no hay clúster."""
    datos = _datos(raiz)
    if not (datos / "PG_VERSION").is_file():
        return
    entorno = _entorno(raiz)
    if _en_ejecucion(datos, entorno):
        orden = [
            str(binario_pg("pg_ctl", entorno)),
            "stop",
            "-w",
            "-m",
            "fast",
            "-t",
            str(PLAZO_ARRANQUE_SEGUNDOS),
            "-D",
            str(datos),
        ]
        resultado = _ejecutar(orden, entorno)
        if resultado.returncode != 0:
            raise ErrorBdLocal(f"pg_ctl stop falló ({resultado.returncode}): {resultado.stderr.strip()}")


def main() -> int:
    salida_en_utf8()
    analizador = argparse.ArgumentParser(description="Levanta (o detiene) el PostgreSQL local de este worktree.")
    analizador.add_argument("--detener", action="store_true", help="detiene el PostgreSQL de este worktree")
    argumentos = analizador.parse_args()
    try:
        if argumentos.detener:
            detener(RAIZ_REPO)
            print("Abasto local detenido.")
        else:
            estado = levantar(RAIZ_REPO)
            cargar_datos_sinteticos(RAIZ_REPO)
            print(f"Datos sintéticos: {len(CONJUNTOS)} conjuntos registrados en B0")
            print(f"Abasto local listo en 127.0.0.1:{estado.puerto} (base abasto, revisión {estado.revision or 'ninguna'})")
    except ErrorBdLocal as error:
        print(f"No se pudo dejar listo el ambiente local: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
