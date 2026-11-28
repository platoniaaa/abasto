"""El aviso de anulación y el seguimiento al proveedor no se pierden en silencio (04 RF-COM-024.CA5, RF-COM-011.CA6; spec
2026-11-27-rebotes, §5).

- Con el correo de OC pausado o la dirección rebotada, la API rechaza el aviso de anulación y el seguimiento con qué hacer, y
  la OC no cambia.
- Si la pausa o el rebote llegan después de aceptar el pedido, el trabajador no manda nada, la OC queda marcada y quien lo pidió
  recibe `oc.envio_fallido` en la app. Un rebote del aviso ya enviado también avisa.

Datos sintéticos (`@abasto.test`).
"""

from typing import Any
from uuid import UUID

import pytest
from cuentas.test_anular_orden import CORREO_PEDIDOS, YA_NO, _anular, _con_correo, _enviada, _estado
from cuentas.test_ciclo_orden import _empresa, _orden
from cuentas.test_comprador_digital import (
    CORREO_PV1,
    _revisar,
    _Trabajador,
    encolador,  # noqa: F401 -- fixture
    trabajador,  # noqa: F401 -- fixture
)
from cuentas.test_correos_rebotados import SECRETO, _enviado
from cuentas.test_rebotes_oc import _aprobar, _auditadas, _avisos, _correo_de_oc, _rebotar
from cuentas.test_rebotes_oc import _con_correo as _premium_con_correo
from utiles_correo import EncoladorFalso

from abasto_api.compras.rebotes_oc import (
    TEXTO_PAUSA_ANULAR,
    TEXTO_PAUSA_SEGUIMIENTO,
    TEXTO_REBOTADO_ANULAR,
    TEXTO_REBOTADO_SEGUIMIENTO,
)
from abasto_api.trabajos.correo import ResultadoTrabajoCorreo

CON_AVISO = {**YA_NO, "avisar_proveedor": True}


def _pausar(cuentas: Any, empresa: UUID, pausada: bool = True) -> None:
    cuentas.ejecutar(
        "UPDATE abasto.empresa SET correo_oc_pausado_en = CASE WHEN %(p)s THEN now() END WHERE id = %(e)s", p=pausada, e=empresa
    )


def _rebotada(cuentas: Any, empresa: UUID, correo: str) -> None:
    """Un correo anterior a esta dirección rebotó hace poco en la empresa."""
    envio = _enviado(cuentas, empresa, correo, f"re_antes_{correo}")
    cuentas.ejecutar(
        "UPDATE abasto.envio_correo SET estado = 'rebotado', rebote_tipo = 'rebote', rebotado_en = now() WHERE id = %(i)s",
        i=envio,
    )


def _texto_aviso(cuentas: Any, empresa: UUID) -> str:
    [texto] = [
        f[0]
        for f in cuentas.filas(
            "SELECT texto FROM abasto.notificacion WHERE evento = 'oc.envio_fallido' AND empresa_id = %(e)s", e=empresa
        )
    ]
    return str(texto)


