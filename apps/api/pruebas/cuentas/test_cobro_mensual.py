"""Cobro mensual, mora y cancelación (docs/superpowers/specs/2026-11-27-cobro.md).

Sin precio configurado el cobro queda apagado: nadie recibe cobros ni avisos de pago. Con un monto, el trabajo diario emite el
cobro del mes una sola vez, avisa por correo, y la mora solo cambia los avisos: nunca borra ni bloquea datos. El cliente cancela
y vuelve a Gratis sin perder nada. Datos sintéticos (`@abasto.test`).
"""

import asyncio
import json
import threading
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from utiles_correo import REMITENTE, AdaptadorFalso

from abasto_api.bd.adaptador import crear_motores, fabrica_de_bucle
from abasto_api.claves import ClavesPlataforma
from abasto_api.correo.buzon import BuzonArchivos
from abasto_api.correo.mensaje import MensajeCorreo
from abasto_api.correo.opciones import OpcionesCorreo
from abasto_api.correo.plantillas import ZONA_SANTIAGO
from abasto_api.plataforma import cobro
from abasto_api.trabajos.correos_ciclo import ArgumentosEvento, ejecutar_evento, pasada_diaria

OCHO = datetime.now(ZONA_SANTIAGO).replace(hour=8, minute=0, second=0, microsecond=0)
HOY = OCHO.date()
MES = HOY.replace(day=1)


def _diario(cuentas: Any, ahora: datetime = OCHO) -> dict[str, int]:
    """Una pasada del trabajo diario con el motor del trabajador y el buzón de la prueba."""
    opciones = OpcionesCorreo(
        ambiente="ci",
        carpeta_buzon=cuentas.carpeta_buzon,
        web_url_base="http://localhost:3000",
        remitente=REMITENTE,
        clave_proveedor=None,
    )

    async def correr() -> dict[str, int]:
        motores = crear_motores(cuentas.config, ClavesPlataforma.por_defecto())
        try:
            adaptador = BuzonArchivos(cuentas.carpeta_buzon, remitente=REMITENTE, ambiente="ci")
            return await pasada_diaria(motores.trabajador, adaptador, opciones, "t-cobro", ahora.astimezone(UTC))
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()

    with asyncio.Runner(loop_factory=fabrica_de_bucle) as ejecutor:
        return ejecutor.run(correr())


def _encender(cuentas: Any, **cambios: Any) -> None:
    """Deja el cobro encendido desde este mes, sin pasar por la API (la API lo enciende desde el mes siguiente)."""
    valor = {
        "montos_clp": {"una_sucursal": None, "pago": 50000, "corporativo": None},
        "descuento_pct": 10,
        "dias_para_pagar": 10,
        "dias_mora": 15,
        "dias_aviso_suspension": 30,
        "primer_periodo": MES.strftime("%Y-%m"),
    } | cambios
    cuentas.fijar_configuracion("cobro_mensual", valor)


def _premium(cuentas: Any, correo: str = "ana@abasto.test", nombre: str = "Ferretería Uno") -> tuple[Any, UUID]:
    ana = cuentas.persona(correo, "Ana Prueba")
    empresa = cuentas.empresa(ana, nombre)
    cuentas.cambiar_plan(empresa, "pago")  # desde hace 40 días: antes del primer día del mes
    # Como una contratación directa: por transferencia y sin precio acordado en pesos (el alta en Gratis deja 0, que es «no se
    # cobra»).
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET precio_acordado_clp = NULL, forma_cobro = 'transferencia' "
        "WHERE empresa_id = %(e)s AND hasta IS NULL",
        e=empresa,
    )
    return ana, empresa


def _cobros(cuentas: Any, empresa: UUID) -> list[tuple[Any, ...]]:
    filas: list[tuple[Any, ...]] = cuentas.filas(
        "SELECT periodo, monto_lista_clp, descuento_pct, monto_clp, vence_el, estado FROM abasto.cobro "
        "WHERE empresa_id = %(e)s ORDER BY periodo",
        e=empresa,
    )
    return filas


def _plantillas(cuentas: Any) -> list[str]:
    return [c["tipo"] for c in cuentas.correos()]


def _rev_config(cuentas: Any) -> dict[str, str]:
    n = cuentas.valor("SELECT count(*) FROM abasto.configuracion_plataforma WHERE clave = 'cobro_mensual'")
    return {"If-Match": f'"{n}"'}


# ---------------------------------------------------------------- reglas puras


