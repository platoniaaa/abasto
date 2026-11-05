"""El orden único de los controles de cada ruta (Tarea 8 de B1; 07 RF-API-007.CA1, D35)."""

import pytest
from utiles_especificacion import criterio_de

from abasto_api.controles import CONTROLES_DIFERIDOS, ETIQUETA_07, ORDEN_DE_CONTROLES, Control
from infra.rutas import RUTA_07


@pytest.mark.criterio("RF-API-007.CA1")
def test_orden_igual_a_07() -> None:
    texto = criterio_de(RUTA_07, "RF-API-007", "CA1")
    tramos = [t.strip().rstrip(".") for t in texto.split(": ", 1)[1].split("→")]
    assert [ETIQUETA_07[c] for c in ORDEN_DE_CONTROLES if c in ETIQUETA_07] == tramos
    assert set(ORDEN_DE_CONTROLES) - set(ETIQUETA_07) == {Control.TASA, Control.REAUTENTICACION}  # D35
    assert ORDEN_DE_CONTROLES.index(Control.TASA) == 1 and CONTROLES_DIFERIDOS == {Control.SEGUNDO_FACTOR: "B10 (C3)"}
