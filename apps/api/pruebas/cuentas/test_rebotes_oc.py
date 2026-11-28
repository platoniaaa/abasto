"""El correo de la OC que rebota y la pausa del correo de OC de la empresa (04 RF-COM-011.CA6, RF-COM-024.CA4 a CA6; spec
2026-11-27-rebotes, §1 a §3).

El trabajador se corre aquí mismo (como en `test_comprador_digital`) y el webhook firmado se llama por HTTP. Una empresa no
frena ni pausa a otra. Datos sintéticos (`@abasto.test`).
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from cuentas.test_ciclo_orden import _orden
from cuentas.test_comprador_digital import (
    CORREO_PV1,
    DALE,
    _bandeja,
    _por_proveedor,
    _premium,
    _revisar,
    _Trabajador,
    encolador,  # noqa: F401 -- fixture
    trabajador,  # noqa: F401 -- fixture
)
from cuentas.test_correos_rebotados import RUTA, SECRETO, _cabeceras, _enviado, _evento
from cuentas.test_flujo_compra import _subir, _xlsx
from utiles_correo import EncoladorFalso

from abasto_api.compras import rebotes_oc
from abasto_api.trabajos.correo import ResultadoTrabajoCorreo

TEXTO_PAUSA = (
    "El envío de OC por correo está pausado para tu empresa. Descarga el PDF o el Excel, envíalo tú y márcala como enviada."
)


def _con_correo(cuentas: Any, nombre: str, correo: str) -> tuple[UUID, dict[str, str], dict[str, Any]]:
    """Una empresa Premium con la OC propuesta para el Proveedor Uno, que tiene correo de pedidos."""
    empresa, cab = _premium(cuentas, nombre, correo)
    proveedores = [["PV1", "Proveedor Uno", 9, 24, 12, CORREO_PV1], ["PV2", "Proveedor Dos", 5, 0, 1, None]]
    encabezados = ["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo", "Email"]
    assert _subir(cuentas, cab, "proveedores", _xlsx(encabezados, proveedores))["aceptada"]
    _revisar(cuentas, cab)
    return empresa, cab, _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]


def _aprobar(cuentas: Any, cab: dict[str, str], orden_id: str) -> Any:
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{orden_id}/aprobar", json=DALE, headers=cab)
    assert r.status_code == 200, r.text
    return r.json()


def _correo_de_oc(cola: EncoladorFalso, orden_id: str) -> dict[str, Any]:
    [llamada] = [x for x in cola.llamadas if x["tipo"] == "oc_proveedor" and str(x["referencia_id"]) == orden_id]
    return llamada


def _rebotar(cuentas: Any, mensaje_id: str, tipo: str = "email.bounced") -> int:
    cuerpo = _evento(mensaje_id, tipo)
    r = cuentas.cliente.post(RUTA, content=cuerpo, headers=_cabeceras(cuerpo))
    assert r.status_code == 200, r.text
    marcados: int = r.json()["marcados"]
    return marcados


def _avisos(cuentas: Any, empresa: UUID, evento: str) -> list[tuple[Any, ...]]:
    avisos: list[tuple[Any, ...]] = cuentas.filas(
        "SELECT u.correo, n.entidad_id FROM abasto.notificacion n JOIN abasto.usuario u ON u.id = n.usuario_id "
        "WHERE n.empresa_id = %(e)s AND n.evento = %(v)s ORDER BY u.correo",
        e=empresa,
        v=evento,
    )
    return avisos


def _auditadas(cuentas: Any, empresa: UUID, accion: str) -> int:
    total: int = cuentas.valor(
        "SELECT count(*) FROM abasto.auditoria WHERE empresa_id = %(e)s AND accion = %(a)s", e=empresa, a=accion
    )
    return total


def _envios_de_oc(cuentas: Any, empresa: UUID, cantidad: int) -> list[str]:
    """`cantidad` correos de OC que ya salieron en la ventana, con su id del proveedor."""
    ids = [f"re_oc_{uuid4().hex}" for _ in range(cantidad)]
    for mensaje in ids:
        envio = _enviado(cuentas, empresa, "otro.pv@abasto.test", mensaje)
        cuentas.ejecutar(
            "UPDATE abasto.envio_correo SET plantilla = 'oc_proveedor', entidad = 'orden_compra', entidad_id = %(o)s "
            "WHERE id = %(i)s",
            o=uuid4(),
            i=envio,
        )
    return ids


@pytest.mark.bd
def test_la_oc_enviada_que_rebota_queda_marcada_y_avisa_a_quien_la_aprobo(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ABASTO_CORREO_WEBHOOK_SECRETO", SECRETO)
    empresa, cab, uno = _con_correo(cuentas, "Rebote Uno", "rebote1@abasto.test")
    _, cab_otra, _ = _con_correo(cuentas, "Rebote Otra", "rebote.otra@abasto.test")
    _aprobar(cuentas, cab, uno["id"])
    assert trabajador.correo(_correo_de_oc(encolador, uno["id"])) is ResultadoTrabajoCorreo.ENVIADO
    mensaje = cuentas.valor(
        "SELECT proveedor_mensaje_id FROM abasto.envio_correo WHERE entidad_id = %(o)s AND estado = 'enviado'", o=uno["id"]
    )
    assert _rebotar(cuentas, mensaje) == 1
    assert _rebotar(cuentas, mensaje) == 0  # el mismo evento otra vez no cambia nada
    orden = _orden(cuentas, cab, uno["id"])["orden"]
    assert (orden["estado"], orden["correo_estado"]) == ("enviada", "rebotado")
    assert _auditadas(cuentas, empresa, "orden_compra.correo_rebotado") == 1
    assert _avisos(cuentas, empresa, "oc.envio_fallido") == [("rebote1@abasto.test", UUID(uno["id"]))]
    [texto] = [
        f[0]
        for f in cuentas.filas(
            "SELECT texto FROM abasto.notificacion WHERE evento = 'oc.envio_fallido' AND empresa_id = %(e)s", e=empresa
        )
    ]
    assert f"N° {uno['numero']}" in texto and "rebotó" in texto and CORREO_PV1 not in texto
    # Un rebote no pausa por sí solo (1 de 1 envío, bajo el mínimo de 3) ni toca a otra empresa.
    assert cuentas.valor("SELECT correo_oc_pausado_en FROM abasto.empresa WHERE id = %(e)s", e=empresa) is None
    assert _bandeja(cuentas, cab_otra)["propuestas"][0]["correo_estado"] in (None, "pendiente")


@pytest.mark.bd
def test_la_cola_no_reenvia_la_oc_a_un_correo_que_reboto(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ABASTO_CORREO_WEBHOOK_SECRETO", SECRETO)
    empresa, cab, uno = _con_correo(cuentas, "Rebote Dos", "rebote2@abasto.test")
    envio = _enviado(cuentas, empresa, CORREO_PV1, "re_de_antes")  # una OC anterior a este proveedor rebotó
    cuentas.ejecutar(
        "UPDATE abasto.envio_correo SET estado = 'rebotado', rebote_tipo = 'rebote', rebotado_en = now() WHERE id = %(i)s",
        i=envio,
    )
    _aprobar(cuentas, cab, uno["id"])
    llamada = _correo_de_oc(encolador, uno["id"])
    assert trabajador.correo(llamada) is ResultadoTrabajoCorreo.OMITIDO_DESTINO_REBOTADO
    assert trabajador.mensajes() == []
    orden = _orden(cuentas, cab, uno["id"])["orden"]
    assert (orden["estado"], orden["correo_estado"]) == ("aprobada", "rebotado")
    assert cuentas.filas("SELECT estado, ultimo_error FROM abasto.envio_correo WHERE entidad_id = %(o)s", o=uno["id"]) == [
        ("fallido", "DESTINO_REBOTADO")
    ]
    assert _avisos(cuentas, empresa, "oc.envio_fallido") == [("rebote2@abasto.test", UUID(uno["id"]))]
    # Correr el trabajo otra vez (un reintento viejo de la cola) no manda nada ni repite el aviso.
    assert trabajador.correo(llamada) is ResultadoTrabajoCorreo.OMITIDO_YA_NO_VIGENTE
    assert trabajador.mensajes() == [] and len(_avisos(cuentas, empresa, "oc.envio_fallido")) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-COM-024.CA4", "RF-COM-024.CA5", "RF-COM-024.CA6")
def test_el_tercer_rebote_de_40_pausa_el_correo_de_oc_y_el_super_admin_lo_reanuda(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ABASTO_CORREO_WEBHOOK_SECRETO", SECRETO)
    empresa, cab, uno = _con_correo(cuentas, "Rebote Tres", "rebote3@abasto.test")
    otra, _, _ = _con_correo(cuentas, "Rebote Vecina", "rebote.vecina@abasto.test")
    fundador = cuentas.persona("fundador.rebotes@abasto.test", "Fundador", super_admin=True)
    mensajes = _envios_de_oc(cuentas, empresa, 40)
    vecina = _envios_de_oc(cuentas, otra, 40)
    pausada = "SELECT correo_oc_pausado_en IS NOT NULL FROM abasto.empresa WHERE id = %(e)s"
    # 2 / 40 = 0,05: no supera la fracción. Una queja cuenta como un rebote.
    assert _rebotar(cuentas, mensajes[0]) == 1 and _rebotar(cuentas, mensajes[1], "email.complained") == 1
    assert cuentas.valor(pausada, e=empresa) is False
    # La vecina llega a 3 / 40 y queda pausada ella sola: sus rebotes no se suman a esta empresa.
    for m in vecina[:3]:
        _rebotar(cuentas, m)
    assert cuentas.valor(pausada, e=otra) is True and cuentas.valor(pausada, e=empresa) is False
    assert _rebotar(cuentas, mensajes[2]) == 1  # 3 / 40 = 0,075 > 0,05
    assert cuentas.valor(pausada, e=empresa) is True
    assert _auditadas(cuentas, empresa, "empresa.correo_oc_pausado") == 1
    assert [f[0] for f in _avisos(cuentas, empresa, "oc.correo_pausado")] == [
        "fundador.rebotes@abasto.test",
        "rebote3@abasto.test",
    ]
    alerta = "SELECT estado FROM abasto.alerta_plataforma WHERE empresa_id = %(e)s AND tipo = 'correo_oc_pausado'"
    assert cuentas.filas(alerta, e=empresa) == [("abierta",)]
    _rebotar(cuentas, mensajes[3])  # ya pausada: no se repite nada
    assert _auditadas(cuentas, empresa, "empresa.correo_oc_pausado") == 1 and len(cuentas.filas(alerta, e=empresa)) == 1

    # Pausada: aprobar se mantiene, pero no se encola ningún correo y la respuesta lo explica.
    aprobada = _aprobar(cuentas, cab, uno["id"])
    assert (aprobada["estado"], aprobada["mensaje"]) == ("correo_pausado", TEXTO_PAUSA)
    assert [x for x in encolador.llamadas if x["tipo"] == "oc_proveedor"] == []
    r = cuentas.cliente.post(f"/api/v1/ordenes/{uno['id']}/enviar_correo", headers=cab)
    assert r.status_code == 200 and r.json()["estado"] == "correo_pausado"
    assert _orden(cuentas, cab, uno["id"])["orden"]["estado"] == "aprobada"
    # Un trabajo que ya estaba en la cola tampoco sale.
    llamada = {"tipo": "oc_proveedor", "referencia_id": UUID(uno["id"]), "empresa_id": empresa, "disparado_por": None}
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET correo_estado = 'pendiente', correo_para = %(c)s WHERE id = %(o)s",
        o=uno["id"],
        c=CORREO_PV1,
    )
    assert trabajador.correo(llamada) is ResultadoTrabajoCorreo.OMITIDO_CORREO_OC_PAUSADO
    assert trabajador.mensajes() == []
    assert _orden(cuentas, cab, uno["id"])["orden"]["correo_estado"] == "fallido"
    # Quien la aprobó se entera en la app de que no salió y qué hacer (spec 2026-11-27-rebotes, §5).
    assert _avisos(cuentas, empresa, "oc.envio_fallido") == [("rebote3@abasto.test", UUID(uno["id"]))]
    assert _auditadas(cuentas, empresa, "orden_compra.correo_frenado") == 1

    ficha = cuentas.cliente.get(f"/api/v1/plataforma/empresas/{empresa}", headers=cuentas.cabeceras(fundador, con_clave=False))
    assert ficha.status_code == 200 and ficha.json()["empresa"]["correo_oc_pausado_en"] is not None

    # Solo el super-admin reanuda; queda auditado y la alerta, atendida.
    reanudar = f"/api/v1/plataforma/empresas/{empresa}/reanudar_correo_oc"
    assert cuentas.cliente.post(reanudar, json={}, headers=cab).status_code == 403
    r = cuentas.cliente.post(reanudar, json={"nota": "Corrigieron los correos"}, headers=cuentas.cabeceras(fundador))
    assert r.status_code == 204, r.text
    assert cuentas.valor(pausada, e=empresa) is False
    assert cuentas.filas(alerta, e=empresa) == [("atendida",)]
    assert (
        cuentas.valor(
            "SELECT count(*) FROM abasto.auditoria WHERE accion = 'empresa.correo_oc_reanudado' AND entidad_id = %(e)s", e=empresa
        )
        == 1
    )
    assert cuentas.cliente.post(reanudar, json={}, headers=cuentas.cabeceras(fundador)).status_code == 409
    r = cuentas.cliente.post(f"/api/v1/ordenes/{uno['id']}/enviar_correo", headers=cab)
    assert r.status_code == 200 and r.json()["estado"] == "en_cola"
    # Tras reanudar se cuenta desde cero: los rebotes viejos de la ventana no vuelven a pausar con un rebote nuevo.
    _rebotar(cuentas, mensajes[4])
    _rebotar(cuentas, mensajes[5])
    [nuevo] = _envios_de_oc(cuentas, empresa, 1)
    assert _rebotar(cuentas, nuevo) == 1
    assert cuentas.valor(pausada, e=empresa) is False
    assert _auditadas(cuentas, empresa, "empresa.correo_oc_pausado") == 1


@pytest.mark.bd
def test_si_falla_lo_de_la_empresa_el_reintento_del_webhook_lo_aplica(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """La marca `enviado → rebotado` se confirma antes que lo de la empresa: si eso falla, el reintento del webhook lo aplica
    (la OC queda rebotada, se avisa y se audita) una sola vez."""
    monkeypatch.setenv("ABASTO_CORREO_WEBHOOK_SECRETO", SECRETO)
    empresa, cab, uno = _con_correo(cuentas, "Rebote Reintento", "rebote.reintento@abasto.test")
    _aprobar(cuentas, cab, uno["id"])
    assert trabajador.correo(_correo_de_oc(encolador, uno["id"])) is ResultadoTrabajoCorreo.ENVIADO
    mensaje = cuentas.valor(
        "SELECT proveedor_mensaje_id FROM abasto.envio_correo WHERE entidad_id = %(o)s AND estado = 'enviado'", o=uno["id"]
    )
    original = rebotes_oc.al_rebotar
    fallas: list[UUID] = []

    async def falla_una_vez(sesion: Any, envio_id: UUID) -> None:
        if not fallas:
            fallas.append(envio_id)
            raise RuntimeError("falla simulada de la segunda parte")
        await original(sesion, envio_id)

    monkeypatch.setattr(rebotes_oc, "al_rebotar", falla_una_vez)
    cuerpo = _evento(mensaje)
    try:
        r = cuentas.cliente.post(RUTA, content=cuerpo, headers=_cabeceras(cuerpo))
        assert r.status_code >= 500
    except RuntimeError:
        pass
    assert fallas
    estado = "SELECT estado FROM abasto.envio_correo WHERE proveedor_mensaje_id = %(m)s"
    assert cuentas.valor(estado, m=mensaje) == "rebotado"  # la primera parte quedó confirmada
    assert _orden(cuentas, cab, uno["id"])["orden"]["correo_estado"] == "enviado"
    # El proveedor reintenta el webhook: lo de la empresa se aplica ahora, una sola vez.
    _rebotar(cuentas, mensaje)
    _rebotar(cuentas, mensaje)
    orden = _orden(cuentas, cab, uno["id"])["orden"]
    assert (orden["estado"], orden["correo_estado"]) == ("enviada", "rebotado")
    assert _auditadas(cuentas, empresa, "orden_compra.correo_rebotado") == 1
    assert _auditadas(cuentas, empresa, "envio_correo.rebotado") == 1
    assert _avisos(cuentas, empresa, "oc.envio_fallido") == [("rebote.reintento@abasto.test", UUID(uno["id"]))]


@pytest.mark.bd
def test_si_falla_el_aviso_del_correo_frenado_el_reintento_lo_da_una_vez(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El aviso de un correo de OC frenado va con la marca: si falla, nada queda marcado y el reintento avisa una vez."""
    empresa, cab, uno = _con_correo(cuentas, "Frenado Reintento", "frenado.reintento@abasto.test")
    envio = _enviado(cuentas, empresa, CORREO_PV1, "re_frenado_antes")
    cuentas.ejecutar(
        "UPDATE abasto.envio_correo SET estado = 'rebotado', rebote_tipo = 'rebote', rebotado_en = now() WHERE id = %(i)s",
        i=envio,
    )
    _aprobar(cuentas, cab, uno["id"])
    llamada = _correo_de_oc(encolador, uno["id"])
    original = rebotes_oc.avisar_envio_fallido
    fallas: list[UUID] = []

    async def falla_una_vez(sesion: Any, orden_id: UUID, *args: Any, **kwargs: Any) -> None:
        if not fallas:
            fallas.append(orden_id)
            raise RuntimeError("falla simulada del aviso")
        await original(sesion, orden_id, *args, **kwargs)

    monkeypatch.setattr(rebotes_oc, "avisar_envio_fallido", falla_una_vez)
    with pytest.raises(RuntimeError):
        trabajador.correo(llamada)
    assert _avisos(cuentas, empresa, "oc.envio_fallido") == []
    assert trabajador.correo(llamada) is ResultadoTrabajoCorreo.OMITIDO_DESTINO_REBOTADO
    assert trabajador.correo(llamada) is ResultadoTrabajoCorreo.OMITIDO_YA_NO_VIGENTE
    assert _avisos(cuentas, empresa, "oc.envio_fallido") == [("frenado.reintento@abasto.test", UUID(uno["id"]))]
    cantidad = "SELECT cantidad_agrupada FROM abasto.notificacion WHERE empresa_id = %(e)s AND evento = 'oc.envio_fallido'"
    assert cuentas.valor(cantidad, e=empresa) == 1
    assert _orden(cuentas, cab, uno["id"])["orden"]["correo_estado"] == "rebotado"
