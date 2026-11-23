"""La revisión de datos de B1 siembra `avisos_refresco_segundos` y deja su fila de auditoría (07 RF-BD-028.CA3, RF-BD-021.CA7)."""

from pathlib import Path

import pytest
from migraciones.utiles import CARPETA_B1_AVISOS, VIGENTE_DESDE_B1, lotes, sembrar_configuracion
from sqlalchemy import create_engine
from utiles_bd import (
    REVISIONES_DE_DATOS_ANTERIORES_A_LA_AUDITORIA,
    revision_por_slug,
    revisiones_de_datos_sin_auditoria,
    valores_vigentes,
)

from abasto_api.semilla import valores_configuracion_semilla
from abasto_api.ubicaciones import RUTA_MIGRACIONES
from abasto_api.url_conexion import url_sqlalchemy


@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-028.CA3")
def test_siembra_avisos_refresco(conexion_migrada) -> None:
    assert valores_vigentes(conexion_migrada)["avisos_refresco_segundos"] == 60
    assert valores_configuracion_semilla()["avisos_refresco_segundos"] == 60


@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-028.CA3", "RF-BD-021.CA7")
def test_revision_de_datos_escribe_su_auditoria(conexion_migrada) -> None:
    rev = revision_por_slug("datos_avisos_refresco")
    assert conexion_migrada.execute(
        "SELECT empresa_id, actor_usuario_id, actor_tipo, entidad, entidad_id, detalle, traza_id, canal FROM abasto.auditoria "
        "WHERE accion = 'mantencion.migracion_datos' AND detalle->>'revision' = %s",
        (rev,),
    ).fetchall() == [(None, None, "sistema", "configuracion_plataforma", None, {"revision": rev, "filas": 1}, rev, "script")]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-028.CA3", "RF-BD-029.CA3")
def test_sembrar_configuracion_dos_veces_no_inserta(base_desechable) -> None:
    with create_engine(url_sqlalchemy(base_desechable.migraciones)).begin() as conexion:
        assert sembrar_configuracion(conexion, CARPETA_B1_AVISOS, VIGENTE_DESDE_B1) == 0


@pytest.mark.criterio("RF-BD-028.CA3")
def test_revisiones_de_datos_auditan(tmp_path: Path) -> None:
    assert revisiones_de_datos_sin_auditoria(RUTA_MIGRACIONES / "versions", REVISIONES_DE_DATOS_ANTERIORES_A_LA_AUDITORIA) == []
    (tmp_path / "20261102_1300_abc123_datos_demo.py").write_text(
        "def upgrade():\n    insertar_si_no_existe(op.get_bind(), 'plan', [])\n"
    )
    assert revisiones_de_datos_sin_auditoria(tmp_path, frozenset()) == ["20261102_1300_abc123_datos_demo.py"]


@pytest.mark.criterio("RF-BD-028.CA3")
def test_lotes() -> None:
    assert [list(lote) for lote in lotes([1, 2, 3, 4, 5], 2)] == [[1, 2], [3, 4], [5]]
