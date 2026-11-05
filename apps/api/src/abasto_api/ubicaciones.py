"""Rutas fijas de `apps/api`, para que ninguna herramienta ni prueba las repita (07 RF-BD-027.CA1)."""

from pathlib import Path

RAIZ_API: Path = Path(__file__).resolve().parents[2]
"""`apps/api`: la carpeta que tiene `alembic.ini`, `migraciones/` y `pruebas/`."""

RAIZ_REPO: Path = RAIZ_API.parents[1]
"""La raíz del repositorio (o del worktree)."""

RUTA_MIGRACIONES: Path = RAIZ_API / "migraciones"
RUTA_DATOS_MIGRACIONES: Path = RUTA_MIGRACIONES / "datos"
RUTA_ALEMBIC_INI: Path = RAIZ_API / "alembic.ini"
RUTA_ENV_EJEMPLO: Path = RAIZ_REPO / ".env.example"
