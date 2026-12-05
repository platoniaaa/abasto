"""La pregunta diaria de recepción por HTTP y su aviso de bandeja (04 RF-COM-035, decisión del fundador del 05-12-2026).

Cuándo aparece, las tres respuestas por el servicio de recepciones, la revisión y la idempotencia, la insistencia del aviso (uno
por OC y día hábil, escalamiento desde el día 3, tope de 5 y alerta fija), sin correo, y el aislamiento entre empresas y entre
sucursales.
"""

import asyncio
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from cuentas.test_ciclo_orden import _empresa, _orden, _post

from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import crear_motores, sesion_de_empresa
from abasto_api.claves import ClavesPlataforma
from abasto_api.compras import recepcion_insistente
from abasto_api.trabajos.contexto import contexto_de_trabajo

HOY = datetime.now(ZoneInfo("America/Santiago")).date()
# Una semana sin feriados en Chile: del lunes 2 al lunes 9 de noviembre de 2026 (el día de la prueba se pasa explícito).
SEMANA = (date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4), date(2026, 11, 5), date(2026, 11, 6), date(2026, 11, 9))
RUTA_PREGUNTAS = "/api/v1/recepciones/preguntas"


def _enviada(cuentas: Any, nombre: str, correo: str) -> tuple[UUID, dict[str, str], str]:
    """La OC de A1, aprobada y enviada; su fecha esperada (la de sus líneas) es ayer: ya toca preguntar."""
    empresa, cab = _empresa(cuentas, nombre, correo)
    ordenes = _post(cuentas, cab, "ordenes").json()["ordenes"]
    orden_id = next(o for o in ordenes if _orden(cuentas, cab, o)["detalle"][0]["codigo"] == "A1")
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    assert _post(cuentas, cab, f"ordenes/{orden_id}/marcar_enviada", {"medio_envio": "pdf"}).status_code == 204
    _fecha_lineas(cuentas, orden_id, HOY - timedelta(days=1))
    return empresa, cab, str(orden_id)


def _fecha_lineas(cuentas: Any, orden_id: str, fecha: date) -> None:
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra_linea SET fecha_esperada = %(f)s WHERE orden_compra_id = %(o)s", f=fecha, o=orden_id
    )


