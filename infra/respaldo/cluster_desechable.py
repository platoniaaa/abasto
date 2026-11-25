"""Un PostgreSQL aparte y desechable para el simulacro: nunca el clúster de desarrollo (docs/operacion/respaldos.md).

Vive en su propia carpeta (`RESPALDO_SIMULACRO_CARPETA`; si no, la carpeta local de la persona, fuera del repositorio y de
OneDrive), en un puerto libre al azar de 127.0.0.1, con claves al azar que no se guardan, sin registro de consultas y con un
administrador que solo lo prepara: la restauración entra con `abasto_migraciones`, sin superusuario. Se borra siempre al
salir, y al empezar se borra lo que haya dejado una corrida cortada.
"""

import os
import secrets
import shutil
import socket
import subprocess
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from infra.local.bd_local import (
    ROLES_CON_SESION,
    ErrorBdLocal,
    aplicar_roles,
    binario_pg,
    crear_base,
    entorno_del_hijo,
    url_de_rol,
)
from infra.respaldo.respaldo import ErrorRespaldo

PREFIJO: Final = "simulacro-"
BASE: Final = "abasto_simulacro"
PLAZO_SEGUNDOS: Final = 120
INTENTOS_DE_BORRADO: Final = 40


@dataclass(frozen=True)
class ClusterDesechable:
    carpeta: Path
    puerto: int
    claves: Mapping[str, str]

    def url(self, rol: str) -> str:
        return url_de_rol(rol, self.claves[rol], "127.0.0.1", self.puerto, BASE)


def carpeta_de_simulacros(entorno: Mapping[str, str] = os.environ) -> Path:
    propia = entorno.get("RESPALDO_SIMULACRO_CARPETA", "").strip()
    if propia:
        return Path(propia)
    local = entorno.get("LOCALAPPDATA", "").strip()
    return (Path(local) if local else Path.home() / ".local" / "share") / "abasto-simulacros"


def _correr(orden: list[str], entorno: Mapping[str, str]) -> int:
    """Sin heredar salidas: en Windows el postmaster las retendría y este proceso no terminaría."""
    try:
        return subprocess.run(
            orden,
            env=entorno_del_hijo(entorno),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=PLAZO_SEGUNDOS,
            check=False,
        ).returncode
    except subprocess.TimeoutExpired:
        raise ErrorRespaldo(f"{Path(orden[0]).stem} no terminó en {PLAZO_SEGUNDOS} s") from None


def _puerto_libre() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def borrar(carpeta: Path, entorno: Mapping[str, str]) -> None:
    """Detiene el clúster de `carpeta` si corre y borra la carpeta; si no puede, lo dice (la copia restaurada no puede quedar)."""
    datos = carpeta / "datos"
    sin_detener = ""
    if (datos / "PG_VERSION").is_file():
        # Que no se pueda detener (sin pg_ctl, o colgado) no impide borrar la carpeta.
        try:
            _correr([str(binario_pg("pg_ctl", entorno)), "stop", "-w", "-m", "immediate", "-t", "60", "-D", str(datos)], entorno)
        except (ErrorRespaldo, ErrorBdLocal, OSError) as error:
            sin_detener = str(error)
    for _ in range(INTENTOS_DE_BORRADO):
        shutil.rmtree(carpeta, ignore_errors=True)
        if not carpeta.exists():
            if sin_detener:
                raise ErrorRespaldo(
                    f"la copia de {carpeta} se borró, pero no se pudo detener su PostgreSQL ({sin_detener}): reinicia el equipo"
                )
            return
        time.sleep(0.5)
    raise ErrorRespaldo(f"NO se pudo borrar la copia restaurada: bórrala a mano en {carpeta}")


def limpiar_restos(entorno: Mapping[str, str] = os.environ) -> int:
    """Borra los simulacros que quedaron de corridas cortadas. Devuelve cuántos."""
    base = carpeta_de_simulacros(entorno)
    restos = [c for c in base.glob(f"{PREFIJO}*") if c.is_dir()] if base.is_dir() else []
    fallas: list[str] = []
    for carpeta in restos:  # todas se intentan, aunque una falle
        try:
            borrar(carpeta, entorno)
        except ErrorRespaldo as error:
            fallas.append(str(error))
    if fallas:
        raise ErrorRespaldo("; ".join(fallas))
    return len(restos)


_AJUSTES: Final = {
    "listen_addresses": "'127.0.0.1'",
    "unix_socket_directories": "''",
    "fsync": "off",
    "full_page_writes": "off",
    "autovacuum": "off",
    "max_connections": "20",
    "wal_level": "minimal",
    "max_wal_senders": "0",
    # Ningún dato en el registro: ni consultas ni el detalle de un error.
    "logging_collector": "off",
    "log_statement": "'none'",
    "log_min_duration_statement": "-1",
    "log_min_messages": "fatal",
    "log_min_error_statement": "panic",
    "log_error_verbosity": "terse",
}


@contextmanager
def cluster_desechable(entorno: Mapping[str, str] = os.environ) -> Iterator[ClusterDesechable]:
    """Un clúster nuevo con los roles de Abasto y la base vacía `abasto_simulacro`; se borra al salir, pase lo que pase."""
    limpiar_restos(entorno)
    carpeta = carpeta_de_simulacros(entorno) / f"{PREFIJO}{secrets.token_hex(8)}"
    carpeta.mkdir(parents=True, mode=0o700)
    try:
        datos = carpeta / "datos"
        claves = {rol: secrets.token_urlsafe(32) for rol in ("postgres", *ROLES_CON_SESION)}
        archivo_de_clave = carpeta / "clave"
        archivo_de_clave.write_text(claves["postgres"], encoding="ascii")
        iniciar = [str(binario_pg("initdb", entorno)), "-D", str(datos), "--auth=scram-sha-256", "--username=postgres"]
        iniciar += [f"--pwfile={archivo_de_clave}", "--encoding=UTF8", "--locale=C", "--locale-provider=builtin"]
        if _correr([*iniciar, "--builtin-locale=C.UTF-8"], entorno) != 0:
            raise ErrorRespaldo("no se pudo crear el clúster del simulacro (initdb)")
        archivo_de_clave.unlink()
        puerto = _puerto_libre()
        ajustes = "".join(f"{nombre} = {valor}\n" for nombre, valor in (_AJUSTES | {"port": str(puerto)}).items())
        with (datos / "postgresql.conf").open("a", encoding="utf-8", newline="\n") as conf:
            conf.write("\n" + ajustes)
        arrancar = [
            str(binario_pg("pg_ctl", entorno)),
            "start",
            "-w",
            "-t",
            "60",
            "-D",
            str(datos),
            "-l",
            str(carpeta / "pg.log"),
        ]
        if _correr(arrancar, entorno) != 0:
            raise ErrorRespaldo("no se pudo arrancar el clúster del simulacro")
        cluster = ClusterDesechable(carpeta, puerto, claves)
        admin = url_de_rol("postgres", claves["postgres"], "127.0.0.1", puerto, "postgres")
        aplicar_roles(admin, {f"BD_CLAVE_{rol.upper()}": claves[rol] for rol in ROLES_CON_SESION}, simular_supabase=True)
        crear_base(admin, BASE)
        yield cluster
    finally:
        borrar(carpeta, entorno)
