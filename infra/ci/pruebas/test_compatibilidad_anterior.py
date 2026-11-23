"""Compatibilidad de la rama con el código de la versión anterior (06 RF-PRU-008.CA3, RF-ARQ-012.CA3)."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from utiles_bd import revision_de

from abasto_api.ubicaciones import RUTA_ALEMBIC_INI
from infra.ci import compatibilidad_anterior
from infra.ci.compatibilidad_anterior import (
    comando_de_compatibilidad,
    deselecciones_en_la_referencia,
    main,
    preparar_base_objetivo,
    pruebas_cabeza_propia_de_la_rama,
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


@pytest.mark.criterio("RF-PRU-008.CA3")
def test_deselecciona_solo_los_nodos_cabeza_propia_que_existen_en_la_referencia(tmp_path: Path) -> None:
    (tmp_path / "apps/api/pruebas/api").mkdir(parents=True)
    (tmp_path / "apps/api/pruebas/api/test_vieja.py").write_text("", encoding="utf-8")
    nodos = ["apps/api/pruebas/api/test_vieja.py::test_a[plan]", "apps/api/pruebas/api/test_nueva.py::test_b"]
    assert deselecciones_en_la_referencia(nodos, tmp_path) == ["--deselect", "apps/api/pruebas/api/test_vieja.py::test_a[plan]"]


@pytest.mark.criterio("RF-PRU-008.CA3")
def test_comando_lleva_las_deselecciones_y_mantiene_las_marcas(tmp_path: Path) -> None:
    (tmp_path / "apps/api/pruebas").mkdir(parents=True)
    (tmp_path / "apps/api/pruebas/test_x.py").write_text("", encoding="utf-8")
    urls = SimpleNamespace(migraciones="postgresql://no-se-usa@127.0.0.1:1/x")
    argumentos, _ = comando_de_compatibilidad(tmp_path, urls, ["apps/api/pruebas/test_x.py::test_y"])  # type: ignore[arg-type]
    assert "not objetos_rotos and not cabeza_propia" in argumentos
    assert argumentos[-2:] == ["--deselect", "apps/api/pruebas/test_x.py::test_y"]


@pytest.mark.criterio("RF-PRU-008.CA3")
def test_la_rama_marca_cabeza_propia_las_pruebas_atadas_a_su_cabeza() -> None:
    nodos = pruebas_cabeza_propia_de_la_rama()
    assert "apps/api/pruebas/api/test_salud.py::test_lista_con_base_atrasada" in nodos
    assert "apps/api/pruebas/datos_referencia/test_tablas_referencia.py::test_rls_forzada_y_lectura_global[plan]" in nodos
    assert all(
        "::" in nodo and not nodo.startswith(("apps/api/pruebas/aislamiento", "apps/api/pruebas/migraciones")) for nodo in nodos
    )
