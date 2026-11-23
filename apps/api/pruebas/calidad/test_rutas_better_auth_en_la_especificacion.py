"""06 y 07 listan la lista cerrada de B1: sin two-factor (C3) y con /token y /verify-password solo del servidor (14.1)."""

import pytest
from utiles_especificacion import criterio_de

from infra.rutas import RUTA_06, RUTA_07


@pytest.mark.criterio("RF-SEG-033.CA1", "RF-BD-026.CA5")
def test_06_y_07_listan_las_rutas_de_la_version_1() -> None:
    ca1 = criterio_de(RUTA_06, "RF-SEG-033", "CA1")
    assert "C3" in ca1 and "B10" in ca1 and "`jwks`" in ca1
    assert "solo desde el servidor" in ca1 and "`/token`" in ca1 and "`/verify-password`" in ca1
    ca5 = criterio_de(RUTA_07, "RF-BD-026", "CA5")
    assert "RF-SEG-033.CA1" in ca5 and "404" in ca5 and "2FA" not in ca5.split("B10")[0]