def _revision(cuentas: Any, orden_id: str) -> int:
    return int(cuentas.valor("SELECT revision FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id))


def _preguntas(cuentas: Any, cab: dict[str, str], orden_id: str | None = None) -> list[dict[str, Any]]:
    r = cuentas.cliente.get(RUTA_PREGUNTAS, params={"orden_id": orden_id} if orden_id else None, headers=cab)
    assert r.status_code == 200, r.text
    preguntas: list[dict[str, Any]] = r.json()["preguntas"]
    return preguntas


def _responder(
    cuentas: Any, cab: dict[str, str], orden_id: str, cuerpo: Any, *, revision: int | None = None, clave: str | None = None
) -> Any:
    vista = _revision(cuentas, orden_id) if revision is None else revision
    cabeceras = {**cab, "Idempotency-Key": clave or str(uuid4()), "If-Match": f'"{vista}"'}
    return cuentas.cliente.post(f"/api/v1/ordenes/{orden_id}/pregunta-recepcion", json=cuerpo, headers=cabeceras)


def _pregunta(cuentas: Any, orden_id: str) -> Any:
    return cuentas.fila(
        "SELECT preguntar_desde, ultima_respuesta, avisos_enviados, primera_pregunta_dia, respondida_por "
        "FROM abasto.orden_compra_pregunta_recepcion WHERE orden_compra_id = %(o)s",
        o=orden_id,
    )


def _avisar(cuentas: Any, empresa: UUID, dia: date) -> int:
    """Una pasada del trabajo para una empresa, con `abasto_worker` y el contexto de sistema, el día `dia`."""

    async def correr() -> int:
        motores = crear_motores(cuentas.config, ClavesPlataforma.por_defecto())
        try:
            async with sesion_de_empresa(motores.trabajador, contexto_de_trabajo(empresa, "prueba", None)) as sesion:
                return await recepcion_insistente.avisar(sesion, dia)
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()

    with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
        return ejecutor.run(correr())


def _avisos(cuentas: Any, orden_id: str) -> Any:
    return cuentas.filas(
        "SELECT usuario_id, texto, requiere_correo, cantidad_agrupada, agrupacion_clave FROM abasto.notificacion "
        "WHERE evento = 'oc.recepcion_por_confirmar' AND entidad_id = %(o)s ORDER BY creado_en, usuario_id",
        o=orden_id,
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-COM-035.CA1", "RF-COM-035.CA9")
def test_la_pregunta_aparece_cuando_llega_la_fecha_esperada(cuentas: Any) -> None:
    _empresa_id, cab, orden_id = _enviada(cuentas, "Recepción Uno", "recepcion1@abasto.test")
    (p,) = _preguntas(cuentas, cab, orden_id)
    assert p["texto"] == f"¿Llegó el pedido N.º {p['numero']} de {p['proveedor']} a {p['sucursal']}?"
    assert (p["tipo"], p["alerta_fija"], p["dias_sin_confirmar"]) == ("pregunta", False, 0)
    assert [x["codigo"] for x in p["lineas"]] == ["A1"] and p["lineas"][0]["saldo"] > 0
    assert orden_id in [x["orden_id"] for x in _preguntas(cuentas, cab)]
    # Con fecha futura no se pregunta; la fecha confirmada por el proveedor manda sobre la de las líneas.
    _fecha_lineas(cuentas, orden_id, HOY + timedelta(days=3))
    assert _preguntas(cuentas, cab, orden_id) == []
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET proveedor_fecha_entrega = %(f)s, proveedor_confirmada_en = now() WHERE id = %(o)s",
        f=HOY,
        o=orden_id,
    )
    assert len(_preguntas(cuentas, cab, orden_id)) == 1
    _fecha_lineas(cuentas, orden_id, HOY - timedelta(days=3))
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET proveedor_fecha_entrega = %(f)s, proveedor_confirmada_en = now() WHERE id = %(o)s",
        f=HOY + timedelta(days=4),
        o=orden_id,
    )
    assert _preguntas(cuentas, cab, orden_id) == []
    # Una OC de tu sistema (externa) no se pregunta: se registra allá.
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET proveedor_fecha_entrega = NULL, proveedor_confirmada_en = NULL, origen = 'externa' "
        "WHERE id = %(o)s",
        o=orden_id,
    )
    assert _preguntas(cuentas, cab, orden_id) == []
    r = _responder(cuentas, cab, orden_id, {"respuesta": "no_llego"})
    assert r.status_code == 422 and "viene de tu sistema" in r.text


