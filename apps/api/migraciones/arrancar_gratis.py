"""`python apps/api/migraciones/arrancar_gratis.py`: migra y luego arranca la API en Render gratis (infra/render.prueba.yaml).

Render Free no tiene `preDeployCommand`, así que el comando de inicio hace las dos cosas, en orden:

1. `desplegar.migrar` con `BD_MIGRACIONES_URL` (rol `abasto_migraciones`) y el mismo candado de sesión que el despliegue pagado:
   si dos arranques coinciden (la versión nueva mientras la anterior reinicia), el segundo espera y no tiene nada que hacer.
   Si las migraciones fallan, el proceso termina con error y la API nueva no arranca (Render deja atendiendo a la anterior).
2. Reemplaza este proceso por `abasto-api` (`os.execve`) SIN `BD_MIGRACIONES_URL` en el entorno: la API y su trabajador en
   proceso solo conocen sus propias URL (`abasto_api`, `abasto_worker`) y nunca la clave del rol que cambia el esquema.

En producción pagada se usa `desplegar.py` como `preDeployCommand` y `abasto-api` como inicio; este archivo no se usa ahí.
"""

import os
import shutil
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # apps/api: `migraciones` vive fuera del paquete de la API

from migraciones import desplegar  # noqa: E402

VARIABLE_MIGRACIONES = "BD_MIGRACIONES_URL"


def entorno_de_la_api(entorno: Mapping[str, str]) -> dict[str, str]:
    """El entorno con que arranca la API: el mismo, menos la URL (y la clave) del rol de migraciones."""
    return {nombre: valor for nombre, valor in entorno.items() if nombre != VARIABLE_MIGRACIONES}


def ejecutable_de_la_api() -> str:
    """`abasto-api` del mismo entorno virtual que este intérprete (en Render, `.venv/bin/abasto-api`)."""
    carpetas = [Path(sys.executable).parent]
    if entorno_virtual := os.environ.get("VIRTUAL_ENV"):
        carpetas += [Path(entorno_virtual) / "bin", Path(entorno_virtual) / "Scripts"]
    for carpeta in carpetas:
        for nombre in ("abasto-api", "abasto-api.exe"):
            if (carpeta / nombre).exists():
                return str(carpeta / nombre)
    if encontrado := shutil.which("abasto-api"):
        return encontrado
    raise FileNotFoundError("no se encontró abasto-api junto al intérprete")


def iniciar(
    migrar: Callable[[str], tuple[str | None, str | None]] = desplegar.migrar,
    reemplazar: Callable[[str, list[str], dict[str, str]], object] = os.execve,
    entorno: Mapping[str, str] = os.environ,
) -> None:
    url = entorno.get(VARIABLE_MIGRACIONES, "").strip()
    if not url:
        print(f"Falta la variable de entorno {VARIABLE_MIGRACIONES}.", file=sys.stderr)  # noqa: T201
        sys.exit(2)
    try:
        antes, despues = migrar(url)
    except Exception as error:  # noqa: BLE001 -- solo el tipo: el mensaje de psycopg puede traer el host o el usuario
        print(f"Las migraciones fallaron ({type(error).__name__}); la API no arranca.", file=sys.stderr)  # noqa: T201
        sys.exit(1)
    print(f"Migraciones al día: {antes or 'vacía'} -> {despues}. Arranca la API.", flush=True)  # noqa: T201
    programa = ejecutable_de_la_api()
    reemplazar(programa, [programa], entorno_de_la_api(entorno))


if __name__ == "__main__":
    iniciar()
