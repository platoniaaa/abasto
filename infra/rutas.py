"""Rutas fijas del repositorio, para que ninguna herramienta ni prueba las repita."""

from pathlib import Path

RAIZ_REPO: Path = Path(__file__).resolve().parent.parent

_CARPETA_REQUERIMIENTOS: Path = RAIZ_REPO / "docs" / "requerimientos"

RUTA_00: Path = _CARPETA_REQUERIMIENTOS / "00-convenciones-y-glosario.md"
RUTA_01: Path = _CARPETA_REQUERIMIENTOS / "01-plataforma-y-planes.md"
RUTA_06: Path = _CARPETA_REQUERIMIENTOS / "06-arquitectura-seguridad-y-rnf.md"
RUTA_07: Path = _CARPETA_REQUERIMIENTOS / "07-modelo-de-datos-y-api.md"
RUTA_08: Path = _CARPETA_REQUERIMIENTOS / "08-etapas-y-construccion.md"

RUTA_PLAN: Path = RAIZ_REPO / "docs" / "plan" / "2026-11-01-b0-cimientos.md"

RUTAS_CAPITULOS: dict[str, Path] = {
    "01": _CARPETA_REQUERIMIENTOS / "01-plataforma-y-planes.md",
    "02": _CARPETA_REQUERIMIENTOS / "02-datos-y-cargas.md",
    "03": _CARPETA_REQUERIMIENTOS / "03-motor-de-calculo.md",
    "04": _CARPETA_REQUERIMIENTOS / "04-sugerencias-compras-e-indicadores.md",
    "05": _CARPETA_REQUERIMIENTOS / "05-abastin.md",
    "06": RUTA_06,
    "07": RUTA_07,
    "08": RUTA_08,
}