@pytest.mark.bd
@pytest.mark.criterio("RF-COM-035.CA2", "RF-COM-035.CA8")
def test_las_tres_respuestas_usan_el_servicio_de_recepciones(cuentas: Any) -> None:
    empresa, cab, orden_id = _enviada(cuentas, "Recepción Dos", "recepcion2@abasto.test")
    sin_if_match = {**cab, "Idempotency-Key": str(uuid4())}
    ruta = f"/api/v1/ordenes/{orden_id}/pregunta-recepcion"
    assert cuentas.cliente.post(ruta, json={"respuesta": "no_llego"}, headers=sin_if_match).status_code == 428
    assert _responder(cuentas, cab, orden_id, {"respuesta": "no_llego"}, revision=99).status_code == 412
    # Validación del cuerpo: cantidades solo con parcial; fecha nueva solo con no_llego.
    r = _responder(cuentas, cab, orden_id, {"respuesta": "parcial"})
    assert (
        r.status_code == 422 and r.json()["error"]["mensaje"] == 'Indica al menos una cantidad recibida o elige "No ha llegado".'
    )
    assert _responder(cuentas, cab, orden_id, {"respuesta": "completo", "fecha_nueva": HOY.isoformat()}).status_code == 422

    # «No ha llegado» con fecha nueva: no se vuelve a preguntar hasta esa fecha; el atraso no se mueve.
    r = _responder(cuentas, cab, orden_id, {"respuesta": "no_llego", "fecha_nueva": HOY.isoformat()})
    assert r.status_code == 422 and "posterior a hoy" in r.text
    nueva = HOY + timedelta(days=2)
    r = _responder(cuentas, cab, orden_id, {"respuesta": "no_llego", "fecha_nueva": nueva.isoformat()})
    assert r.status_code == 200, r.text
    assert r.json()["mensaje"].startswith(f"Anotado. No te volveremos a preguntar hasta el {nueva.strftime('%d-%m-%Y')}.")
    assert r.json()["seguimiento_disponible"] is False  # todavía no está atrasada
    assert _preguntas(cuentas, cab, orden_id) == []
    preguntar_desde, respuesta, avisos, primera, quien = _pregunta(cuentas, orden_id)
    assert (preguntar_desde, respuesta, avisos, primera) == (nueva, "no_llego", 0, None) and quien is not None

    # Llega la fecha: vuelve. «Llegó parcial» registra lo que llegó y la pregunta sigue el próximo día hábil por el saldo.
    cuentas.ejecutar("UPDATE abasto.orden_compra_pregunta_recepcion SET preguntar_desde = %(f)s", f=HOY)
    (p,) = _preguntas(cuentas, cab, orden_id)
    linea, saldo = p["lineas"][0]["linea_id"], p["lineas"][0]["saldo"]
    demas = {"respuesta": "parcial", "lineas": [{"linea_id": linea, "cantidad": str(saldo + 1)}]}
    r = _responder(cuentas, cab, orden_id, demas)
    assert r.status_code == 422 and "llegaron más unidades de las que faltaban" in r.text
    r = _responder(cuentas, cab, orden_id, {"respuesta": "parcial", "lineas": [{"linea_id": linea, "cantidad": "0"}]})
    assert r.status_code == 422 and "elige" in r.text
    r = _responder(cuentas, cab, orden_id, {"respuesta": "parcial", "lineas": [{"linea_id": linea, "cantidad": "1"}]})
    assert r.status_code == 200, r.text
    assert r.json()["estado_texto"] == "Recepción parcial"
    assert "Te volveremos a preguntar por el resto el próximo día hábil" in r.json()["mensaje"]
    assert _preguntas(cuentas, cab, orden_id) == []
    assert _pregunta(cuentas, orden_id)[0] > HOY

    # «Llegó completo» recibe el saldo leído en el servidor y cierra la OC; el doble clic no repite la recepción.
    cuentas.ejecutar("UPDATE abasto.orden_compra_pregunta_recepcion SET preguntar_desde = %(f)s", f=HOY)
    clave, vista = str(uuid4()), _revision(cuentas, orden_id)
    r = _responder(cuentas, cab, orden_id, {"respuesta": "completo", "canal": "chat"}, revision=vista, clave=clave)
    assert r.status_code == 200, r.text
    assert r.json()["estado_texto"] == "Cerrada"
    repetida = _responder(cuentas, cab, orden_id, {"respuesta": "completo", "canal": "chat"}, revision=vista, clave=clave)
    assert repetida.status_code == 200 and repetida.headers.get("Idempotency-Replayed") == "true"
    origenes = cuentas.filas("SELECT origen FROM abasto.recepcion WHERE orden_compra_id = %(o)s", o=orden_id)
    assert origenes == [("marcada",), ("marcada",)]
    assert _orden(cuentas, cab, orden_id)["orden"]["estado"] == "cerrada"
    assert _preguntas(cuentas, cab, orden_id) == []
    respondidas = [a for a in cuentas.auditoria(empresa) if a.accion == "orden_compra.recepcion_respondida"]
    assert [(a.detalle["respuesta"], a.detalle["canal"]) for a in respondidas] == [
        ("no_llego", "panel"),
        ("parcial", "panel"),
        ("completo", "chat"),
    ]
    assert all(a.entidad_id == UUID(orden_id) for a in respondidas)
    assert [a.accion for a in cuentas.auditoria(empresa)].count("recepcion.registrada") == 2


@pytest.mark.bd
@pytest.mark.criterio("RF-COM-035.CA2")
def test_no_ha_llegado_ofrece_el_seguimiento_si_esta_atrasada_y_nunca_lo_envia(cuentas: Any) -> None:
    _empresa_id, cab, orden_id = _enviada(cuentas, "Recepción Tres", "recepcion3@abasto.test")
    cuentas.ejecutar("UPDATE abasto.orden_compra SET es_atrasada = true WHERE id = %(o)s", o=orden_id)
    r = _responder(cuentas, cab, orden_id, {"respuesta": "no_llego"})
    assert r.status_code == 200, r.text
    assert r.json() == {
        "estado_texto": "Enviada",
        "mensaje": (
            "Anotado. Te volveremos a preguntar el próximo día hábil. Este pedido ya está atrasado. Te dejamos listo un correo "
            "de seguimiento para el proveedor: revísalo y envíalo tú."
        ),
        "seguimiento_disponible": True,
    }
    assert cuentas.valor("SELECT count(*) FROM abasto.envio_correo") == 0
    assert _pregunta(cuentas, orden_id)[0] > HOY


