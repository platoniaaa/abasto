"""Lista los últimos correos del buzón local (D16): `uv run python -m infra.local.buzon [--ultimos N] [--para correo]`.

El buzón es una carpeta de archivos (`ABASTO_BUZON_DIR`, por defecto `.buzon/` del worktree) con un `.eml` y un `.json` por
correo. Cada mensaje sale como `{creado_en}  {tipo}  {destinatario}  {asunto}` y, por cada enlace, `  enlace: {url}`; el más
nuevo primero. No imprime cuerpos. Sirve para tomar a mano el enlace de una invitación o de una verificación.
"""

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from abasto_api.correo.buzon import listar_mensajes
from infra.local.bd_local import salida_en_utf8
from infra.rutas import RAIZ_REPO

ULTIMOS_POR_DEFECTO = 10


def carpeta_por_defecto() -> Path:
    """`ABASTO_BUZON_DIR` si está definida y no vacía; si no, `.buzon/` de la raíz del repositorio."""
    return Path(os.environ.get("ABASTO_BUZON_DIR") or RAIZ_REPO / ".buzon")


def principal(argv: Sequence[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(
        prog="python -m infra.local.buzon", description="Lista los últimos correos del buzón local."
    )
    analizador.add_argument("--carpeta", type=Path, help="carpeta del buzón (por defecto ABASTO_BUZON_DIR o .buzon/)")
    analizador.add_argument(
        "--ultimos", type=int, default=ULTIMOS_POR_DEFECTO, help=f"cuántos mostrar ({ULTIMOS_POR_DEFECTO} por defecto)"
    )
    analizador.add_argument("--para", help="solo los correos para esta dirección")
    args = analizador.parse_args(argv)
    carpeta: Path = args.carpeta if args.carpeta is not None else carpeta_por_defecto()
    mensajes = listar_mensajes(carpeta, ultimos=args.ultimos, para=args.para)
    if not mensajes:
        print(f"El buzón está vacío ({carpeta}).")
        return 0
    for mensaje in mensajes:
        print(f"{mensaje.creado_en.isoformat()}  {mensaje.tipo}  {mensaje.destinatario}  {mensaje.asunto}")
        for enlace in mensaje.enlaces:
            print(f"  enlace: {enlace}")
    return 0


if __name__ == "__main__":
    salida_en_utf8()
    sys.exit(principal())
