"""El ciclo de la OC por HTTP (00 §6.1; 04 RF-COM-001 a RF-COM-018): selección parcial, edición, aprobación por rol, envío,
recepción total o parcial con su efecto en el tránsito, y aislamiento entre empresas y entre sucursales."""

import math
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from cuentas.caso_a1 import AYER, caso_a1, permitir_historia_corta_de
from cuentas.test_flujo_compra import _subir, _xlsx

# La API fecha en America/Santiago: con la fecha UTC del runner la prueba falla entre las 21:00 y las 24:00 de Chile.
HOY = datetime.now(ZoneInfo("America/Santiago")).date()


def _empresa(cuentas: Any, nombre: str, correo: str) -> tuple[UUID, dict[str, str]]:
    """Dos productos con proveedores distintos; A1 es el caso de test_flujo_compra
    (sugerido 48 u, con el stock ajustado a los días hábiles)."""
    admin = cuentas.persona(correo)
    empresa = cuentas.empresa(admin, nombre)
    cuentas.ver_historial_completo(empresa)  # ventas de marzo de 2026: más atrás que los 3 meses que muestra Gratis
    cab = cuentas.cabeceras(admin, empresa)
    proveedores = [["PV1", "Proveedor Uno", 9, 24, 12], ["PV2", "Proveedor Dos", 5, 0, 1]]
    assert _subir(
        cuentas, cab, "proveedores", _xlsx(["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo"], proveedores)
    )["aceptada"]
    productos = [["A1", "Producto A", 1000, "PV1"], ["B1", "Producto B", 500, "PV2"]]
    assert _subir(cuentas, cab, "productos", _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], productos))["aceptada"]
    ventas = [["A1", "", AYER - timedelta(days=i), 3 if i % 2 == 0 else 5] for i in range(10)]
    ventas += [["B1", "", AYER - timedelta(days=i), 2] for i in range(10)]
    assert _subir(cuentas, cab, "ventas", _xlsx(["Producto", "Local", "Fecha", "Unidades"], ventas))["aceptada"]
    permitir_historia_corta_de(cuentas, cab)  # 10 días de ventas: ver caso_a1.HISTORIA_CORTA_PERMITIDA
    # El stock deja a A1 con 36 < S − stock ≤ 48 en días hábiles (caso_a1): la compra es 48 (AYER fijo: S = 60, stock 18).
    stock = [["A1", math.floor(caso_a1(cuentas).nivel - 42), AYER], ["B1", 0, AYER]]
    assert _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], stock))["aceptada"]
    _calcular(cuentas, cab)
    return empresa, cab


def _calcular(cuentas: Any, cab: dict[str, str]) -> None:
    r = cuentas.cliente.post("/api/v1/calculos", json={"dias_recientes": 10, "dias_cobertura": 7}, headers=cab)
    assert r.status_code == 200, r.text


def _sugerencias(cuentas: Any, cab: dict[str, str]) -> dict[str, Any]:
    return {s["codigo"]: s for s in cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]}


def _orden(cuentas: Any, cab: dict[str, str], orden_id: str) -> Any:
    r = cuentas.cliente.get(f"/api/v1/ordenes/{orden_id}", headers=cab)
    assert r.status_code == 200, r.text
    return r.json()


def _post(cuentas: Any, cab: dict[str, str], ruta: str, cuerpo: Any = None) -> Any:
    cabeceras = {**cab, "Idempotency-Key": str(uuid4())}
    if ruta == "recepciones":  # 07: Idem y Rev de la OC
        filas = cuentas.filas("SELECT revision FROM abasto.orden_compra WHERE id = %(o)s", o=cuerpo["orden_compra_id"])
        cabeceras["If-Match"] = f'"{filas[0][0] if filas else 1}"'
    return cuentas.cliente.post(f"/api/v1/{ruta}", json=cuerpo, headers=cabeceras)


def _con_revision(cuentas: Any, ruta: str, cab: dict[str, str]) -> dict[str, str]:
    """`If-Match` con la revisión actual de la línea (la lee la conexión de administración, como lo haría la web en el GET)."""
    linea = ruta.rsplit("/", 1)[1]
    filas = cuentas.filas("SELECT revision FROM abasto.orden_compra_linea WHERE id = %(l)s", l=linea)
    return {**cab, "If-Match": f'"{filas[0][0] if filas else 1}"'}


def _patch(cuentas: Any, ruta: str, json: Any, headers: dict[str, str]) -> Any:
    return cuentas.cliente.patch(ruta, json=json, headers=_con_revision(cuentas, ruta, headers))


