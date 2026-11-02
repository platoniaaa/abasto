"""Compatibilidad de la rama con el código de la versión anterior (06 RF-PRU-008.CA3, RF-ARQ-012.CA3)."""

import os
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from utiles_bd import revision_de

from abasto_api.ubicaciones import RUTA_ALEMBIC_INI
from infra.ci.compatibilidad_anterior import comando_de_compatibilidad, preparar_base_objetivo, referencia_anterior


@pytest.mark.criterio("RF-PRU-008.CA3")
def test_referencia_anterior() -> None:
    assert referencia_anterior([], "origin/main") == "origin/main"
    assert referencia_anterior(["v2027.01.1", "v2027.02.1", "otra"], "origin/main") == "v2027.02.1"


@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-008.CA3", "RF-ARQ-012.CA3")
def test_compatibilidad_usa_el_esquema_nuevo(tmp_path: Path, conexion_admin) -> None:
    urls = preparar_base_objetivo(os.environ["BD_ADMIN_URL"])
    try:
        assert revision_de(urls.migraciones) == ScriptDirectory.from_config(Config(str(RUTA_ALEMBIC_INI))).get_current_head()
        argumentos, entorno = comando_de_compatibilidad(tmp_path, urls)
        assert entorno["BD_OBJETIVO_URL"] == urls.migraciones and "not objetos_rotos and not cabeza_propia" in argumentos
    finally:
        from infra.local.bd_local import borrar_base

        borrar_base(os.environ["BD_ADMIN_URL"], urls.nombre)
