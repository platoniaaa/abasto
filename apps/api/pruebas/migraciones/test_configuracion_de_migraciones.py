"""Configuración de Alembic, ubicaciones, semilla y ayudantes de conexión: pruebas que no necesitan un servidor."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import Script, ScriptDirectory
from migraciones.utiles import preparar_conexion

from abasto_api.semilla import valores_configuracion_semilla
from abasto_api.ubicaciones import (
    RAIZ_API,
    RUTA_ALEMBIC_INI,
    RUTA_DATOS_MIGRACIONES,
    RUTA_ENV_EJEMPLO,
    RUTA_MIGRACIONES,
)
from infra.rutas import RAIZ_REPO


def _entrada(valor: object, motivo: str = "motivo de prueba") -> dict[str, object]:
    return {"valor": valor, "motivo": motivo}


def _escribir(raiz: Path, carpeta: str, contenido: object) -> None:
    (raiz / carpeta).mkdir(parents=True)
    (raiz / carpeta / "configuracion_plataforma.json").write_text(json.dumps(contenido), encoding="utf-8")


@pytest.mark.criterio("RF-BD-027.CA1")
def test_ubicaciones_apuntan_a_archivos_y_carpetas_que_existen() -> None:
    assert RAIZ_API == RAIZ_REPO / "apps" / "api"
    assert RUTA_MIGRACIONES == RAIZ_API / "migraciones" and (RUTA_MIGRACIONES / "env.py").is_file()
    assert RUTA_DATOS_MIGRACIONES == RUTA_MIGRACIONES / "datos" and RUTA_DATOS_MIGRACIONES.is_dir()
    assert RUTA_ALEMBIC_INI == RAIZ_API / "alembic.ini" and RUTA_ALEMBIC_INI.is_file()
    assert RUTA_ENV_EJEMPLO == RAIZ_REPO / ".env.example" and RUTA_ENV_EJEMPLO.is_file()


@pytest.mark.criterio("RF-BD-027.CA1")
def test_alembic_ini_se_resuelve_desde_cualquier_directorio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """CI y las pruebas corren Alembic desde la raíz del repositorio y desde carpetas ajenas, no solo desde apps/api."""
    monkeypatch.chdir(tmp_path)
    config = Config(str(RUTA_ALEMBIC_INI))
    assert config.get_main_option("file_template") == "%(year)d%(month).2d%(day).2d_%(hour).2d%(minute).2d_%(rev)s_%(slug)s"
    guion = ScriptDirectory.from_config(config)
    assert Path(guion.dir) == RUTA_MIGRACIONES
    assert len(guion.get_heads()) == 1


@pytest.mark.criterio("RF-BD-028.CA1")
def test_toda_revision_tiene_downgrade() -> None:
    guion = ScriptDirectory.from_config(Config(str(RUTA_ALEMBIC_INI)))
    revisiones = list(guion.walk_revisions())
    assert revisiones, "migraciones/versions no tiene ninguna revisión"
    for revision in revisiones:
        assert callable(getattr(revision.module, "downgrade", None)), revision.revision


def test_una_revision_generada_con_la_plantilla_pasa_ruff(tmp_path: Path) -> None:
    """`alembic revision` no deja importaciones sobrantes (`sa`), líneas largas ni comillas por reformatear.

    El cuerpo `pass` se cambia por un `op.execute`, como en toda revisión de Abasto: una revisión vacía deja `op` sin usar.
    """
    ubicacion = tmp_path / "migraciones"
    shutil.copytree(RUTA_MIGRACIONES, ubicacion, ignore=shutil.ignore_patterns("__pycache__"))
    config = Config(str(RUTA_ALEMBIC_INI))
    config.set_main_option("script_location", str(ubicacion).replace("%", "%%"))
    nueva = command.revision(config, message="prueba de la plantilla")
    assert isinstance(nueva, Script)
    archivo = Path(nueva.path)
    texto = archivo.read_text(encoding="utf-8").replace("    pass\n", '    op.execute("SELECT 1")\n')
    assert texto.count('op.execute("SELECT 1")') == 2, (
        "la revisión generada debería traer un `pass` en upgrade y otro en downgrade"
    )
    archivo.write_text(texto, encoding="utf-8")
    for orden in (["check"], ["format", "--check"]):
        resultado = subprocess.run(
            [sys.executable, "-m", "ruff", *orden, "--config", str(RAIZ_REPO / "pyproject.toml"), "--no-cache", str(archivo)],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            check=False,
        )
        assert resultado.returncode == 0, resultado.stdout + resultado.stderr


def test_la_semilla_trae_el_lock_timeout_de_migraciones() -> None:
    """El valor lo decide el fundador (00 §8.6): aquí solo importa que exista y que sea un plazo válido (un entero positivo)."""
    segundos = valores_configuracion_semilla()["migracion_lock_timeout_segundos"]
    assert isinstance(segundos, int) and not isinstance(segundos, bool) and segundos > 0


def test_la_semilla_une_las_carpetas_en_orden_y_la_ultima_gana(tmp_path: Path) -> None:
    _escribir(tmp_path, "20261101_a", {"uno": _entrada(1), "dos": _entrada("a")})
    _escribir(tmp_path, "20261102_b", {"dos": _entrada("b"), "tres": _entrada(None)})
    (tmp_path / "20261103_sin_archivo").mkdir()
    (tmp_path / "suelto.txt").write_text("no es una carpeta", encoding="utf-8")
    assert valores_configuracion_semilla(tmp_path) == {"uno": 1, "dos": "b", "tres": None}


@pytest.mark.parametrize(
    "contenido",
    [
        [],
        {"clave": 5},
        {"clave": {"valor": 5}},
        {"clave": {"motivo": "sin valor"}},
        {"clave": {"valor": 5, "motivo": 7}},
    ],
)
def test_la_semilla_rechaza_una_entrada_mal_formada(tmp_path: Path, contenido: object) -> None:
    _escribir(tmp_path, "20261101_a", contenido)
    with pytest.raises(ValueError, match="configuracion_plataforma.json"):
        valores_configuracion_semilla(tmp_path)


@pytest.mark.criterio("RF-BD-028.CA4")
def test_preparar_conexion_fija_el_rol_y_el_plazo_y_confirma() -> None:
    conexion = MagicMock()
    preparar_conexion(conexion, 7)
    sentencias = [llamada.args[0] for llamada in conexion.exec_driver_sql.call_args_list]
    assert sentencias == ["SET ROLE abasto_owner", "SET lock_timeout = '7s'"]
    conexion.commit.assert_called_once_with()


@pytest.mark.criterio("RF-BD-028.CA4")
@pytest.mark.parametrize("segundos", [0, -1])
def test_preparar_conexion_no_acepta_un_plazo_sin_limite(segundos: int) -> None:
    conexion = MagicMock()
    with pytest.raises(ValueError, match="positivo"):
        preparar_conexion(conexion, segundos)
    conexion.exec_driver_sql.assert_not_called()