def _correo_estado(cuentas: Any, orden_id: str) -> Any:
    return cuentas.valor("SELECT correo_estado FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id)


@pytest.mark.bd
@pytest.mark.criterio("RF-COM-024.CA5")
def test_la_api_no_acepta_el_aviso_de_anulacion_que_no_va_a_salir(cuentas: Any, encolador: EncoladorFalso) -> None:  # noqa: F811
    empresa, cab = _empresa(cuentas, "Aviso Uno", "aviso1@abasto.test")
    orden_id = _enviada(cuentas, cab)
    _con_correo(cuentas, cab, orden_id)

    _pausar(cuentas, empresa)
    r = _anular(cuentas, cab, orden_id, CON_AVISO)
    assert r.status_code == 422 and r.json()["error"]["mensaje"] == TEXTO_PAUSA_ANULAR, r.text
    assert _estado(cuentas, orden_id) == "enviada" and encolador.llamadas == []

    _pausar(cuentas, empresa, pausada=False)
    _rebotada(cuentas, empresa, CORREO_PEDIDOS)
    r = _anular(cuentas, cab, orden_id, CON_AVISO)
    assert r.status_code == 422 and r.json()["error"]["mensaje"] == TEXTO_REBOTADO_ANULAR, r.text
    assert _estado(cuentas, orden_id) == "enviada" and encolador.llamadas == []
    assert _auditadas(cuentas, empresa, "orden_compra.anulada") == 0

    # Sin el aviso se anula igual: la persona le avisa por otro medio.
    assert _anular(cuentas, cab, orden_id, YA_NO).status_code == 204
    assert _estado(cuentas, orden_id) == "anulada" and encolador.llamadas == []


@pytest.mark.bd
@pytest.mark.parametrize("causa", ["pausa", "destino_rebotado"])
def test_el_aviso_de_anulacion_frenado_en_la_cola_avisa_a_quien_anulo(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
    causa: str,
) -> None:
    empresa, cab = _empresa(cuentas, f"Aviso Dos {causa}", f"aviso2.{causa}@abasto.test")
    vecina, cab_vecina = _empresa(cuentas, f"Aviso Vecina {causa}", f"aviso.vecina.{causa}@abasto.test")
    orden_id = _enviada(cuentas, cab)
    _con_correo(cuentas, cab, orden_id)
    assert _anular(cuentas, cab, orden_id, CON_AVISO).status_code == 204
    [llamada] = encolador.llamadas
    # Entre la anulación y el trabajo, la empresa queda pausada o la dirección rebota.
    if causa == "pausa":
        _pausar(cuentas, empresa)
        esperado = ResultadoTrabajoCorreo.OMITIDO_CORREO_OC_PAUSADO
    else:
        _rebotada(cuentas, empresa, CORREO_PEDIDOS)
        esperado = ResultadoTrabajoCorreo.OMITIDO_DESTINO_REBOTADO
    assert trabajador.correo(llamada) is esperado
    assert trabajador.mensajes() == []
    assert _orden(cuentas, cab, orden_id)["orden"]["correo_estado"] == "fallido"
    assert _avisos(cuentas, empresa, "oc.envio_fallido") == [(f"aviso2.{causa}@abasto.test", UUID(orden_id))]
    texto = _texto_aviso(cuentas, empresa)
    numero = _orden(cuentas, cab, orden_id)["orden"]["numero"]
    assert f"anulaste la OC N° {numero}" in texto and "no la despache" in texto and CORREO_PEDIDOS not in texto
    assert ("pausado" in texto) is (causa == "pausa")
    (registro,) = [a for a in cuentas.auditoria(empresa) if a.accion == "orden_compra.correo_frenado"]
    assert registro.despues["correo_estado"] == "fallido" and registro.detalle["causa"] == causa
    # Un reintento viejo de la cola no manda nada ni repite el aviso; la vecina no ve nada.
    assert trabajador.correo(llamada) is ResultadoTrabajoCorreo.OMITIDO_YA_NO_VIGENTE
    assert trabajador.mensajes() == [] and len(_avisos(cuentas, empresa, "oc.envio_fallido")) == 1
    assert _avisos(cuentas, vecina, "oc.envio_fallido") == []
    assert cuentas.cliente.get(f"/api/v1/ordenes/{orden_id}", headers=cab_vecina).status_code == 404


@pytest.mark.bd
def test_el_aviso_de_anulacion_que_rebota_despues_marca_la_oc_y_avisa(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ABASTO_CORREO_WEBHOOK_SECRETO", SECRETO)
    empresa, cab = _empresa(cuentas, "Aviso Tres", "aviso3@abasto.test")
    orden_id = _enviada(cuentas, cab)
    _con_correo(cuentas, cab, orden_id)
    assert _anular(cuentas, cab, orden_id, CON_AVISO).status_code == 204
    assert trabajador.correo(encolador.llamadas[0]) is ResultadoTrabajoCorreo.ENVIADO
    mensaje = cuentas.valor(
        "SELECT proveedor_mensaje_id FROM abasto.envio_correo WHERE entidad_id = %(o)s AND plantilla = 'oc_anulada'", o=orden_id
    )
    assert _rebotar(cuentas, mensaje) == 1
    orden = _orden(cuentas, cab, orden_id)["orden"]
    assert (orden["estado"], orden["correo_estado"]) == ("anulada", "rebotado")
    assert _auditadas(cuentas, empresa, "orden_compra.correo_rebotado") == 1
    assert _avisos(cuentas, empresa, "oc.envio_fallido") == [("aviso3@abasto.test", UUID(orden_id))]
    assert "anulaste" in _texto_aviso(cuentas, empresa) and "rebotó" in _texto_aviso(cuentas, empresa)


def _atrasada(cuentas: Any, encolador: EncoladorFalso, trabajador: _Trabajador, nombre: str, correo: str) -> Any:  # noqa: F811
    """Una OC enviada por correo al Proveedor Uno que ya está atrasada."""
    empresa, cab, uno = _premium_con_correo(cuentas, nombre, correo)
    _aprobar(cuentas, cab, uno["id"])
    assert trabajador.correo(_correo_de_oc(encolador, uno["id"])) is ResultadoTrabajoCorreo.ENVIADO
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra_linea SET fecha_esperada = current_date - 15 WHERE orden_compra_id = %(o)s", o=uno["id"]
    )
    _revisar(cuentas, cab)
    return empresa, cab, uno


@pytest.mark.bd
@pytest.mark.criterio("RF-COM-024.CA5")
def test_el_seguimiento_no_se_acepta_ni_se_pierde_en_silencio(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
) -> None:
    empresa, cab, uno = _atrasada(cuentas, encolador, trabajador, "Aviso Cuatro", "aviso4@abasto.test")
    ruta = f"/api/v1/abastin/seguimiento/{uno['id']}/enviar"
    seguimientos = (
        "SELECT count(*) FROM abasto.auditoria WHERE accion = 'orden_compra.seguimiento_enviado' AND entidad_id = %(o)s"
    )

    # La API lo rechaza mientras está pausado o con la dirección rebotada: no audita un envío que no va a salir.
    _pausar(cuentas, empresa)
    r = cuentas.cliente.post(ruta, json={}, headers=cab)
    assert r.status_code == 422 and r.json()["error"]["mensaje"] == TEXTO_PAUSA_SEGUIMIENTO, r.text
    _pausar(cuentas, empresa, pausada=False)
    _rebotada(cuentas, empresa, CORREO_PV1)
    r = cuentas.cliente.post(ruta, json={}, headers=cab)
    assert r.status_code == 422 and r.json()["error"]["mensaje"] == TEXTO_REBOTADO_SEGUIMIENTO, r.text
    assert cuentas.valor(seguimientos, o=uno["id"]) == 0
    assert [x for x in encolador.llamadas if x["tipo"] == "oc_seguimiento"] == []

    # Aceptado antes de la pausa, el trabajador no lo manda y avisa a quien lo envió.
    cuentas.ejecutar("DELETE FROM abasto.envio_correo WHERE proveedor_mensaje_id = %(m)s", m=f"re_antes_{CORREO_PV1}")
    assert cuentas.cliente.post(ruta, json={"nota": "Lo necesitamos ya."}, headers=cab).status_code == 202
    [llamada] = [x for x in encolador.llamadas if x["tipo"] == "oc_seguimiento"]
    _pausar(cuentas, empresa)
    enviados = len(trabajador.mensajes())
    assert trabajador.correo(llamada) is ResultadoTrabajoCorreo.OMITIDO_CORREO_OC_PAUSADO
    assert len(trabajador.mensajes()) == enviados
    assert cuentas.valor("SELECT seguimiento_enviado_en FROM abasto.orden_compra WHERE id = %(o)s", o=uno["id"]) is None
    assert _avisos(cuentas, empresa, "oc.envio_fallido") == [("aviso4@abasto.test", UUID(uno["id"]))]
    texto = _texto_aviso(cuentas, empresa)
    assert f"seguimiento de la OC N° {uno['numero']}" in texto and "pausado" in texto and CORREO_PV1 not in texto
    assert _auditadas(cuentas, empresa, "orden_compra.correo_frenado") == 1


@pytest.mark.bd
def test_el_rebote_tardio_de_la_oc_ya_anulada_avisa_igual(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El correo de la OC rebota cuando la OC ya se anuló (sin aviso): la OC no cambia, pero quien la envió se entera."""
    monkeypatch.setenv("ABASTO_CORREO_WEBHOOK_SECRETO", SECRETO)
    empresa, cab, uno = _premium_con_correo(cuentas, "Rebote Tardío", "rebote.tardio@abasto.test")
    _aprobar(cuentas, cab, uno["id"])
    assert trabajador.correo(_correo_de_oc(encolador, uno["id"])) is ResultadoTrabajoCorreo.ENVIADO
    mensaje = cuentas.valor(
        "SELECT proveedor_mensaje_id FROM abasto.envio_correo WHERE entidad_id = %(o)s AND plantilla = 'oc_proveedor'",
        o=uno["id"],
    )
    assert _anular(cuentas, cab, uno["id"], YA_NO).status_code == 204
    assert _rebotar(cuentas, mensaje) == 1
    assert _estado(cuentas, uno["id"]) == "anulada"
    assert _avisos(cuentas, empresa, "oc.envio_fallido") == [("rebote.tardio@abasto.test", UUID(uno["id"]))]
    assert "rebotó" in _texto_aviso(cuentas, empresa)
