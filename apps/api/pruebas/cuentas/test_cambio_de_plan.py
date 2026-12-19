"""Cambiar de plan mientras corre uno cancelado (docs/superpowers/specs/2026-12-16-cancelar-fin-de-periodo.md).

Decisión del fundador del 16-12-2026: los días pagados sin usar se descuentan del primer pago. Datos sintéticos (`@abasto.test`).
"""

from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from cuentas.test_cancelar_fin_de_periodo import _activar, _cancelar, _pasar_el_termino, _plan, _seguir
from cuentas.test_cobro_mensual import MES, OCHO, _cobros, _diario, _encender, _premium
from cuentas.test_contratacion import _contratar, _rev

from abasto_api.autenticacion.tasa import LimitadorTasa
from abasto_api.correo.plantillas import ZONA_SANTIAGO
from abasto_api.errores import ErrorAbasto
from abasto_api.planes import PLANES_OFRECIDOS
from abasto_api.plataforma import cambio_de_plan, de_la_empresa
from abasto_api.trabajos import correos_ciclo

# ---------------------------------------------------------------- reglas puras


def test_cuanto_valen_los_dias_sin_usar() -> None:
    valor = cambio_de_plan.valor_de_los_dias
    hoy = date(2026, 12, 16)
    # El ejemplo que aprobó el fundador: pagó $60.000 por 30 días y le quedan 10.
    ejemplo: Any = {"anual": False, "precio": 60000, "pagada": date(2026, 11, 26), "precio_pagado": 60000}
    assert valor(hoy, date(2026, 12, 26), **ejemplo) == 20000
    # Un mes cobrado: 15 de los 31 días de diciembre, por lo que se cobró (con su descuento) y no por el precio de lista.
    diciembre = {date(2026, 12, 1): 31000}
    assert valor(hoy, date(2026, 12, 31), anual=False, precio=99999, cobros=diciembre) == 15000
    # Facturado, sin cobro en Abasto: el precio del mes.
    assert valor(hoy, date(2026, 12, 31), anual=False, precio=62000) == 30000
    # Anual: 12 meses repartidos en 365 días, sin pasar nunca de lo pagado.
    assert valor(hoy, hoy + timedelta(days=73), anual=True, precio=100000) == 240000
    assert valor(date(2027, 3, 1), date(2028, 3, 1), anual=True, precio=100000) == 1200000
    # El último día, o después, no queda nada; sin precio en pesos no se inventa uno.
    assert valor(hoy, hoy, anual=True, precio=None) == 0
    assert valor(hoy, hoy - timedelta(days=3), anual=False, precio=1) == 0
    assert valor(hoy, date(2026, 12, 31), anual=False, precio=None) is None
    assert valor(hoy, date(2026, 12, 31), anual=True, precio=None) is None


def _cambio(**cambios: Any) -> cambio_de_plan.CambioDePlan:
    base: dict[str, Any] = {
        "plan_actual": "pago",
        "ultimo_dia": date(2026, 12, 26),
        "sube": True,
        "dias": 10,
        "credito_clp": 20000,
    }
    return cambio_de_plan.CambioDePlan(**(base | cambios))


def test_el_descuento_lo_confirma_el_fundador_y_no_pasa_del_primer_pago() -> None:
    confirmar = cambio_de_plan.condiciones_del_descuento
    assert confirmar(None, None, 100000) is None and confirmar(None, 0, 100000) is None
    hecho = confirmar(_cambio(), 15000, 100000)
    assert hecho is not None and (hecho["descuento_clp"], hecho["sugerido_clp"], hecho["saldo_a_favor_clp"]) == (15000, 20000, 0)
    # No cabe entero: lo que sobra queda anotado.
    hecho = confirmar(_cambio(credito_clp=500000), 100000, 100000)
    assert hecho is not None and hecho["saldo_a_favor_clp"] == 400000
    hecho = confirmar(_cambio(dias=0, credito_clp=0), None, 100000)
    assert hecho is not None and hecho["descuento_clp"] == 0
    for cambio, monto in ((None, 5), (_cambio(), None), (_cambio(), 100001), (_cambio(sube=False), 0)):
        with pytest.raises(ErrorAbasto):
            confirmar(cambio, monto, 100000)


