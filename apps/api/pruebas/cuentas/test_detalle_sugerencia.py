"""El detalle de una sugerencia lee solo esa fila (prueba de escala): mismo contenido que la lista, 404 fuera de la corrida."""

from typing import Any
from uuid import uuid4

import pytest
from cuentas.test_flujo_compra import _calcular, _empresa_con_datos


@pytest.mark.bd
def test_detalle_igual_a_la_fila_de_la_lista_y_aislado(cuentas: Any) -> None:
    cab = _empresa_con_datos(cuentas, "Detalle", "detalle@abasto.test")
    _calcular(cuentas, cab)
    lista = cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]
    for fila in lista:
        r = cuentas.cliente.get(f"/api/v1/sugerencias/{fila['id']}", headers=cab)
        assert r.status_code == 200, r.text
        assert r.json()["sugerencia"] == fila
        assert r.json()["ventas"], "trae la venta de sus últimos meses"
    assert cuentas.cliente.get(f"/api/v1/sugerencias/{uuid4()}", headers=cab).status_code == 404

    persona_b = cuentas.persona("detalle-b@abasto.test")
    cab_b = cuentas.cabeceras(persona_b, cuentas.empresa(persona_b, "Detalle B"))
    assert cuentas.cliente.get(f"/api/v1/sugerencias/{lista[0]['id']}", headers=cab_b).status_code == 404
    # Una corrida nueva deja la fila anterior fuera de la vigente.
    _calcular(cuentas, cab)
    assert cuentas.cliente.get(f"/api/v1/sugerencias/{lista[0]['id']}", headers=cab).status_code == 404
