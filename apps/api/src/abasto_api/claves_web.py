"""Las claves de `configuracion_plataforma` que la web lee sin pedírselas a la API (D38 del plan de B1).

`uv run python -m abasto_api.claves_web exportar` escribe `apps/web/src/lib/claves_web.generado.json` desde la semilla de las
migraciones; `verificar` sale con 1 si el archivo está desactualizado. La web las usa en las páginas legales (plazos, versión) y
en la campana de avisos (frecuencia de refresco). Cambiarlas en el panel de plataforma exige publicar la web.
"""

import argparse
import json
import sys
from pathlib import Path

from abasto_api.semilla import valores_configuracion_semilla
from abasto_api.ubicaciones import RUTA_DATOS_MIGRACIONES

RUTA_EXPORTACION: Path = Path(__file__).resolve().parents[4] / "apps/web/src/lib/claves_web.generado.json"

MENSAJE_DESACTUALIZADO = (
    'apps/web/src/lib/claves_web.generado.json está desactualizado: corre "uv run python -m abasto_api.claves_web exportar"'
)

# Claves fijas, además de todas las `retencion_*` (06 RF-SEG-031: la política de privacidad declara todos los plazos).
CLAVES_FIJAS: tuple[str, ...] = (
    "avisos_refresco_segundos",
    "derechos_respuesta_dias_corridos",
    "eliminacion_gracia_dias_corridos",
    "incidente_aviso_empresas_horas",
    "subencargado_aviso_dias_corridos",
    "terminos_version_vigente",
)


def claves_de_la_web(raiz: Path = RUTA_DATOS_MIGRACIONES) -> dict[str, object]:
    """Clave → valor de la semilla, solo las que lee la web, ordenadas por clave."""
    semilla = valores_configuracion_semilla(raiz)
    faltan = [clave for clave in CLAVES_FIJAS if clave not in semilla]
    if faltan:
        raise ValueError(f"La semilla no trae las claves que lee la web: {', '.join(faltan)}.")
    elegidas = {clave: valor for clave, valor in semilla.items() if clave in CLAVES_FIJAS or clave.startswith("retencion_")}
    return dict(sorted(elegidas.items()))


def exportar_claves_web(raiz: Path = RUTA_DATOS_MIGRACIONES) -> str:
    """El archivo de la web: claves ordenadas, sangría de 2 espacios, `ensure_ascii=False` y salto de línea final."""
    return json.dumps(claves_de_la_web(raiz), indent=2, ensure_ascii=False) + "\n"


def principal(argumentos: list[str] | None = None) -> int:
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]  # Windows usa cp1252 por defecto
    analizador = argparse.ArgumentParser(prog="abasto_api.claves_web", description=__doc__)
    analizador.add_argument("accion", choices=["exportar", "verificar"])
    analizador.add_argument("--ruta", type=Path, default=RUTA_EXPORTACION, help="archivo de la web (por defecto, el de apps/web)")
    datos = analizador.parse_args(argumentos)
    if datos.accion == "exportar":
        with datos.ruta.open("w", encoding="utf-8", newline="\n") as archivo:
            archivo.write(exportar_claves_web())
        return 0
    if datos.ruta.is_file() and datos.ruta.read_text(encoding="utf-8") == exportar_claves_web():
        return 0
    print(MENSAJE_DESACTUALIZADO, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(principal())
