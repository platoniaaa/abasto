"""Estructura del monorepo (06 RF-ARQ-002.CA1)."""

import pytest

from infra.rutas import RAIZ_REPO


@pytest.mark.criterio("RF-ARQ-002.CA1")
def test_estructura_del_repositorio() -> None:
    carpetas = (
        "apps/web",
        "apps/api/src/abasto_api",
        "apps/api/migraciones",
        "apps/api/pruebas",
        "packages/engine/src/abasto_motor",
        "packages/engine/pruebas",
        "pruebas_e2e",
        "infra",
        "docs",
        ".github/workflows",
    )
    for ruta in carpetas:
        assert (RAIZ_REPO / ruta).is_dir(), ruta
    for ruta in ("pyproject.toml", "uv.lock", "package-lock.json"):
        assert (RAIZ_REPO / ruta).is_file(), ruta
    assert not (RAIZ_REPO / "apps/web/package-lock.json").exists()  # un solo lockfile de npm, en la raíz del workspace
