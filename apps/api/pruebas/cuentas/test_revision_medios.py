"""Arreglos de la revisión completa del 12-12-2026 (gravedad media) que se ven por HTTP: aprobar lo que se vio, no cambiar una
OC mientras sale su correo, rehacer todo sin borradores viejos y no desactivar una sucursal con OC por recibir."""

import math
from typing import Any
from uuid import uuid4

import pytest
from cuentas.caso_a1 import AYER, caso_a1
from cuentas.test_ciclo_orden import _empresa, _orden, _patch, _post, _sugerencias
from cuentas.test_flujo_compra import _subir, _xlsx

from abasto_api.compras.ordenes import TEXTO_ENVIANDOSE
from abasto_api.compras.servicio import MOTIVO_BORRADOR_SIN_COMPRA


def _revision_oc(cuentas: Any, orden_id: str) -> int:
    return int(cuentas.valor("SELECT revision FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id))


@pytest.mark.bd
def test_aprobar_con_la_revision_vieja_recibe_412_y_no_aprueba(cuentas: Any) -> None:
    """#20: el Administrador vio la OC y el Comprador le cambió una línea antes de que apretara «Aprobar»."""
    _empresa_id, cab = _empresa(cuentas, "Aprobar lo visto", "aprobar.visto@abasto.test")
    (orden_id,) = _post(cuentas, cab, "ordenes", {"sugerencia_ids": [_sugerencias(cuentas, cab)["A1"]["id"]]}).json()["ordenes"]
    vista = _revision_oc(cuentas, orden_id)
    linea = _orden(cuentas, cab, orden_id)["detalle"][0]["id"]
    r = _patch(cuentas, f"/api/v1/ordenes/{orden_id}/lineas/{linea}", {"cantidad": "480"}, cab)
    assert r.status_code == 204, r.text
    assert _revision_oc(cuentas, orden_id) > vista  # cambiar una línea recalcula el total y sube la revisión de la OC

    vieja = cuentas.cliente.post(f"/api/v1/ordenes/{orden_id}/aprobar", headers={**cab, "If-Match": f'"{vista}"'})
    assert vieja.status_code == 412 and "REVISION_DESACTUALIZADA" in vieja.text, vieja.text
    assert _orden(cuentas, cab, orden_id)["orden"]["estado"] == "borrador"
    actual = f'"{_revision_oc(cuentas, orden_id)}"'
    assert cuentas.cliente.post(f"/api/v1/ordenes/{orden_id}/aprobar", headers={**cab, "If-Match": actual}).status_code == 204
    assert _orden(cuentas, cab, orden_id)["orden"]["estado"] == "aprobada"


@pytest.mark.bd
def test_no_se_cambia_una_oc_aprobada_mientras_sale_su_correo(cuentas: Any) -> None:
    """#41: el trabajador ya armó el PDF y está llamando al proveedor de correo; cambiar la OC dejaría al proveedor con la
    versión vieja. Como al anular, se espera a que quede enviada o fallida."""
    _empresa_id, cab = _empresa(cuentas, "Correo saliendo", "correo.saliendo@abasto.test")
    (orden_id,) = _post(cuentas, cab, "ordenes", {"sugerencia_ids": [_sugerencias(cuentas, cab)["A1"]["id"]]}).json()["ordenes"]
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    cuentas.ejecutar("UPDATE abasto.orden_compra SET correo_estado = 'pendiente' WHERE id = %(o)s", o=orden_id)
    linea = _orden(cuentas, cab, orden_id)["detalle"][0]["id"]
    ruta = f"/api/v1/ordenes/{orden_id}/lineas/{linea}"

    r = _patch(cuentas, ruta, {"cantidad": "10"}, cab)
    assert r.status_code == 409 and TEXTO_ENVIANDOSE in r.text, r.text
    revision = cuentas.valor("SELECT revision FROM abasto.orden_compra_linea WHERE id = %(l)s", l=linea)
    r = cuentas.cliente.delete(ruta, headers={**cab, "If-Match": f'"{revision}"'})
    assert r.status_code == 409 and TEXTO_ENVIANDOSE in r.text, r.text
    assert _orden(cuentas, cab, orden_id)["orden"]["estado"] == "aprobada"

    cuentas.ejecutar("UPDATE abasto.orden_compra SET correo_estado = 'fallido' WHERE id = %(o)s", o=orden_id)
    assert _patch(cuentas, ruta, {"cantidad": "10"}, cab).status_code == 204  # nadie la recibió: se puede corregir
    assert _orden(cuentas, cab, orden_id)["orden"]["estado"] == "borrador"


@pytest.mark.bd
def test_rehacer_todo_anula_el_borrador_del_proveedor_que_hoy_no_tiene_compra(cuentas: Any) -> None:
    """#21: el borrador de Proveedor Dos se armó con un cálculo viejo; hoy B1 tiene stock de sobra y no hay compra."""
    empresa, cab = _empresa(cuentas, "Rehacer todo", "rehacer.todo@abasto.test")
    armadas = _post(cuentas, cab, "ordenes").json()["ordenes"]
    por_proveedor = {_orden(cuentas, cab, x)["detalle"][0]["codigo"]: x for x in armadas}
    assert set(por_proveedor) == {"A1", "B1"}

    stock = [["A1", math.floor(caso_a1(cuentas).nivel - 42), AYER], ["B1", 100000, AYER]]  # A1 como en _empresa
    assert _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], stock))["aceptada"]
    r = cuentas.cliente.post("/api/v1/calculos", json={"dias_recientes": 10, "dias_cobertura": 7}, headers=cab)
    assert r.status_code == 200, r.text
    assert _sugerencias(cuentas, cab)["B1"]["cantidad_final"] == 0

    r = _post(cuentas, cab, "ordenes")
    assert r.status_code == 200, r.text
    assert r.json()["ordenes"] == [por_proveedor["A1"]]
    vieja = _orden(cuentas, cab, por_proveedor["B1"])
    assert vieja["orden"]["estado"] == "anulada" and vieja["detalle"] == []
    motivo = cuentas.valor("SELECT motivo_rechazo FROM abasto.orden_compra WHERE id = %(o)s", o=por_proveedor["B1"])
    assert motivo == MOTIVO_BORRADOR_SIN_COMPRA


