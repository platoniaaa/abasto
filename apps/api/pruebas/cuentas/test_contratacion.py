"""Contratación directa (decisión del fundador del 18-11-2026; 01 RF-PLAT-073.CA4).

Premium y Corporativo piden fecha de puesta en marcha y siguen la integración; «1 sucursal» (que la web no ofrece, pero la API
admite) queda activa al confirmar con la transferencia por confirmar. Cada cambio manda un correo al fundador y al cliente. En
el panel: confirmar la transferencia, suspender y reactivar, bajar de plan y cambiar condiciones, todo auditado.
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest

from abasto_api.correo.buzon import RegistroBuzon, listar_mensajes
from abasto_api.plataforma import precios
from abasto_api.trabajos import correos_ciclo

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


DATOS_CUENTA = "Banco: Banco de Prueba\nTipo de cuenta: Corriente\nCuenta: 000123\nCorreo: pagos@abasto.test"


def _cargar_transferencia(cuentas: Any, datos: str = DATOS_CUENTA) -> None:
    cuentas.ejecutar(
        "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
        "VALUES ('transferencia_datos', to_jsonb(CAST(%(d)s AS text)), now(), 'prueba')",
        d=datos,
    )


def _integrando(cuentas: Any, fundador: Any, ana: Any, a: Any, plan: str = "pago", periodicidad: str = "mensual") -> Any:
    """Contrata `plan`, lleva la solicitud a `integrando` y devuelve `(id, post)` para dar pasos del panel sobre ella."""
    solicitud_id = _contratar(cuentas, cuentas.cabeceras(ana, a), plan, periodicidad).json()["id"]
    for estado in ("llamada_agendada", "integrando"):
        cuentas.ejecutar("UPDATE abasto.solicitud_plan_pago SET estado = %(s)s WHERE id = %(i)s", s=estado, i=solicitud_id)

    def post(ruta: str, cuerpo: dict[str, Any] | None = None) -> Any:
        cab = {**cuentas.cabeceras(fundador), **_rev(cuentas, "solicitud_plan_pago", solicitud_id)}
        return cuentas.cliente.post(f"/api/v1/plataforma/solicitudes_plan_pago/{solicitud_id}/{ruta}", json=cuerpo, headers=cab)

    return solicitud_id, post


def _ver_plan(cuentas: Any, ana: Any, a: Any) -> dict[str, Any]:
    r = cuentas.cliente.get("/api/v1/plan", headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert r.status_code == 200, r.text
    datos: dict[str, Any] = r.json()
    return datos


def _transferencia(precio: int) -> dict[str, Any]:
    return {"precio_acordado_clp": precio, "forma_cobro": "transferencia", "motivo": "Prueba"}


@pytest.mark.bd
@pytest.mark.parametrize(
    ("plan", "periodicidad", "forma_cobro", "precio", "monto"),
    [
        ("pago", "mensual", "transferencia", 150000, "$150.000 + IVA al mes, más 5 UF + IVA de puesta en marcha"),
        ("pago", "anual", "transferencia", 150000, "$1.800.000 + IVA al año"),
        # Precio 0 con puesta en marcha por pagar: también se cobra.
        ("pago", "mensual", "transferencia", 0, "5 UF + IVA de puesta en marcha"),
        ("corporativo", "anual", "transferencia", 300000, "$3.600.000 + IVA al año"),
        # Sin nada por pagar, o con factura, no queda una transferencia pendiente.
        ("pago", "anual", "transferencia", 0, None),
        ("pago", "mensual", "factura", 150000, None),
    ],
)
def test_activado_con_transferencia_se_cobra_y_se_confirma(
    cuentas: Any, plan: str, periodicidad: str, forma_cobro: str, precio: int, monto: str | None
) -> None:
    """El cliente ve cuánto y dónde transferir, y el fundador confirma el pago."""
    fundador = cuentas.persona("fundador.cobra@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    solicitud_id, post = _integrando(cuentas, fundador, ana, a, plan, periodicidad)
    activar = {**_transferencia(precio), "forma_cobro": forma_cobro}
    if monto is not None:
        assert post("activar", activar).status_code == 422  # sin los datos de la cuenta no se activa
        _cargar_transferencia(cuentas)
    r = post("activar", activar)
    assert r.status_code == 200, r.text
    visto = _ver_plan(cuentas, ana, a)
    if monto is None:
        assert (visto["transferencia_pendiente"], visto["transferencia_monto"]) == (None, None)
        assert post("confirmar_transferencia").status_code == 409
        return
    assert (visto["transferencia_pendiente"]["id"], visto["transferencia_pendiente"]["plan_codigo"]) == (solicitud_id, plan)
    assert visto["transferencia_datos"] == DATOS_CUENTA
    assert visto["transferencia_monto"] == monto
    assert visto["transferencia_referencia"].startswith("AB-")
    lista = cuentas.cliente.get("/api/v1/plataforma/solicitudes_plan_pago", headers=cuentas.cabeceras(fundador)).json()
    assert next(s for s in lista if s["id"] == solicitud_id)["transferencia_monto"] == monto
    assert post("confirmar_transferencia").status_code == 204
    assert _ver_plan(cuentas, ana, a)["transferencia_pendiente"] is None


@pytest.mark.bd
def test_no_se_activa_con_datos_de_cuenta_a_medias(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.medias@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    _, post = _integrando(cuentas, fundador, ana, a)
    _cargar_transferencia(cuentas, "Banco: Banco de Prueba\nTipo de cuenta: Corriente")
    r = post("activar", _transferencia(150000))
    assert r.status_code == 422, r.text
    assert "Plataforma > Precios" in r.text and "banco" in r.text and "cuenta" in r.text
    assert _plan(cuentas, a) == "prueba"


def test_datos_de_cuenta_que_sirven_para_transferir() -> None:
    for sirve in (
        DATOS_CUENTA,
        "Cuenta 123 en Banco X",
        "BancoEstado; N° 000-00000-00",
        "Banco: Uno\nNúmero de cuenta: 0.001.234",
    ):
        assert precios.transferencia_usable(sirve), sirve
    for no in (
        None,
        "",
        "Banco: Uno",
        "Cuenta: 000123",
        "Banco:\nCuenta: 000123",
        "Banco: —\nCuenta: 000123",
        "Banco: Uno\nCuenta: —",
    ):
        assert not precios.transferencia_usable(no), no


@pytest.mark.bd
def test_contacto_directo_sin_condiciones_se_cobra_con_el_precio_acordado(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.directo@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    solicitud_id, post = _integrando(cuentas, fundador, ana, a)
    cuentas.ejecutar("UPDATE abasto.solicitud_plan_pago SET condiciones = NULL WHERE id = %(i)s", i=solicitud_id)
    _cargar_transferencia(cuentas)
    assert post("activar", _transferencia(150000)).status_code == 200
    assert _ver_plan(cuentas, ana, a)["transferencia_monto"] == "$150.000 + IVA al mes"


@pytest.mark.bd
def test_el_monto_queda_fijo_al_activar_y_la_factura_quita_la_transferencia(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.fijo@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    solicitud_id, post = _integrando(cuentas, fundador, ana, a, "corporativo")
    _cargar_transferencia(cuentas)
    assert post("activar", _transferencia(300000)).status_code == 200
    monto = _ver_plan(cuentas, ana, a)["transferencia_monto"]
    assert monto.startswith("$300.000 + IVA al mes")

    def cambiar(**cuerpo: Any) -> None:
        r = cuentas.cliente.post(
            f"/api/v1/plataforma/empresas/{a}/plan", json={"motivo": "Acordado", **cuerpo}, headers=cuentas.cabeceras(fundador)
        )
        assert r.status_code == 200, r.text

    # Bajar de plan y de precio rige hacia adelante: lo pendiente es lo acordado al activar, y nombra el plan activado.
    cambiar(plan_codigo="pago", precio_acordado_clp=90000)
    visto = _ver_plan(cuentas, ana, a)
    assert (visto["transferencia_monto"], visto["transferencia_pendiente"]["plan_codigo"]) == (monto, "corporativo")
    vencia = cuentas.valor(
        "SELECT transferencia_confirmar_antes_de FROM abasto.solicitud_plan_pago WHERE id = %(i)s", i=solicitud_id
    )

    cambiar(forma_cobro="factura")
    assert _ver_plan(cuentas, ana, a)["transferencia_pendiente"] is None
    assert post("confirmar_transferencia").status_code == 409
    assert any("con factura" in m.texto for m in _contratacion_desde(cuentas, 0))
    # La historia queda: el precio acordado en la solicitud y el plazo que tenía, en la auditoría.
    condiciones = cuentas.valor("SELECT condiciones FROM abasto.solicitud_plan_pago WHERE id = %(i)s", i=solicitud_id)
    assert condiciones["precio_acordado_clp"] == 300000
    ((antes, despues),) = cuentas.filas(
        "SELECT antes, despues FROM abasto.auditoria WHERE accion = 'empresa.condiciones_cambiadas' "
        "AND entidad = 'solicitud_plan_pago' AND entidad_id = %(i)s",
        i=solicitud_id,
    )
    assert datetime.fromisoformat(antes["transferencia_confirmar_antes_de"]) == vencia
    assert despues["transferencia_confirmar_antes_de"] is None


def _espiar_eventos(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict[str, Any]]]:
    eventos: list[tuple[str, dict[str, Any]]] = []

    async def encolar(_cola: object, evento: str, **kwargs: Any) -> bool:
        eventos.append((evento, kwargs))
        return True

    monkeypatch.setattr(correos_ciclo, "encolar_evento", encolar)
    monkeypatch.setattr(cuentas.app.state, "cola", object())
    return eventos


def _contratacion_desde(cuentas: Any, ya: int) -> list[RegistroBuzon]:
    """Los correos de contratación después de los primeros `ya` del buzón."""
    return [m for m in listar_mensajes(cuentas.carpeta_buzon)[::-1][ya:] if m.tipo == "contratacion"]


@pytest.mark.bd
def test_al_activar_y_confirmar_cada_persona_recibe_un_solo_correo(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """El evento va a los Administradores de la empresa; el aviso de contratación no se lo repite al contacto que ya es uno."""
    fundador = cuentas.persona("fundador.unico@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    solicitud_id, post = _integrando(cuentas, fundador, ana, a)
    _cargar_transferencia(cuentas)
    eventos = _espiar_eventos(cuentas, monkeypatch)

    def avisados(ruta: str, cuerpo: dict[str, Any] | None = None) -> list[str]:
        ya = len(cuentas.correos())
        assert post(ruta, cuerpo).status_code in (200, 204)
        return sorted(m.destinatario for m in _contratacion_desde(cuentas, ya))

    assert avisados("activar", _transferencia(150000)) == ["fundador.unico@abasto.test"]
    # Un contacto que no es Administrador no recibe el evento: a él sí le llega el aviso.
    cuentas.ejecutar(
        "UPDATE abasto.solicitud_plan_pago SET contacto_correo = 'otra@abasto.test' WHERE id = %(i)s", i=solicitud_id
    )
    assert avisados("confirmar_transferencia") == ["fundador.unico@abasto.test", "otra@abasto.test"]
    assert [(e, str(k["empresa_id"]), str(k["referencia_id"]), k.get("usuario_id")) for e, k in eventos] == [
        ("contratacion_transferencia", str(a), solicitud_id, None),
        ("pago_recibido", str(a), solicitud_id, None),
    ]


@pytest.mark.bd
def test_si_el_evento_no_se_encola_el_contacto_recibe_el_aviso(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    fundador = cuentas.persona("fundador.falla@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    _, post = _integrando(cuentas, fundador, ana, a)
    _cargar_transferencia(cuentas)

    async def falla(_cola: object, _evento: str, **_kwargs: Any) -> bool:
        raise RuntimeError("cola caída")

    monkeypatch.setattr(correos_ciclo, "encolar_evento", falla)
    monkeypatch.setattr(cuentas.app.state, "cola", object())
    ya = len(cuentas.correos())
    assert post("activar", _transferencia(150000)).status_code == 200
    assert "ana@abasto.test" in [m.destinatario for m in _contratacion_desde(cuentas, ya)]


@pytest.mark.bd
def test_con_factura_no_hay_evento_y_el_fundador_que_es_contacto_recibe_un_solo_correo(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    fundador = cuentas.persona("fundador.factura@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno", plan=None)
    solicitud_id, post = _integrando(cuentas, fundador, ana, a)
    cuentas.ejecutar(
        "UPDATE abasto.solicitud_plan_pago SET contacto_correo = 'fundador.factura@abasto.test' WHERE id = %(i)s", i=solicitud_id
    )
    eventos = _espiar_eventos(cuentas, monkeypatch)
    ya = len(cuentas.correos())
    assert post("activar", {**_transferencia(150000), "forma_cobro": "factura"}).status_code == 200
    nuevos = _contratacion_desde(cuentas, ya)
    assert [m.destinatario for m in nuevos] == ["fundador.factura@abasto.test"]
    assert "tu plan Premium quedó activo" in nuevos[0].texto
    assert eventos == []
