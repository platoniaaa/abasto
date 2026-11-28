"""Anular una OC, también ya enviada (04 RF-COM-019; mini-especificación docs/superpowers/specs/2026-11-27-anular.md).

Una OC enviada sin recepciones la anula solo un Administrador, con un motivo del catálogo de §3.0; deja de contar como en
camino y queda en la auditoría. Al proveedor se le avisa solo si la persona lo aprueba en la misma solicitud, y solo por su
correo de pedidos, con texto fijo. Con recepciones, cerrada o despachada por el proveedor, no se anula. Otra empresa no la ve.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from cuentas.test_ciclo_orden import HOY, _calcular, _empresa, _orden, _post, _sugerencias
from cuentas.test_comprador_digital import _Trabajador, encolador, trabajador  # noqa: F401 -- fixtures
from utiles_correo import EncoladorFalso

from abasto_api.correo.mensaje import MensajeCorreo, ResultadoEnvio
from abasto_api.trabajos.correo import ResultadoTrabajoCorreo

CORREO_PEDIDOS = "pedidos.anular@abasto.test"
YA_NO = {"motivo": "PROVEEDOR_NO_LA_TOMARA"}


def _revision(cuentas: Any, orden_id: str) -> int:
    filas = cuentas.filas("SELECT revision FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id)
    return int(filas[0][0]) if filas else 1


def _anular(
    cuentas: Any, cab: dict[str, str], orden_id: str, cuerpo: Any, clave: str | None = None, revision: int | None = None
) -> Any:
    """`If-Match` con la revisión que vio la persona (por omisión, la actual) y una `Idempotency-Key` (por omisión, nueva)."""
    vista = _revision(cuentas, orden_id) if revision is None else revision
    cabeceras = {**cab, "Idempotency-Key": clave or str(uuid4()), "If-Match": f'"{vista}"'}
    return cuentas.cliente.post(f"/api/v1/ordenes/{orden_id}/anular", json=cuerpo, headers=cabeceras)


def _enviada(cuentas: Any, cab: dict[str, str]) -> str:
    """La OC de A1 (Proveedor Uno), aprobada y marcada enviada: su saldo cuenta como en camino."""
    ordenes = _post(cuentas, cab, "ordenes").json()["ordenes"]
    orden_id = next(o for o in ordenes if _orden(cuentas, cab, o)["detalle"][0]["codigo"] == "A1")
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    assert _post(cuentas, cab, f"ordenes/{orden_id}/marcar_enviada", {"medio_envio": "pdf"}).status_code == 204
    return str(orden_id)


def _con_correo(cuentas: Any, cab: dict[str, str], orden_id: str) -> None:
    proveedor = cuentas.valor("SELECT proveedor_id FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id)
    r = cuentas.cliente.post(f"/api/v1/proveedores/{proveedor}/correo", json={"correo_pedidos": CORREO_PEDIDOS}, headers=cab)
    assert r.status_code == 200, r.text


def _estado(cuentas: Any, orden_id: str) -> str:
    return str(cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id))


@pytest.mark.bd
def test_anular_una_enviada_la_saca_del_transito_sin_avisar_si_no_se_aprueba(cuentas: Any, encolador: EncoladorFalso) -> None:  # noqa: F811
    empresa, cab = _empresa(cuentas, "Anular Uno", "anular1@abasto.test")
    orden_id = _enviada(cuentas, cab)
    _con_correo(cuentas, cab, orden_id)
    _calcular(cuentas, cab)
    assert _sugerencias(cuentas, cab)["A1"]["transito"] == 48

    # El motivo es del catálogo; "Otro" exige texto; TOLERANCIA lo usa solo el sistema.
    assert _anular(cuentas, cab, orden_id, {"motivo": "PORQUE_SI"}).status_code == 422
    assert _anular(cuentas, cab, orden_id, {"motivo": "TOLERANCIA"}).status_code == 422
    r = _anular(cuentas, cab, orden_id, {"motivo": "OTRO", "motivo_texto": "  "})
    assert r.status_code == 422 and "Cuéntanos el motivo" in r.text
    assert _anular(cuentas, cab, orden_id, {}).status_code == 422
    assert _estado(cuentas, orden_id) == "enviada"

    clave, vista = str(uuid4()), _revision(cuentas, orden_id)
    primera = _anular(cuentas, cab, orden_id, YA_NO, clave, vista)
    assert primera.status_code == 204, primera.text
    # El doble clic (la misma solicitud, con la misma clave) repite la respuesta sin repetir el efecto.
    repetida = _anular(cuentas, cab, orden_id, YA_NO, clave, vista)
    assert repetida.status_code == 204 and repetida.headers.get("Idempotency-Replayed") == "true"
    # Una clave nueva sobre una OC ya anulada: 409.
    r = _anular(cuentas, cab, orden_id, YA_NO)
    assert r.status_code == 409 and "ya está anulada" in r.text

    detalle = _orden(cuentas, cab, orden_id)
    assert detalle["orden"]["estado"] == "anulada"
    assert detalle["orden"]["estado_texto"] == "Anulada"
    assert detalle["orden"]["motivo_cierre_texto"] == "El proveedor no tomará esta OC"
    assert detalle["orden"]["numero"] > 0  # conserva su número (RF-COM-019.CA5)
    assert encolador.llamadas == []  # nadie aprobó el aviso: no sale nada al proveedor
    assert cuentas.valor("SELECT correo_estado FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id) is None

    # Deja de contar como en camino en el próximo cálculo.
    _calcular(cuentas, cab)
    assert _sugerencias(cuentas, cab)["A1"]["transito"] == 0

    (registro,) = [a for a in cuentas.auditoria(empresa) if a.accion == "orden_compra.anulada"]
    assert registro.antes["estado"] == "enviada" and registro.despues["estado"] == "anulada"
    assert registro.detalle["motivo"] == "PROVEEDOR_NO_LA_TOMARA"
    assert registro.detalle["aviso_proveedor"] is False


@pytest.mark.bd
def test_con_el_aviso_aprobado_el_proveedor_recibe_un_correo_fijo(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
) -> None:
    empresa, cab = _empresa(cuentas, "Anular Dos", "anular2@abasto.test")
    orden_id = _enviada(cuentas, cab)
    numero = _orden(cuentas, cab, orden_id)["orden"]["numero"]

    # Sin correo de pedidos no se puede avisar: la OC no cambia y nada queda en la cola.
    r = _anular(cuentas, cab, orden_id, {**YA_NO, "avisar_proveedor": True})
    assert r.status_code == 422 and "no tiene correo de pedidos" in r.text
    assert _estado(cuentas, orden_id) == "enviada" and encolador.llamadas == []

    _con_correo(cuentas, cab, orden_id)
    cuerpo = {"motivo": "OTRO", "motivo_texto": "Cambiamos de proveedor", "avisar_proveedor": True}
    assert _anular(cuentas, cab, orden_id, cuerpo).status_code == 204
    assert [(x["tipo"], str(x["referencia_id"])) for x in encolador.llamadas] == [("oc_anulada", orden_id)]
    assert trabajador.correo(encolador.llamadas[0]) is ResultadoTrabajoCorreo.ENVIADO
    (mensaje,) = trabajador.mensajes()
    assert mensaje["To"] == CORREO_PEDIDOS
    assert mensaje["Subject"].startswith(f"Orden de compra N° {numero} anulada")
    cuerpo_correo = mensaje.get_body(("plain",)).get_content()
    assert "no la despaches" in cuerpo_correo
    assert "Cambiamos de proveedor" not in cuerpo_correo  # el motivo es interno: no va al proveedor
    assert list(mensaje.iter_attachments()) == []
    assert cuentas.valor("SELECT correo_estado FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id) == "enviado"
    # El trabajador no lo manda dos veces.
    assert trabajador.correo(encolador.llamadas[0]) is not ResultadoTrabajoCorreo.ENVIADO
    assert len(trabajador.mensajes()) == 1
    assert _orden(cuentas, cab, orden_id)["orden"]["motivo_cierre_texto"] == "Cambiamos de proveedor"
    (registro,) = [a for a in cuentas.auditoria(empresa) if a.accion == "orden_compra.anulada"]
    assert registro.detalle["aviso_proveedor"] is True and registro.detalle["motivo_texto"] == "Cambiamos de proveedor"


@pytest.mark.bd
def test_el_trabajador_no_avisa_lo_que_nadie_aprobo(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
) -> None:
    """Defensa en el trabajador: un aviso encolado para una OC anulada sin aprobar (o no anulada) no sale."""
    _empresa_id, cab = _empresa(cuentas, "Anular Tres", "anular3@abasto.test")
    orden_id = _enviada(cuentas, cab)
    _con_correo(cuentas, cab, orden_id)
    empresa_id = cuentas.valor("SELECT empresa_id FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id)
    llamada = {"tipo": "oc_anulada", "referencia_id": UUID(orden_id), "empresa_id": empresa_id, "disparado_por": None}
    assert trabajador.correo(llamada) is ResultadoTrabajoCorreo.OMITIDO_YA_NO_VIGENTE  # sigue enviada
    assert _anular(cuentas, cab, orden_id, YA_NO).status_code == 204
    assert trabajador.correo(llamada) is ResultadoTrabajoCorreo.OMITIDO_YA_NO_VIGENTE  # anulada sin aprobar el aviso
    assert trabajador.mensajes() == [] and encolador.llamadas == []


@pytest.mark.bd
def test_con_recepciones_cerrada_o_despachada_no_se_anula(cuentas: Any, encolador: EncoladorFalso) -> None:  # noqa: F811
    _empresa_id, cab = _empresa(cuentas, "Anular Cuatro", "anular4@abasto.test")
    orden_id = _enviada(cuentas, cab)
    linea = _orden(cuentas, cab, orden_id)["detalle"][0]["id"]

    # Despachada por el proveedor en su enlace: se cierra con faltante, no se anula.
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET proveedor_confirmada_en = now(), proveedor_fecha_entrega = current_date, "
        "proveedor_despachada_en = now() WHERE id = %(o)s",
        o=orden_id,
    )
    r = _anular(cuentas, cab, orden_id, YA_NO)
    assert r.status_code == 409 and "despachada" in r.text
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET proveedor_confirmada_en = NULL, proveedor_fecha_entrega = NULL, "
        "proveedor_despachada_en = NULL WHERE id = %(o)s",
        o=orden_id,
    )

    # Recepción parcial: no se anula, se cierra con faltante.
    recepcion = {
        "orden_compra_id": orden_id,
        "fecha_recepcion": HOY.isoformat(),
        "lineas": [{"linea_id": linea, "cantidad": "5"}],
    }
    assert _post(cuentas, cab, "recepciones", recepcion).status_code == 201
    r = _anular(cuentas, cab, orden_id, YA_NO)
    assert r.status_code == 409 and "ya tiene recepciones: ciérrala con faltante" in r.text
    assert _post(cuentas, cab, f"ordenes/{orden_id}/cerrar_con_faltante", {"motivo": "No llega el resto"}).status_code == 204
    r = _anular(cuentas, cab, orden_id, YA_NO)
    assert r.status_code == 409 and "cerrada" in r.text
    assert _estado(cuentas, orden_id) == "cerrada_con_faltante"
    assert encolador.llamadas == []


@pytest.mark.bd
def test_permisos_y_estados_previos_al_envio(cuentas: Any, encolador: EncoladorFalso) -> None:  # noqa: F811
    empresa, cab = _empresa(cuentas, "Anular Cinco", "anular5@abasto.test")
    comprador = cuentas.persona("comprador.anular@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    cab_c = cuentas.cabeceras(comprador, empresa)
    encargado = cuentas.persona("encargado.anular@abasto.test")
    cuentas.miembro(empresa, encargado, "encargado_sucursal", [cuentas.sucursal_principal(empresa)])
    cab_e = cuentas.cabeceras(encargado, empresa)

    # La Compradora arma los borradores: el de B1 lo anula ella; antes del envío no hay a quién avisar.
    propias = _post(cuentas, cab_c, "ordenes").json()["ordenes"]
    de_a1 = next(o for o in propias if _orden(cuentas, cab, o)["detalle"][0]["codigo"] == "A1")
    de_b1 = next(o for o in propias if o != de_a1)
    r = _anular(cuentas, cab_c, de_b1, {**YA_NO, "avisar_proveedor": True})
    assert r.status_code == 422 and "no la recibió" in r.text
    assert _anular(cuentas, cab_c, de_b1, {"motivo": "ERROR_DE_DIGITACION"}).status_code == 204
    assert _estado(cuentas, de_b1) == "anulada"

    # Un borrador que armó el Administrador: la Compradora no lo anula; el Administrador sí, ya aprobado.
    (ajena,) = [o for o in _post(cuentas, cab, "ordenes").json()["ordenes"] if o not in propias]
    assert _post(cuentas, cab, f"ordenes/{ajena}/aprobar").status_code == 204
    r = _anular(cuentas, cab_c, ajena, YA_NO)
    assert r.status_code == 403 and "No tienes permiso para esto" in r.text
    antes = _ya_en_orden(cuentas, cab)
    assert _anular(cuentas, cab, ajena, {"motivo": "YA_NO_SE_NECESITA"}).status_code == 204
    assert _ya_en_orden(cuentas, cab) < antes  # la OC anulada deja de contar como "Ya en una OC" (RF-COM-019.CA1)

    # Ya enviada, ni quien la creó la anula: solo un Administrador. El Encargado tampoco.
    assert _post(cuentas, cab, f"ordenes/{de_a1}/aprobar").status_code == 204
    assert _post(cuentas, cab, f"ordenes/{de_a1}/marcar_enviada").status_code == 204
    r = _anular(cuentas, cab_c, de_a1, YA_NO)
    assert r.status_code == 403 and "No tienes permiso para esto" in r.text
    assert _anular(cuentas, cab_e, de_a1, YA_NO).status_code == 403
    assert _estado(cuentas, de_a1) == "enviada"
    assert _anular(cuentas, cab, de_a1, YA_NO).status_code == 204
    assert encolador.llamadas == []


class _AnulaMientrasSale:
    """El buzón del trabajador, pero justo antes de mandar el correo de la OC alguien intenta anularla (la carrera real)."""

    def __init__(self, buzon: Any, intento: Any) -> None:
        self.buzon = buzon
        self.intento = intento
        self.respuestas: list[Any] = []

    async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio:
        self.respuestas.append(self.intento())
        resultado: ResultadoEnvio = await self.buzon.enviar(mensaje)
        return resultado


@pytest.mark.bd
def test_no_se_anula_la_oc_cuyo_correo_va_saliendo(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
    trabajador: _Trabajador,  # noqa: F811
) -> None:
    """El trabajador manda el correo fuera de su transacción: si se anulara en ese momento, el proveedor recibiría el PDF de una
    OC anulada y nadie le avisaría. Mientras el correo de la OC aprobada está en la cola o saliendo, no se anula (409)."""
    empresa, cab = _empresa(cuentas, "Anular Seis", "anular6@abasto.test")
    cuentas.cambiar_plan(empresa, "pago")
    ordenes = _post(cuentas, cab, "ordenes").json()["ordenes"]
    orden_id = str(next(o for o in ordenes if _orden(cuentas, cab, o)["detalle"][0]["codigo"] == "A1"))
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    _con_correo(cuentas, cab, orden_id)
    r = cuentas.cliente.post(f"/api/v1/ordenes/{orden_id}/enviar_correo", headers=cab)
    assert r.status_code == 200 and r.json()["estado"] == "en_cola", r.text
    (llamada,) = encolador.llamadas
    assert llamada["tipo"] == "oc_proveedor"

    # En la cola: todavía no se anula.
    r = _anular(cuentas, cab, orden_id, YA_NO)
    assert r.status_code == 409 and "se está enviando al proveedor" in r.text

    # Saliendo: el Administrador lo intenta justo cuando el trabajador ya cerró su transacción y llama al adaptador.
    carrera = _AnulaMientrasSale(trabajador.buzon, lambda: _anular(cuentas, cab, orden_id, YA_NO))
    trabajador.buzon = carrera  # type: ignore[assignment]
    assert trabajador.correo(llamada) is ResultadoTrabajoCorreo.ENVIADO
    (intento,) = carrera.respuestas
    assert intento.status_code == 409 and "espera y vuelve a intentarlo" in intento.text
    assert _estado(cuentas, orden_id) == "enviada"
    assert cuentas.valor("SELECT correo_estado FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id) == "enviado"
    assert not [a for a in cuentas.auditoria(empresa) if a.accion == "orden_compra.anulada"]

    # Ya enviada, el Administrador la anula y puede avisarle al proveedor, que sí la tiene en su correo.
    assert _anular(cuentas, cab, orden_id, {**YA_NO, "avisar_proveedor": True}).status_code == 204
    assert [x["tipo"] for x in encolador.llamadas] == ["oc_proveedor", "oc_anulada"]
    assert trabajador.correo(encolador.llamadas[1]) is ResultadoTrabajoCorreo.ENVIADO
    numero = _orden(cuentas, cab, orden_id)["orden"]["numero"]
    oc, aviso = trabajador.mensajes()
    assert len(list(oc.iter_attachments())) == 2
    assert aviso["Subject"].startswith(f"Orden de compra N° {numero} anulada")


@pytest.mark.bd
def test_si_el_correo_de_la_oc_fallo_se_anula_sin_aviso(cuentas: Any, encolador: EncoladorFalso) -> None:  # noqa: F811
    """Con el correo `fallido` el proveedor no la recibió: se anula y no hay a quién avisar."""
    empresa, cab = _empresa(cuentas, "Anular Siete", "anular7@abasto.test")
    ordenes = _post(cuentas, cab, "ordenes").json()["ordenes"]
    orden_id = str(next(o for o in ordenes if _orden(cuentas, cab, o)["detalle"][0]["codigo"] == "A1"))
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    cuentas.ejecutar("UPDATE abasto.orden_compra SET correo_estado = 'fallido' WHERE id = %(o)s", o=orden_id)
    r = _anular(cuentas, cab, orden_id, {**YA_NO, "avisar_proveedor": True})
    assert r.status_code == 422 and "no la recibió" in r.text
    assert _anular(cuentas, cab, orden_id, YA_NO).status_code == 204
    assert _estado(cuentas, orden_id) == "anulada" and encolador.llamadas == []


def _ya_en_orden(cuentas: Any, cab: dict[str, str]) -> float:
    r = cuentas.cliente.get("/api/v1/indicadores/tablero", headers=cab)
    assert r.status_code == 200, r.text
    return float(r.json()["semaforo"]["ya_en_orden"])


@pytest.mark.bd
def test_otra_empresa_no_anula_ni_ve(cuentas: Any, encolador: EncoladorFalso) -> None:  # noqa: F811
    _empresa_a, cab_a = _empresa(cuentas, "Anular A", "anulara@abasto.test")
    orden_id = _enviada(cuentas, cab_a)
    _con_correo(cuentas, cab_a, orden_id)
    _empresa_b, cab_b = _empresa(cuentas, "Anular B", "anularb@abasto.test")
    r = _anular(cuentas, cab_b, orden_id, {**YA_NO, "avisar_proveedor": True})
    assert r.status_code == 404
    assert _estado(cuentas, orden_id) == "enviada" and encolador.llamadas == []
    # Sin clave de idempotencia, sin revisión o con una revisión vieja, la API no hace nada.
    ruta = f"/api/v1/ordenes/{orden_id}/anular"
    sin_clave = {k: v for k, v in cab_a.items() if k != "Idempotency-Key"}
    vigente = f'"{_revision(cuentas, orden_id)}"'
    assert cuentas.cliente.post(ruta, json=YA_NO, headers={**sin_clave, "If-Match": vigente}).status_code == 428
    assert cuentas.cliente.post(ruta, json=YA_NO, headers={**cab_a, "Idempotency-Key": str(uuid4())}).status_code == 428
    vieja = {**cab_a, "Idempotency-Key": str(uuid4()), "If-Match": '"1"'}
    assert cuentas.cliente.post(ruta, json=YA_NO, headers=vieja).status_code == 412
    assert _estado(cuentas, orden_id) == "enviada"
