"""Flexibilidad de compras (bloque 4) por HTTP: «No reponer», compras calzadas y la ida y vuelta de los pedidos de sucursal
entre el Encargado y el Comprador. Datos sintéticos: los dos productos de `test_ciclo_orden._empresa`."""

from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from cuentas.test_ciclo_orden import HOY, _calcular, _empresa, _orden, _post, _sugerencias


def _con_revision(cuentas: Any, tabla: str, fila_id: str, cab: dict[str, str]) -> dict[str, str]:
    revision = cuentas.filas(f"SELECT revision FROM abasto.{tabla} WHERE id = %(i)s", i=fila_id)[0][0]  # noqa: S608
    return {**cab, "If-Match": f'"{revision}"', "Idempotency-Key": str(uuid4())}


def _borrador_abasto(cuentas: Any, empresa: Any) -> list[Any]:
    return list(
        cuentas.filas(
            "SELECT o.id, l.tipo_linea, l.cantidad, l.cantidad_sugerida FROM abasto.orden_compra o "
            "JOIN abasto.orden_compra_linea l ON l.orden_compra_id = o.id "
            "WHERE o.empresa_id = %(e)s AND o.estado = 'borrador' AND o.origen = 'abasto' ORDER BY l.tipo_linea",
            e=empresa,
        )
    )


@pytest.mark.bd
def test_no_reponer_gana_al_calculo_se_explica_y_se_deshace(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "No reponer", "noreponer@abasto.test")
    a1 = _sugerencias(cuentas, cab)["A1"]
    assert a1["cantidad_final"] == 48 and a1["no_reponer"] is None
    ruta = f"/api/v1/productos/{a1['producto_id']}/no-reponer"

    r = cuentas.cliente.post(ruta, json={"motivo_codigo": "otro"}, headers=cab)
    assert r.status_code == 422 and "pocas palabras" in r.text
    # Sin fecha: rige desde hoy, aunque los últimos datos cargados sean de ayer (el cálculo de hoy ya no lo pide).
    r = cuentas.cliente.post(ruta, json={"motivo_codigo": "sale_de_linea"}, headers=cab)
    assert r.status_code == 201, r.text
    (marca,) = cuentas.cliente.get(ruta, headers=cab).json()
    assert (marca["motivo"], marca["sucursal_id"], marca["desde"]) == ("Sale de la línea", None, str(HOY))

    _calcular(cuentas, cab)
    a1 = _sugerencias(cuentas, cab)["A1"]
    assert (a1["cantidad_final"], a1["modo"], a1["no_reponer"]["motivo"]) == (0, "no_comprar", "Sale de la línea")
    detalle = cuentas.cliente.get(f"/api/v1/sugerencias/{a1['id']}", headers=cab).json()
    politica = next(p["texto"] for p in detalle["explicacion_pasos"] if p["codigo_paso"] == "POLITICA")
    assert politica.startswith("No reponer desde el ") and "sale de la línea. Por eso no lo pido." in politica

    # Una fecha futura todavía no rige: el cálculo de hoy vuelve a pedirlo.
    r = cuentas.cliente.post(
        ruta, json={"motivo_codigo": "sale_de_linea", "vigente_desde": str(HOY + timedelta(days=30))}, headers=cab
    )
    assert r.status_code == 201, r.text
    _calcular(cuentas, cab)
    assert _sugerencias(cuentas, cab)["A1"]["cantidad_final"] == 48

    # El Encargado ve la marca pero no la cambia; deshacerla la saca de la lista.
    encargado = cuentas.persona("encargado.noreponer@abasto.test")
    cuentas.miembro(empresa, encargado, "encargado_sucursal", [cuentas.sucursal_principal(empresa)])
    cab_e = cuentas.cabeceras(encargado, empresa)
    assert cuentas.cliente.get(ruta, headers=cab_e).status_code == 200
    assert cuentas.cliente.post(ruta, json={"motivo_codigo": "sale_de_linea"}, headers=cab_e).status_code == 403
    politica_id = cuentas.cliente.get(ruta, headers=cab).json()[0]["politica_id"]
    assert cuentas.cliente.post(f"/api/v1/no-reponer/{politica_id}/deshacer", headers=cab).status_code == 204
    assert cuentas.cliente.get(ruta, headers=cab).json() == []
    acciones = {f[0] for f in cuentas.filas("SELECT accion FROM abasto.auditoria WHERE empresa_id = %(e)s", e=empresa)}
    assert {"no_reponer.marcado", "no_reponer.deshecho"} <= acciones


