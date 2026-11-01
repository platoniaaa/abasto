"""Pureza del motor: `abasto_motor` no importa infraestructura ni la API (06 RF-ARQ-002.CA2)."""

from pathlib import Path

import pytest

from infra.ci.importaciones import MODULOS_PROHIBIDOS_EN_MOTOR, importaciones_prohibidas
from infra.rutas import RAIZ_REPO


@pytest.mark.criterio("RF-ARQ-002.CA2")
def test_prohibidos_son_los_de_la_especificacion() -> None:
    assert MODULOS_PROHIBIDOS_EN_MOTOR == (
        "sqlalchemy",
        "psycopg",
        "fastapi",
        "httpx",
        "anthropic",
        "boto3",
        "procrastinate",
        "abasto_api",
    )


@pytest.mark.criterio("RF-ARQ-002.CA2")
def test_motor_no_importa_paquetes_prohibidos() -> None:
    assert importaciones_prohibidas(RAIZ_REPO / "packages/engine/src/abasto_motor", MODULOS_PROHIBIDOS_EN_MOTOR) == []


@pytest.mark.criterio("RF-ARQ-002.CA2")
def test_detecta_importacion_prohibida(tmp_path: Path) -> None:
    (tmp_path / "m.py").write_text("from sqlalchemy import select\nimport abasto_api.config\nimport polars\n")
    assert importaciones_prohibidas(tmp_path, MODULOS_PROHIBIDOS_EN_MOTOR) == [("m.py", "abasto_api"), ("m.py", "sqlalchemy")]


@pytest.mark.criterio("RF-ARQ-002.CA2")
def test_falla_si_la_raiz_no_existe(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="no_existe"):
        importaciones_prohibidas(tmp_path / "no_existe", MODULOS_PROHIBIDOS_EN_MOTOR)
