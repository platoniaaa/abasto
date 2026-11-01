"""Configuración raíz de pytest: complementos compartidos por todo el monorepo.

Queda fuera de `files` de mypy (ver `pyproject.toml`).
"""

pytest_plugins = ["pytester", "infra.pruebas_comunes"]
