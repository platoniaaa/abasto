"""Genera `apps/web/src/lib/auth/claves_auth.generado.ts` desde la semilla de configuración (D23 y decisión 14.15 del plan B1).

`abasto_auth` no puede leer la base `abasto` (06 RF-SEG-002.CA3), así que la web recibe como constantes los valores que usa
Better Auth. Una prueba de `calidad` exige que el archivo esté al día; cambiar un valor exige publicar la web.

Uso: `uv run python -m infra.local.claves_auth --escribir` (guarda el archivo) o `--verificar` (sale con 1 si difiere).
"""

import argparse
import json
import sys
from collections.abc import Mapping, Sequence

from abasto_api.semilla import valores_configuracion_semilla
from infra.rutas import RAIZ_REPO

# Las nueve claves de D23, la versión de los términos (decisión 14.15) y la vigencia de la reautenticación (decisión 14.14).
CLAVES: tuple[str, ...] = (
    "contrasena_largo_min",
    "jwt_api_vigencia_minutos",
    "login_bloqueo_intentos",
    "login_bloqueo_minutos",
    "reautenticacion_vigencia_minutos",
    "recuperacion_contrasena_vigencia_minutos",
    "sesion_super_admin_vigencia_horas",
    "sesion_vigencia_dias_corridos",
    "tasa_correo_cuenta_por_destinatario_hora",
    "terminos_version_vigente",
    "verificacion_correo_vigencia_horas",
)

RUTA_GENERADA = RAIZ_REPO / "apps" / "web" / "src" / "lib" / "auth" / "claves_auth.generado.ts"
CABECERA = "// Generado por `uv run python -m infra.local.claves_auth --escribir`. No editar a mano.\n"


def contenido_generado(valores: Mapping[str, object] | None = None) -> str:
    """El archivo TypeScript con una línea por clave, en orden alfabético; `KeyError` si falta alguna clave."""
    origen = valores_configuracion_semilla() if valores is None else valores
    lineas = [f"  {clave}: {json.dumps(origen[clave], ensure_ascii=False)}," for clave in CLAVES]
    return CABECERA + "export const CLAVES_AUTH = {\n" + "\n".join(lineas) + "\n} as const;\n"


def main(argv: Sequence[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description="Genera claves_auth.generado.ts desde la semilla de configuración.")
    grupo = analizador.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--escribir", action="store_true", help="guarda el archivo generado")
    grupo.add_argument("--verificar", action="store_true", help="sale con 1 si el archivo no está al día")
    argumentos = analizador.parse_args(argv)
    texto = contenido_generado()
    if argumentos.escribir:
        RUTA_GENERADA.write_text(texto, encoding="utf-8", newline="\n")
        print(f"Escrito {RUTA_GENERADA.relative_to(RAIZ_REPO).as_posix()}")
        return 0
    if not RUTA_GENERADA.is_file() or RUTA_GENERADA.read_text(encoding="utf-8") != texto:
        print(
            "claves_auth.generado.ts no está al día: corre `uv run python -m infra.local.claves_auth --escribir`.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
