"""Prueba de 30 días con todo y elección de plan (decisión del fundador, 17-11-2026; 00 §7.2, 01 RF-PLAT-060).

Por HTTP sobre la base real: la empresa nueva parte en `prueba` con término a `prueba_dias`; al vencer queda en solo lectura
(los cambios responden 403 `PRUEBA_VENCIDA`) salvo elegir plan, que crea la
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
    assert (r.status_code, error["codigo"]) == (403, "PRUEBA_VENCIDA")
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


@pytest.mark.bd
def test_la_extension_respeta_el_maximo_de_configuracion(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    fundador = cuentas.persona("fundador@abasto.test", "Fundador", super_admin=True)
    cuentas.fijar_configuracion("prueba_extension_max_dias", 5)

    def extender(dias: int) -> Any:
        return cuentas.cliente.post(
            f"/api/v1/plataforma/empresas/{a}/prueba/extender",
            json={"dias": dias, "motivo": "Falta cargar el stock"},
            headers=cuentas.cabeceras(fundador),
        )

    r = extender(6)
    error = r.json()["error"]
    assert (r.status_code, error["codigo"], error["detalle"]) == (422, "DURACION_FUERA_DE_RANGO", {"maximo": 5})
    assert extender(5).status_code == 200


@pytest.mark.bd
def test_abasto_admin_pasa_las_empresas_gratis_a_la_prueba(cuentas: Any, capsys: pytest.CaptureFixture[str]) -> None:
    from abasto_api.admin.comando import principal

    ana, beto, carla = (cuentas.persona(f"{n}@abasto.test") for n in ("ana", "beto", "carla"))
    a = cuentas.empresa(ana, "Ferretería Uno")  # en Gratis, como las empresas anteriores al cambio
    b = cuentas.empresa(beto, "Ferretería Dos")
    c = cuentas.empresa(carla, "Ferretería Tres", plan="pago")
    entorno = {"BD_MIGRACIONES_URL": cuentas.base.migraciones}
    capsys.readouterr()  # descarta los registros de la API al crear las empresas
    assert principal(["pasar-gratis-a-prueba", "--simular"], entorno) == 0
    assert capsys.readouterr().out.strip() == "Hay 2 empresas en Gratis. No cambié nada (--simular)."
    assert principal(["pasar-gratis-a-prueba", "--dias", "15"], entorno) == 0
    assert capsys.readouterr().out.startswith("Listo: 2 empresas pasaron a la prueba")
    vigentes = dict(
        cuentas.filas(
            "SELECT pa.empresa_id, p.codigo FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
            "WHERE pa.hasta IS NULL"
        )
    )
    assert (vigentes[a], vigentes[b], vigentes[c]) == ("prueba", "prueba", "pago")
    vence = cuentas.valor("SELECT vence_en FROM abasto.plan_asignado WHERE empresa_id = %(e)s AND hasta IS NULL", e=a)
    assert timedelta(days=14, hours=23) < vence - datetime.now(UTC) <= timedelta(days=15)
    assert cuentas.valor("SELECT prueba_vence_en FROM abasto.resumen_empresa WHERE empresa_id = %(e)s", e=a) == vence
    auditadas = cuentas.filas(
        "SELECT actor_tipo, canal, detalle->>'empresa_id' FROM abasto.auditoria WHERE accion = 'plan_asignado.creado' "
        "AND detalle->>'desde' = 'gratis' ORDER BY 3"
    )
    assert sorted(auditadas) == sorted([("sistema", "script", str(a)), ("sistema", "script", str(b))])
    assert principal(["pasar-gratis-a-prueba"], entorno) == 0
    assert capsys.readouterr().out.strip() == "No quedan empresas en Gratis. No cambié nada."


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
