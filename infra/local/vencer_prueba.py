"""Solo local: deja vencida la prueba de una empresa, para el recorrido `pruebas_e2e/recorrido_prueba_y_panel.mjs`.

Corre con `BD_MIGRACIONES_URL` (BYPASSRLS), como las semillas locales. Mueve `desde` y `vence_en` del plan vigente al pasado
(el CHECK pide `vence_en > desde`). Nunca corre fuera de una base local.

Uso: `uv run --env-file .env python infra/local/vencer_prueba.py "<nombre de fantasía>"`
"""

import os
import sys
from pathlib import Path

import psycopg


def _url() -> str:
    url = os.environ.get("BD_MIGRACIONES_URL")
    if not url:
        for linea in (Path(__file__).resolve().parents[2] / ".env").read_text(encoding="utf-8").splitlines():
            if linea.startswith("BD_MIGRACIONES_URL="):
                url = linea.split("=", 1)[1].strip().strip('"')
    if not url or not ("@127.0.0.1:" in url or "@localhost:" in url):
        raise SystemExit("vencer_prueba solo corre contra una base local")
    return url


def main() -> None:
    nombre = sys.argv[1]
    with psycopg.connect(_url()) as conexion:
        filas = conexion.execute(
            """
            UPDATE abasto.plan_asignado pa SET desde = now() - interval '31 days', vence_en = now() - interval '1 day'
              FROM abasto.empresa e, abasto.plan p
             WHERE e.id = pa.empresa_id AND p.id = pa.plan_id AND e.nombre_fantasia = %s
               AND pa.hasta IS NULL AND p.codigo = 'prueba'
            """,
            (nombre,),
        ).rowcount
    if filas != 1:
        raise SystemExit(f"No encontré una empresa en prueba llamada {nombre!r}")
    print(f"Prueba vencida: {nombre}")


if __name__ == "__main__":
    main()
