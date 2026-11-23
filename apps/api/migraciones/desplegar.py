"""`python apps/api/migraciones/desplegar.py`: aplica las migraciones antes de publicar una versión (07 RF-BD-027; B10).

La API y el trabajador nunca migran al arrancar (`migraciones/env.py`): este comando es un paso aparte del despliegue
(`preDeployCommand` de Render, o `docker run <imagen> python apps/api/migraciones/desplegar.py` antes de cambiar la versión).
Vive fuera de `apps/api/src` a propósito: el código de la aplicación nunca llama a `upgrade` (07 RF-BD-027.CA4). Es seguro con
varias copias:

- Usa solo `BD_MIGRACIONES_URL` (rol `abasto_migraciones`, que hace `SET ROLE abasto_owner`), nunca la URL de la API.
- Toma un candado de sesión (`pg_advisory_lock`) antes de migrar: si dos despliegues corren a la vez, el segundo espera y después
  no tiene nada que hacer. Si no consigue el candado en `ESPERA_CANDADO_SEGUNDOS`, termina con error y el despliegue se detiene.
- Cada migración va en su propia transacción y con `lock_timeout` (env.py): si una falla, la base queda en la revisión anterior,
  la versión nueva no se publica y la que estaba sigue atendiendo.

La salida nunca muestra la URL ni la clave.
"""

import os
import sys
import time
from pathlib import Path
from typing import Final

import psycopg
from alembic import command
from alembic.config import Config

RUTA_ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"

CLAVE_CANDADO: Final = "abasto:migraciones"
ESPERA_CANDADO_SEGUNDOS: Final = 600
PAUSA_SEGUNDOS: Final = 2.0


def _revision(conexion: psycopg.Connection) -> str | None:
    existe = conexion.execute("SELECT to_regclass('abasto.alembic_version') IS NOT NULL").fetchone()
    if existe is None or not existe[0]:
        return None
    fila = conexion.execute("SELECT version_num FROM abasto.alembic_version LIMIT 1").fetchone()
    return None if fila is None else str(fila[0])


def migrar(url: str, espera_segundos: float = ESPERA_CANDADO_SEGUNDOS) -> tuple[str | None, str | None]:
    """Aplica `upgrade head` con el candado tomado. Devuelve (revisión antes, revisión después)."""
    with psycopg.connect(url, autocommit=True, application_name="abasto-desplegar", connect_timeout=15) as candado:
        limite = time.monotonic() + espera_segundos
        while not candado.execute("SELECT pg_try_advisory_lock(hashtextextended(%s, 0))", (CLAVE_CANDADO,)).fetchone()[0]:  # type: ignore[index]
            if time.monotonic() > limite:
                raise TimeoutError("otro despliegue tiene tomadas las migraciones")
            time.sleep(PAUSA_SEGUNDOS)
        try:
            antes = _revision(candado)
            configuracion = Config(str(RUTA_ALEMBIC_INI))
            configuracion.attributes["url"] = url
            command.upgrade(configuracion, "head")
            return antes, _revision(candado)
        finally:
            candado.execute("SELECT pg_advisory_unlock(hashtextextended(%s, 0))", (CLAVE_CANDADO,))


def iniciar() -> None:
    url = os.environ.get("BD_MIGRACIONES_URL", "").strip()
    if not url:
        print("Falta la variable de entorno BD_MIGRACIONES_URL.", file=sys.stderr)  # noqa: T201
        sys.exit(2)
    try:
        antes, despues = migrar(url)
    except Exception as error:  # noqa: BLE001 -- solo el tipo: el mensaje de psycopg puede traer el host o el usuario
        print(f"Las migraciones fallaron ({type(error).__name__}); la base quedó en la revisión anterior.", file=sys.stderr)  # noqa: T201
        sys.exit(1)
    print(f"Migraciones al día: {antes or 'vacía'} -> {despues}.")  # noqa: T201


if __name__ == "__main__":
    iniciar()
