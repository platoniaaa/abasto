"""Contratación directa (decisión del fundador del 18-11-2026; 01 RF-PLAT-073.CA4).

Premium y Corporativo piden fecha de puesta en marcha y siguen la integración; «1 sucursal» (que la web no ofrece, pero la API
admite) queda activa al confirmar con la transferencia por confirmar. Cada cambio manda un correo al fundador y al cliente. En
el panel: confirmar la transferencia, suspender y reactivar, bajar de plan y cambiar condiciones, todo auditado.
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest

MANANA = (date.today() + timedelta(days=1)).isoformat()


def _contratar(cuentas: Any, cab: dict[str, str], plan: str, periodicidad: str = "mensual", **extra: Any) -> Any:
    cuerpo = {
        "plan_codigo": plan,
        "periodicidad": periodicidad,
        "contacto_nombre": "Ana Prueba",
        "contacto_correo": "ana@abasto.test",
        **extra,
    }
    return cuentas.cliente.post("/api/v1/solicitudes_plan_pago/contratar", json=cuerpo, headers=cab)


def _rev(cuentas: Any, tabla: str, fila: Any) -> dict[str, str]:
    return {"If-Match": f'"{cuentas.valor(f"SELECT revision FROM abasto.{tabla} WHERE id = %(i)s", i=fila)}"'}  # noqa: S608


def _plan(cuentas: Any, empresa: Any) -> str:
    return str(
        cuentas.valor(
            "SELECT p.codigo FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
            "WHERE pa.empresa_id = %(e)s AND pa.hasta IS NULL",
            e=empresa,
        )
    )


@pytest.mark.bd
def test_una_sucursal_queda_activa_y_el_fundador_confirma_la_transferencia(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.contrata@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    # Con la prueba vencida también se contrata.
    cuentas.cambiar_plan(a, "prueba", vence_en=(datetime.now(UTC) - timedelta(days=1)).isoformat())
    r = _contratar(cuentas, cuentas.cabeceras(ana, a), "una_sucursal", "anual")
    assert r.status_code == 201, r.text
    hecha = r.json()
    assert (hecha["estado"], hecha["periodicidad"], hecha["condiciones"]["mensual_uf"]) == ("activo", "anual", 2)
    assert _plan(cuentas, a) == "una_sucursal"
    plan = cuentas.cliente.get("/api/v1/plan", headers=cuentas.cabeceras(ana, a, con_clave=False)).json()
    assert plan["prueba_vencida"] is False and plan["transferencia_pendiente"]["id"] == hecha["id"]
    destinos = {c["destinatario"] for c in cuentas.correos() if c["tipo"] == "contratacion"}
    assert {"ana@abasto.test", "fundador.contrata@abasto.test"} <= destinos

    # Otra contratación mientras hay una en curso no pasa.
    assert _contratar(cuentas, cuentas.cabeceras(ana, a), "pago", fecha_puesta_en_marcha=MANANA).status_code in (409, 422)

    # El plazo vence: el panel lo avisa.
    cuentas.ejecutar(
        "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmar_antes_de = now() - interval '1 hour' WHERE id = %(i)s",
        i=hecha["id"],
    )
    cab_f = cuentas.cabeceras(fundador)
    avisos = cuentas.cliente.get("/api/v1/plataforma/avisos_contratacion", headers=cab_f).json()
    assert avisos["transferencias_atrasadas"] >= 1
    lista = cuentas.cliente.get("/api/v1/plataforma/solicitudes_plan_pago", headers=cab_f).json()
    assert next(s for s in lista if s["id"] == hecha["id"])["transferencia_atrasada"] is True

    ruta = f"/api/v1/plataforma/solicitudes_plan_pago/{hecha['id']}/confirmar_transferencia"
    r = cuentas.cliente.post(ruta, headers={**cab_f, **_rev(cuentas, "solicitud_plan_pago", hecha["id"])})
    assert r.status_code == 204, r.text
    assert cuentas.valor(
        "SELECT transferencia_confirmada_en IS NOT NULL FROM abasto.solicitud_plan_pago WHERE id = %(i)s", i=hecha["id"]
    )
    otra = cuentas.cliente.post(
        ruta, headers={**cuentas.cabeceras(fundador), **_rev(cuentas, "solicitud_plan_pago", hecha["id"])}
    )
    assert otra.status_code == 409
    # Solo el fundador confirma.
    assert cuentas.cliente.post(ruta, headers=cuentas.cabeceras(ana, a)).status_code == 403


@pytest.mark.bd
@pytest.mark.parametrize("plan", ["pago", "corporativo"])
def test_premium_y_corporativo_piden_puesta_en_marcha_y_siguen_la_integracion(cuentas: Any, plan: str) -> None:
    fundador = cuentas.persona("fundador.integra@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    # La fecha suelta de antes se rechaza: la puesta en marcha se agenda en la agenda propia (RF-PLAT-074).
    assert _contratar(cuentas, cuentas.cabeceras(ana, a), plan, fecha_puesta_en_marcha=MANANA).status_code == 422
    r = _contratar(cuentas, cuentas.cabeceras(ana, a), plan, "anual")
    assert r.status_code == 201, r.text
    hecha = r.json()
    assert (hecha["estado"], hecha["transferencia_datos"], hecha["reunion_pendiente"]) == ("solicitada", None, True)
    assert hecha["condiciones"]["puesta_en_marcha_a_pagar_uf"] == 0  # gratis con contrato anual
    if plan == "corporativo":
        assert hecha["condiciones"]["mensual_uf"] is None  # «a conversar» mientras el fundador no lo fije
    assert _plan(cuentas, a) == "prueba"
    cab_c = cuentas.cabeceras(fundador, con_clave=False)
    rev = cuentas.cliente.get("/api/v1/plataforma/agenda", headers=cab_c).json()["revision"]
    franjas = [{"dia_semana": d, "hora_inicio": "09:00", "hora_fin": "18:00"} for d in range(1, 8)]
    r = cuentas.cliente.put(
        "/api/v1/plataforma/agenda",
        json={"anticipacion_minima_horas": 0, "franjas": franjas},
        headers={**cab_c, "If-Match": f'"{rev}"'},
    )
    assert r.status_code == 200, r.text
    cab_a = cuentas.cabeceras(ana, a, con_clave=False)
    libres = cuentas.cliente.get("/api/v1/reunion_puesta_en_marcha/horarios", headers=cab_a).json()["horarios"]
    r = cuentas.cliente.post(
        "/api/v1/reunion_puesta_en_marcha",
        json={"inicia_en": libres[0]["inicia_en"], "persona_nombre": "Ana Prueba"},
        headers=cuentas.cabeceras(ana, a),
    )
    assert r.status_code == 201, r.text
    estado = cuentas.valor("SELECT estado FROM abasto.solicitud_plan_pago WHERE id = %(i)s", i=hecha["id"])
    assert estado == "llamada_agendada"

    cab_f = cuentas.cabeceras(fundador)
    base = f"/api/v1/plataforma/solicitudes_plan_pago/{hecha['id']}"
    r = cuentas.cliente.post(f"{base}/integrar", headers={**cab_f, **_rev(cuentas, "solicitud_plan_pago", hecha["id"])})
    assert r.status_code == 204, r.text
    efectivo = cuentas.cliente.get("/api/v1/plan", headers=cuentas.cabeceras(ana, a, con_clave=False)).json()
    assert (efectivo["plan_codigo"], efectivo["por_integracion"]) == (plan, True)
    r = cuentas.cliente.post(
        f"{base}/activar",
        json={"precio_acordado_clp": 150000, "forma_cobro": "factura"},
        headers={**cuentas.cabeceras(fundador), **_rev(cuentas, "solicitud_plan_pago", hecha["id"])},
    )
    assert r.status_code == 200, r.text
    assert _plan(cuentas, a) == plan
    titulos = [c["asunto"] for c in cuentas.correos() if c["tipo"] == "contratacion"]
    assert any("Estamos configurando tu cuenta" in t for t in titulos)
    assert any("Tu plan de Abasto está activo" in t for t in titulos)


@pytest.mark.bd
def test_el_panel_suspende_baja_de_plan_y_cambia_condiciones_auditado(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.panel@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    cuentas.cambiar_plan(a, "corporativo")

    def post(ruta: str, cuerpo: dict[str, Any] | None = None) -> Any:
        cab = cuentas.cabeceras(fundador)
        if ruta in ("suspender", "reactivar"):
            cab = {**cab, **_rev(cuentas, "empresa", a)}
        return cuentas.cliente.post(f"/api/v1/plataforma/empresas/{a}/{ruta}", json=cuerpo, headers=cab)

    # Subir no se hace desde aquí; bajar sí.
    assert post("plan", {"plan_codigo": "corporativo", "motivo": "Igual"}).status_code == 200
    r = post("plan", {"plan_codigo": "pago", "precio_acordado_clp": 120000, "forma_cobro": "factura", "motivo": "Pidió bajar"})
    assert r.status_code == 200, r.text
    assert _plan(cuentas, a) == "pago"
    assert post("plan", {"plan_codigo": "corporativo", "motivo": "Subir"}).status_code == 409
    r = post("plan", {"limite_usuarios": 40, "motivo": "Más usuarios acordados"})
    assert r.status_code == 200, r.text
    limites = cuentas.valor("SELECT limites_propios FROM abasto.plan_asignado WHERE empresa_id = %(e)s AND hasta IS NULL", e=a)
    assert limites == {"limite_usuarios": 40}
    precio = cuentas.valor("SELECT precio_acordado_clp FROM abasto.plan_asignado WHERE empresa_id = %(e)s AND hasta IS NULL", e=a)
    assert int(precio) == 120000  # lo que no viene queda como estaba
    cambios = cuentas.valor("SELECT count(*) FROM abasto.auditoria WHERE accion = 'empresa.condiciones_cambiadas'")
    assert cambios >= 3

    assert post("suspender", {"motivo_suspension": "otro"}).status_code == 422
    assert post("suspender", {"motivo_suspension": "falta_de_pago"}).status_code == 204
    assert cuentas.valor("SELECT estado FROM abasto.empresa WHERE id = %(e)s", e=a) == "suspendida"
    r = cuentas.cliente.get("/api/v1/plan", headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "EMPRESA_SUSPENDIDA"
    assert post("suspender", {"motivo_suspension": "falta_de_pago"}).status_code == 409
    assert post("reactivar").status_code == 204
    assert cuentas.valor("SELECT estado FROM abasto.empresa WHERE id = %(e)s", e=a) == "activa"
    acciones = {
        f[0] for f in cuentas.filas("SELECT accion FROM abasto.auditoria WHERE detalle ->> 'empresa_id' = %(e)s", e=str(a))
    }
    assert {"empresa.suspendida", "empresa.reactivada", "empresa.condiciones_cambiadas"} <= acciones
    assert any(c["asunto"].startswith("[Abasto] Suspendimos") for c in cuentas.correos())
    # Solo el super-admin.
    r = cuentas.cliente.post(
        f"/api/v1/plataforma/empresas/{a}/suspender",
        json={"motivo_suspension": "falta_de_pago"},
        headers=cuentas.cabeceras(ana, a),
    )
    assert r.status_code == 403
    assert post("plan", {"motivo": "x"}).status_code == 422
    assert (
        cuentas.cliente.post(
            f"/api/v1/plataforma/empresas/{uuid4()}/reactivar", headers={**cuentas.cabeceras(fundador), "If-Match": "1"}
        ).status_code
        == 404
    )


@pytest.mark.bd
def test_precios_de_premium_y_corporativo_a_conversar(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.corpo@abasto.test", "Fundador", super_admin=True)
    cab = cuentas.cabeceras(fundador)
    vigentes = cuentas.cliente.get("/api/v1/plataforma/precios", headers=cab).json()
    assert vigentes["precios"]["planes"]["corporativo"]["mensual_uf"] is None
    cuerpo = {
        "pago": {"mensual_uf": 4, "sucursal_adicional_uf": 1, "puesta_en_marcha_uf": 5, "puesta_en_marcha_gratis_anual": True},
        "corporativo": {"mensual_uf": 9, "puesta_en_marcha_uf": 10},
        "transferencia_plazo_confirmacion_dias": 5,
        "motivo": "Precio del Corporativo",
    }
    r = cuentas.cliente.put("/api/v1/plataforma/precios", json=cuerpo, headers={**cab, "If-Match": f'"{vigentes["revision"]}"'})
    assert r.status_code == 200, r.text
    planes = r.json()["precios"]["planes"]
    assert (planes["corporativo"]["mensual_uf"], planes["una_sucursal"]["mensual_uf"]) == (9, 2)  # 1 sucursal se conserva
