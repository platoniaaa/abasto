"""Reglas de código: la vigencia se lee con las funciones de la base y la auditoría se escribe en un lugar (07 RF-BD-020, 021)."""

from pathlib import Path

import pytest

from infra.ci.importaciones import inserciones_en_auditoria, reimplementaciones_de_vigencia
from infra.rutas import RAIZ_REPO


@pytest.mark.criterio("RF-BD-020.CA3")
def test_nadie_reimplementa_la_vigencia(tmp_path: Path) -> None:
    assert reimplementaciones_de_vigencia(RAIZ_REPO / "apps/api/src/abasto_api") == []
    assert (
        reimplementaciones_de_vigencia(
            RAIZ_REPO / "apps/api/pruebas", excluir=("calidad/test_reglas_de_auditoria_y_vigencia.py",)
        )
        == []
    )
    (tmp_path / "x.py").write_text('q = "SELECT valor FROM abasto.configuracion_plataforma ORDER BY vigente_desde DESC"\n')
    assert reimplementaciones_de_vigencia(tmp_path) == [("x.py", 1)]


@pytest.mark.criterio("RF-BD-021.CA2")
def test_un_solo_escritor_de_auditoria() -> None:
    assert inserciones_en_auditoria(RAIZ_REPO / "apps/api/src") == ["abasto_api/auditoria/registro.py"]


@pytest.mark.criterio("RF-SEG-023.CA2")
def test_registro_sin_savepoint() -> None:
    fuente = (RAIZ_REPO / "apps/api/src/abasto_api/auditoria/registro.py").read_text(encoding="utf-8")
    assert "begin_nested" not in fuente and "SAVEPOINT" not in fuente.upper()
