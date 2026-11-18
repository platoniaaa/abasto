"""Precios visibles de los planes (decisión del fundador del 18-11-2026; 01 §6.4): salen de `configuracion_plataforma`, se
muestran sin sesión y en /plan, y solo el fundador los cambia, auditado."""

from typing import Any

import pytest
from cuentas.test_ciclo_orden import _empresa

PRECIOS = {
    "una_sucursal": {"mensual_uf": 2, "puesta_en_marcha_uf": 0},
    "pago": {"mensual_uf": 4, "sucursal_adicional_uf": 1, "puesta_en_marcha_uf": 5, "puesta_en_marcha_gratis_anual": True},
    "transferencia_plazo_confirmacion_dias": 5,
    "motivo": "Ajuste de precios",
}


@pytest.mark.bd
def test_precios_desde_configuracion_y_solo_el_fundador_los_cambia(cuentas: Any) -> None:
    publico = cuentas.cliente.get("/api/v1/precios")
    assert publico.status_code == 200, publico.text
    planes = publico.json()["precios"]["planes"]
    assert (planes["una_sucursal"]["mensual_uf"], planes["pago"]["mensual_uf"], planes["pago"]["puesta_en_marcha_uf"]) == (
        2,
        4,
        5,
    )
    assert publico.json()["precios"]["iva_incluido"] is False
    assert "transferencia_datos" not in publico.json()

    _, cab = _empresa(cuentas, "Precios Uno", "precios1@abasto.test")
    assert cuentas.cliente.put("/api/v1/plataforma/precios", json=PRECIOS, headers=cab).status_code == 403

    fundador = cuentas.persona("fundador.precios@abasto.test", "Fundador", super_admin=True)
    cab_f = cuentas.cabeceras(fundador)
    nuevo = PRECIOS | {
        "una_sucursal": {"mensual_uf": 2.5, "puesta_en_marcha_uf": 0},
        "transferencia_datos": "Banco Prueba, cuenta corriente 123",
        "enlace_agenda": "https://agenda.abasto.test/fundador",
    }
    r = cuentas.cliente.put("/api/v1/plataforma/precios", json=nuevo, headers=cab_f)
    assert r.status_code == 200, r.text
    assert r.json()["precios"]["planes"]["una_sucursal"]["mensual_uf"] == 2.5
    assert r.json()["transferencia_datos"] == "Banco Prueba, cuenta corriente 123"
    # Rige al tiro en la portada y en /plan, sin tocar el código.
    assert cuentas.cliente.get("/api/v1/precios").json()["precios"]["planes"]["una_sucursal"]["mensual_uf"] == 2.5
    plan = cuentas.cliente.get("/api/v1/plan", headers=cab)
    assert plan.json()["precios"]["planes"]["una_sucursal"]["mensual_uf"] == 2.5
    assert plan.json()["enlace_agenda"] == "https://agenda.abasto.test/fundador"
    assert cuentas.valor("SELECT count(*) FROM abasto.auditoria WHERE accion = 'precios_planes.cambiados'") >= 1

    # Validaciones: enlace sin https y plazo fuera de rango.
    assert (
        cuentas.cliente.put("/api/v1/plataforma/precios", json=nuevo | {"enlace_agenda": "http://x"}, headers=cab_f).status_code
        == 422
    )
    malo = nuevo | {"transferencia_plazo_confirmacion_dias": 0}
    assert cuentas.cliente.put("/api/v1/plataforma/precios", json=malo, headers=cab_f).status_code == 422
