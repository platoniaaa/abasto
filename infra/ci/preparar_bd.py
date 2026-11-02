"""Deja lista la base PostgreSQL de un job de CI: aplica `roles.sql` (con los roles de Supabase simulados) y, con `--migrar`,
las migraciones.

Uso: `uv run python -m infra.ci.preparar_bd [--migrar]`, con el servicio `postgres` de la imagen de `[postgres.ci]` ya sano y el
entorno del flujo (`BD_ADMIN_URL`, `BD_CLAVE_*` y `BD_MIGRACIONES_URL`, todos falsos de CI). A diferencia de
`infra.local.levantar` no necesita el PostgreSQL portátil del equipo: solo `psql` (15 o más nuevo, por `\\getenv`) en el PATH.
"""

import argparse
import os
import sys
from collections.abc import Mapping, Sequence

from infra.local.bd_local import ErrorBdLocal, aplicar_migraciones, aplicar_roles, salida_en_utf8


def preparar(entorno: Mapping[str, str], *, migrar: bool) -> None:
    """Aplica los roles y, si se pide, las migraciones; lanza `KeyError` con el nombre de la variable que falte."""
    aplicar_roles(entorno["BD_ADMIN_URL"], entorno, simular_supabase=True)
    if migrar:
        aplicar_migraciones(entorno["BD_MIGRACIONES_URL"])


def main(argv: Sequence[str] | None = None) -> int:
    salida_en_utf8()
    analizador = argparse.ArgumentParser(description="Aplica los roles (y las migraciones) a la base de un job de CI.")
    analizador.add_argument("--migrar", action="store_true", help="además aplica las migraciones con abasto_migraciones")
    datos = analizador.parse_args(argv)
    try:
        preparar(os.environ, migrar=datos.migrar)
    except KeyError as error:
        print(f"Falta la variable de entorno {error.args[0]}.", file=sys.stderr)
        return 1
    except ErrorBdLocal as error:
        print(f"No se pudo preparar la base: {error}", file=sys.stderr)
        return 1
    print("Base de CI lista" + (" y migrada." if datos.migrar else "."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
