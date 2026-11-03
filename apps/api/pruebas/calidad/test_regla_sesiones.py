"""Solo el adaptador crea conexiones y nadie fija el contexto de sesión (06 RF-SEG-003.CA4, RF-ARQ-006.CA3)."""

from pathlib import Path

import pytest

from infra.ci.importaciones import (
    cambios_de_contexto_fuera_de_lugar,
    contexto_de_sesion,
    transacciones_fuera_del_adaptador,
    usos_de_conexion_fuera_del_adaptador,
)
from infra.rutas import RAIZ_REPO


@pytest.mark.criterio("RF-SEG-003.CA4", "RF-ARQ-002.CA3")
def test_el_adaptador_es_el_unico_que_crea_conexiones(tmp_path: Path) -> None:
    assert usos_de_conexion_fuera_del_adaptador(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text("from sqlalchemy.ext.asyncio import create_async_engine\nm = create_async_engine('x')\n")
    assert usos_de_conexion_fuera_del_adaptador(tmp_path) == [("x.py", "create_async_engine")]


@pytest.mark.criterio("RF-ARQ-006.CA3")
def test_sin_contexto_de_sesion(tmp_path: Path) -> None:
    assert contexto_de_sesion(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text("q = \"SET app.empresa_id = '1'\"\nr = \"SELECT set_config('app.rol', 'x', false)\"\n")
    assert contexto_de_sesion(tmp_path) == [("x.py", 1), ("x.py", 2)]


@pytest.mark.criterio("RF-ARQ-006.CA3")
def test_sin_contexto_de_sesion_con_argumentos_anidados_o_en_varias_lineas(tmp_path: Path) -> None:
    (tmp_path / "z.py").write_text(
        "a = \"SELECT set_config('app.x', cast(:e as text), false)\"\n"  # argumento anidado
        'b = """SELECT set_config(\n'  # llamada en varias líneas
        "    'app.y',\n"
        "    coalesce(:e, 'z'),\n"
        "    false\n"
        ')"""\n'
        "c = \"SELECT set_config('app.w', cast(:e as text), true)\"\n"  # local a la transacción: permitido
        'd = """SELECT set_config(\n'
        "    'app.v', lower(trim(:e)), true\n"
        ')"""\n'  # varias líneas y local: permitido
    )
    assert contexto_de_sesion(tmp_path) == [("z.py", 1), ("z.py", 2)]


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


@pytest.mark.criterio("RF-ARQ-006.CA3")
def test_contexto_de_sesion_es_lista_blanca(tmp_path: Path) -> None:
    """Solo `set_config(..., true)` y `SET LOCAL app.*` pasan: lo que PostgreSQL acepte como falso, o no se sepa, se marca."""
    (tmp_path / "w.py").write_text(
        "a = \"SELECT set_config('app.x', :e, :es_local)\"\n"  # 1: parámetro enlazado
        "b = \"SELECT set_config('app.x', :e, 'f')\"\n"  # 2
        "c = \"SELECT set_config('app.x', :e, 'off')\"\n"  # 3
        "d = \"SELECT set_config('app.x', :e, 0::boolean)\"\n"  # 4
        "e = \"SELECT set_config('app.x', :e, FALSE )\"\n"  # 5
        "f = 'SET \"app.empresa_id\" = 1'\n"  # 6: nombre entre comillas
        "g = 'SET SESSION \"app\".rol = 1'\n"  # 7
        "h = \"SELECT set_config('app.x', :e, %s)\"\n"  # 8: marcador de psycopg
        "i = \"SELECT set_config('app.x', :e, TRUE)\"\n"  # permitidos desde aquí
        "j = \"SELECT set_config('app.x', :e, 'true' )\"\n"
        "k = 'SET LOCAL \"app.empresa_id\" = 1'\n"
        "m = 'set local app.rol = 1'\n"
        "n = 'SET statement_timeout = 1'\n"
    )
    assert contexto_de_sesion(tmp_path) == [("w.py", numero) for numero in range(1, 9)]


@pytest.mark.criterio("RF-SEG-003.CA4", "RF-SEG-003.CA1")
def test_solo_el_adaptador_abre_transacciones_y_fija_el_contexto(tmp_path: Path) -> None:
    assert transacciones_fuera_del_adaptador(RAIZ_REPO / "apps/api/src/abasto_api") == []
    (tmp_path / "x.py").write_text(
        "async def f(motor, sesion):\n"
        "    async with motor.begin() as c:\n"
        "        pass\n"
        "    async with motor.connect() as c:\n"
        "        pass\n"
        "    await sesion.begin_nested()\n"
        "q = 'SELECT app.fijar_contexto(:e)'\n"
    )
    assert transacciones_fuera_del_adaptador(tmp_path) == [
        ("x.py", ".begin("),
        ("x.py", ".begin_nested("),
        ("x.py", ".connect("),
        ("x.py", "app.fijar_contexto"),
    ]
    (tmp_path / "bd").mkdir()
    (tmp_path / "bd" / "adaptador.py").write_text("async def g(motor):\n    async with motor.connect() as c:\n        pass\n")
    assert ("bd/adaptador.py", ".connect(") not in transacciones_fuera_del_adaptador(tmp_path)


@pytest.mark.criterio("RF-BD-004.CA7")
def test_solo_registro_e_invitacion_cambian_de_contexto(tmp_path: Path) -> None:
    assert cambios_de_contexto_fuera_de_lugar(RAIZ_REPO / "apps/api/src/abasto_api") == []
    for ruta in ("empresas/crear.py", "invitaciones/aceptar.py", "rutas/sucursales.py"):
        (tmp_path / ruta).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / ruta).write_text(
            "from abasto_api.bd.adaptador import cambiar_contexto_a_sistema\n"
            "async def f(s, e):\n    await cambiar_contexto_a_sistema(s, e)\n"
        )
    assert cambios_de_contexto_fuera_de_lugar(tmp_path) == [("rutas/sucursales.py", "cambiar_contexto_a_sistema")]
