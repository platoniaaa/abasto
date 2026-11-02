"""Solo el adaptador crea conexiones y nadie fija el contexto de sesión (06 RF-SEG-003.CA4, RF-ARQ-006.CA3)."""

from pathlib import Path

import pytest

from infra.ci.importaciones import contexto_de_sesion, usos_de_conexion_fuera_del_adaptador
from infra.rutas import RAIZ_REPO


@pytest.mark.criterio("RF-SEG-003.CA4")
def test_solo_el_adaptador_crea_conexiones(tmp_path: Path) -> None:
    assert usos_de_conexion_fuera_del_adaptador(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text("from sqlalchemy.ext.asyncio import create_async_engine\nm = create_async_engine('x')\n")
    assert usos_de_conexion_fuera_del_adaptador(tmp_path) == [("x.py", "create_async_engine")]


@pytest.mark.criterio("RF-ARQ-006.CA3")
def test_sin_contexto_de_sesion(tmp_path: Path) -> None:
    assert contexto_de_sesion(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text("q = \"SET app.empresa_id = '1'\"\nr = \"SELECT set_config('app.rol', 'x', false)\"\n")
    assert contexto_de_sesion(tmp_path) == [("x.py", 1), ("x.py", 2)]


@pytest.mark.criterio("RF-SEG-003.CA4")
def test_la_regla_ve_cada_forma_de_abrir_conexiones(tmp_path: Path) -> None:
    (tmp_path / "y.py").write_text(
        "import psycopg\n"
        "from psycopg import AsyncConnection\n"
        "a = psycopg.connect('x')\n"
        "b = AsyncConnection.connect('x')\n"
        "c = AsyncSession(motor)\n"
        "d = sessionmaker(motor)\n"
    )
    assert usos_de_conexion_fuera_del_adaptador(tmp_path) == [
        ("y.py", "AsyncConnection.connect"),
        ("y.py", "AsyncSession("),
        ("y.py", "psycopg.connect"),
        ("y.py", "sessionmaker"),
    ]
    (tmp_path / "bd").mkdir()
    (tmp_path / "bd" / "adaptador.py").write_text("m = create_async_engine('x')\n")
    assert ("bd/adaptador.py", "create_async_engine") not in usos_de_conexion_fuera_del_adaptador(tmp_path)