@pytest.mark.bd
@pytest.mark.criterio("RF-COM-035.CA5", "RF-COM-035.CA6", "RF-COM-035.CA4")
def test_un_aviso_por_dia_habil_escala_desde_el_tercero_y_corta_en_cinco(cuentas: Any) -> None:
    empresa, cab, orden_id = _enviada(cuentas, "Recepción Cuatro", "recepcion4@abasto.test")
    cuentas.cambiar_plan(empresa, "pago")  # aunque el plan mande avisos por correo, este queda en la bandeja
    admin = cuentas.valor("SELECT usuario_id FROM abasto.membresia WHERE empresa_id = %(e)s AND rol = 'administrador'", e=empresa)
    comprador = cuentas.persona("comprador.recepcion4@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    encargado = cuentas.persona("encargado.recepcion4@abasto.test", "Enzo Encargado")
    cuentas.miembro(empresa, encargado, "encargado_sucursal", [cuentas.sucursal_principal(empresa)])
    _fecha_lineas(cuentas, orden_id, SEMANA[0] - timedelta(days=1))

    assert _avisar(cuentas, empresa, SEMANA[0]) == 1
    assert _avisar(cuentas, empresa, SEMANA[0]) == 0  # el trabajo corre varias veces al día
    avisos = _avisos(cuentas, orden_id)
    assert [(a[0], a[3]) for a in avisos] == [(encargado.usuario_id, 1)]
    (p,) = _preguntas(cuentas, cab, orden_id)
    assert avisos[0][1] == p["texto"]
    assert _avisar(cuentas, empresa, SEMANA[1]) == 1
    assert {a[0] for a in _avisos(cuentas, orden_id)} == {encargado.usuario_id}
    # Día hábil 3: también el Comprador y el Administrador, con los días sin respuesta.
    assert _avisar(cuentas, empresa, SEMANA[2]) == 1
    del_dia = [a for a in _avisos(cuentas, orden_id) if a[4].endswith(SEMANA[2].isoformat())]
    assert {a[0] for a in del_dia} == {encargado.usuario_id, comprador.usuario_id, admin}
    assert all(a[1] == f"{p['texto']} Lleva 2 días sin respuesta." for a in del_dia)
    assert _avisar(cuentas, empresa, SEMANA[3]) == 1
    assert _avisar(cuentas, empresa, SEMANA[4]) == 1
    # El sábado no avisa; el sexto día hábil tampoco: queda la alerta fija.
    assert _avisar(cuentas, empresa, date(2026, 11, 7)) == 0
    assert _avisar(cuentas, empresa, SEMANA[5]) == 0
    _desde, _respuesta, enviados, primera, _quien = _pregunta(cuentas, orden_id)
    assert (enviados, primera) == (5, SEMANA[0])
    (p,) = _preguntas(cuentas, cab, orden_id)
    assert p["alerta_fija"] is True and p["dias_sin_confirmar"] == (HOY - SEMANA[0]).days
    assert not any(a[2] for a in _avisos(cuentas, orden_id))  # nunca pide correo
    # Al responder, la serie parte de nuevo.
    assert _responder(cuentas, cab, orden_id, {"respuesta": "no_llego"}).status_code == 200
    assert _pregunta(cuentas, orden_id)[2:4] == (0, None)


@pytest.mark.bd
@pytest.mark.criterio("RF-COM-035.CA5")
def test_sin_encargado_avisa_a_compradores_y_administradores_desde_el_primer_dia(cuentas: Any) -> None:
    empresa, _cab, orden_id = _enviada(cuentas, "Recepción Cinco", "recepcion5@abasto.test")
    admin = cuentas.valor("SELECT usuario_id FROM abasto.membresia WHERE empresa_id = %(e)s AND rol = 'administrador'", e=empresa)
    _fecha_lineas(cuentas, orden_id, SEMANA[0] - timedelta(days=1))
    assert _avisar(cuentas, empresa, SEMANA[0]) == 1
    assert [a[0] for a in _avisos(cuentas, orden_id)] == [admin]


@pytest.mark.bd
@pytest.mark.criterio("RF-COM-035.CA7")
def test_aislamiento_entre_empresas_y_entre_sucursales(cuentas: Any) -> None:
    empresa, cab, orden_id = _enviada(cuentas, "Recepción Seis", "recepcion6@abasto.test")
    assert _responder(cuentas, cab, orden_id, {"respuesta": "no_llego"}).status_code == 200
    cuentas.ejecutar("UPDATE abasto.orden_compra_pregunta_recepcion SET preguntar_desde = %(f)s", f=HOY)
    # Otra empresa no ve la pregunta ni puede responderla.
    _otra, cab_otra = _empresa(cuentas, "Recepción Ajena", "recepcion.ajena@abasto.test")
    assert _preguntas(cuentas, cab_otra) == []
    assert _responder(cuentas, cab_otra, orden_id, {"respuesta": "no_llego"}).status_code == 404
    # El Encargado de otra sucursal tampoco; el de la sucursal de destino sí responde.
    ajeno = cuentas.persona("encargado.otra.recepcion@abasto.test")
    cuentas.miembro(empresa, ajeno, "encargado_sucursal", [cuentas.sucursal(empresa, "otra", "Otra")])
    cab_ajeno = cuentas.cabeceras(ajeno, empresa)
    assert _preguntas(cuentas, cab_ajeno) == []
    assert _responder(cuentas, cab_ajeno, orden_id, {"respuesta": "no_llego"}).status_code == 404
    propio = cuentas.persona("encargado.principal.recepcion@abasto.test")
    cuentas.miembro(empresa, propio, "encargado_sucursal", [cuentas.sucursal_principal(empresa)])
    cab_propio = cuentas.cabeceras(propio, empresa)
    assert [p["orden_id"] for p in _preguntas(cuentas, cab_propio)] == [orden_id]
    r = _responder(cuentas, cab_propio, orden_id, {"respuesta": "no_llego"})
    assert r.status_code == 200, r.text
    assert r.json()["mensaje"].endswith("Si necesitas reclamar al proveedor, avísale al Comprador o al Administrador.")
    filas = cuentas.filas(
        "SELECT empresa_id, sucursal_id FROM abasto.orden_compra_pregunta_recepcion WHERE orden_compra_id = %(o)s", o=orden_id
    )
    assert filas == [(empresa, cuentas.sucursal_principal(empresa))]


@pytest.mark.bd
@pytest.mark.criterio("RF-COM-035.CA4")
def test_el_chat_muestra_la_tarjeta_y_no_registra_nada(cuentas: Any) -> None:
    from abasto_api.adaptadores.claude.simulado import ClienteSimulado  # noqa: PLC0415

    _empresa_id, cab, orden_id = _enviada(cuentas, "Recepción Siete", "recepcion7@abasto.test")
    (p,) = _preguntas(cuentas, cab, orden_id)
    cuentas.cliente.app.state.cliente_claude = SimpleNamespace(messages=ClienteSimulado().messages)
    try:
        cuerpo = {"texto": "¿Llegaron mis pedidos?", "mensaje_cliente_id": str(uuid4())}
        r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=cuerpo, headers=cab).json()
        assert r["herramientas"] == ["ver_preguntas_recepcion"] and p["texto"] in r["texto"]
        (tarjeta,) = r["preguntas_recepcion"]
        assert (tarjeta["orden_id"], tarjeta["texto"], tarjeta["revision"]) == (orden_id, p["texto"], p["revision"])
        assert tarjeta["lineas"][0]["saldo_por_llegar"] == p["lineas"][0]["saldo"]
        # El mismo envío otra vez devuelve la tarjeta guardada sin llamar de nuevo.
        repetida = cuentas.cliente.post("/api/v1/abastin/mensajes", json=cuerpo, headers=cab).json()
        assert repetida["preguntas_recepcion"] == r["preguntas_recepcion"]
    finally:
        cuentas.cliente.app.state.cliente_claude = None
    assert cuentas.valor("SELECT count(*) FROM abasto.recepcion WHERE orden_compra_id = %(o)s", o=orden_id) == 0
    assert len(_preguntas(cuentas, cab, orden_id)) == 1
