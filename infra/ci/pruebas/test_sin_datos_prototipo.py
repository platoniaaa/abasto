"""Detector de nombres del prototipo en el repositorio (06 RF-PRU-010.CA2; 06 RF-ARQ-002.CA4: nombre de la empresa ficticia)."""

import hashlib
import os
from pathlib import Path

import pytest

from infra.ci.sin_datos_prototipo import coincidencias
from infra.rutas import RAIZ_REPO


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_detecta_nombre_prohibido(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("hola\nVisita Ferretería  Ejemplo hoy\n")
    assert coincidencias(tmp_path, {hashlib.sha256(b"ferreteria ejemplo").hexdigest()}, [tmp_path / "a.txt"]) == [("a.txt", 2)]


@pytest.mark.criterio("RF-PRU-010.CA2", "RF-ARQ-002.CA4")
def test_repositorio_sin_nombres_del_prototipo() -> None:
    huellas = {h for h in os.environ.get("HASHES_PROHIBIDOS", "").split(",") if h}
    if not huellas and os.environ.get("ABASTO_EXIGIR_HASHES") != "si":
        pytest.skip("HASHES_PROHIBIDOS no está en este equipo")
    assert huellas and coincidencias(RAIZ_REPO, huellas) == []
