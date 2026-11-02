"""Compatibilidad de la rama con el código de la versión anterior (06 RF-PRU-008.CA3, RF-ARQ-012.CA3)."""

import os
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from utiles_bd import revision_de

from abasto_api.ubicaciones import RUTA_ALEMBIC_INI
from infra.ci import compatibilidad_anterior
from infra.ci.compatibilidad_anterior import (
    comando_de_compatibilidad,
    main,
    preparar_base_objetivo,
    referencia_anterior,
)
from infra.local.bd_local import borrar_base


@pytest.mark.criterio("RF-PRU-008.CA3")
def test_referencia_anterior() -> None:
    assert referencia_anterior([], "origin/main") == "origin/main"
    assert referencia_anterior(["v2027.01.1", "v2027.02.1", "otra"], "origin/main") == "v2027.02.1"


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-008.CA3", "RF-ARQ-012.CA3", "RF-BD-028.CA2")
def test_compatibilidad_usa_el_esquema_nuevo(tmp_path: Path, conexion_admin) -> None:
    urls = preparar_base_objetivo(os.environ["BD_ADMIN_URL"])
    try:
        assert revision_de(urls.migraciones) == ScriptDirectory.from_config(Config(str(RUTA_ALEMBIC_INI))).get_current_head()
        argumentos, entorno = comando_de_compatibilidad(tmp_path, urls)
        assert entorno["BD_OBJETIVO_URL"] == urls.migraciones and "not objetos_rotos and not cabeza_propia" in argumentos
    finally:
        borrar_base(os.environ["BD_ADMIN_URL"], urls.nombre)


@pytest.mark.criterio("RF-PRU-008.CA3")
def test_main_sale_con_1_si_la_referencia_no_admite_el_objetivo(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """Sin clúster: la referencia cuyo `conftest` no menciona `BD_OBJETIVO_URL` corta antes de crear base ni worktree."""
    monkeypatch.setenv("BD_ADMIN_URL", "postgresql://no-se-usa@127.0.0.1:1/postgres")
    monkeypatch.setattr(compatibilidad_anterior, "_conftest_admite_objetivo", lambda referencia: False)
    assert main(["--base", "referencia-sin-modo"]) == 1
    assert "La referencia referencia-sin-modo no admite BD_OBJETIVO_URL" in capsys.readouterr().err


def test_conexion_admin_de_infra_es_la_comun(request: pytest.FixtureRequest) -> None:
    """Una sola definición de `conexion_admin` (en `infra.pruebas_comunes`) para `apps/api` e `infra/ci`."""
    (definicion,) = request._fixturemanager.getfixturedefs("conexion_admin", request.node) or []  # noqa: SLF001
    assert definicion.func.__module__ == "infra.pruebas_comunes"