def test_corregir_el_precio_no_pierde_ni_repite_el_descuento() -> None:
    corregir = cambio_de_plan.corregir_descuento
    tenia = {"plan_anterior": "pago", "dias": 10, "descuento_clp": 130000, "saldo_a_favor_clp": 0}

    def montos(cambio: dict[str, Any] | None) -> tuple[int, int]:
        assert cambio is not None
        return cambio["descuento_clp"], cambio["saldo_a_favor_clp"]

    assert montos(corregir(tenia, None, 150000, reabre=False)) == (130000, 0)
    bajo = corregir(tenia, None, 100000, reabre=False)
    assert montos(bajo) == (100000, 30000)  # lo que ya no cabe queda a favor
    assert montos(corregir(bajo, None, 150000, reabre=False)) == (130000, 0)  # y vuelve si el precio sube
    assert montos(corregir(tenia, 50000, 150000, reabre=False)) == (50000, 0)
    assert montos(corregir(tenia, None, 150000, reabre=True)) == (0, 0)  # pudo descontarse en la factura
    assert corregir(None, None, 150000, reabre=False) is None
    for cambio, pedido in ((None, 1), (tenia, 150001)):
        with pytest.raises(ErrorAbasto):
            corregir(cambio, pedido, 150000, reabre=False)


def test_el_monto_que_ve_el_cliente_dice_el_descuento() -> None:
    descuento = {"plan_anterior": "pago", "dias": 10, "descuento_clp": 20000}
    condiciones = {"precio_acordado_clp": 150000, "cambio_de_plan": descuento}
    monto = correos_ciclo.monto_primer_pago
    assert monto(condiciones, "mensual") == (
        "$130.000 + IVA ($150.000 + IVA al mes, menos $20.000 por 10 días de Premium sin usar)"
    )
    assert monto(condiciones, "anual").startswith("$1.780.000 + IVA (")
    assert correos_ciclo.monto_de(condiciones, "mensual") == "$150.000 + IVA al mes"  # la renovación no lo repite
    assert correos_ciclo.precio_del_primer_pago(condiciones | {"precio_acordado_clp": 5000}, "mensual") == 0


# ---------------------------------------------------------------- de punta a punta


def _fundador(cuentas: Any) -> Any:
    return cuentas.persona("fundador.cambio@abasto.test", "Fundador", super_admin=True)


def _cancelado(cuentas: Any, *, plan: str = "pago", periodicidad: str = "mensual", hace: int = 20) -> tuple[Any, UUID, UUID]:
    """Una empresa que pagó $60.000 al mes por transferencia hace `hace` días y que ya canceló."""
    ana, a = _premium(cuentas)
    if plan != "pago":
        cuentas.cambiar_plan(a, plan)
    solicitud = _activar(cuentas, a, periodicidad=periodicidad, pagada_hace=hace, hace=hace)
    cuentas.ejecutar(
        "UPDATE abasto.solicitud_plan_pago SET plan_codigo = %(p)s, condiciones = '{\"precio_acordado_clp\": 60000}' "
        "WHERE id = %(i)s",
        p=plan,
        i=solicitud,
    )
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET precio_acordado_clp = 60000, forma_cobro = 'transferencia' "
        "WHERE empresa_id = %(e)s AND hasta IS NULL",
        e=a,
    )
    r = _cancelar(cuentas, ana, a)
    assert r.status_code == 200 and r.json()["ultimo_dia"] is not None, r.text
    return ana, a, solicitud


def _pedir(cuentas: Any, ana: Any, empresa: UUID, plan: str, periodicidad: str = "mensual") -> UUID:
    """Pide el plan y lo deja en `integrando`, sin pasar por la agenda. Sin puesta en marcha, para mirar solo el descuento."""
    r = _contratar(cuentas, cuentas.cabeceras(ana, empresa), plan, periodicidad)
    assert r.status_code == 201, r.text
    solicitud = UUID(r.json()["id"])
    for estado in ("llamada_agendada", "integrando"):
        cuentas.ejecutar(
            "UPDATE abasto.solicitud_plan_pago SET estado = %(s)s, "
            "condiciones = condiciones || '{\"puesta_en_marcha_a_pagar_uf\": 0}' WHERE id = %(i)s",
            s=estado,
            i=solicitud,
        )
    return solicitud


def _activar_nuevo(cuentas: Any, fundador: Any, solicitud: UUID, **cuerpo: Any) -> Any:
    return cuentas.cliente.post(
        f"/api/v1/plataforma/solicitudes_plan_pago/{solicitud}/activar",
        json={"precio_acordado_clp": 150000, "forma_cobro": "transferencia", **cuerpo},
        headers={**cuentas.cabeceras(fundador), **_rev(cuentas, "solicitud_plan_pago", solicitud)},
    )