def test_reglas_de_configuracion_monto_y_mora() -> None:
    apagado = cobro.desde_valor(None)
    assert not apagado.encendido
    assert cobro.monto_de_empresa(apagado, "pago", None) is None
    sin_montos = cobro.desde_valor({"montos_clp": {"pago": None, "corporativo": 0}, "primer_periodo": "2026-12"})
    assert not sin_montos.encendido
    cfg = cobro.desde_valor({"montos_clp": {"pago": 50000}, "descuento_pct": 10, "primer_periodo": "2026-12"})
    assert cfg.encendido and (cfg.dias_para_pagar, cfg.dias_mora, cfg.dias_aviso_suspension) == (10, 15, None)
    assert cobro.monto_de_empresa(cfg, "pago", None) == (50000, 45000)
    assert cobro.monto_de_empresa(cfg, "corporativo", None) is None  # su plan no tiene monto
    assert cobro.monto_de_empresa(cfg, "pago", 120000) == (120000, 108000)  # el precio acordado manda
    assert cobro.monto_de_empresa(cfg, "pago", 0) is None  # un piloto en 0 no se cobra
    assert cobro.monto_de_empresa(cfg, "gratis", None) is None
    # Un plan sin monto no se cobra aunque la empresa tenga un precio acordado (no se le cobra sin querer a otro plan).
    assert cobro.monto_de_empresa(cfg, "corporativo", 80000) is None
    plan_en_cero = cobro.desde_valor({"montos_clp": {"pago": 0, "una_sucursal": 1000}, "primer_periodo": "2026-12"})
    assert cobro.monto_de_empresa(plan_en_cero, "pago", 80000) is None
    # Un descuento de 100 % deja el monto en $0: no se emite un cobro de $0.
    sin_costo = cobro.desde_valor({"montos_clp": {"pago": 50000}, "descuento_pct": 100, "primer_periodo": "2026-12"})
    assert cobro.monto_de_empresa(sin_costo, "pago", None) is None
    assert cobro.monto_de_empresa(sin_costo, "pago", 120000) is None
    vence = date(2026, 12, 11)
    cfg30 = cobro.desde_valor({"montos_clp": {"pago": 1}, "dias_aviso_suspension": 30, "primer_periodo": "2026-12"})
    assert [cobro.estado_mora(vence, d, cfg30) for d in (date(2026, 12, 11), date(2026, 12, 12))] == ["por_pagar", "vencido"]
    assert cobro.estado_mora(vence, date(2026, 12, 26), cfg30) == "en_mora"
    assert cobro.estado_mora(vence, date(2027, 1, 10), cfg30) == "para_suspender"
    assert cobro.referencia(UUID("12345678-0000-0000-0000-000000000000")) == "AB-12345678"
    assert cobro.nombre_del_mes(date(2026, 12, 1)) == "diciembre de 2026"


def _pendiente(mes: int, estado: str) -> dict[str, Any]:
    periodo = date(2026, mes, 1)
    return {
        "periodo": periodo,
        "mes": cobro.nombre_del_mes(periodo),
        "monto_clp": 45000,
        "vence_el": periodo,
        "estado_mora": estado,
    }


def test_la_franja_suma_solo_lo_atrasado() -> None:
    """Octubre en mora y noviembre todavía por pagar: la franja dice $45.000 atrasados (de octubre), no $90.000."""
    lista = [_pendiente(10, "en_mora"), _pendiente(11, "por_pagar")]
    franja = cobro.atrasado(lista)
    assert franja is not None
    assert (franja["estado"], franja["total_clp"], franja["mes"]) == ("en_mora", 45000, "octubre de 2026")
    todo = cobro.resumen(lista)
    assert todo is not None and todo["total_clp"] == 90000  # Plan y soporte muestra todo lo pendiente
    assert cobro.atrasado([_pendiente(11, "por_pagar")]) is None
    dos = cobro.atrasado([_pendiente(9, "vencido"), _pendiente(10, "en_mora"), _pendiente(11, "por_pagar")])
    assert dos is not None and (dos["estado"], dos["total_clp"], dos["mes"]) == ("en_mora", 90000, "septiembre de 2026")


# ---------------------------------------------------------------- apagado


