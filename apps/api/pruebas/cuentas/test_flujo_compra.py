"""El flujo de compra por HTTP sobre la base real: carga, cálculo, ajuste, orden, descargas y aislamiento entre empresas."""

import io
from datetime import timedelta
from typing import Any

import pytest
from cuentas.caso_a1 import AYER, caso_a1, permitir_historia_corta_de
from openpyxl import Workbook, load_workbook


def _xlsx(encabezados: list[str], filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.append(encabezados)
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _subir(cuentas: Any, cab: dict[str, str], tipo: str, contenido: bytes) -> Any:
    r = cuentas.cliente.post(f"/api/v1/cargas/{tipo}", content=contenido, headers=cab)
    assert r.status_code == 200, r.text
    return r.json()


def _empresa_con_datos(cuentas: Any, nombre: str, correo: str) -> Any:
    persona = cuentas.persona(correo)
    empresa = cuentas.empresa(persona, nombre)
    cuentas.ver_historial_completo(empresa)  # ventas de marzo de 2026: más atrás que los 3 meses que muestra Gratis
    cab = cuentas.cabeceras(persona, empresa)
    filas_proveedor = [["PV1", "Proveedor Uno", 9, 24, 12]]
    proveedores = _xlsx(["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo"], filas_proveedor)
    assert _subir(cuentas, cab, "proveedores", proveedores)["aceptada"]
    productos = _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], [["A1", "Producto A", 1000, "PV1"]])
    assert _subir(cuentas, cab, "productos", productos)["aceptada"]
    # 10 días alternando 3 y 5: DD 4, σ 1,054093 (el mismo caso de test_reposicion.py).
    ventas = [["A1", "", AYER - timedelta(days=i), 3 if i % 2 == 0 else 5] for i in range(10)]
    assert _subir(cuentas, cab, "ventas", _xlsx(["Producto", "Local", "Fecha", "Unidades"], ventas))["aceptada"]
    permitir_historia_corta_de(cuentas, cab)  # 10 días de ventas: ver caso_a1.HISTORIA_CORTA_PERMITIDA
    assert _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], [["A1", 30, AYER]]))["aceptada"]
    return cab


def _calcular(cuentas: Any, cab: dict[str, str]) -> None:
    r = cuentas.cliente.post("/api/v1/calculos", json={"dias_recientes": 10, "dias_cobertura": 7}, headers=cab)
    assert r.status_code == 200, r.text


@pytest.mark.bd
def test_errores_por_fila_y_nada_se_guarda(cuentas: Any) -> None:
    persona = cuentas.persona("errores@abasto.test")
    cab = cuentas.cabeceras(persona, cuentas.empresa(persona, "Errores"))
    malo = _xlsx(["Código proveedor", "Nombre", "Plazo"], [["P1", "Uno", 5], ["P2", "", "pronto"], ["P1", "Otra vez", 3]])
    r = _subir(cuentas, cab, "proveedores", malo)
    assert not r["aceptada"]
    assert r["filas_guardadas"] == 0
    textos = [(e["fila"], e["mensaje"]) for e in r["errores"]]
    assert (3, "Falta Nombre.") in textos
    assert (3, "Plazo (días): «pronto» no es un número.") in textos
    assert (4, "El código P1 ya viene en la fila 2.") in textos
    assert cuentas.cliente.get("/api/v1/cargas/resumen", headers=cab).json()["proveedores"] == 0
    assert "no se pudo abrir" in _subir(cuentas, cab, "ventas", b"no soy excel")["errores"][0]["mensaje"]


@pytest.mark.bd
def test_flujo_completo_con_numeros_a_mano(cuentas: Any) -> None:
    cab = _empresa_con_datos(cuentas, "Flujo", "flujo@abasto.test")
    _calcular(cuentas, cab)
    fila = cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"][0]
    esperado = caso_a1(cuentas)  # 03: días hábiles, S = DD × (R + L) sin colchón con menos de 2 meses
    assert (esperado.dd, esperado.plazo, esperado.compra) == (5, 7, 36)  # la fecha fija de AYER (caso_a1.py)
    assert fila["dd"] == pytest.approx(esperado.dd, abs=1e-4)
    assert (fila["sugerido"], fila["es_riesgo_quiebre"]) == (esperado.compra, True)
    assert fila["punto_pedido"] is None  # periódico (R,S): sin punto de pedido (RF-MOT-070.CA4)
    assert fila["plazo_dias_habiles"] == esperado.plazo
    assert any(f"→ {esperado.compra:g} unidades" in paso for paso in fila["explicacion"])

    r = cuentas.cliente.post(f"/api/v1/sugerencias/{fila['id']}/ajuste", json={"cantidad": "60", "motivo": "Oferta"}, headers=cab)
    assert r.status_code == 204, r.text
    r = cuentas.cliente.post("/api/v1/ordenes", headers=cab)
    orden_id = r.json()["ordenes"][0]
    detalle = cuentas.cliente.get(f"/api/v1/ordenes/{orden_id}", headers=cab).json()
    assert (detalle["orden"]["estado"], detalle["orden"]["monto_total_clp"]) == ("borrador", 60000)
    assert detalle["detalle"][0]["motivo_cambio"] == "Oferta"

    excel = cuentas.cliente.get(f"/api/v1/ordenes/{orden_id}/excel", headers=cab)
    celdas = [c for fila_x in load_workbook(io.BytesIO(excel.content)).active.iter_rows(values_only=True) for c in fila_x]
    assert 60000 in celdas
    pdf = cuentas.cliente.get(f"/api/v1/ordenes/{orden_id}/pdf", headers=cab)
    assert pdf.content.startswith(b"%PDF-1.4")
    assert b"$60.000" in pdf.content

    assert cuentas.cliente.post(f"/api/v1/ordenes/{orden_id}/marcar_enviada", headers=cab).status_code == 409  # sin aprobar
    assert cuentas.cliente.post(f"/api/v1/ordenes/{orden_id}/aprobar", headers=cab).status_code == 204
    assert cuentas.cliente.post(f"/api/v1/ordenes/{orden_id}/marcar_enviada", headers=cab).status_code == 204
    assert cuentas.cliente.post(f"/api/v1/ordenes/{orden_id}/marcar_enviada", headers=cab).status_code == 409
    # Lo enviado queda en tránsito: 30 + 60 ya supera el punto de reorden y no se vuelve a sugerir.
    _calcular(cuentas, cab)
    fila = cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"][0]
    assert (fila["transito"], fila["sugerido"]) == (60, 0)