def _cambio_en_el_panel(cuentas: Any, fundador: Any, solicitud: UUID) -> dict[str, Any] | None:
    lista = cuentas.cliente.get(
        "/api/v1/plataforma/solicitudes_plan_pago", headers=cuentas.cabeceras(fundador, con_clave=False)
    ).json()
    cambio: dict[str, Any] | None = next(s for s in lista if s["id"] == str(solicitud))["cambio_de_plan"]
    return cambio


def _con_datos_de_transferencia(cuentas: Any) -> None:
    cuentas.ejecutar(
        "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) VALUES ('transferencia_datos', "
        '\'{"banco": "Banco Prueba", "numero": "123"}\', now(), \'Prueba\')'
    )


@pytest.mark.bd
def test_sube_a_corporativo_sin_esperar_y_se_descuentan_los_dias(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    ana, a, _vieja = _cancelado(cuentas)
    fundador = _fundador(cuentas)
    _con_datos_de_transferencia(cuentas)
    plan = _plan(cuentas, ana, a)
    hasta = plan["cancelado_hasta"]
    assert plan["puede_pedir_pago"] is True and [p["codigo"] for p in plan["planes_elegibles"]] == ["corporativo"]
    assert _contratar(cuentas, cuentas.cabeceras(ana, a), "pago").status_code == 409  # ese es el que ya tiene
    assert _contratar(cuentas, cuentas.cabeceras(ana, a), "una_sucursal").status_code == 422  # ya no se ofrece (#29)
    with monkeypatch.context() as m:
        m.setattr(de_la_empresa, "PLANES_OFRECIDOS", (*PLANES_OFRECIDOS, "una_sucursal"))
        assert _contratar(cuentas, cuentas.cabeceras(ana, a), "una_sucursal").status_code == 409  # y cortaría lo pagado
    cuentas.cliente.app.state.limitador = LimitadorTasa()  # los tres rechazos ya gastaron el cupo del día; aquí no se mide

    nueva = _pedir(cuentas, ana, a, "corporativo")
    plan = _plan(cuentas, ana, a)
    assert (plan["codigo_asignado"], plan["plan_codigo"], plan["cancelado_hasta"]) == ("pago", "corporativo", hasta)
    assert _seguir(cuentas, ana, a).status_code == 409  # primero se cierra la solicitud
    cambio = _cambio_en_el_panel(cuentas, fundador, nueva)
    assert cambio is not None
    assert (cambio["plan_actual"], cambio["sube"], cambio["dias"], cambio["credito_clp"]) == ("pago", True, 10, 20000)

    # Sin confirmar el descuento no se activa, y tampoco con uno mayor que el primer pago.
    assert _activar_nuevo(cuentas, fundador, nueva).status_code == 422
    assert _activar_nuevo(cuentas, fundador, nueva, descuento_dias_clp=150001).status_code == 422
    r = _activar_nuevo(cuentas, fundador, nueva, descuento_dias_clp=20000)
    assert r.status_code == 200, r.text
    plan = _plan(cuentas, ana, a)
    assert (plan["codigo_asignado"], plan["cancelado_hasta"]) == ("corporativo", None)
    assert plan["transferencia_monto"].startswith("$130.000 + IVA (")
    assert (
        cuentas.valor(
            "SELECT detalle -> 'cambio_de_plan' ->> 'descuento_clp' FROM abasto.auditoria WHERE accion = 'plan_asignado.creado' "
            "AND detalle ->> 'solicitud_plan_pago_id' = %(i)s",
            i=str(nueva),
        )
        == "20000"
    )


@pytest.mark.bd
def test_retirar_el_cambio_no_le_quita_nada(cuentas: Any) -> None:
    ana, a, _vieja = _cancelado(cuentas)
    hasta = _plan(cuentas, ana, a)["cancelado_hasta"]
    nueva = _contratar(cuentas, cuentas.cabeceras(ana, a), "corporativo").json()["id"]
    r = cuentas.cliente.post(
        f"/api/v1/solicitudes_plan_pago/{nueva}/retirar",
        headers={**cuentas.cabeceras(ana, a), **_rev(cuentas, "solicitud_plan_pago", nueva)},
    )
    assert r.status_code == 204, r.text
    plan = _plan(cuentas, ana, a)
    assert (plan["plan_codigo"], plan["cancelado_hasta"]) == ("pago", hasta)
    assert _seguir(cuentas, ana, a).status_code == 200


@pytest.mark.bd
def test_bajar_de_plan_parte_cuando_termina_el_pagado(cuentas: Any) -> None:
    ana, a, _vieja = _cancelado(cuentas, plan="corporativo")
    fundador = _fundador(cuentas)
    _con_datos_de_transferencia(cuentas)
    nueva = _pedir(cuentas, ana, a, "pago")
    plan = _plan(cuentas, ana, a)
    assert (plan["plan_codigo"], plan["por_integracion"]) == ("corporativo", False)  # no pierde lo que pagó
    cambio = _cambio_en_el_panel(cuentas, fundador, nueva)
    assert cambio is not None and (cambio["sube"], cambio["credito_clp"]) == (False, 0)
    assert _activar_nuevo(cuentas, fundador, nueva, descuento_dias_clp=0).status_code == 409
    _pasar_el_termino(cuentas, a)
    assert _plan(cuentas, ana, a)["plan_codigo"] == "pago"  # sin pasar por Gratis entre medio
    assert _cambio_en_el_panel(cuentas, fundador, nueva) is None
    assert _activar_nuevo(cuentas, fundador, nueva, descuento_dias_clp=5).status_code == 422  # ya no hay días
    assert _activar_nuevo(cuentas, fundador, nueva).status_code == 200


@pytest.mark.bd
def test_cancelar_el_plan_nuevo_sin_pagarlo_devuelve_el_que_tenia_pagado(cuentas: Any) -> None:
    ana, a, vieja = _cancelado(cuentas)
    fundador = _fundador(cuentas)
    _con_datos_de_transferencia(cuentas)
    hasta = _plan(cuentas, ana, a)["cancelado_hasta"]
    nueva = _pedir(cuentas, ana, a, "corporativo")
    assert _activar_nuevo(cuentas, fundador, nueva, descuento_dias_clp=20000).status_code == 200
    plan = _plan(cuentas, ana, a)
    assert (plan["si_cancela_hasta"], plan["si_cancela_vuelve_a"]) == (hasta, "pago")
    r = _cancelar(cuentas, ana, a)
    assert r.status_code == 200, r.text
    assert (r.json()["plan_codigo"], r.json()["ultimo_dia"], r.json()["vuelve_a"]) == ("pago", hasta, "pago")
    plan = _plan(cuentas, ana, a)
    assert (plan["plan_codigo"], plan["cancelado_hasta"]) == ("pago", hasta)
    # Y desde ahí puede seguir con su plan de antes, con su contrato.
    assert _seguir(cuentas, ana, a).status_code == 200
    estados = dict(cuentas.filas("SELECT id, estado FROM abasto.solicitud_plan_pago WHERE empresa_id = %(e)s", e=a))
    assert (estados[vieja], estados[nueva]) == ("activo", "cancelada")
    # Recuperó sus días: el descuento por ellos ya no corre en la deuda del plan nuevo.
    assert (
        cuentas.valor(
            "SELECT (condiciones -> 'cambio_de_plan' ->> 'descuento_clp')::int FROM abasto.solicitud_plan_pago WHERE id = %(i)s",
            i=nueva,
        )
        == 0
    )


@pytest.mark.bd
def test_un_plan_nuevo_ya_pagado_no_devuelve_los_dias_descontados(cuentas: Any) -> None:
    ana, a, _vieja = _cancelado(cuentas, periodicidad="anual", hace=60)
    fundador = _fundador(cuentas)
    nueva = _pedir(cuentas, ana, a, "corporativo")
    assert _activar_nuevo(cuentas, fundador, nueva, descuento_dias_clp=150000).status_code == 200  # cubre el primer pago
    # Pasan los 30 días pagados, sin un cobro mensual de por medio.
    cuentas.ejecutar(
        "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmada_en = now() - interval '40 days' WHERE id = %(i)s", i=nueva
    )
    plan = _plan(cuentas, ana, a)
    assert (plan["si_cancela_hasta"], plan["si_cancela_vuelve_a"]) == (None, None)
    r = _cancelar(cuentas, ana, a)
    assert (r.status_code, r.json()["plan_codigo"], r.json()["vuelve_a"]) == (200, "gratis", None)


@pytest.mark.bd
def test_corregir_a_un_precio_que_el_descuento_cubre_deja_la_transferencia_pagada(cuentas: Any) -> None:
    ana, a, _vieja = _cancelado(cuentas)
    fundador = _fundador(cuentas)
    _con_datos_de_transferencia(cuentas)
    nueva = _pedir(cuentas, ana, a, "corporativo")
    assert _activar_nuevo(cuentas, fundador, nueva, descuento_dias_clp=20000).status_code == 200
    r = cuentas.cliente.post(
        f"/api/v1/plataforma/solicitudes_plan_pago/{nueva}/corregir_transferencia",
        json={"precio_acordado_clp": 15000, "motivo": "Precio mal escrito"},
        headers={**cuentas.cabeceras(fundador), **_rev(cuentas, "solicitud_plan_pago", nueva)},
    )
    assert r.status_code == 200, r.text
    assert _plan(cuentas, ana, a)["transferencia_pendiente"] is None
    assert cuentas.fila(
        "SELECT transferencia_confirmada_en IS NOT NULL, (condiciones -> 'cambio_de_plan' ->> 'saldo_a_favor_clp')::int "
        "FROM abasto.solicitud_plan_pago WHERE id = %(i)s",
        i=nueva,
    ) == (True, 5000)


@pytest.mark.bd
def test_un_anual_facturado_se_descuenta_al_precio_que_pago(cuentas: Any) -> None:
    """El fundador cambió el precio a mitad de año: los días valen lo que se facturó al activar."""
    ana, a, vieja = _cancelado(cuentas, periodicidad="anual", hace=100)
    cuentas.ejecutar(
        "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmada_en = NULL, transferencia_confirmar_antes_de = NULL "
        "WHERE id = %(i)s",
        i=vieja,
    )
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET precio_acordado_clp = 90000, forma_cobro = 'factura' "
        "WHERE empresa_id = %(e)s AND hasta IS NULL",
        e=a,
    )
    nueva = _pedir(cuentas, ana, a, "corporativo")
    cambio = _cambio_en_el_panel(cuentas, _fundador(cuentas), nueva)
    assert cambio is not None and cambio["credito_clp"] == cambio_de_plan.valor_de_los_dias(
        date(2026, 1, 1), date(2026, 1, 1) + timedelta(days=cambio["dias"]), anual=True, precio=60000
    )


