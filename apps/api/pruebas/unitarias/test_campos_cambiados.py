"""Solo los campos que cambiaron, valores en JSON y datos prohibidos (07 RF-BD-021.CA3; 06 RF-SEG-023.CA4; 01 RF-PLAT-100)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from abasto_api.auditoria.registro import DatoProhibidoEnAuditoria, a_json, campos_cambiados, validar_sin_datos_prohibidos

ID = UUID("00000000-0000-4000-8000-000000000001")


@pytest.mark.criterio("RF-BD-021.CA3", "RF-SEG-023.CA4", "RF-PLAT-100.CA1")
def test_solo_los_campos_que_cambiaron_mas_el_id() -> None:
    assert campos_cambiados(
        {"id": ID, "nombre": "Casa matriz", "codigo": "CM"}, {"id": ID, "nombre": "Local Centro", "codigo": "CM"}, ID
    ) == ({"id": str(ID), "nombre": "Casa matriz"}, {"id": str(ID), "nombre": "Local Centro"})
    assert campos_cambiados(None, {"nombre": "Local Centro", "codigo": "CM"}, ID) == (
        None,
        {"id": str(ID), "nombre": "Local Centro", "codigo": "CM"},
    )
    assert campos_cambiados({"nombre": "Casa matriz"}, None, ID) == ({"id": str(ID), "nombre": "Casa matriz"}, None)
    assert campos_cambiados({"rol": "comprador"}, {"rol": "comprador"}, ID) == ({"id": str(ID)}, {"id": str(ID)})
    assert campos_cambiados(None, None, ID) == (None, None)


def test_valores_a_json() -> None:
    valor = {
        "en": datetime(2026, 7, 1, 12, 0, 30, 500, tzinfo=UTC),
        "fecha": date(2026, 7, 1),
        "monto": Decimal("2.50"),
        "n": Decimal("3"),
        "ids": [ID],
    }
    assert a_json(valor) == {"en": "2026-07-01T08:00:30-04:00", "fecha": "2026-07-01", "monto": 2.5, "n": 3, "ids": [str(ID)]}


@pytest.mark.criterio("RF-BD-021.CA3", "RF-SEG-023.CA4", "RF-PLAT-100.CA2")
@pytest.mark.parametrize(
    "datos",
    [
        {"contrasena": "x"},
        {"token": "x"},
        {"token_hash": "ab12"},
        {"secreto": "x"},
        {"cuenta": {"token_reenvio": "x"}},
        {"contacto": "ana@abasto.test"},
    ],
)
def test_rechaza_datos_prohibidos(datos: dict[str, object]) -> None:
    with pytest.raises(DatoProhibidoEnAuditoria):
        validar_sin_datos_prohibidos(datos)