@pytest.mark.bd
@pytest.mark.parametrize("estado", ["aprobada", "enviada"])
def test_no_se_desactiva_una_sucursal_con_oc_por_recibir(cuentas: Any, estado: str) -> None:
    """#14: desactivada, la RLS por sucursal le oculta la OC al Encargado y nadie puede recibir la mercadería."""
    empresa, cab = _empresa(cuentas, f"Sucursal con OC {estado}", f"sucursal.oc.{estado}@abasto.test")
    cuentas.sucursal(empresa, "S2", "Otra")  # la principal no es la única activa: lo único que la frena es la OC
    principal = cuentas.sucursal_principal(empresa)
    (orden_id,) = _post(cuentas, cab, "ordenes", {"sugerencia_ids": [_sugerencias(cuentas, cab)["A1"]["id"]]}).json()["ordenes"]
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    if estado == "enviada":
        assert _post(cuentas, cab, f"ordenes/{orden_id}/marcar_enviada").status_code == 204
    numero = _orden(cuentas, cab, orden_id)["orden"]["numero"]

    def desactivar() -> Any:
        revision = cuentas.valor("SELECT revision FROM abasto.sucursal WHERE id = %(s)s", s=principal)
        return cuentas.cliente.patch(
            f"/api/v1/sucursales/{principal}", json={"activa": False}, headers={**cab, "If-Match": f'"{revision}"'}
        )

    r = desactivar()
    assert r.status_code == 409 and "SUCURSAL_CON_PENDIENTES" in r.text and f"OC N° {numero}" in r.text, r.text
    assert cuentas.valor("SELECT activa FROM abasto.sucursal WHERE id = %(s)s", s=principal) is True

    if estado == "enviada":
        r = _post(cuentas, cab, f"ordenes/{orden_id}/cerrar_con_faltante", {"motivo": "No va a llegar"})
    else:
        cabeceras = {**cab, "Idempotency-Key": str(uuid4()), "If-Match": f'"{_revision_oc(cuentas, orden_id)}"'}
        r = cuentas.cliente.post(
            f"/api/v1/ordenes/{orden_id}/anular", json={"motivo": "OTRO", "motivo_texto": "Ya no va"}, headers=cabeceras
        )
    assert r.status_code == 204, r.text
    assert desactivar().status_code == 200  # cerrada o anulada ya no queda nada por recibir


@pytest.mark.bd
def test_cambiar_el_proveedor_principal_no_arrastra_la_unidad_de_compra_del_anterior(cuentas: Any) -> None:
    """#23: Proveedor Uno vende A1 en cajas de 24. La planilla cambia A1 a Proveedor Dos, que vende por unidad, sin columnas de
    unidad de compra: la caja de 24 no pasa al nuevo. Con el mismo proveedor y sin la columna, la que tenía se queda."""
    empresa, cab = _empresa(cuentas, "Cambio de proveedor", "cambio.proveedor@abasto.test")
    columnas = ["SKU", "Glosa", "Costo", "Proveedor", "Unidad de compra", "Factor"]
    assert _subir(cuentas, cab, "productos", _xlsx(columnas, [["A1", "Producto A", 1000, "PV1", "caja", 24]]))["aceptada"]
    unidad = (
        "SELECT pv.codigo, pp.unidad_compra, pp.factor FROM abasto.producto_proveedor pp "
        "JOIN abasto.producto p ON p.id = pp.producto_id JOIN abasto.proveedor pv ON pv.id = pp.proveedor_id "
        "WHERE p.codigo = 'A1' AND pp.es_principal AND pp.eliminado_en IS NULL AND pp.empresa_id = %(e)s"
    )
    assert cuentas.fila(unidad, e=empresa) == ("PV1", "caja", 24)
    sin_unidad = ["SKU", "Glosa", "Costo", "Proveedor"]
    assert _subir(cuentas, cab, "productos", _xlsx(sin_unidad, [["A1", "Producto A", 1000, "PV1"]]))["aceptada"]
    assert cuentas.fila(unidad, e=empresa) == ("PV1", "caja", 24)  # mismo proveedor: se queda
    assert _subir(cuentas, cab, "productos", _xlsx(sin_unidad, [["A1", "Producto A", 1000, "PV2"]]))["aceptada"]
    assert cuentas.fila(unidad, e=empresa) == ("PV2", None, None)


def test_cada_token_de_invitacion_tiene_su_clave_de_idempotencia() -> None:
    """#13: con la misma clave y otro cuerpo Resend responde 409 y el enlace del reenvío nunca llega."""
    from abasto_api.trabajos.correo import ArgumentosCorreo, _clave_de_idempotencia  # noqa: PLC0415

    argumentos = ArgumentosCorreo(v=1, empresa_id=uuid4(), tipo="invitacion", referencia_id=uuid4(), traza_id="t")
    primera, reenvio = (_clave_de_idempotencia(argumentos, h) for h in ("a" * 64, "b" * 64))
    assert primera != reenvio and primera.startswith(f"invitacion:{argumentos.referencia_id}:")
    assert _clave_de_idempotencia(argumentos) == f"invitacion:{argumentos.referencia_id}:{argumentos.revision}"
