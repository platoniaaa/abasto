"""Cancelar el plan lo deja activo hasta el fin del período pagado (docs/superpowers/specs/2026-12-16-cancelar-fin-de-periodo.md).

Decisión del fundador del 16-12-2026. Datos sintéticos (`@abasto.test`).
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from cuentas.test_cobro_mensual import (
    HOY,
    MES,
    OCHO,
    _cobros,
    _diario,
    _encender,
    _pago_recibido,
    _plantillas,
    _premium,
    _vencer,
)

from abasto_api.correo.plantillas import ZONA_SANTIAGO
from abasto_api.planes import PLANES_OFRECIDOS
from abasto_api.plataforma import cobro, de_la_empresa

FIN_DE_MES = (MES + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def _activar(
    cuentas: Any, empresa: UUID, *, periodicidad: str = "mensual", hace: int = 40, pagada_hace: int | None = None
) -> UUID:
    """Una contratación activa desde hace `hace` días, y la transferencia confirmada hace `pagada_hace` (nulo: sin confirmar)."""
    solicitud: UUID = cuentas.valor(
        "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, plan_codigo, periodicidad, contacto_nombre, "
        "contacto_correo, activada_en, transferencia_confirmar_antes_de, transferencia_confirmada_en) VALUES (%(e)s, 'activo', "
        "'desde_abasto', 'pago', %(p)s, 'Ana Prueba', 'ana@abasto.test', now() - make_interval(days => %(h)s), "
        "now() - make_interval(days => %(h)s - 5), "
        "now() - make_interval(days => %(c)s)) RETURNING id",
        e=empresa,
        p=periodicidad,
        h=hace,
        c=pagada_hace,
    )
    return solicitud


def _cancelar(cuentas: Any, ana: Any, empresa: UUID, **cuerpo: Any) -> Any:
    return cuentas.cliente.post("/api/v1/plan/cancelar", json=cuerpo, headers=cuentas.cabeceras(ana, empresa))


def _seguir(cuentas: Any, persona: Any, empresa: UUID) -> Any:
    return cuentas.cliente.post("/api/v1/plan/seguir", headers=cuentas.cabeceras(persona, empresa))


def _plan(cuentas: Any, ana: Any, empresa: UUID) -> dict[str, Any]:
    r = cuentas.cliente.get("/api/v1/plan", headers=cuentas.cabeceras(ana, empresa, con_clave=False))
    assert r.status_code == 200, r.text
    plan: dict[str, Any] = r.json()
    return plan


def _pasar_el_termino(cuentas: Any, empresa: UUID) -> None:
    """Como si ya hubiera pasado el último día pagado."""
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET termina_en = now() - interval '1 minute' WHERE empresa_id = %(e)s AND hasta IS NULL",
        e=empresa,
    )


# ---------------------------------------------------------------- reglas puras


def test_hasta_cuando_esta_pagado() -> None:
    fin = cobro.fin_del_periodo_pagado
    hoy = date(2026, 12, 16)
    diciembre = date(2026, 12, 31)
    # Mensual: el mes cobrado o facturado, la primera transferencia, o lo que llegue más lejos.
    assert fin(hoy, anual=False, mes_cobrado=True) == diciembre
    assert fin(hoy, anual=False, facturado=True) == diciembre
    assert fin(hoy, anual=False, pagada=date(2026, 12, 10)) == date(2027, 1, 9)
    assert fin(hoy, anual=False, pagada=date(2026, 12, 10), mes_cobrado=True) == date(2027, 1, 9)
    assert fin(hoy, anual=False, pagada=date(2026, 11, 20), mes_cobrado=True) == diciembre
    assert fin(hoy, anual=False, pagada=date(2026, 11, 16)) == hoy  # el último día todavía cuenta
    assert fin(hoy, anual=False, pagada=date(2026, 11, 15)) is None
    # Anual: la renovación que viene, también después del primer año y el 29 de febrero.
    marzo = date(2026, 3, 5)
    assert fin(hoy, anual=True, activada=marzo, pagada=marzo) == date(2027, 3, 5)
    assert fin(hoy, anual=True, activada=marzo.replace(year=2024), pagada=marzo.replace(year=2024)) == date(2027, 3, 5)
    assert fin(hoy, anual=True, activada=date(2026, 5, 2), facturado=True) == date(2027, 5, 2)
    assert fin(hoy, anual=True, activada=hoy, pagada=hoy) == date(2027, 12, 16)
    bisiesto = date(2024, 2, 29)
    assert fin(date(2027, 3, 1), anual=True, activada=bisiesto, pagada=bisiesto) == date(2028, 2, 29)
    assert fin(hoy, anual=True, activada=bisiesto, pagada=bisiesto) == date(2027, 2, 28)
    # Transferencia confirmada una semana después de activar: el primer año dura lo que prometió el correo del pago, y quien
    # ya renovó (lo avisado fue el aniversario de la activación) tiene el año nuevo entero.
    tarde: Any = {"anual": True, "activada": date(2027, 1, 5), "pagada": date(2027, 1, 12)}
    assert fin(date(2027, 12, 1), **tarde) == date(2028, 1, 12)
    assert fin(date(2028, 1, 8), **tarde) == date(2029, 1, 5)
    # Nada pagado: sin confirmar, solo la puesta en marcha o el cobro apagado.
    assert fin(hoy, anual=False) is None
    assert fin(hoy, anual=True, activada=marzo) is None


def test_el_plan_termina_a_medianoche_de_santiago_tambien_con_cambio_de_hora() -> None:
    assert cobro.termino_despues_de(date(2026, 12, 31)).astimezone(UTC) == datetime(2027, 1, 1, 3, tzinfo=UTC)
    assert cobro.termino_despues_de(date(2026, 6, 30)).astimezone(UTC) == datetime(2026, 7, 1, 4, tzinfo=UTC)
    dia = date(2026, 1, 1)
    while dia.year == 2026:  # ningún día del año se corre, tampoco los dos del cambio de hora
        assert cobro.ultimo_dia_antes_de(cobro.termino_despues_de(dia).astimezone(UTC)) == dia
        dia += timedelta(days=1)


# ---------------------------------------------------------------- cancelar


@pytest.mark.bd
def test_cancelar_un_mes_cobrado_mantiene_el_plan_hasta_fin_de_mes_y_no_cobra_mas(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    solicitud = _activar(cuentas, a, pagada_hace=39)
    otro_admin = cuentas.persona("otro.admin@abasto.test", "Otra Admin")
    cuentas.miembro(a, otro_admin, "administrador")
    _encender(cuentas)
    _diario(cuentas)
    antes = _plan(cuentas, ana, a)
    assert (antes["puede_cancelar"], antes["si_cancela_hasta"], antes["cancelado_hasta"]) == (True, FIN_DE_MES.isoformat(), None)

    r = _cancelar(cuentas, ana, a, motivo="Por ahora no")
    assert r.status_code == 200, r.text
    assert (r.json()["plan_codigo"], r.json()["ultimo_dia"]) == ("pago", FIN_DE_MES.isoformat())
    plan = _plan(cuentas, ana, a)
    assert (plan["plan_codigo"], plan["codigo_asignado"], plan["puede_pedir_pago"]) == ("pago", "pago", True)
    assert (plan["puede_cancelar"], plan["si_cancela_hasta"], plan["cancelado_hasta"]) == (False, None, FIN_DE_MES.isoformat())
    assert cuentas.fila("SELECT estado, motivo_cancelacion FROM abasto.solicitud_plan_pago WHERE id = %(i)s", i=solicitud) == (
        "cancelada",
        "Por ahora no",
    )
    # El mes en curso se debe y sigue a la vista; no nace otro cobro, ni aunque llegue el mes siguiente.
    assert [f[5] for f in _cobros(cuentas, a)] == ["pendiente"]
    assert plan["cobro_mensual"]["total_clp"] == 45000
    _diario(cuentas, OCHO + timedelta(days=32))
    assert len(_cobros(cuentas, a)) == 1
    # El correo y el aviso dicen hasta cuándo.
    dia = FIN_DE_MES.strftime("%d-%m-%Y")
    avisos = cuentas.filas(
        "SELECT usuario_id, texto FROM abasto.notificacion WHERE empresa_id = %(e)s AND evento = 'empresa.plan_cambiado'", e=a
    )
    assert [(u, dia in t and "Se canceló" in t) for u, t in avisos] == [(otro_admin.usuario_id, True)]
    assert any(c["tipo"] == "contratacion" and c["destinatario"] == "ana@abasto.test" for c in cuentas.correos())
    # Cancelar otra vez no cambia nada.
    otra = _cancelar(cuentas, ana, a)
    assert otra.status_code == 409 and dia in otra.text

    _pasar_el_termino(cuentas, a)
    plan = _plan(cuentas, ana, a)
    assert (plan["plan_codigo"], plan["codigo_asignado"], plan["puede_pedir_pago"]) == ("gratis", "gratis", True)
    assert (plan["puede_cancelar"], plan["cancelado_hasta"]) == (False, None)
    assert _cancelar(cuentas, ana, a).status_code == 409
    _diario(cuentas, OCHO + timedelta(days=32))
    assert len(_cobros(cuentas, a)) == 1


@pytest.mark.bd
@pytest.mark.parametrize("ya_termino", [False, True])
def test_lo_que_debe_se_recuerda_mientras_usa_el_plan_y_no_despues(cuentas: Any, ya_termino: bool) -> None:
    ana, a = _premium(cuentas)
    _encender(cuentas)
    _diario(cuentas)
    assert _cancelar(cuentas, ana, a).status_code == 200
    _vencer(cuentas, a, HOY - timedelta(days=2))
    if ya_termino:
        _pasar_el_termino(cuentas, a)
    _diario(cuentas)
    assert ("cobro_atrasado" in _plantillas(cuentas)) is not ya_termino
    assert [f[5] for f in _cobros(cuentas, a)] == ["pendiente"]  # la deuda no se borra


@pytest.mark.bd
def test_cancelar_un_contrato_anual_pagado_lo_mantiene_hasta_el_aniversario_y_sin_avisos_de_renovacion(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    _activar(cuentas, a, periodicidad="anual", hace=345, pagada_hace=340)
    pagada = (datetime.now(ZONA_SANTIAGO) - timedelta(days=340)).date()
    r = _cancelar(cuentas, ana, a)
    assert r.status_code == 200, r.text
    assert r.json()["ultimo_dia"] == pagada.replace(year=pagada.year + 1).isoformat()
    _diario(cuentas)
    assert "renovacion_proxima" not in _plantillas(cuentas)


@pytest.mark.bd
def test_cancelar_sin_confirmar_la_transferencia_vuelve_a_gratis_al_instante(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    _activar(cuentas, a, periodicidad="anual", hace=2)
    assert _plan(cuentas, ana, a)["si_cancela_hasta"] is None
    r = _cancelar(cuentas, ana, a)
    assert (r.status_code, r.json()["plan_codigo"], r.json()["ultimo_dia"]) == (200, "gratis", None)
    assert _plan(cuentas, ana, a)["plan_codigo"] == "gratis"


@pytest.mark.bd
def test_al_contratar_de_nuevo_el_plan_cancelado_se_cierra_en_su_termino(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """La historia no dice que tuvo Premium los días en que ya estaba en Gratis."""
    # «1 sucursal» ya no se contrata (revisión 12-12-2026 #29); aquí se abre esa puerta para armar el caso sin reunión.
    monkeypatch.setattr(de_la_empresa, "PLANES_OFRECIDOS", (*PLANES_OFRECIDOS, "una_sucursal"))
    ana, a = _premium(cuentas)
    _activar(cuentas, a, pagada_hace=5, hace=6)
    assert _cancelar(cuentas, ana, a).status_code == 200
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET termina_en = now() - interval '3 days' WHERE empresa_id = %(e)s AND hasta IS NULL", e=a
    )
    cuerpo = {
        "plan_codigo": "una_sucursal",  # el que se activa al contratar, sin reunión
        "periodicidad": "mensual",
        "contacto_nombre": "Ana Prueba",
        "contacto_correo": "ana@abasto.test",
    }
    r = cuentas.cliente.post("/api/v1/solicitudes_plan_pago/contratar", json=cuerpo, headers=cuentas.cabeceras(ana, a))
    assert r.status_code == 201, r.text
    assert cuentas.valor(
        "SELECT hasta = termina_en FROM abasto.plan_asignado WHERE empresa_id = %(e)s AND termina_en IS NOT NULL", e=a
    )
    plan = _plan(cuentas, ana, a)
    assert (plan["codigo_asignado"], plan["cancelado_hasta"], plan["puede_cancelar"]) == ("una_sucursal", None, True)


@pytest.mark.bd
def test_contratar_de_nuevo_el_mismo_mes_no_cobra_ese_mes_dos_veces(cuentas: Any) -> None:
    """El plan cancelado terminó dentro del mes; la primera transferencia del nuevo contrato ya es la de ese mes."""
    _ana, a = _premium(cuentas)
    termino = datetime.combine(MES, datetime.min.time(), ZONA_SANTIAGO) + timedelta(hours=1)
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET hasta = %(t)s, termina_en = %(t)s, termino_pedido_en = desde + interval '1 day' "
        "WHERE empresa_id = %(e)s AND hasta IS NULL",
        t=termino,
        e=a,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde, forma_cobro, motivo) "
        "SELECT empresa_id, plan_id, hasta + interval '1 hour', forma_cobro, 'Contrató de nuevo' FROM abasto.plan_asignado "
        "WHERE empresa_id = %(e)s AND termina_en IS NOT NULL",
        e=a,
    )
    _encender(cuentas)
    _diario(cuentas)
    assert _cobros(cuentas, a) == []


@pytest.mark.bd
@pytest.mark.parametrize("caso", ["al_instante", "cambio_de_condiciones"])
def test_cancelar_y_volver_el_mismo_mes_tampoco_se_cobra_dos_veces_si(cuentas: Any, caso: str) -> None:
    """Las otras dos formas de dejar el plan a mitad de mes: canceló sin nada pagado (pasó por Gratis), o el fundador cambió las
    condiciones de un plan ya cancelado (la fila de antes se cierra por ese cambio y no por el término)."""
    _ana, a = _premium(cuentas)
    inicio = datetime.combine(MES, datetime.min.time(), ZONA_SANTIAGO)
    t1, t2 = inicio + timedelta(minutes=20), inicio + timedelta(minutes=40)
    con_termino = caso == "cambio_de_condiciones"
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET hasta = %(t1)s, termina_en = %(fin)s, termino_pedido_en = %(pedido)s "
        "WHERE empresa_id = %(e)s AND hasta IS NULL",
        t1=t1,
        fin=t2 if con_termino else None,
        pedido=inicio - timedelta(days=2) if con_termino else None,
        e=a,
    )
    for codigo, desde, hasta, forma in (
        ("pago" if con_termino else "gratis", t1, t2, "transferencia" if con_termino else None),
        ("pago", t2, None, "transferencia"),
    ):
        cuentas.ejecutar(
            "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde, hasta, termina_en, termino_pedido_en, forma_cobro) "
            "SELECT %(e)s, id, %(d)s, %(h)s, %(f)s, %(p)s, %(c)s FROM app.plan_vigente(%(codigo)s)",
            e=a,
            d=desde,
            h=hasta,
            f=hasta if con_termino else None,
            p=inicio - timedelta(days=2) if con_termino and hasta is not None else None,
            c=forma,
            codigo=codigo,
        )
    _encender(cuentas)
    _diario(cuentas)
    assert _cobros(cuentas, a) == []


def _cobrar_con(cuentas: Any, empresa: UUID, forma: str, precio: int | None) -> None:
    """El fundador cambia el precio y la forma de cobro, como desde la ficha de la empresa."""
    fundador = cuentas.persona("fundador.cobro@abasto.test", "Fundador", super_admin=True)
    r = cuentas.cliente.post(
        f"/api/v1/plataforma/empresas/{empresa}/plan",
        json={"forma_cobro": forma, "precio_acordado_clp": precio, "motivo": "Cambio de cobro"},
        headers=cuentas.cabeceras(fundador),
    )
    assert r.status_code == 200, r.text


@pytest.mark.bd
def test_un_piloto_que_paso_a_pagar_con_factura_no_pierde_el_mes(cuentas: Any) -> None:
    """La transferencia del piloto (precio 0) pagó solo la puesta en marcha; desde que paga con factura, el mes es suyo."""
    ana, a = _premium(cuentas)
    solicitud = _activar(cuentas, a, pagada_hace=39)
    cuentas.ejecutar(
        "UPDATE abasto.solicitud_plan_pago SET condiciones = '{\"precio_acordado_clp\": 0}' WHERE id = %(i)s", i=solicitud
    )
    assert _plan(cuentas, ana, a)["si_cancela_hasta"] is None  # todavía no paga nada
    _cobrar_con(cuentas, a, "factura", 150000)
    assert _plan(cuentas, ana, a)["si_cancela_hasta"] == FIN_DE_MES.isoformat()


@pytest.mark.bd
@pytest.mark.parametrize("periodicidad", ["mensual", "anual"])
def test_pasar_de_factura_a_transferencia_no_borra_lo_facturado(cuentas: Any, periodicidad: str) -> None:
    ana, a = _premium(cuentas)
    cuentas.ejecutar("UPDATE abasto.plan_asignado SET forma_cobro = 'factura' WHERE empresa_id = %(e)s AND hasta IS NULL", e=a)
    solicitud = _activar(cuentas, a, periodicidad=periodicidad, hace=39)
    cuentas.ejecutar(
        "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmar_antes_de = NULL WHERE id = %(i)s", i=solicitud
    )
    antes = _plan(cuentas, ana, a)["si_cancela_hasta"]
    activada = (datetime.now(ZONA_SANTIAGO) - timedelta(days=39)).date()
    assert antes == (FIN_DE_MES if periodicidad == "mensual" else activada.replace(year=activada.year + 1)).isoformat()
    _cobrar_con(cuentas, a, "transferencia", 150000)
    assert _plan(cuentas, ana, a)["si_cancela_hasta"] == antes


@pytest.mark.bd
def test_un_anual_que_paso_de_factura_a_transferencia_conserva_el_anio_renovado(cuentas: Any) -> None:
    """Su primer pago fue una factura, así que nunca tendrá una transferencia confirmada: el segundo año también es suyo."""
    ana, a = _premium(cuentas)
    solicitud = _activar(cuentas, a, periodicidad="anual", hace=400)
    cuentas.ejecutar(
        "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmar_antes_de = NULL WHERE id = %(i)s", i=solicitud
    )
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET forma_cobro = 'factura', desde = now() - interval '400 days', "
        "hasta = now() - interval '100 days' WHERE empresa_id = %(e)s AND hasta IS NULL",
        e=a,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde, forma_cobro) "
        "SELECT %(e)s, id, now() - interval '100 days', 'transferencia' FROM app.plan_vigente('pago')",
        e=a,
    )
    activada = (datetime.now(ZONA_SANTIAGO) - timedelta(days=400)).date()
    assert _plan(cuentas, ana, a)["si_cancela_hasta"] == cobro._en_el_anio(activada, activada.year + 2).isoformat()


@pytest.mark.bd
@pytest.mark.parametrize("caso", ["transferencia_por_confirmar", "contrato_anterior"])
def test_una_factura_que_no_paga_este_contrato_no_regala_el_plan(cuentas: Any, caso: str) -> None:
    ana, a = _premium(cuentas)
    ahora = datetime.now(ZONA_SANTIAGO)
    inicio = datetime.combine(MES, datetime.min.time(), ZONA_SANTIAGO)
    if ahora - inicio < timedelta(hours=2):
        pytest.skip("Hace falta que el mes lleve un par de horas.")
    cambio = inicio + (ahora - inicio) / 2
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET forma_cobro = 'factura', hasta = %(c)s WHERE empresa_id = %(e)s AND hasta IS NULL",
        c=cambio,
        e=a,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde, forma_cobro) "
        "SELECT %(e)s, id, %(c)s, 'transferencia' FROM app.plan_vigente('pago')",
        c=cambio,
        e=a,
    )
    solicitud = _activar(cuentas, a, periodicidad="anual" if caso == "transferencia_por_confirmar" else "mensual", hace=39)
    if caso == "contrato_anterior":
        # La factura era del contrato que terminó; el de ahora empezó después y tampoco tiene nada pagado.
        cuentas.ejecutar(
            "UPDATE abasto.solicitud_plan_pago SET activada_en = %(c)s, transferencia_confirmar_antes_de = NULL WHERE id = %(i)s",
            c=cambio,
            i=solicitud,
        )
    assert _plan(cuentas, ana, a)["si_cancela_hasta"] is None


# ---------------------------------------------------------------- arrepentirse


@pytest.mark.bd
def test_seguir_con_el_plan_antes_del_termino_deja_todo_como_estaba(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    solicitud = _activar(cuentas, a, pagada_hace=39)
    comprador = cuentas.persona("compra@abasto.test", "Compra")
    cuentas.miembro(a, comprador, "comprador")
    _encender(cuentas)
    assert _seguir(cuentas, ana, a).status_code == 409  # no hay nada que deshacer
    _diario(cuentas)
    assert _cancelar(cuentas, ana, a, motivo="Me equivoqué").status_code == 200
    assert _seguir(cuentas, comprador, a).status_code == 403
    r = _seguir(cuentas, ana, a)
    assert r.status_code == 200, r.text
    plan = _plan(cuentas, ana, a)
    assert (plan["plan_codigo"], plan["puede_cancelar"], plan["cancelado_hasta"]) == ("pago", True, None)
    assert cuentas.fila(
        "SELECT estado, cancelada_en, cancelada_por, motivo_cancelacion FROM abasto.solicitud_plan_pago WHERE id = %(i)s",
        i=solicitud,
    ) == ("activo", None, None, None)
    acciones = {f[0] for f in cuentas.filas("SELECT accion FROM abasto.auditoria WHERE empresa_id = %(e)s", e=a)}
    assert {"plan.cancelado", "plan.cancelacion_deshecha"} <= acciones
    # Vuelve a cobrarse como siempre, y puede cancelar de nuevo.
    _diario(cuentas, OCHO + timedelta(days=32))
    assert len(_cobros(cuentas, a)) == 2
    assert _cancelar(cuentas, ana, a).status_code == 200


@pytest.mark.bd
def test_despues_del_termino_no_se_puede_seguir(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    _activar(cuentas, a, pagada_hace=5, hace=6)
    assert _cancelar(cuentas, ana, a).status_code == 200
    _pasar_el_termino(cuentas, a)
    assert _seguir(cuentas, ana, a).status_code == 409
    assert _plan(cuentas, ana, a)["plan_codigo"] == "gratis"


@pytest.mark.bd
def test_nadie_toca_la_cancelacion_de_otra_empresa(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    beto, b = _premium(cuentas, "beto@abasto.test", "Ferretería Dos")
    for persona, empresa in ((ana, a), (beto, b)):
        _activar(cuentas, empresa, pagada_hace=5, hace=6)
        assert _cancelar(cuentas, persona, empresa).status_code == 200
    assert _seguir(cuentas, beto, b).status_code == 200
    assert _plan(cuentas, ana, a)["cancelado_hasta"] is not None
    assert _seguir(cuentas, beto, a).status_code in (403, 404)


# ---------------------------------------------------------------- fundador y correos


@pytest.mark.bd
def test_cambiar_las_condiciones_no_renueva_un_plan_cancelado_y_la_ficha_muestra_el_termino(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    _activar(cuentas, a, pagada_hace=5, hace=6)
    ultimo = _cancelar(cuentas, ana, a).json()["ultimo_dia"]
    fundador = cuentas.persona("fundador.condiciones@abasto.test", "Fundador", super_admin=True)
    r = cuentas.cliente.post(
        f"/api/v1/plataforma/empresas/{a}/plan",
        json={"precio_acordado_clp": 1000, "motivo": "Cambio de precio"},
        headers=cuentas.cabeceras(fundador),
    )
    assert r.status_code == 200, r.text
    assert _plan(cuentas, ana, a)["cancelado_hasta"] == ultimo
    ficha = cuentas.cliente.get(f"/api/v1/plataforma/empresas/{a}", headers=cuentas.cabeceras(fundador, con_clave=False)).json()
    # Solo el vigente dice que se canceló; el de antes se cerró por el cambio de precio.
    assert [(p["hasta"] is None, p["ultimo_dia"]) for p in ficha["planes"]][:2] == [(True, ultimo), (False, None)]
    assert _seguir(cuentas, ana, a).status_code == 200


@pytest.mark.bd
def test_el_correo_de_pago_recibido_de_un_plan_cancelado_dice_hasta_cuando_sigue(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    solicitud = _activar(cuentas, a, pagada_hace=0, hace=1)
    assert _cancelar(cuentas, ana, a).status_code == 200
    mensajes = _pago_recibido(cuentas, a, solicitud)
    ultimo = (HOY + timedelta(days=30)).strftime("%d-%m-%Y")
    assert mensajes and all(f"hasta el {ultimo}" in m.texto and "Premium" in m.texto for m in mensajes)