@pytest.mark.bd
def test_un_descuento_que_cubre_el_primer_pago_lo_deja_pagado_y_anota_lo_que_sobra(cuentas: Any) -> None:
    ana, a, _vieja = _cancelado(cuentas, periodicidad="anual")
    fundador = _fundador(cuentas)
    nueva = _pedir(cuentas, ana, a, "corporativo")
    cambio = _cambio_en_el_panel(cuentas, fundador, nueva)
    assert cambio is not None and cambio["credito_clp"] > 600000 and cambio["avisos"] == []
    # No hace falta tener cargada la cuenta: no hay nada que transferir.
    r = _activar_nuevo(cuentas, fundador, nueva, descuento_dias_clp=150000)
    assert r.status_code == 200, r.text
    plan = _plan(cuentas, ana, a)
    hoy = datetime.now(ZONA_SANTIAGO).date()
    assert plan["transferencia_pendiente"] is None
    assert plan["si_cancela_hasta"] == (hoy + timedelta(days=30)).isoformat()
    saldo = cuentas.valor(
        "SELECT (condiciones -> 'cambio_de_plan' ->> 'saldo_a_favor_clp')::int FROM abasto.solicitud_plan_pago WHERE id = %(i)s",
        i=nueva,
    )
    assert saldo == cambio["credito_clp"] - 150000


@pytest.mark.bd
def test_el_mes_del_cambio_no_se_cobra_otra_vez(cuentas: Any) -> None:
    """Venía de un contrato anual, sin cobro de este mes: su primera transferencia de Corporativo ya es la de este mes."""
    ana, a, _vieja = _cancelado(cuentas, periodicidad="anual", hace=60)
    fundador = _fundador(cuentas)
    _encender(cuentas, montos_clp={"una_sucursal": None, "pago": 50000, "corporativo": 150000})
    nueva = _pedir(cuentas, ana, a, "corporativo")
    assert _activar_nuevo(cuentas, fundador, nueva, descuento_dias_clp=150000).status_code == 200
    _diario(cuentas)
    assert _cobros(cuentas, a) == []
    _diario(cuentas, OCHO + timedelta(days=32))
    assert [(f[0], f[3]) for f in _cobros(cuentas, a)] == [((MES + timedelta(days=32)).replace(day=1), 135000)]
