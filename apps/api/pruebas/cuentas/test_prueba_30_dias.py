"""Prueba de 30 días con todo y elección de plan (decisión del fundador, 17-11-2026; 00 §7.2, 01 RF-PLAT-060).

Por HTTP sobre la base real: la empresa nueva parte en `prueba` con término a `prueba_dias`; al vencer queda en solo lectura
(los cambios responden 403 `FUNCION_NO_HABILITADA` con `detalle.funcion = "prueba_vencida"`) salvo elegir plan, que crea la
solicitud con `plan_codigo`; el fundador ve el término y lo extiende.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest


@pytest.mark.bd
def test_la_empresa_nueva_parte_en_prueba_con_todo_y_su_termino(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    sesion = cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(ana, a, con_clave=False)).json()["empresa_activa"]
    assert (sesion["plan_codigo"], sesion["prueba_vencida"], sesion["funciones"]["red_multisucursal"]) == ("prueba", False, True)
    vence = datetime.fromisoformat(sesion["prueba_vence_en"])
    assert timedelta(days=29, hours=23) < vence - datetime.now(UTC) <= timedelta(days=30)
    plan = cuentas.cliente.get("/api/v1/plan", headers=cuentas.cabeceras(ana, a, con_clave=False)).json()
    assert [p["codigo"] for p in plan["planes_elegibles"]] == ["una_sucursal", "pago"]
    assert [p["nombre"] for p in plan["planes_elegibles"]] == ["1 sucursal", "Multisucursal"]
    assert plan["puede_pedir_pago"] is True


@pytest.mark.bd
def test_con_la_prueba_vencida_solo_se_lee_y_se_elige_plan(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    cuentas.cambiar_plan(a, "prueba", vence_en=(datetime.now(UTC) - timedelta(days=1)).isoformat())
    assert cuentas.cliente.get("/api/v1/sucursales", headers=cuentas.cabeceras(ana, a, con_clave=False)).status_code == 200
    r = cuentas.cliente.post(
        "/api/v1/sucursales", json={"codigo": "S2", "nombre": "Sucursal Dos"}, headers=cuentas.cabeceras(ana, a)
    )
    error = r.json()["error"]
    assert (r.status_code, error["codigo"], error["detalle"]) == (403, "FUNCION_NO_HABILITADA", {"funcion": "prueba_vencida"})
    r = cuentas.cliente.post(
        "/api/v1/solicitudes_plan_pago",
        json={"contacto_nombre": "Ana Prueba", "contacto_correo": "ana@abasto.test", "plan_codigo": "una_sucursal"},
        headers=cuentas.cabeceras(ana, a),
    )
    assert r.status_code == 201, r.text
    assert cuentas.valor("SELECT plan_codigo FROM abasto.solicitud_plan_pago WHERE empresa_id = %(e)s", e=a) == "una_sucursal"


@pytest.mark.bd
def test_el_fundador_ve_y_extiende_la_prueba(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    cuentas.cambiar_plan(a, "prueba", vence_en=(datetime.now(UTC) - timedelta(days=2)).isoformat())
    fundador = cuentas.persona("fundador@abasto.test", "Fundador", super_admin=True)
    r = cuentas.cliente.post(
        f"/api/v1/plataforma/empresas/{a}/prueba/extender",
        json={"dias": 10, "motivo": "Falta cargar el stock"},
        headers=cuentas.cabeceras(fundador),
    )
    assert r.status_code == 200, r.text
    vence = datetime.fromisoformat(r.json()["prueba_vence_en"])
    assert timedelta(days=9, hours=23) < vence - datetime.now(UTC) <= timedelta(days=10)
    ficha = cuentas.cliente.get(f"/api/v1/plataforma/empresas/{a}", headers=cuentas.cabeceras(fundador, con_clave=False)).json()
    assert ficha["empresa"]["prueba_vence_en"] is not None
    assert [p["plan_codigo"] for p in ficha["planes"]][:2] == ["prueba", "prueba"]
    r = cuentas.cliente.post(
        "/api/v1/sucursales", json={"codigo": "S2", "nombre": "Sucursal Dos"}, headers=cuentas.cabeceras(ana, a)
    )
    assert r.status_code == 201, r.text
    # Una empresa que ya no está en prueba no se extiende.
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    b = cuentas.empresa(beto, "Ferretería Dos", plan="pago")
    r = cuentas.cliente.post(
        f"/api/v1/plataforma/empresas/{b}/prueba/extender",
        json={"dias": 10, "motivo": "No aplica"},
        headers=cuentas.cabeceras(fundador),
    )
    assert (r.status_code, r.json()["error"]["codigo"]) == (409, "TRANSICION_NO_PERMITIDA")