@pytest.mark.bd
def test_seleccion_parcial_edicion_aprobacion_y_recepcion(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ciclo OC", "ciclo@abasto.test")
    sug = _sugerencias(cuentas, cab)
    assert sug["A1"]["cantidad_final"] == 48 and sug["B1"]["cantidad_final"] > 0

    # Solo A1 va a la orden: B1 queda fuera aunque tenga compra.
    r = _post(cuentas, cab, "ordenes", {"sugerencia_ids": [sug["A1"]["id"]]})
    assert r.status_code == 200, r.text
    (orden_id,) = r.json()["ordenes"]
    orden = _orden(cuentas, cab, orden_id)
    assert [x["codigo"] for x in orden["detalle"]] == ["A1"]
    assert _post(cuentas, cab, "ordenes", {"sugerencia_ids": []}).status_code == 422

    # Editar una línea: el motivo de apartarse de lo sugerido es opcional (bloque 4) y la línea queda sin motivo.
    linea = orden["detalle"][0]["id"]
    ruta_linea = f"/api/v1/ordenes/{orden_id}/lineas/{linea}"
    assert _patch(cuentas, ruta_linea, json={"cantidad": "50"}, headers=cab).status_code == 204
    assert _orden(cuentas, cab, orden_id)["detalle"][0]["motivo_cambio"] is None
    assert _patch(cuentas, ruta_linea, json={"cantidad": "50", "motivo": "Viene oferta"}, headers=cab).status_code == 204
    orden = _orden(cuentas, cab, orden_id)
    assert (orden["detalle"][0]["cantidad"], orden["detalle"][0]["motivo_cambio"], orden["orden"]["monto_total_clp"]) == (
        50,
        "Viene oferta",
        50000,
    )
    assert _patch(cuentas, ruta_linea, json={"cantidad": "48"}, headers=cab).status_code == 204

    # El Comprador pide aprobación y no puede aprobar; el Administrador aprueba; el Comprador la envía.
    comprador = cuentas.persona("comprador.ciclo@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    cab_c = cuentas.cabeceras(comprador, empresa)
    assert _post(cuentas, cab_c, f"ordenes/{orden_id}/pedir_aprobacion").status_code == 204
    assert _orden(cuentas, cab, orden_id)["orden"]["estado"] == "por_aprobar"
    assert _patch(cuentas, ruta_linea, json={"cantidad": "10", "motivo": "x" * 5}, headers=cab_c).status_code == 409
    r = _post(cuentas, cab_c, f"ordenes/{orden_id}/aprobar")
    assert r.status_code == 403 and "SIN_PERMISO" in r.text
    assert _post(cuentas, cab_c, f"ordenes/{orden_id}/marcar_enviada").status_code == 409
    assert _post(cuentas, cab, f"ordenes/{orden_id}/rechazar", {"motivo": "Revisa el precio"}).status_code == 204
    assert _orden(cuentas, cab, orden_id)["orden"]["motivo_rechazo"] == "Revisa el precio"
    assert _post(cuentas, cab_c, f"ordenes/{orden_id}/pedir_aprobacion").status_code == 204
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    orden = _orden(cuentas, cab, orden_id)["orden"]
    assert (orden["estado"], orden["aprobada_por"], orden["motivo_rechazo"]) == ("aprobada", "Ana Prueba", None)
    # Cambiar una OC aprobada la devuelve a borrador (RF-COM-008); se aprueba de nuevo.
    assert _patch(cuentas, ruta_linea, json={"cantidad": "48"}, headers=cab_c).status_code == 204
    assert _orden(cuentas, cab, orden_id)["orden"]["estado"] == "borrador"
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    assert _post(cuentas, cab_c, f"ordenes/{orden_id}/marcar_enviada", {"medio_envio": "pdf"}).status_code == 204
    orden = _orden(cuentas, cab, orden_id)["orden"]
    assert (orden["estado"], orden["medio_envio"], orden["fecha_envio"]) == ("enviada", "pdf", HOY.isoformat())
    _calcular(cuentas, cab)
    assert _sugerencias(cuentas, cab)["A1"]["transito"] == 48

    # Recepción parcial: la OC queda parcial; lo recibido hoy todavía no está en la foto de ayer, así que el tránsito no baja.
    recepcion = {
        "orden_compra_id": orden_id,
        "fecha_recepcion": HOY.isoformat(),
        "lineas": [{"linea_id": linea, "cantidad": "20"}],
    }
    futura = {**recepcion, "fecha_recepcion": (HOY + timedelta(days=1)).isoformat()}
    r = _post(cuentas, cab, "recepciones", futura)
    assert r.status_code == 422 and "futura ni anterior al envío" in r.text
    r = _post(cuentas, cab, "recepciones", recepcion)
    assert r.status_code == 201, r.text
    assert r.json() == {"estado": "recepcion_parcial", "estado_texto": "Recepción parcial"}
    detalle = _orden(cuentas, cab, orden_id)
    assert (detalle["detalle"][0]["cantidad_recibida"], detalle["detalle"][0]["saldo"]) == (20, 28)
    assert [x["unidades"] for x in detalle["recepciones"]] == [20]
    _calcular(cuentas, cab)
    assert _sugerencias(cuentas, cab)["A1"]["transito"] == 48
    # Con la foto de stock de hoy, lo recibido ya está en el stock: el tránsito es solo el saldo.
    assert _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], [["A1", 46, HOY], ["B1", 0, HOY]]))[
        "aceptada"
    ]
    _calcular(cuentas, cab)
    assert _sugerencias(cuentas, cab)["A1"]["transito"] == 28

    # 47 de 48 está dentro de la tolerancia de 5%: la línea se cierra y la OC también; ya no es tránsito.
    resto = {**recepcion, "lineas": [{"linea_id": linea, "cantidad": "27"}]}
    assert _post(cuentas, cab, "recepciones", resto).json()["estado"] == "cerrada"
    detalle = _orden(cuentas, cab, orden_id)["detalle"][0]
    assert (detalle["cantidad_recibida"], detalle["cantidad_cancelada"], detalle["saldo"]) == (47, 1, 0)
    assert _post(cuentas, cab, "recepciones", resto).status_code == 409
    _calcular(cuentas, cab)
    assert _sugerencias(cuentas, cab)["A1"]["transito"] == 0  # lo recibido el día de la foto se da por contado en ella
    acciones = [a.accion for a in cuentas.auditoria(empresa)]
    for accion in ("orden_compra.aprobada", "orden_compra.rechazada", "orden_compra.enviada", "recepcion.registrada"):
        assert accion in acciones