@pytest.mark.bd
def test_no_reponer_no_pisa_otra_regla_del_producto(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Otra regla", "otraregla@abasto.test")
    a1 = _sugerencias(cuentas, cab)["A1"]
    cuentas.ejecutar(
        "INSERT INTO abasto.politica_asignada (empresa_id, alcance, producto_id, modo, motivo) "
        "VALUES (%(e)s, 'producto', %(p)s, 'minimo_maximo', 'Regla del dueño')",
        e=empresa,
        p=a1["producto_id"],
    )
    r = cuentas.cliente.post(
        f"/api/v1/productos/{a1['producto_id']}/no-reponer", json={"motivo_codigo": "sale_de_linea"}, headers=cab
    )
    assert r.status_code == 409 and "Configuración > Reglas" in r.text


@pytest.mark.bd
def test_no_reponer_reutiliza_una_regla_no_comprar_de_antes(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Regla de antes", "regladeantes@abasto.test")
    a1 = _sugerencias(cuentas, cab)["A1"]
    (antigua,) = cuentas.fila(
        "INSERT INTO abasto.politica_asignada (empresa_id, alcance, producto_id, modo, motivo) "
        "VALUES (%(e)s, 'producto', %(p)s, 'no_comprar', 'Ya no lo traemos') RETURNING id",
        e=empresa,
        p=a1["producto_id"],
    )
    ruta = f"/api/v1/productos/{a1['producto_id']}/no-reponer"
    (marca,) = cuentas.cliente.get(ruta, headers=cab).json()
    assert (marca["politica_id"], marca["motivo"], marca["desde"]) == (str(antigua), "Ya no lo traemos", None)
    _calcular(cuentas, cab)
    a1 = _sugerencias(cuentas, cab)["A1"]
    assert a1["cantidad_final"] == 0 and a1["no_reponer"]["motivo"] == "Ya no lo traemos"

    # Marcarla le agrega motivo y fecha a la misma regla, sin 409 y sin crear otra.
    r = cuentas.cliente.post(ruta, json={"motivo_codigo": "descontinuado_proveedor"}, headers=cab)
    assert r.status_code == 201, r.text
    (marca,) = cuentas.cliente.get(ruta, headers=cab).json()
    assert (marca["politica_id"], marca["motivo"]) == (str(antigua), "Descontinuado por el proveedor")
    assert cuentas.cliente.post(f"/api/v1/no-reponer/{antigua}/deshacer", headers=cab).status_code == 204


@pytest.mark.bd
def test_no_reponer_de_empresa_avisa_y_no_se_muestra_donde_manda_una_regla_de_sucursal(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Regla de sucursal", "reglasucursal@abasto.test")
    a1 = _sugerencias(cuentas, cab)["A1"]
    sucursal = cuentas.sucursal_principal(empresa)
    (nombre,) = cuentas.fila("SELECT nombre FROM abasto.sucursal WHERE id = %(s)s", s=sucursal)
    cuentas.ejecutar(
        "INSERT INTO abasto.politica_asignada (empresa_id, alcance, producto_id, sucursal_id, modo, motivo) "
        "VALUES (%(e)s, 'producto', %(p)s, %(s)s, 'minimo_maximo', 'Regla de la sucursal')",
        e=empresa,
        p=a1["producto_id"],
        s=sucursal,
    )
    ruta = f"/api/v1/productos/{a1['producto_id']}/no-reponer"
    r = cuentas.cliente.post(ruta, json={"motivo_codigo": "sale_de_linea"}, headers=cab)
    assert r.status_code == 201, r.text
    assert r.json()["aviso"].startswith(f"En {nombre} manda otra regla de este producto")
    (marca,) = cuentas.cliente.get(ruta, headers=cab).json()
    assert marca["aviso"] == r.json()["aviso"]
    # En esa sucursal manda la regla de la sucursal: la fila no lleva la etiqueta «No reponer».
    _calcular(cuentas, cab)
    a1 = _sugerencias(cuentas, cab)["A1"]
    assert a1["modo"] != "no_comprar" and a1["no_reponer"] is None


@pytest.mark.bd
def test_compra_calzada_va_a_su_linea_compromete_al_enviarse_y_se_entrega(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Calzadas", "calzadas@abasto.test")
    a1 = _sugerencias(cuentas, cab)["A1"]
    sucursal = str(cuentas.sucursal_principal(empresa))
    cuerpo = {
        "producto_id": a1["producto_id"],
        "sucursal_id": sucursal,
        "cantidad": "6",
        "referencia_cliente": "COT-1001",
        "necesita_para": str(HOY + timedelta(days=10)),
    }
    r = _post(cuentas, cab, "compras-calzadas", cuerpo)
    assert r.status_code == 201, r.text
    calzada = r.json()
    assert (calzada["estado"], calzada["estado_texto"], calzada["aviso"]) == ("en_orden", "En orden", None)

    # «Armar órdenes» rehace la reposición del borrador sin tocar la línea calzada.
    assert _post(cuentas, cab, "ordenes").status_code == 200
    lineas = _borrador_abasto(cuentas, empresa)
    assert sorted((str(t), float(c)) for _, t, c, _s in lineas if str(t) == "calzada") == [("calzada", 6.0)]
    orden_id = str(calzada["orden_compra_id"])
    detalle = _orden(cuentas, cab, orden_id)["detalle"]
    especial = next(x for x in detalle if x["tipo_linea"] == "calzada")
    assert especial["calzadas"][0]["referencia_cliente"] == "COT-1001" and especial["cantidad_sugerida"] is None
    # El documento del proveedor suma por producto y no lleva la referencia del cliente.
    excel = cuentas.cliente.get(f"/api/v1/ordenes/{orden_id}/excel", headers=cab)
    assert excel.status_code == 200 and b"COT-1001" not in excel.content

    # Mientras la orden no se envía, el motor no la ve: la reposición de A1 sigue en 48.
    _calcular(cuentas, cab)
    assert _sugerencias(cuentas, cab)["A1"]["cantidad_final"] == 48
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204
    assert _post(cuentas, cab, f"ordenes/{orden_id}/marcar_enviada", {"medio_envio": "pdf"}).status_code == 204
    _calcular(cuentas, cab)
    enviada = _sugerencias(cuentas, cab)["A1"]
    # Enviada: la calzada suma 6 al tránsito y 6 al comprometido; se anulan y la reposición normal no cambia.
    assert enviada["transito"] == 54

    r = cuentas.cliente.post(
        f"/api/v1/compras-calzadas/{calzada['id']}/entregada",
        json={"entregada_en": str(HOY)},
        headers=_con_revision(cuentas, "compra_calzada", calzada["id"], cab),
    )
    assert r.status_code == 200 and r.json()["estado"] == "entregada", r.text
    assert cuentas.cliente.get("/api/v1/compras-calzadas?estado=entregada", headers=cab).json()[0]["id"] == calzada["id"]


@pytest.mark.bd
def test_calzada_sin_proveedor_queda_por_agregar_y_anular_resta_del_borrador(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Calzada sin proveedor", "calzadasin@abasto.test")
    a1 = _sugerencias(cuentas, cab)["A1"]
    sucursal = str(cuentas.sucursal_principal(empresa))
    cuentas.ejecutar("UPDATE abasto.producto_proveedor SET es_principal = false WHERE producto_id = %(p)s", p=a1["producto_id"])
    cuerpo = {
        "producto_id": a1["producto_id"],
        "sucursal_id": sucursal,
        "cantidad": "2",
        "referencia_cliente": "NV-55",
        "necesita_para": str(HOY + timedelta(days=3)),
    }
    r = _post(cuentas, cab, "compras-calzadas", cuerpo)
    assert r.status_code == 201, r.text
    assert (r.json()["estado"], r.json()["estado_texto"]) == ("pendiente", "Por agregar")
    assert "no tiene proveedor principal" in r.json()["aviso"]
    cuentas.ejecutar("UPDATE abasto.producto_proveedor SET es_principal = true WHERE producto_id = %(p)s", p=a1["producto_id"])
    calzada_id = r.json()["id"]
    r = cuentas.cliente.post(
        f"/api/v1/compras-calzadas/{calzada_id}/agregar-a-orden",
        headers=_con_revision(cuentas, "compra_calzada", calzada_id, cab),
    )
    assert r.status_code == 200 and r.json()["estado"] == "en_orden", r.text
    r = cuentas.cliente.post(
        f"/api/v1/compras-calzadas/{calzada_id}/anular", headers=_con_revision(cuentas, "compra_calzada", calzada_id, cab)
    )
    assert r.status_code == 200 and r.json()["estado"] == "anulada", r.text
    assert [t for _, t, _c, _s in _borrador_abasto(cuentas, empresa) if t == "calzada"] == []


@pytest.mark.bd
def test_pedido_de_sucursal_ida_y_vuelta_con_avisos(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Pedidos sucursal", "pedidos@abasto.test")
    b1 = _sugerencias(cuentas, cab)["B1"]
    principal = cuentas.sucursal_principal(empresa)
    otra = cuentas.sucursal(empresa, "otra", "Otra")
    encargado = cuentas.persona("encargado.pedidos@abasto.test")
    cuentas.miembro(empresa, encargado, "encargado_sucursal", [principal])
    cab_e = cuentas.cabeceras(encargado, empresa)

    pedido = {"sucursal_id": str(principal), "producto_id": b1["producto_id"], "cantidad": "4", "motivo": "Lo piden en el mesón"}
    assert _post(cuentas, cab_e, "solicitudes-sucursal", {**pedido, "sucursal_id": str(otra)}).status_code in (403, 404)
    r = _post(cuentas, cab_e, "solicitudes-sucursal", pedido)
    assert r.status_code == 201, r.text
    creado = r.json()
    assert (creado["estado_texto"], creado["orden_numero"] is not None) == ("Esperando al comprador", True)
    fuera = _post(
        cuentas,
        cab_e,
        "solicitudes-sucursal",
        {"sucursal_id": str(principal), "texto_producto": "Guante talla M", "cantidad": "5", "motivo": "Clientes"},
    )
    assert fuera.status_code == 201 and fuera.json()["orden_compra_id"] is None
    avisos = cuentas.filas(
        "SELECT texto FROM abasto.notificacion WHERE empresa_id = %(e)s AND evento = 'solicitud.creada'", e=empresa
    )
    assert any("pide 4 de B1" in a[0] for a in avisos)

    # La orden no se manda a aprobar con el pedido sin revisar; el Encargado no resuelve.
    orden_id = str(creado["orden_compra_id"])
    r = _post(cuentas, cab, f"ordenes/{orden_id}/pedir_aprobacion")
    assert r.status_code == 422 and "pedidos de sucursal sin revisar" in r.text
    ruta = f"/api/v1/solicitudes-sucursal/{creado['id']}/resolver"
    sin_permiso = cuentas.cliente.post(
        ruta, json={"decision": "aceptar"}, headers=_con_revision(cuentas, "solicitud_sucursal", creado["id"], cab_e)
    )
    assert sin_permiso.status_code == 403
    r = cuentas.cliente.post(
        ruta,
        json={"decision": "aceptar", "cantidad": "6"},
        headers=_con_revision(cuentas, "solicitud_sucursal", creado["id"], cab),
    )
    assert r.status_code == 200 and r.json()["estado"] == "aceptada", r.text
    linea = next(x for x in _orden(cuentas, cab, orden_id)["detalle"] if x["tipo_linea"] == "pedido_sucursal")
    assert linea["cantidad"] == 6
    avisos = cuentas.filas(
        "SELECT texto FROM abasto.notificacion WHERE empresa_id = %(e)s AND evento = 'solicitud.resuelta'", e=empresa
    )
    assert any("aceptó tu pedido de 6 de B1" in a[0] for a in avisos)

    # Rechazar pide la respuesta, que llega a la sucursal.
    ruta_fuera = f"/api/v1/solicitudes-sucursal/{fuera.json()['id']}/resolver"
    cab_r = _con_revision(cuentas, "solicitud_sucursal", fuera.json()["id"], cab)
    assert cuentas.cliente.post(ruta_fuera, json={"decision": "rechazar"}, headers=cab_r).status_code == 422
    r = cuentas.cliente.post(ruta_fuera, json={"decision": "rechazar", "respuesta": "No lo trabajamos"}, headers=cab_r)
    assert r.status_code == 200 and r.json()["estado_texto"] == "Rechazado"
    propios = cuentas.cliente.get("/api/v1/solicitudes-sucursal", headers=cab_e).json()
    assert {p["estado"] for p in propios} == {"aceptada", "rechazada"}
    assert _post(cuentas, cab, f"ordenes/{orden_id}/pedir_aprobacion").status_code == 204


@pytest.mark.bd
def test_calzada_por_agregar_entra_sola_al_elegir_proveedor_principal(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Calzada reintento", "calzadareintento@abasto.test")
    a1 = _sugerencias(cuentas, cab)["A1"]
    sucursal = str(cuentas.sucursal_principal(empresa))
    proveedor = cuentas.valor(
        "SELECT proveedor_id FROM abasto.producto_proveedor WHERE producto_id = %(p)s AND es_principal", p=a1["producto_id"]
    )
    cuentas.ejecutar("UPDATE abasto.producto_proveedor SET es_principal = false WHERE producto_id = %(p)s", p=a1["producto_id"])
    cuerpo = {
        "producto_id": a1["producto_id"],
        "sucursal_id": sucursal,
        "cantidad": "3",
        "referencia_cliente": "COT-77",
        "necesita_para": str(HOY + timedelta(days=4)),
    }
    r = _post(cuentas, cab, "compras-calzadas", cuerpo)
    assert r.status_code == 201 and r.json()["estado"] == "pendiente", r.text
    calzada_id = r.json()["id"]

    # Elegir el proveedor principal en la ficha del producto la agrega sola al borrador.
    revision = cuentas.valor("SELECT revision FROM abasto.producto WHERE id = %(p)s", p=a1["producto_id"])
    r = cuentas.cliente.patch(
        f"/api/v1/productos/{a1['producto_id']}",
        json={"proveedor_id": str(proveedor)},
        headers={**cab, "If-Match": f'"{revision}"'},
    )
    assert r.status_code == 200, r.text
    estado = cuentas.valor("SELECT estado FROM abasto.compra_calzada WHERE id = %(c)s", c=calzada_id)
    assert estado == "en_orden"
    assert [float(c) for _, t, c, _s in _borrador_abasto(cuentas, empresa) if t == "calzada"] == [3.0]
