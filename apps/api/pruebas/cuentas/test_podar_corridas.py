"""Los cálculos anteriores se podan y lo que alguien cita se conserva (`app.podar_corridas_motor`, revisión del 16-12-2026)."""

from typing import Any

import pytest
from cuentas.test_quitar_ejemplo import _conteo, _empresa


def _calcular(cuentas: Any, cab: dict[str, str]) -> None:
    r = cuentas.cliente.post("/api/v1/calculos", json={"dias_recientes": 10, "dias_cobertura": 7}, headers=cab)
    assert r.status_code == 200, r.text


@pytest.mark.bd
def test_calcular_muchas_veces_no_acumula_resultados(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "poda-a@abasto.test", propios=True)
    otra_cab, otra = _empresa(cuentas, "poda-b@abasto.test", propios=True)
    de_la_otra = _conteo(cuentas, otra, "resultado_motor")
    for _ in range(4):
        _calcular(cuentas, cab)
    # Quedan las filas de los tres más nuevos; los cálculos de la última semana siguen en la lista, sin filas.
    assert _conteo(cuentas, empresa, "corrida_motor") == 5
    assert _conteo(cuentas, empresa, "resultado_motor") == 9
    assert _conteo(cuentas, otra, "resultado_motor") == de_la_otra == 3


@pytest.mark.bd
def test_la_orden_conserva_el_resultado_que_cita(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "poda-c@abasto.test", propios=True)
    r = cuentas.cliente.post("/api/v1/ordenes", json={}, headers=cab)
    assert r.status_code in (200, 201), r.text
    citados = "id IN (SELECT resultado_motor_id FROM abasto.orden_compra_linea)"
    antes = _conteo(cuentas, empresa, "resultado_motor", citados)
    assert antes > 0
    for _ in range(4):
        _calcular(cuentas, cab)
    assert _conteo(cuentas, empresa, "resultado_motor", citados) == antes
    cuentas.ejecutar(
        "UPDATE abasto.corrida_motor SET creado_en = creado_en - interval '8 days' WHERE empresa_id = %(e)s", e=empresa
    )
    _calcular(cuentas, cab)
    # Los tres más nuevos y el primero, que cita la orden: los demás ya pasaron la semana.
    assert _conteo(cuentas, empresa, "corrida_motor") == 4


@pytest.mark.bd
def test_se_conserva_la_ultima_sugerencia_de_compra_del_mes(cuentas: Any) -> None:
    """«Lo que ahorraste» cuenta los productos que Abasto sugirió comprar en 30 días: podar no puede bajar esa cuenta."""
    cab, empresa = _empresa(cuentas, "poda-d@abasto.test", propios=True)
    sugeridos = "sugerido > 0"
    assert _conteo(cuentas, empresa, "resultado_motor", sugeridos) == 3
    cuentas.ejecutar("UPDATE abasto.foto_stock SET stock_fisico = 100000 WHERE empresa_id = %(e)s", e=empresa)
    for _ in range(4):
        _calcular(cuentas, cab)
    assert _conteo(cuentas, empresa, "resultado_motor", sugeridos) == 3
    assert _conteo(cuentas, empresa, "resultado_motor") == 12