@pytest.mark.bd
@pytest.mark.criterio("RF-API-006.CA3", "RF-API-006.CA4")
def test_dos_recepciones_con_la_misma_revision_sobre_una_oc_parcial_la_segunda_recibe_412(cuentas: Any) -> None:
    """La OC ya está en `recepcion_parcial` y sigue parcial: la recepción igual sube su revisión. Así, quien anota la misma
    entrega con la pantalla vieja (otra persona, otra clave de idempotencia) recibe 412 y no la cuenta dos veces."""
    _empresa_id, cab = _empresa(cuentas, "Recepción doble", "recepcion.doble@abasto.test")
    (orden_id,) = _post(cuentas, cab, "ordenes", {"sugerencia_ids": [_sugerencias(cuentas, cab)["A1"]["id"]]}).json()["ordenes"]
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    assert _post(cuentas, cab, f"ordenes/{orden_id}/marcar_enviada").status_code == 204
    linea = _orden(cuentas, cab, orden_id)["detalle"][0]["id"]
    recepcion = {
        "orden_compra_id": orden_id,
        "fecha_recepcion": HOY.isoformat(),
        "lineas": [{"linea_id": linea, "cantidad": "10"}],
    }
    assert _post(cuentas, cab, "recepciones", recepcion).json()["estado"] == "recepcion_parcial"

    vista = cuentas.valor("SELECT revision FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id)
    dos_pantallas = [{**cab, "Idempotency-Key": str(uuid4()), "If-Match": f'"{vista}"'} for _ in range(2)]
    primera = cuentas.cliente.post("/api/v1/recepciones", json=recepcion, headers=dos_pantallas[0])
    assert (primera.status_code, primera.json()["estado"]) == (201, "recepcion_parcial")
    segunda = cuentas.cliente.post("/api/v1/recepciones", json=recepcion, headers=dos_pantallas[1])
    assert segunda.status_code == 412 and "REVISION_DESACTUALIZADA" in segunda.text, segunda.text
    detalle = _orden(cuentas, cab, orden_id)["detalle"][0]
    assert (detalle["cantidad_recibida"], detalle["saldo"]) == (20, 28)  # 48 pedidas: la misma entrega se cuenta una vez


@pytest.mark.bd
def test_cerrar_con_faltante_saca_el_saldo_del_transito(cuentas: Any) -> None:
    _empresa_id, cab = _empresa(cuentas, "Faltante", "faltante@abasto.test")
    orden_id = _post(cuentas, cab, "ordenes").json()["ordenes"][0]
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    assert _post(cuentas, cab, f"ordenes/{orden_id}/marcar_enviada").status_code == 204
    assert _post(cuentas, cab, f"ordenes/{orden_id}/cerrar_con_faltante", {"motivo": "El proveedor no tiene"}).status_code == 204
    orden = _orden(cuentas, cab, orden_id)
    assert orden["orden"]["estado"] == "cerrada_con_faltante"
    assert all(x["saldo"] == 0 for x in orden["detalle"])
    _calcular(cuentas, cab)
    assert all(s["transito"] == 0 for s in _sugerencias(cuentas, cab).values())


@pytest.mark.bd
@pytest.mark.parametrize("estado", ["por_aprobar", "aprobada"])
def test_armar_no_vuelve_a_pedir_lo_que_ya_esta_en_una_orden_que_no_sale(cuentas: Any, estado: str) -> None:
    """Una OC por aprobar o aprobada todavía no es tránsito: el cálculo vuelve a sugerir A1, pero armar órdenes no la pide
    otra vez (04 RF-COM-001.CA3, RF-SUG-008.CA1). Lo demás se arma como siempre."""
    empresa, cab = _empresa(cuentas, f"Ya en orden {estado}", f"ya.en.orden.{estado}@abasto.test")
    (orden_id,) = _post(cuentas, cab, "ordenes", {"sugerencia_ids": [_sugerencias(cuentas, cab)["A1"]["id"]]}).json()["ordenes"]
    accion = "pedir_aprobacion" if estado == "por_aprobar" else "aprobar"
    assert _post(cuentas, cab, f"ordenes/{orden_id}/{accion}").status_code == 204
    antes = _orden(cuentas, cab, orden_id)
    assert antes["orden"]["estado"] == estado
    _calcular(cuentas, cab)
    sug = _sugerencias(cuentas, cab)
    assert sug["A1"]["transito"] == 0 and sug["A1"]["cantidad_final"] > 0  # no salió: el motor la vuelve a sugerir

    r = _post(cuentas, cab, "ordenes")
    assert r.status_code == 200, r.text
    (nueva,) = r.json()["ordenes"]
    assert [x["codigo"] for x in _orden(cuentas, cab, nueva)["detalle"]] == ["B1"]
    assert r.json()["ya_en_otra_orden"] == [antes["orden"]["numero"]]  # la pantalla avisa que A1 no se agregó
    # Ni eligiéndola: la respuesta dice en qué OC ya está. Elegida junto a B1, B1 se arma y A1 vuelve en el aviso.
    r = _post(cuentas, cab, "ordenes", {"sugerencia_ids": [sug["A1"]["id"]]})
    assert r.status_code == 422 and f"OC N° {antes['orden']['numero']}" in r.text, r.text
    r = _post(cuentas, cab, "ordenes", {"sugerencia_ids": [sug["A1"]["id"], sug["B1"]["id"]]})
    assert r.status_code == 200, r.text
    assert r.json()["ordenes"] == [nueva] and r.json()["ya_en_otra_orden"] == [antes["orden"]["numero"]]
    lineas_a1 = (
        "SELECT count(*) FROM abasto.orden_compra_linea l JOIN abasto.producto p ON p.id = l.producto_id "
        "WHERE p.codigo = 'A1' AND l.empresa_id = %(e)s"
    )
    assert cuentas.valor(lineas_a1, e=empresa) == 1
    assert _orden(cuentas, cab, orden_id) == antes


@pytest.mark.bd
def test_armar_no_vuelve_a_pedir_lo_enviado_despues_del_calculo(cuentas: Any) -> None:
    """Aprobar y enviar sin volver a calcular: la corrida vigente no tiene la OC como tránsito y sigue sugiriendo A1, pero
    armar órdenes no la pide otra vez (04 RF-SUG-008.CA2 y CA4, RF-COM-001.CA3). Al calcular de nuevo ya es tránsito."""
    empresa, cab = _empresa(cuentas, "Enviada después", "enviada.despues@abasto.test")
    sug = _sugerencias(cuentas, cab)
    (orden_id,) = _post(cuentas, cab, "ordenes", {"sugerencia_ids": [sug["A1"]["id"]]}).json()["ordenes"]
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    assert _post(cuentas, cab, f"ordenes/{orden_id}/marcar_enviada").status_code == 204
    enviada = _orden(cuentas, cab, orden_id)
    assert enviada["orden"]["estado"] == "enviada"
    assert _sugerencias(cuentas, cab)["A1"]["cantidad_final"] == 48  # la misma corrida: sin tránsito

    r = _post(cuentas, cab, "ordenes")
    assert r.status_code == 200, r.text
    (nueva,) = r.json()["ordenes"]
    assert [x["codigo"] for x in _orden(cuentas, cab, nueva)["detalle"]] == ["B1"]
    assert r.json()["ya_en_otra_orden"] == [enviada["orden"]["numero"]]
    r = _post(cuentas, cab, "ordenes", {"sugerencia_ids": [sug["A1"]["id"]]})
    assert r.status_code == 422 and f"OC N° {enviada['orden']['numero']}" in r.text, r.text
    lineas_a1 = (
        "SELECT count(*) FROM abasto.orden_compra_linea l JOIN abasto.producto p ON p.id = l.producto_id "
        "WHERE p.codigo = 'A1' AND l.empresa_id = %(e)s"
    )
    assert cuentas.valor(lineas_a1, e=empresa) == 1
    assert _orden(cuentas, cab, orden_id) == enviada

    _calcular(cuentas, cab)
    assert _sugerencias(cuentas, cab)["A1"]["transito"] == 48


@pytest.mark.bd
def test_el_encargado_recibe_solo_en_sus_sucursales(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Encargados", "encargados@abasto.test")
    orden_id = _post(cuentas, cab, "ordenes").json()["ordenes"][0]
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    assert _post(cuentas, cab, f"ordenes/{orden_id}/marcar_enviada").status_code == 204
    linea = _orden(cuentas, cab, orden_id)["detalle"][0]["id"]
    recepcion = {
        "orden_compra_id": orden_id,
        "fecha_recepcion": HOY.isoformat(),
        "lineas": [{"linea_id": linea, "cantidad": "1"}],
    }

    ajeno = cuentas.persona("encargado.otra@abasto.test")
    cuentas.miembro(empresa, ajeno, "encargado_sucursal", [cuentas.sucursal(empresa, "otra", "Otra")])
    cab_ajeno = cuentas.cabeceras(ajeno, empresa)
    assert cuentas.cliente.get("/api/v1/ordenes", headers=cab_ajeno).json() == []
    assert _post(cuentas, cab_ajeno, "recepciones", recepcion).status_code == 404
    assert _post(cuentas, cab_ajeno, f"ordenes/{orden_id}/aprobar").status_code == 403

    propio = cuentas.persona("encargado.principal@abasto.test")
    cuentas.miembro(empresa, propio, "encargado_sucursal", [cuentas.sucursal_principal(empresa)])
    cab_propio = cuentas.cabeceras(propio, empresa)
    assert orden_id in [o["id"] for o in cuentas.cliente.get("/api/v1/ordenes", headers=cab_propio).json()]
    assert _post(cuentas, cab_propio, "recepciones", recepcion).status_code == 201
    assert (
        cuentas.cliente.patch(
            f"/api/v1/ordenes/{orden_id}/lineas/{linea}", json={"cantidad": "1"}, headers=cab_propio
        ).status_code
        == 403
    )


@pytest.mark.bd
def test_otra_empresa_no_ve_ni_toca_lineas_ni_recepciones(cuentas: Any) -> None:
    _empresa_a, cab_a = _empresa(cuentas, "Ciclo A", "cicloa@abasto.test")
    orden_id = _post(cuentas, cab_a, "ordenes").json()["ordenes"][0]
    antes = _orden(cuentas, cab_a, orden_id)
    linea = antes["detalle"][0]["id"]
    _empresa_b, cab_b = _empresa(cuentas, "Ciclo B", "ciclob@abasto.test")
    otra_sug = next(iter(_sugerencias(cuentas, cab_a).values()))["id"]
    ruta_linea = f"/api/v1/ordenes/{orden_id}/lineas/{linea}"
    assert _patch(cuentas, ruta_linea, json={"cantidad": "1", "motivo": "Intruso"}, headers=cab_b).status_code == 404
    assert cuentas.cliente.delete(ruta_linea, headers=_con_revision(cuentas, ruta_linea, cab_b)).status_code == 404
    for ruta, cuerpo in (
        (f"ordenes/{orden_id}/pedir_aprobacion", None),
        (f"ordenes/{orden_id}/rechazar", {"motivo": "Intruso"}),
        (f"ordenes/{orden_id}/cerrar_con_faltante", {"motivo": "Intruso"}),
        (
            "recepciones",
            {"orden_compra_id": orden_id, "fecha_recepcion": HOY.isoformat(), "lineas": [{"linea_id": linea, "cantidad": "1"}]},
        ),
    ):
        assert _post(cuentas, cab_b, ruta, cuerpo).status_code == 404, ruta
    # Una sugerencia de A no entra en una orden de B.
    assert _post(cuentas, cab_b, "ordenes", {"sugerencia_ids": [otra_sug]}).status_code == 422
    assert _orden(cuentas, cab_a, orden_id) == antes