@pytest.mark.bd
def test_volver_a_armar_con_seleccion_actualiza_la_misma_linea(cuentas: Any) -> None:
    """Armar dos veces la misma sugerencia deja una sola línea en el mismo borrador, con la cantidad nueva."""
    cab = _empresa_con_datos(cuentas, "Reamar", "rearmar@abasto.test")
    _calcular(cuentas, cab)
    fila = cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"][0]
    seleccion = {"sugerencia_ids": [fila["id"]]}
    primera = cuentas.cliente.post("/api/v1/ordenes", json=seleccion, headers=cab)
    assert primera.status_code == 200, primera.text
    orden_id = primera.json()["ordenes"][0]
    r = cuentas.cliente.post(f"/api/v1/sugerencias/{fila['id']}/ajuste", json={"cantidad": "60", "motivo": "Oferta"}, headers=cab)
    assert r.status_code == 204, r.text
    segunda = cuentas.cliente.post("/api/v1/ordenes", json=seleccion, headers=cab)
    assert segunda.status_code == 200, segunda.text
    assert segunda.json()["ordenes"] == [orden_id]
    detalle = cuentas.cliente.get(f"/api/v1/ordenes/{orden_id}", headers=cab).json()
    assert len(detalle["detalle"]) == 1
    assert detalle["detalle"][0]["motivo_cambio"] == "Oferta"
    assert detalle["orden"]["monto_total_clp"] == 60000


@pytest.mark.bd
def test_una_empresa_no_ve_ni_toca_datos_de_otra(cuentas: Any) -> None:
    cab_a = _empresa_con_datos(cuentas, "Empresa A", "a@abasto.test")
    _calcular(cuentas, cab_a)
    sugerencia = cuentas.cliente.get("/api/v1/sugerencias", headers=cab_a).json()["sugerencias"][0]
    orden_id = cuentas.cliente.post("/api/v1/ordenes", headers=cab_a).json()["ordenes"][0]

    persona_b = cuentas.persona("b@abasto.test")
    cab_b = cuentas.cabeceras(persona_b, cuentas.empresa(persona_b, "Empresa B"))
    resumen = cuentas.cliente.get("/api/v1/cargas/resumen", headers=cab_b).json()
    assert (resumen["empresa"], resumen["productos"], resumen["ventas"], resumen["stock"]) == ("Empresa B", 0, 0, 0)
    assert cuentas.cliente.get("/api/v1/sugerencias", headers=cab_b).json() == {"corrida": None, "sugerencias": []}
    assert cuentas.cliente.get("/api/v1/ordenes", headers=cab_b).json() == []
    for metodo, ruta, cuerpo in (
        ("GET", f"/api/v1/ordenes/{orden_id}", None),
        ("GET", f"/api/v1/ordenes/{orden_id}/pdf", None),
        ("POST", f"/api/v1/ordenes/{orden_id}/aprobar", None),
        ("POST", f"/api/v1/ordenes/{orden_id}/marcar_enviada", None),
        ("POST", f"/api/v1/sugerencias/{sugerencia['id']}/ajuste", {"cantidad": "1", "motivo": "Intruso"}),
    ):
        assert cuentas.cliente.request(metodo, ruta, json=cuerpo, headers=cab_b).status_code == 404
    # El mismo código de producto puede existir en las dos empresas sin chocar.
    plantilla = _xlsx(["Código producto", "Descripción", "Costo unitario"], [["A1", "De B", 5]])
    assert _subir(cuentas, cab_b, "productos", plantilla)["aceptada"]
    assert cuentas.cliente.get(f"/api/v1/ordenes/{orden_id}", headers=cab_a).json()["orden"]["estado"] == "borrador"
