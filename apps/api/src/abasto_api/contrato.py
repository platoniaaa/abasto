"""Contrato OpenAPI de la API: se genera sin levantar el servidor y se guarda en `apps/api/openapi.json` (06 RNF-API-001.CA1).

`uv run python -m abasto_api.contrato exportar` reescribe el archivo; `verificar` sale con 1 si está desactualizado. Los tipos de
la web se generan de ese archivo (`npm run tipos:api -w apps/web`).
"""

import argparse
import json
import sys
from pathlib import Path

from pydantic import SecretStr

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.config import Configuracion

RUTA_CONTRATO: Path = Path(__file__).resolve().parents[2] / "openapi.json"

MENSAJE_DESACTUALIZADO = 'apps/api/openapi.json está desactualizado: corre "uv run python -m abasto_api.contrato exportar"'

# Valores sintéticos: crear la aplicación no abre conexiones, así que el contrato no depende del entorno ni de la base.
_VERSION_DEL_CONTRATO = "contrato"
_URL_SINTETICA = SecretStr("postgresql://sintetico@localhost/sintetico")
_CLAVE_SINTETICA = SecretStr("c" * 32)
_ORIGEN_SINTETICO = "http://localhost:3000"


def generar_contrato() -> str:
    """El contrato OpenAPI de la aplicación, con claves ordenadas, sangría de 2 espacios y salto de línea final."""
    config = Configuracion(
        ambiente="ci",
        version=_VERSION_DEL_CONTRATO,
        bd_api_url=_URL_SINTETICA,
        bd_trabajador_url=_URL_SINTETICA,
        cursor_clave_hmac=_CLAVE_SINTETICA,
        web_origen=_ORIGEN_SINTETICO,
        web_jwks_url=f"{_ORIGEN_SINTETICO}/api/auth/jwks",
    )
    app = crear_aplicacion(config)
    return json.dumps(app.openapi(), sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def exportar(ruta: Path = RUTA_CONTRATO) -> None:
    """Escribe el contrato actual en `ruta` (UTF-8, saltos de línea `\\n`)."""
    with ruta.open("w", encoding="utf-8", newline="\n") as archivo:
        archivo.write(generar_contrato())


def verificar(ruta: Path = RUTA_CONTRATO) -> bool:
    """Verdadero si el archivo guardado es idéntico al contrato actual."""
    if not ruta.is_file():
        return False
    with ruta.open(encoding="utf-8", newline="") as archivo:
        return archivo.read() == generar_contrato()


def principal(argumentos: list[str] | None = None) -> int:
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]  # Windows usa cp1252 por defecto
    analizador = argparse.ArgumentParser(prog="abasto_api.contrato", description=__doc__)
    analizador.add_argument("accion", choices=["exportar", "verificar"])
    analizador.add_argument(
        "--ruta", type=Path, default=RUTA_CONTRATO, help="archivo del contrato (por defecto, apps/api/openapi.json)"
    )
    datos = analizador.parse_args(argumentos)
    if datos.accion == "exportar":
        exportar(datos.ruta)
        return 0
    if verificar(datos.ruta):
        return 0
    print(MENSAJE_DESACTUALIZADO, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(principal())
