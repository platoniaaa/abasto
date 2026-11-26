"""Sin prueba de 30 días (Gratis para siempre, decisión del fundador del 25-11-2026; antes, la prueba del 17-11-2026).

Por HTTP sobre la base real: la empresa nueva parte en Gratis sin término; extender la prueba responde 410 y el comando
`pasar-gratis-a-prueba` ya no existe. Elegir un plan de pago sigue igual.
"""

from typing import Any

import pytest


@pytest.mark.bd
def test_la_empresa_nueva_parte_en_gratis_sin_termino(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    sesion = cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(ana, a, con_clave=False)).json()["empresa_activa"]
    assert (sesion["plan_codigo"], sesion["prueba_vencida"], sesion["prueba_vence_en"]) == ("gratis", False, None)
    plan = cuentas.cliente.get("/api/v1/plan", headers=cuentas.cabeceras(ana, a, con_clave=False)).json()
    assert [p["codigo"] for p in plan["planes_elegibles"]] == ["pago", "corporativo"]
    assert [p["nombre"] for p in plan["planes_elegibles"]] == ["Premium", "Corporativo"]
    assert plan["puede_pedir_pago"] is True
    assert cuentas.cliente.get("/api/v1/precios").json()["prueba_dias"] is None


@pytest.mark.bd
def test_extender_la_prueba_responde_410_y_no_cambia_nada(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    fundador = cuentas.persona("fundador@abasto.test", "Fundador", super_admin=True)
    r = cuentas.cliente.post(
        f"/api/v1/plataforma/empresas/{a}/prueba/extender",
        json={"dias": 10, "motivo": "Falta cargar el stock"},
        headers=cuentas.cabeceras(fundador),
    )
    error = r.json()["error"]
    assert (r.status_code, error["codigo"], error["mensaje"]) == (410, "FUNCION_RETIRADA", "La prueba de 30 días ya no existe.")
    assert cuentas.valor("SELECT count(*) FROM abasto.plan_asignado WHERE empresa_id = %(e)s", e=a) == 1


@pytest.mark.bd
def test_el_comando_pasar_gratis_a_prueba_ya_no_existe(cuentas: Any, capsys: pytest.CaptureFixture[str]) -> None:
    from abasto_api.admin.comando import principal

    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno")
    capsys.readouterr()
    assert principal(["pasar-gratis-a-prueba", "--dias", "15"], {"BD_MIGRACIONES_URL": cuentas.base.migraciones}) == 2
    assert capsys.readouterr().err.strip() == "pasar-gratis-a-prueba ya no existe: las empresas están en Gratis para siempre."
    plan = cuentas.valor(
        "SELECT p.codigo FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
        "WHERE pa.empresa_id = %(e)s AND pa.hasta IS NULL",
        e=a,
    )
    assert plan == "gratis"


@pytest.mark.bd
def test_elegir_plan_devuelve_el_enlace_de_agenda_de_la_configuracion(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    cuentas.fijar_configuracion("enlace_agenda_externa", "https://agenda.abasto.test/fundador")
    r = cuentas.cliente.post(
        "/api/v1/solicitudes_plan_pago",
        json={"contacto_nombre": "Ana Prueba", "contacto_correo": "ana@abasto.test", "plan_codigo": "pago"},
        headers=cuentas.cabeceras(ana, a),
    )
    assert r.status_code == 201, r.text
    assert r.json()["enlace_agenda"] == "https://agenda.abasto.test/fundador"
    assert cuentas.valor("SELECT plan_codigo FROM abasto.solicitud_plan_pago WHERE empresa_id = %(e)s", e=a) == "pago"
