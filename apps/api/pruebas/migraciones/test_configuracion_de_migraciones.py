"""Configuración de Alembic, ubicaciones, semilla y ayudantes de conexión: pruebas que no necesitan un servidor."""

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from migraciones.utiles import preparar_conexion, url_con_controlador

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


def test_la_semilla_trae_el_lock_timeout_de_migraciones() -> None:
    assert valores_configuracion_semilla()["migracion_lock_timeout_segundos"] == 5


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


@pytest.mark.parametrize(
    ("entrada", "salida"),
    [
        ("postgresql://u:p@127.0.0.1:5432/abasto", "postgresql+psycopg://u:p@127.0.0.1:5432/abasto"),
        ("postgres://u:p@h/b?sslmode=require", "postgresql+psycopg://u:p@h/b?sslmode=require"),
        ("postgresql+psycopg://u:p@h/b", "postgresql+psycopg://u:p@h/b"),
    ],
)
def test_url_con_controlador(entrada: str, salida: str) -> None:
    assert url_con_controlador(entrada) == salida


def test_url_con_controlador_rechaza_otros_motores() -> None:
    with pytest.raises(ValueError, match="postgresql://"):
        url_con_controlador("mysql://u:p@h/b")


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