@pytest.mark.bd
def test_sin_precio_configurado_nadie_recibe_cobros_ni_avisos(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    _diario(cuentas)
    assert _cobros(cuentas, a) == []
    assert not {"cobro_emitido", "cobro_atrasado"} & set(_plantillas(cuentas))
    cab = cuentas.cabeceras(ana, a, con_clave=False)
    assert cuentas.cliente.get("/api/v1/plan", headers=cab).json()["cobro_mensual"] is None
    avisos = cuentas.cliente.get("/api/v1/plan/avisos", headers=cab).json()
    assert avisos["cobro"] is None
    # Con la clave pero sin un monto mayor que cero, sigue apagado.
    _encender(cuentas, montos_clp={"pago": None, "una_sucursal": 0, "corporativo": None})
    _diario(cuentas)
    assert _cobros(cuentas, a) == []


# ---------------------------------------------------------------- configuración del fundador


@pytest.mark.bd
def test_el_fundador_configura_el_cobro_validado_y_auditado(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.cobro@abasto.test", "Fundador", super_admin=True)
    ana, a = _premium(cuentas)
    cab_f = cuentas.cabeceras(fundador)
    vista = cuentas.cliente.get("/api/v1/plataforma/cobro", headers=cab_f)
    assert vista.status_code == 200, vista.text
    assert vista.json()["encendido"] is False and vista.json()["revision"] == 0
    cuerpo = {
        "montos_clp": {"una_sucursal": None, "pago": 45000, "corporativo": None},
        "descuento_pct": 0,
        "dias_para_pagar": 10,
        "dias_mora": 15,
        "dias_aviso_suspension": None,
        "motivo": "Precio inicial",
    }
    for malo in ({"dias_para_pagar": 0}, {"descuento_pct": 101}, {"montos_clp": {"pago": -1}}, {"dias_mora": 91}):
        r = cuentas.cliente.put("/api/v1/plataforma/cobro", json=cuerpo | malo, headers={**cab_f, **_rev_config(cuentas)})
        assert r.status_code == 422, (malo, r.text)
    # Solo el fundador.
    assert cuentas.cliente.put("/api/v1/plataforma/cobro", json=cuerpo, headers=cuentas.cabeceras(ana, a)).status_code == 403
    r = cuentas.cliente.put("/api/v1/plataforma/cobro", json=cuerpo, headers={**cab_f, **_rev_config(cuentas)})
    assert r.status_code == 200, r.text
    siguiente = (MES + timedelta(days=32)).replace(day=1)
    assert r.json()["encendido"] is True
    assert r.json()["configuracion"]["primer_periodo"] == siguiente.strftime("%Y-%m")  # el mes en curso no se cobra
    assert (
        cuentas.valor(
            "SELECT count(*) FROM abasto.auditoria WHERE accion = 'cobro.configuracion_cambiada' AND empresa_id IS NULL"
        )
        == 1
    )
    # Encendido desde el mes siguiente: hoy no se emite nada.
    _diario(cuentas)
    assert _cobros(cuentas, a) == []
    # La revisión vieja no pisa un cambio de otro.
    viejo = {"If-Match": '"0"'}
    assert cuentas.cliente.put("/api/v1/plataforma/cobro", json=cuerpo, headers={**cab_f, **viejo}).status_code == 412


# ---------------------------------------------------------------- emisión, avisos y mora


@pytest.mark.bd
def test_emite_el_cobro_del_mes_una_vez_y_lo_avisa(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    _encender(cuentas)
    _diario(cuentas)
    _diario(cuentas)  # la segunda pasada no repite nada
    vence = HOY + timedelta(days=10)  # diez días desde que se emite
    assert _cobros(cuentas, a) == [(MES, 50000, 10, 45000, vence, "pendiente")]
    assert _plantillas(cuentas).count("cobro_emitido") == 1
    correo = next(c for c in cuentas.correos() if c["tipo"] == "cobro_emitido")
    assert correo["destinatario"] == "ana@abasto.test"
    assert "$45.000 + IVA" in correo["asunto"]
    assert cuentas.valor("SELECT count(*) FROM abasto.auditoria WHERE accion = 'cobro.creado' AND empresa_id = %(e)s", e=a) == 1
    cab = cuentas.cabeceras(ana, a, con_clave=False)
    plan = cuentas.cliente.get("/api/v1/plan", headers=cab).json()["cobro_mensual"]
    assert plan["estado"] == "por_pagar" and plan["pendientes"][0]["monto_clp"] == 45000
    assert plan["pendientes"][0]["referencia"].startswith("AB-")


def _vencer(cuentas: Any, empresa: Any, dia: date) -> None:
    """Deja vencido en `dia` el cobro más antiguo. Su periodo retrocede con él: un cobro no puede vencer antes de su mes."""
    cuentas.ejecutar(
        "UPDATE abasto.cobro SET periodo = LEAST(periodo, %(m)s), vence_el = %(d)s WHERE id = "
        "(SELECT id FROM abasto.cobro WHERE empresa_id = %(e)s ORDER BY periodo LIMIT 1)",
        m=dia.replace(day=1),
        d=dia,
        e=empresa,
    )


@pytest.mark.bd
def test_la_mora_avisa_sin_borrar_ni_bloquear(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    _encender(cuentas)
    _diario(cuentas)
    sucursales = cuentas.valor("SELECT count(*) FROM abasto.sucursal WHERE empresa_id = %(e)s", e=a)
    # Venció hace 2 días: un aviso de atraso.
    _vencer(cuentas, a, HOY - timedelta(days=2))
    _diario(cuentas)
    _diario(cuentas)
    assert _plantillas(cuentas).count("cobro_atrasado") == 1
    cab = cuentas.cabeceras(ana, a, con_clave=False)
    assert cuentas.cliente.get("/api/v1/plan/avisos", headers=cab).json()["cobro"]["estado"] == "vencido"
    # En mora (15 días después de vencer): otro aviso, y nada más cambia.
    _vencer(cuentas, a, HOY - timedelta(days=20))
    _diario(cuentas)
    assert _plantillas(cuentas).count("cobro_atrasado") == 2
    assert cuentas.cliente.get("/api/v1/plan/avisos", headers=cab).json()["cobro"]["estado"] == "en_mora"
    assert cuentas.valor("SELECT estado FROM abasto.empresa WHERE id = %(e)s", e=a) == "activa"
    assert cuentas.valor("SELECT count(*) FROM abasto.sucursal WHERE empresa_id = %(e)s", e=a) == sucursales
    assert cuentas.cliente.get("/api/v1/sucursales", headers=cab).status_code == 200
    # El fundador la ve en su lista, con su estado de mora.
    fundador = cuentas.persona("fundador.mora@abasto.test", "Fundador", super_admin=True)
    lista = cuentas.cliente.get("/api/v1/plataforma/cobros?estado=pendiente", headers=cuentas.cabeceras(fundador)).json()
    fila = next(c for c in lista if c["empresa_id"] == str(a))
    assert (fila["estado_mora"], fila["empresa"]) == ("en_mora", "Ferretería Uno")


@pytest.mark.bd
def test_no_se_emite_a_quien_no_corresponde(cuentas: Any) -> None:
    _, suspendida = _premium(cuentas, "s@abasto.test", "Suspendida")
    cuentas.llevar_empresa_a(suspendida, "suspendida")
    _, nueva = _premium(cuentas, "n@abasto.test", "Recién llegada")
    cuentas.ejecutar("UPDATE abasto.plan_asignado SET desde = now() WHERE empresa_id = %(e)s AND hasta IS NULL", e=nueva)
    _, piloto = _premium(cuentas, "p@abasto.test", "Piloto")
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET precio_acordado_clp = 0 WHERE empresa_id = %(e)s AND hasta IS NULL", e=piloto
    )
    gratis_admin = cuentas.persona("g@abasto.test", "Gratis")
    gratis = cuentas.empresa(gratis_admin, "Gratis")
    # Con factura no hay transferencia ni recordatorios (01 RF-PLAT-073.CA9).
    factura_admin, factura = _premium(cuentas, "f@abasto.test", "Con factura")
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET forma_cobro = 'factura' WHERE empresa_id = %(e)s AND hasta IS NULL", e=factura
    )
    _encender(cuentas)
    _diario(cuentas)
    for empresa in (suspendida, nueva, piloto, gratis, factura):
        assert _cobros(cuentas, empresa) == [], empresa
    assert not {"cobro_emitido", "cobro_atrasado"} & set(_plantillas(cuentas))
    cab = cuentas.cabeceras(factura_admin, factura, con_clave=False)
    assert cuentas.cliente.get("/api/v1/plan/avisos", headers=cab).json()["cobro"] is None


@pytest.mark.bd
def test_un_descuento_de_100_no_emite_un_cobro_de_cero(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    _encender(cuentas, descuento_pct=100)
    _diario(cuentas)
    assert _cobros(cuentas, a) == []
    assert not {"cobro_emitido", "cobro_atrasado"} & set(_plantillas(cuentas))
    cab = cuentas.cabeceras(ana, a, con_clave=False)
    assert cuentas.cliente.get("/api/v1/plan/avisos", headers=cab).json()["cobro"] is None
    # Y la base tampoco lo deja pasar.
    plan_asignado = cuentas.valor("SELECT id FROM abasto.plan_asignado WHERE empresa_id = %(e)s AND hasta IS NULL", e=a)
    with pytest.raises(Exception, match="ck_cobro_monto_positivo"):
        cuentas.ejecutar(
            "INSERT INTO abasto.cobro (empresa_id, plan_asignado_id, periodo, plan_codigo, monto_lista_clp, descuento_pct, "
            "monto_clp, vence_el) VALUES (%(e)s, %(p)s, %(m)s, 'pago', 50000, 100, 0, %(m)s)",
            e=a,
            p=plan_asignado,
            m=MES,
        )


@pytest.mark.bd
def test_un_plan_sin_monto_no_se_cobra_aunque_tenga_precio_acordado(cuentas: Any) -> None:
    _, a = _premium(cuentas)
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET precio_acordado_clp = 80000 WHERE empresa_id = %(e)s AND hasta IS NULL", e=a
    )
    _encender(cuentas, montos_clp={"una_sucursal": 1000, "pago": None, "corporativo": None})
    _diario(cuentas)
    assert _cobros(cuentas, a) == []
    # Con el plan encendido, sí manda el precio acordado.
    _encender(cuentas, montos_clp={"una_sucursal": None, "pago": 50000, "corporativo": None})
    _diario(cuentas)
    assert [(f[1], f[3]) for f in _cobros(cuentas, a)] == [(80000, 72000)]


@pytest.mark.bd
def test_la_franja_no_suma_lo_que_todavia_no_vence(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    _encender(cuentas)
    _diario(cuentas)  # el cobro de este mes, por pagar
    anterior = (MES - timedelta(days=1)).replace(day=1)
    cuentas.ejecutar(  # el del mes anterior, en mora
        "INSERT INTO abasto.cobro (empresa_id, plan_asignado_id, periodo, plan_codigo, monto_lista_clp, descuento_pct, "
        "monto_clp, vence_el) SELECT empresa_id, plan_asignado_id, %(p)s, plan_codigo, monto_lista_clp, descuento_pct, "
        "monto_clp, %(v)s FROM abasto.cobro WHERE empresa_id = %(e)s",
        p=anterior,
        v=HOY - timedelta(days=20),
        e=a,
    )
    cab = cuentas.cabeceras(ana, a, con_clave=False)
    franja = cuentas.cliente.get("/api/v1/plan/avisos", headers=cab).json()["cobro"]
    assert (franja["estado"], franja["total_clp"], franja["mes"]) == ("en_mora", 45000, cobro.nombre_del_mes(anterior))
    assert cuentas.cliente.get("/api/v1/plan", headers=cab).json()["cobro_mensual"]["total_clp"] == 90000


@pytest.mark.bd
def test_el_fundador_ve_el_precio_en_uf_que_aceptaron_al_contratar(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.uf@abasto.test", "Fundador", super_admin=True)
    _, a = _premium(cuentas)
    solicitud = cuentas.valor(
        "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, plan_codigo, contacto_nombre, contacto_correo, "
        "activada_en, condiciones) VALUES (%(e)s, 'activo', 'desde_abasto', 'pago', 'Ana Prueba', 'ana@abasto.test', now(), "
        "CAST(%(c)s AS jsonb)) RETURNING id",
        e=a,
        c=json.dumps({"mensual_uf": 2.5, "iva_incluido": False}),
    )
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET solicitud_plan_pago_id = %(s)s WHERE empresa_id = %(e)s AND hasta IS NULL",
        s=solicitud,
        e=a,
    )
    vista = cuentas.cliente.get("/api/v1/plataforma/cobro", headers=cuentas.cabeceras(fundador)).json()
    assert {"plan_codigo": "pago", "mensual_uf": 2.5, "iva_incluido": False, "empresas": 1} in vista["contratados_en_uf"]


@pytest.mark.bd
def test_el_fundador_marca_pagado_o_anula_y_queda_auditado(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    _encender(cuentas)
    _diario(cuentas)
    fundador = cuentas.persona("fundador.paga@abasto.test", "Fundador", super_admin=True)
    cobro_id = cuentas.valor("SELECT id FROM abasto.cobro WHERE empresa_id = %(e)s", e=a)
    rev = {"If-Match": f'"{cuentas.valor("SELECT revision FROM abasto.cobro WHERE id = %(i)s", i=cobro_id)}"'}
    base = f"/api/v1/plataforma/cobros/{cobro_id}"
    # El cliente no puede marcarlo pagado.
    assert cuentas.cliente.post(f"{base}/marcar_pagado", headers={**cuentas.cabeceras(ana, a), **rev}).status_code == 403
    r = cuentas.cliente.post(f"{base}/marcar_pagado", headers={**cuentas.cabeceras(fundador), **rev})
    assert r.status_code == 204, r.text
    assert cuentas.valor("SELECT estado FROM abasto.cobro WHERE id = %(i)s", i=cobro_id) == "pagado"
    rev = {"If-Match": f'"{cuentas.valor("SELECT revision FROM abasto.cobro WHERE id = %(i)s", i=cobro_id)}"'}
    otra = cuentas.cliente.post(f"{base}/anular", json={"motivo": "Error"}, headers={**cuentas.cabeceras(fundador), **rev})
    assert otra.status_code == 409
    acciones = {f[0] for f in cuentas.filas("SELECT accion FROM abasto.auditoria WHERE entidad_id = %(i)s", i=cobro_id)}
    assert {"cobro.creado", "cobro.pagado"} <= acciones
    cab = cuentas.cabeceras(ana, a, con_clave=False)
    assert cuentas.cliente.get("/api/v1/plan", headers=cab).json()["cobro_mensual"] is None  # pagado: nada pendiente


# ---------------------------------------------------------------- cancelación


@pytest.mark.bd
def test_el_cliente_cancela_y_vuelve_a_gratis_sin_perder_datos(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    solicitud = cuentas.valor(
        "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, plan_codigo, contacto_nombre, contacto_correo, "
        "activada_en) VALUES (%(e)s, 'activo', 'desde_abasto', 'pago', 'Ana Prueba', 'ana@abasto.test', now()) RETURNING id",
        e=a,
    )
    otro_admin = cuentas.persona("otro.admin@abasto.test", "Otra Admin")
    cuentas.miembro(a, otro_admin, "administrador")
    sucursales = cuentas.valor("SELECT count(*) FROM abasto.sucursal WHERE empresa_id = %(e)s AND activa", e=a)
    membresias = cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE empresa_id = %(e)s AND estado = 'activa'", e=a)
    r = cuentas.cliente.post("/api/v1/plan/cancelar", json={"motivo": "Por ahora no"}, headers=cuentas.cabeceras(ana, a))
    assert r.status_code == 200, r.text
    assert r.json()["plan_codigo"] == "gratis"
    plan = cuentas.valor(
        "SELECT p.codigo FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
        "WHERE pa.empresa_id = %(e)s AND pa.hasta IS NULL",
        e=a,
    )
    assert plan == "gratis"
    assert cuentas.fila(
        "SELECT estado, motivo_cancelacion, cancelada_en IS NOT NULL FROM abasto.solicitud_plan_pago WHERE id = %(i)s",
        i=solicitud,
    ) == ("cancelada", "Por ahora no", True)
    # Nada se borra ni se desactiva.
    assert cuentas.valor("SELECT count(*) FROM abasto.sucursal WHERE empresa_id = %(e)s AND activa", e=a) == sucursales
    assert (
        cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE empresa_id = %(e)s AND estado = 'activa'", e=a) == membresias
    )
    # Sin nada pagado ni cobrado este mes no hay un período que respetar: Gratis al instante, y no se le cobra.
    assert r.json()["ultimo_dia"] is None
    _encender(cuentas)
    _diario(cuentas)
    assert _cobros(cuentas, a) == []
    acciones = {f[0] for f in cuentas.filas("SELECT accion FROM abasto.auditoria WHERE empresa_id = %(e)s", e=a)}
    assert {"plan.cancelado", "plan_asignado.creado"} <= acciones
    # El aviso llega a los demás Administradores (quien canceló no se avisa a sí mismo; recibe el correo).
    avisos = cuentas.filas(
        "SELECT usuario_id, texto FROM abasto.notificacion WHERE empresa_id = %(e)s AND evento = 'empresa.plan_cambiado'", e=a
    )
    assert [(u, "Gratis" in t) for u, t in avisos] == [(otro_admin.usuario_id, True)]
    assert any(c["tipo"] == "contratacion" and c["destinatario"] == "ana@abasto.test" for c in cuentas.correos())
    # Ya en Gratis no hay nada que cancelar.
    otra = cuentas.cliente.post("/api/v1/plan/cancelar", json={}, headers=cuentas.cabeceras(ana, a))
    assert otra.status_code == 409


def _rev_solicitud(cuentas: Any, solicitud: UUID) -> dict[str, str]:
    return {"If-Match": f'"{cuentas.valor("SELECT revision FROM abasto.solicitud_plan_pago WHERE id = %(i)s", i=solicitud)}"'}


def _contratacion(cuentas: Any, empresa: UUID, activada_hace: str, vence_en: str) -> UUID:
    """Una contratación directa activa con la primera transferencia sin confirmar."""
    solicitud: UUID = cuentas.valor(
        "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, plan_codigo, contacto_nombre, contacto_correo, "
        "activada_en, transferencia_confirmar_antes_de) VALUES (%(e)s, 'activo', 'desde_abasto', 'pago', 'Ana Prueba', "
        "'ana@abasto.test', now() - CAST(%(a)s AS interval), now() + CAST(%(v)s AS interval)) RETURNING id",
        e=empresa,
        a=activada_hace,
        v=vence_en,
    )
    return solicitud


def _cancela_sin_pagar(cuentas: Any) -> tuple[Any, UUID, UUID, Any]:
    """El cliente cancela con la primera transferencia vencida sin confirmar."""
    fundador = cuentas.persona("fundador.cancela@abasto.test", "Fundador", super_admin=True)
    ana, a = _premium(cuentas)
    solicitud = _contratacion(cuentas, a, "10 days", "-1 day")
    assert cuentas.cliente.post("/api/v1/plan/cancelar", json={}, headers=cuentas.cabeceras(ana, a)).status_code == 200
    return fundador, a, solicitud, ana


def _pago_recibido(cuentas: Any, empresa: UUID, solicitud: UUID) -> list[MensajeCorreo]:
    """Ejecuta el evento `pago_recibido` que encola la confirmación, como lo haría el trabajador, y devuelve lo que mandó."""
    opciones = OpcionesCorreo(
        ambiente="ci",
        carpeta_buzon=cuentas.carpeta_buzon,
        web_url_base="http://localhost:3000",
        remitente=REMITENTE,
        clave_proveedor=None,
    )
    argumentos = ArgumentosEvento(
        v=1,
        evento="pago_recibido",
        empresa_id=empresa,
        referencia_id=solicitud,
        ocurrido_en=datetime.now(UTC),
        traza_id="traza",
    )
    adaptador = AdaptadorFalso()

    async def correr() -> None:
        motores = crear_motores(cuentas.config, ClavesPlataforma.por_defecto())
        try:
            await ejecutar_evento(motores.trabajador, adaptador, opciones, argumentos, "t-pago")
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()

    with asyncio.Runner(loop_factory=fabrica_de_bucle) as ejecutor:
        ejecutor.run(correr())
    return [m for m in adaptador.mensajes if m.plantilla == "pago_recibido"]


def _anular(cuentas: Any, fundador: Any, solicitud: UUID, cuerpo: dict[str, Any]) -> Any:
    ruta = f"/api/v1/plataforma/solicitudes_plan_pago/{solicitud}/anular_transferencia"
    return cuentas.cliente.post(ruta, json=cuerpo, headers={**cuentas.cabeceras(fundador), **_rev_solicitud(cuentas, solicitud)})


@pytest.mark.bd
def test_si_cancela_con_la_transferencia_por_confirmar_el_fundador_la_registra(cuentas: Any) -> None:
    fundador, empresa, solicitud, _ = _cancela_sin_pagar(cuentas)
    cab_f = cuentas.cabeceras(fundador)
    lista = cuentas.cliente.get("/api/v1/plataforma/solicitudes_plan_pago", headers=cab_f).json()
    fila = next(s for s in lista if s["id"] == str(solicitud))
    assert (fila["estado"], fila["transferencia_pendiente"], fila["transferencia_atrasada"]) == ("cancelada", True, True)
    assert cuentas.cliente.get("/api/v1/plataforma/avisos_contratacion", headers=cab_f).json()["transferencias_atrasadas"] >= 1
    ruta = f"/api/v1/plataforma/solicitudes_plan_pago/{solicitud}/confirmar_transferencia"
    r = cuentas.cliente.post(ruta, headers={**cab_f, **_rev_solicitud(cuentas, solicitud)})
    assert r.status_code == 204, r.text
    # La ruta encola `pago_recibido` para los Administradores: el correo no promete un plan vigente, la empresa ya está en Gratis.
    mensajes = _pago_recibido(cuentas, empresa, solicitud)
    assert [m.destinatario for m in mensajes] == ["ana@abasto.test"]
    assert "vigente" not in mensajes[0].texto and "plan Gratis" in mensajes[0].texto
    assert cuentas.fila(
        "SELECT estado, transferencia_confirmada_en IS NOT NULL FROM abasto.solicitud_plan_pago WHERE id = %(i)s", i=solicitud
    ) == ("cancelada", True)
    # Ya confirmada, no se anula.
    assert _anular(cuentas, fundador, solicitud, {"motivo": "No pagó"}).status_code == 409


@pytest.mark.bd
def test_pago_recibido_de_la_cancelada_no_dice_gratis_si_volvio_a_contratar(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    # La cancelada no cuenta como abierta: el cliente vuelve a tener «1 sucursal» y después llega la transferencia vieja.
    # Desde la revisión #29 el cliente no puede contratarlo solo; aquí se abre esa puerta para armar el caso que se prueba.
    from abasto_api.planes import PLANES_OFRECIDOS  # noqa: PLC0415
    from abasto_api.plataforma import de_la_empresa  # noqa: PLC0415

    monkeypatch.setattr(de_la_empresa, "PLANES_OFRECIDOS", (*PLANES_OFRECIDOS, "una_sucursal"))
    fundador, empresa, solicitud, ana = _cancela_sin_pagar(cuentas)
    cuerpo = {
        "plan_codigo": "una_sucursal",
        "periodicidad": "mensual",
        "contacto_nombre": "Ana Prueba",
        "contacto_correo": "ana@abasto.test",
    }
    r = cuentas.cliente.post("/api/v1/solicitudes_plan_pago/contratar", json=cuerpo, headers=cuentas.cabeceras(ana, empresa))
    assert r.status_code == 201, r.text
    ruta = f"/api/v1/plataforma/solicitudes_plan_pago/{solicitud}/confirmar_transferencia"
    r = cuentas.cliente.post(ruta, headers={**cuentas.cabeceras(fundador), **_rev_solicitud(cuentas, solicitud)})
    assert r.status_code == 204, r.text
    mensajes = _pago_recibido(cuentas, empresa, solicitud)
    assert [m.destinatario for m in mensajes] == ["ana@abasto.test"]
    texto = mensajes[0].texto
    assert "Gratis" not in texto and "vigente" not in texto
    assert "cancelada" in texto and "plan 1 sucursal" in texto


@pytest.mark.bd
def test_si_cancela_sin_pagar_el_fundador_anula_la_transferencia_auditada(cuentas: Any) -> None:
    fundador, a, solicitud, ana = _cancela_sin_pagar(cuentas)
    ruta = f"/api/v1/plataforma/solicitudes_plan_pago/{solicitud}/anular_transferencia"
    # Solo el fundador, y con motivo.
    assert cuentas.cliente.post(ruta, json={"motivo": "No pagó"}, headers=cuentas.cabeceras(ana, a)).status_code == 403
    assert _anular(cuentas, fundador, solicitud, {}).status_code == 422
    r = _anular(cuentas, fundador, solicitud, {"motivo": "Canceló sin pagar"})
    assert r.status_code == 204, r.text
    lista = cuentas.cliente.get("/api/v1/plataforma/solicitudes_plan_pago", headers=cuentas.cabeceras(fundador)).json()
    fila = next(s for s in lista if s["id"] == str(solicitud))
    assert fila["transferencia_pendiente"] is False and not fila["transferencia_atrasada"]
    assert fila["condiciones"]["transferencia_anulada_motivo"] == "Canceló sin pagar"
    auditada = cuentas.valor(
        "SELECT count(*) FROM abasto.auditoria WHERE entidad_id = %(i)s AND accion = 'empresa.condiciones_cambiadas' "
        "AND detalle ->> 'motivo' = 'Canceló sin pagar'",
        i=solicitud,
    )
    assert auditada == 1


@pytest.mark.bd
def test_con_la_contratacion_activa_no_se_anula_la_transferencia(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.activa@abasto.test", "Fundador", super_admin=True)
    _, a = _premium(cuentas)
    solicitud = _contratacion(cuentas, a, "0 days", "5 days")
    assert _anular(cuentas, fundador, solicitud, {"motivo": "Error"}).status_code == 409


@pytest.mark.bd
def test_solo_el_administrador_cancela_y_solo_lo_de_su_empresa(cuentas: Any) -> None:
    ana, a = _premium(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto")
    b = cuentas.empresa(beto, "Ferretería Dos")
    cuentas.cambiar_plan(b, "pago")
    comprador = cuentas.persona("compra@abasto.test", "Compra")
    cuentas.miembro(a, comprador, "comprador")
    assert cuentas.cliente.post("/api/v1/plan/cancelar", json={}, headers=cuentas.cabeceras(comprador, a)).status_code == 403
    assert cuentas.cliente.post("/api/v1/plan/cancelar", json={}, headers=cuentas.cabeceras(ana, a)).status_code == 200
    plan_b = cuentas.valor(
        "SELECT p.codigo FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
        "WHERE pa.empresa_id = %(e)s AND pa.hasta IS NULL",
        e=b,
    )
    assert plan_b == "pago"


# ---------------------------------------------------------------- carreras


def _en_hilo(funcion: Any) -> tuple[threading.Thread, list[Any]]:
    resultado: list[Any] = []
    hilo = threading.Thread(target=lambda: resultado.append(funcion()), daemon=True)
    hilo.start()
    return hilo, resultado


@pytest.mark.bd
def test_dos_cambios_simultaneos_del_cobro_el_segundo_recibe_412(cuentas: Any) -> None:
    """Guardar el cobro toma un candado: el segundo PUT con la misma revisión espera al primero y recibe 412."""
    fundador = cuentas.persona("fundador.carrera@abasto.test", "Fundador", super_admin=True)
    cab_f = cuentas.cabeceras(fundador)
    cuerpo = {
        "montos_clp": {"una_sucursal": None, "pago": 45000, "corporativo": None},
        "descuento_pct": 0,
        "dias_para_pagar": 10,
        "dias_mora": 15,
        "dias_aviso_suspension": None,
        "motivo": "Carrera",
    }
    revision = _rev_config(cuentas)
    cuentas.ejecutar("SELECT pg_advisory_lock(hashtext('abasto.cobro_mensual'))")  # el primer PUT, en curso
    try:
        hilo, resultado = _en_hilo(
            lambda: cuentas.cliente.put("/api/v1/plataforma/cobro", json=cuerpo, headers={**cab_f, **revision})
        )
        hilo.join(1.5)
        assert hilo.is_alive(), "el segundo PUT no esperó al primero"
        _encender(cuentas)  # lo que guardó el primero
    finally:
        cuentas.ejecutar("SELECT pg_advisory_unlock(hashtext('abasto.cobro_mensual'))")
    hilo.join(30)
    assert resultado and resultado[0].status_code == 412, resultado


@pytest.mark.bd
def test_el_cobro_del_mes_espera_a_la_cancelacion_en_curso(cuentas: Any) -> None:
    """Emitir el cobro y cancelar el plan toman el mismo candado: si la cancelación gana, no se emite."""
    _, a = _premium(cuentas)
    _encender(cuentas)
    candado = f"hashtext('abasto.plan_asignado:' || '{a}')"
    cuentas.ejecutar(f"SELECT pg_advisory_lock({candado})")  # noqa: S608 -- la cancelación, en curso
    try:
        hilo, _ = _en_hilo(lambda: _diario(cuentas))
        hilo.join(1.5)
        assert hilo.is_alive(), "la emisión no esperó a la cancelación"
        cuentas.cambiar_plan(a, "gratis")  # lo que dejó la cancelación
    finally:
        cuentas.ejecutar(f"SELECT pg_advisory_unlock({candado})")  # noqa: S608
    hilo.join(60)
    assert not hilo.is_alive()
    assert _cobros(cuentas, a) == []


@pytest.mark.bd
def test_cambiar_las_condiciones_el_dia_1_antes_del_trabajo_no_salta_el_cobro_del_mes(cuentas: Any) -> None:
    """Revisión 12-12-2026 #33: el fundador cambia el precio el día 1 temprano y el trabajo diario corre después. El plan
    vigente nace ese día, pero la empresa ya tenía un plan de pago al empezar el mes: el mes se cobra igual, una vez."""
    _ana, a = _premium(cuentas)
    cambio = datetime.combine(MES, datetime.min.time(), ZONA_SANTIAGO) + timedelta(hours=1)
    cuentas.ejecutar("UPDATE abasto.plan_asignado SET hasta = %(t)s WHERE empresa_id = %(e)s AND hasta IS NULL", t=cambio, e=a)
    cuentas.ejecutar(
        "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde, precio_acordado_clp, forma_cobro, motivo) "
        "SELECT empresa_id, plan_id, %(t)s, NULL, forma_cobro, 'Nuevas condiciones' FROM abasto.plan_asignado "
        "WHERE empresa_id = %(e)s AND hasta = %(t)s",
        t=cambio,
        e=a,
    )
    _encender(cuentas)
    _diario(cuentas)
    _diario(cuentas)
    assert [(periodo, estado) for periodo, *_resto, estado in _cobros(cuentas, a)] == [(MES, "pendiente")]


@pytest.mark.bd
def test_cancelar_con_un_correo_en_el_motivo_no_da_500(cuentas: Any) -> None:
    """Revisión 12-12-2026 #31: la auditoría no guarda correos; el motivo completo queda en la contratación cancelada."""
    ana, a = _premium(cuentas)
    solicitud = cuentas.valor(
        "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, plan_codigo, contacto_nombre, contacto_correo, "
        "activada_en) VALUES (%(e)s, 'activo', 'desde_abasto', 'pago', 'Ana Prueba', 'ana@abasto.test', now()) RETURNING id",
        e=a,
    )
    motivo = "Cualquier duda escriban a contabilidad@ferreteria.test"
    r = cuentas.cliente.post("/api/v1/plan/cancelar", json={"motivo": motivo}, headers=cuentas.cabeceras(ana, a))
    assert r.status_code == 200, r.text
    assert r.json()["plan_codigo"] == "gratis"
    assert cuentas.valor("SELECT motivo_cancelacion FROM abasto.solicitud_plan_pago WHERE id = %(s)s", s=solicitud) == motivo
    detalle = cuentas.valor(
        "SELECT detalle FROM abasto.auditoria WHERE empresa_id = %(e)s AND accion = 'plan.cancelado' "
        "ORDER BY instante DESC LIMIT 1",
        e=a,
    )
    assert "@" not in json.dumps(detalle) and "motivo" in detalle
