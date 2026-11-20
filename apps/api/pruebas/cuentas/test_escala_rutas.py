"""Rutas que la prueba de escala cambió: el detalle de una sugerencia lee una fila y la planilla se lee fuera del bucle."""

import asyncio
from typing import Any
from uuid import uuid4

import pytest
from cuentas.test_flujo_compra import _calcular, _empresa_con_datos

from abasto_api.compras import lector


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


@pytest.mark.bd
def test_la_planilla_se_lee_fuera_del_bucle(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Leer el .xlsx es CPU puro: corre en un hilo sin bucle de eventos, y el resultado de la carga es el mismo."""
    original = lector.analizar
    hilos: list[bool] = []

    def analizar(*args: Any, **kwargs: Any) -> Any:
        try:
            asyncio.get_running_loop()
            hilos.append(False)
        except RuntimeError:
            hilos.append(True)  # sin bucle corriendo: es un hilo aparte, no el de la API
        return original(*args, **kwargs)

    monkeypatch.setattr(lector, "analizar", analizar)
    cab = _empresa_con_datos(cuentas, "Lectura en hilo", "hilo@abasto.test")
    assert hilos == [True, True, True, True]  # proveedores, productos, ventas y stock
    resumen = cuentas.cliente.get("/api/v1/cargas/resumen", headers=cab).json()
    assert (resumen["productos"], resumen["ventas"], resumen["stock"]) == (1, 10, 1)
