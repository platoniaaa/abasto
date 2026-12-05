"""OC en formato para tu sistema por la API (bloque 5): una OC, varias en un lote y el formato de la empresa.

- Solo se bajan las OC aprobadas o que siguieron su camino; borrador, por aprobar y anulada dan 409 con su texto.
- Montos y cantidades salen tal cual de la OC: los mismos de la pantalla y del Excel (RNF-COM-001).
- Si falta el RUT del proveedor o el código del producto en el proveedor, la línea sale igual con aviso.
- Cada descarga queda en la auditoría (`exportacion.generada`, tipo `oc_para_sistema`, con la IP).
- El lote excluye las importadas desde el sistema del cliente y valida el rango (hasta 3 meses).
- El formato lo cambia el Administrador con If-Match; un Comprador recibe 403; `null` vuelve a la plantilla de Chile.
- El soporte no baja OC para el sistema (ni con lectura y escritura) y una sola OC también cuenta en la tasa de exportaciones.
"""

import csv
import io
import json
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from cuentas.test_anular_orden import YA_NO, _anular
from cuentas.test_ciclo_orden import HOY, _empresa, _orden, _post
from cuentas.test_flujo_compra import _subir, _xlsx
from openpyxl import load_workbook

from abasto_api.compras import formato_sistema
from abasto_api.compras.formato_sistema import AVISO_SIN_CODIGO_PROVEEDOR, AVISO_SIN_RUT

_SIN_DATOS = f"{AVISO_SIN_RUT} · {AVISO_SIN_CODIGO_PROVEEDOR}"


def _ordenes(cuentas: Any, cab: dict[str, str]) -> dict[str, str]:
    """Las dos OC de la empresa de prueba, por el código de su producto (A1 de Proveedor Uno, B1 de Proveedor Dos)."""
    ordenes = _post(cuentas, cab, "ordenes").json()["ordenes"]
    return {_orden(cuentas, cab, o)["detalle"][0]["codigo"]: str(o) for o in ordenes}


def _aprobar(cuentas: Any, cab: dict[str, str], orden_id: str) -> None:
    assert _post(cuentas, cab, f"ordenes/{orden_id}/aprobar").status_code == 204


def _bajar(cuentas: Any, cab: dict[str, str], ruta: str, **parametros: Any) -> Any:
    return cuentas.cliente.get(f"/api/v1/{ruta}", params=parametros, headers=cab)


def _csv(respuesta: Any, separador: str = ";") -> list[list[str]]:
    texto = respuesta.content.decode("utf-8")
    assert texto.startswith("﻿") and "\r\n" in texto
    return list(csv.reader(io.StringIO(texto[1:]), delimiter=separador))


def _descargas(cuentas: Any, empresa: UUID) -> list[Any]:
    return [
        a for a in cuentas.auditoria(empresa) if a.accion == "exportacion.generada" and a.detalle.get("tipo") == "oc_para_sistema"
    ]


@pytest.mark.bd
def test_una_oc_aprobada_sale_para_tu_sistema_con_los_montos_de_la_oc(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Para Sistema Uno", "sistema1@abasto.test")
    ordenes = _ordenes(cuentas, cab)
    orden_id = ordenes["A1"]

    r = _bajar(cuentas, cab, f"ordenes/{orden_id}/sistema", formato="csv")
    assert r.status_code == 409 and r.json()["error"]["mensaje"] == "Esta OC todavía no está aprobada."
    assert _post(cuentas, cab, f"ordenes/{orden_id}/pedir_aprobacion").status_code == 204
    assert _bajar(cuentas, cab, f"ordenes/{orden_id}/sistema").status_code == 409
    _aprobar(cuentas, cab, orden_id)

    detalle = _orden(cuentas, cab, orden_id)
    numero, linea = detalle["orden"]["numero"], detalle["detalle"][0]
    r = _bajar(cuentas, cab, f"ordenes/{orden_id}/sistema", formato="csv")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/csv")
    assert r.headers["cache-control"] == "no-store"
    assert f'filename="oc_{numero}_para_tu_sistema.csv"' in r.headers["content-disposition"]
    encabezado, *filas = _csv(r)
    assert encabezado[:3] == ["N° OC", "Fecha OC", "Código sucursal"]
    assert len(filas) == len(detalle["detalle"]) == 1
    fila = dict(zip(encabezado, filas[0], strict=True))
    assert fila["N° OC"] == str(numero)
    assert fila["Fecha OC"] == HOY.strftime("%d-%m-%Y")
    assert fila["Código producto"] == "A1" and fila["Código proveedor"] == "PV1" and fila["Proveedor"] == "Proveedor Uno"
    # Los mismos montos de la pantalla y del Excel de la OC (RNF-COM-001), sin recalcular.
    assert fila["Cantidad"] == "48" and float(linea["cantidad"]) == 48
    assert fila["Precio unitario neto"] == f"{float(linea['costo_unitario_clp']):g}".replace(".", ",")
    assert fila["Total neto"] == f"{float(linea['monto_linea_clp']):g}".replace(".", ",")
    excel = load_workbook(io.BytesIO(_bajar(cuentas, cab, f"ordenes/{orden_id}/excel").content)).active
    assert excel is not None
    fila_excel = next(f for f in excel.iter_rows(values_only=True) if f[0] == "A1")
    assert (fila_excel[2], fila_excel[3], fila_excel[4]) == (
        48,
        float(linea["costo_unitario_clp"]),
        float(linea["monto_linea_clp"]),
    )
    # Sin RUT del proveedor ni código del producto en el proveedor: la línea sale igual, con aviso.
    assert fila["RUT proveedor"] == "" and fila["Código del producto en el proveedor"] == ""
    assert fila["Aviso"] == _SIN_DATOS

    (registro,) = _descargas(cuentas, empresa)
    assert registro.entidad == "orden_compra" and str(registro.entidad_id) == orden_id
    assert {k: registro.detalle[k] for k in ("formato", "ordenes", "lineas", "avisos")} == {
        "formato": "csv",
        "ordenes": 1,
        "lineas": 1,
        "avisos": 1,
    }
    assert "ip_origen" in registro.detalle

    # Con el RUT en la ficha y el código en el proveedor, el aviso desaparece.
    proveedor = cuentas.valor("SELECT proveedor_id FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id)
    revision = cuentas.valor("SELECT revision FROM abasto.proveedor WHERE id = %(p)s", p=proveedor)
    r = cuentas.cliente.patch(
        f"/api/v1/proveedores/{proveedor}", json={"rut": "76.123.451-k"}, headers={**cab, "If-Match": f'"{revision}"'}
    )
    assert r.status_code == 200, r.text
    assert r.json()["rut"] == "76123451-K"
    malo = cuentas.cliente.patch(
        f"/api/v1/proveedores/{proveedor}", json={"rut": "76123451-0"}, headers={**cab, "If-Match": f'"{r.json()["revision"]}"'}
    )
    assert malo.status_code == 422 and malo.json()["error"]["mensaje"] == "Revisa el RUT: no es válido."
    cuentas.ejecutar(
        "UPDATE abasto.producto_proveedor SET codigo_proveedor = 'FD-9' WHERE proveedor_id = %(p)s AND eliminado_en IS NULL",
        p=proveedor,
    )
    encabezado, *filas = _csv(_bajar(cuentas, cab, f"ordenes/{orden_id}/sistema"))
    fila = dict(zip(encabezado, filas[0], strict=True))
    assert (fila["RUT proveedor"], fila["Código del producto en el proveedor"], fila["Aviso"]) == ("76123451-K", "FD-9", "")

    documento = json.loads(_bajar(cuentas, cab, f"ordenes/{orden_id}/sistema", formato="json").content)
    (oc,) = documento["ordenes"]
    assert oc["numero_oc"] == numero and oc["fecha_oc"] == HOY.isoformat()
    assert oc["proveedor"] == {"rut": "76123451-K", "codigo": "PV1", "nombre": "Proveedor Uno"}
    assert oc["lineas"][0]["cantidad"] == "48" and oc["lineas"][0]["codigo_proveedor"] == "FD-9"
    libro = load_workbook(io.BytesIO(_bajar(cuentas, cab, f"ordenes/{orden_id}/sistema", formato="xlsx").content))
    assert libro.sheetnames == ["Órdenes", "Avisos"]
    assert libro["Avisos"]["A1"].value == "Todas las líneas salieron completas."
    assert len(_descargas(cuentas, empresa)) == 4


@pytest.mark.bd
def test_una_oc_anulada_no_se_baja(cuentas: Any) -> None:
    _, cab = _empresa(cuentas, "Para Sistema Dos", "sistema2@abasto.test")
    orden_id = _ordenes(cuentas, cab)["B1"]
    _aprobar(cuentas, cab, orden_id)
    assert _anular(cuentas, cab, orden_id, YA_NO).status_code == 204
    r = _bajar(cuentas, cab, f"ordenes/{orden_id}/sistema", formato="xlsx")
    assert r.status_code == 409 and r.json()["error"]["mensaje"] == "Esta OC está anulada."


@pytest.mark.bd
def test_el_lote_junta_las_aprobadas_del_rango_sin_las_importadas(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Para Sistema Tres", "sistema3@abasto.test")
    rango = {"desde": (HOY - timedelta(days=5)).isoformat(), "hasta": HOY.isoformat()}
    r = _bajar(cuentas, cab, "ordenes/sistema", **rango)
    assert r.status_code == 404 and r.json()["error"]["mensaje"] == "No hay órdenes aprobadas en ese rango."

    ordenes = _ordenes(cuentas, cab)
    for orden_id in ordenes.values():
        _aprobar(cuentas, cab, orden_id)
    assert _post(cuentas, cab, f"ordenes/{ordenes['B1']}/marcar_enviada", {"medio_envio": "pdf"}).status_code == 204

    r = _bajar(cuentas, cab, "ordenes/sistema", formato="csv", **rango)
    assert r.status_code == 200, r.text
    assert r.headers["cache-control"] == "no-store"
    assert f'filename="ordenes_compra_{rango["desde"]}_{rango["hasta"]}.csv"' in r.headers["content-disposition"]
    _, *filas = _csv(r)
    assert sorted(f[7] for f in filas) == ["A1", "B1"]

    proveedor_b = cuentas.valor("SELECT proveedor_id FROM abasto.orden_compra WHERE id = %(o)s", o=ordenes["B1"])
    _, *filas = _csv(_bajar(cuentas, cab, "ordenes/sistema", proveedor_id=str(proveedor_b), **rango))
    assert [f[7] for f in filas] == ["B1"]

    # Una OC importada desde el sistema del cliente no vuelve en el lote (se duplicaría al cargarla).
    cuentas.ejecutar("UPDATE abasto.orden_compra SET origen = 'externa' WHERE id = %(o)s", o=ordenes["A1"])
    _, *filas = _csv(_bajar(cuentas, cab, "ordenes/sistema", **rango))
    assert [f[7] for f in filas] == ["B1"]
    assert _bajar(cuentas, cab, f"ordenes/{ordenes['A1']}/sistema").status_code == 200  # sola, sí

    (registro, *_) = [d for d in _descargas(cuentas, empresa) if d.entidad_id is None]
    assert registro.detalle["filtros"] == {**rango, "sucursal_id": None, "proveedor_id": None}
    assert registro.detalle["ordenes"] == 2 and "ip_origen" in registro.detalle

    largo = _bajar(cuentas, cab, "ordenes/sistema", desde=(HOY - timedelta(days=92)).isoformat(), hasta=HOY.isoformat())
    assert largo.status_code == 422 and largo.json()["error"]["mensaje"] == "El rango máximo es de 3 meses."
    al_reves = _bajar(cuentas, cab, "ordenes/sistema", desde=HOY.isoformat(), hasta=(HOY - timedelta(days=1)).isoformat())
    assert al_reves.status_code == 422
    assert al_reves.json()["error"]["mensaje"] == "La fecha de inicio debe ser anterior a la de término."

    # El Encargado de una sucursal sin órdenes: vacío, y el texto dice por qué.
    otra = cuentas.sucursal(empresa, "S2", "Sucursal Dos")
    encargado = cuentas.persona("sistema3.encargado@abasto.test")
    cuentas.miembro(empresa, encargado, "encargado_sucursal", [otra])
    r = _bajar(cuentas, cuentas.cabeceras(encargado, empresa), "ordenes/sistema", **rango)
    assert r.status_code == 404
    assert r.json()["error"]["mensaje"] == "No hay órdenes aprobadas en ese rango (solo se buscan las de tus sucursales)."


@pytest.mark.bd
def test_el_soporte_no_baja_y_una_oc_sola_cuenta_en_la_tasa(cuentas: Any) -> None:
    """00 §9 «Descargar OC para su sistema»: No para el soporte; 06 RF-SEG-016.CA7: cuenta en la tasa de una o de varias."""
    empresa, cab = _empresa(cuentas, "Para Sistema Cinco", "sistema5@abasto.test")
    orden_id = _ordenes(cuentas, cab)["A1"]
    _aprobar(cuentas, cab, orden_id)

    fundador = cuentas.persona("sistema5.fundador@abasto.test", "Fundador", super_admin=True)
    for alcance in ("lectura", "lectura_escritura"):
        acceso = cuentas._acceso_de_soporte(fundador, empresa, alcance)
        soporte = {**cuentas.cabeceras(fundador), "X-Abasto-Acceso-Soporte": str(acceso)}
        assert _bajar(cuentas, soporte, f"ordenes/{orden_id}/sistema").status_code == 403
        rango = {"desde": HOY.isoformat(), "hasta": HOY.isoformat()}
        assert _bajar(cuentas, soporte, "ordenes/sistema", **rango).status_code == 403
        # Una empresa tiene un solo acceso de soporte abierto (uq_acceso_soporte_abierto): se cierra antes de abrir el otro.
        cuentas.ejecutar("UPDATE abasto.acceso_soporte SET estado = 'revocado', terminado_en = now() WHERE id = %(a)s", a=acceso)
    assert _descargas(cuentas, empresa) == []

    cuentas.fijar_configuracion("tasa_exportaciones_por_hora", 1)
    assert _bajar(cuentas, cab, f"ordenes/{orden_id}/sistema").status_code == 200
    r = _bajar(cuentas, cab, f"ordenes/{orden_id}/sistema", formato="xlsx")
    assert r.status_code == 429, r.text
    assert len(_descargas(cuentas, empresa)) == 1


@pytest.mark.bd
def test_si_el_archivo_falla_no_queda_una_descarga_en_la_auditoria(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """El archivo se arma antes de auditar, en la misma transacción: si falla, no queda registrada una descarga que no hubo."""
    empresa, cab = _empresa(cuentas, "Para Sistema Seis", "sistema6@abasto.test")
    orden_id = _ordenes(cuentas, cab)["A1"]
    _aprobar(cuentas, cab, orden_id)

    def falla(*_: Any, **__: Any) -> bytes:
        raise RuntimeError("archivo de prueba que falla")

    monkeypatch.setattr(formato_sistema, "archivo", falla)
    # El cliente de pruebas relanza los errores no previstos; aquí se quiere ver el 500 que recibe la persona.
    r = cuentas.cliente_sin_relanzar.get(f"/api/v1/ordenes/{orden_id}/sistema", params={"formato": "xlsx"}, headers=cab)
    assert r.status_code == 500
    assert _descargas(cuentas, empresa) == []
    monkeypatch.undo()
    assert _bajar(cuentas, cab, f"ordenes/{orden_id}/sistema", formato="xlsx").status_code == 200
    assert len(_descargas(cuentas, empresa)) == 1


@pytest.mark.bd
def test_el_formato_lo_cambia_el_administrador_con_if_match(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Para Sistema Cuatro", "sistema4@abasto.test")
    r = cuentas.cliente.get("/api/v1/empresa/formato-oc", headers=cab)
    assert r.status_code == 200, r.text
    inicial = r.json()
    assert inicial["es_por_defecto"] is True and inicial["formato"]["separador"] == ";"
    assert r.headers["etag"] == f'"{inicial["revision"]}"'
    generica = inicial["plantillas"]["generica"]

    comprador = cuentas.persona("sistema4.comprador@abasto.test")
    cuentas.miembro(empresa, comprador, "comprador")
    cab_comprador = cuentas.cabeceras(comprador, empresa)
    assert cuentas.cliente.get("/api/v1/empresa/formato-oc", headers=cab_comprador).status_code == 403
    r = cuentas.cliente.put(
        "/api/v1/empresa/formato-oc",
        json={"formato": generica},
        headers={**cab_comprador, "If-Match": f'"{inicial["revision"]}"'},
    )
    assert r.status_code == 403

    viejo = {**cab, "If-Match": f'"{inicial["revision"] + 5}"'}
    r = cuentas.cliente.put("/api/v1/empresa/formato-oc", json={"formato": generica}, headers=viejo)
    assert r.status_code == 412
    assert r.json()["error"]["mensaje"] == "Otra persona cambió este formato recién. Revisa y vuelve a guardar."

    vigente = {**cab, "If-Match": f'"{inicial["revision"]}"'}
    coma_y_coma = {**generica, "separador_decimal": ","}
    r = cuentas.cliente.put("/api/v1/empresa/formato-oc", json={"formato": coma_y_coma}, headers=vigente)
    assert r.status_code == 422
    assert r.json()["error"]["mensaje"] == "Si separas las columnas con coma, los decimales deben ir con punto."
    sin_aviso = {**generica, "columnas": [c for c in generica["columnas"] if c["clave"] != "aviso"]}
    r = cuentas.cliente.put("/api/v1/empresa/formato-oc", json={"formato": sin_aviso}, headers=vigente)
    assert r.status_code == 422
    assert r.json()["error"]["mensaje"] == "Faltan columnas: N° OC, Código producto, Cantidad y Aviso siempre van en el archivo."
    repetidos = {
        **generica,
        "columnas": [
            {**c, "nombre": "codigo"} if c["clave"] in {"producto_codigo", "codigo_proveedor"} else c
            for c in generica["columnas"]
        ],
    }
    r = cuentas.cliente.put("/api/v1/empresa/formato-oc", json={"formato": repetidos}, headers=vigente)
    assert r.status_code == 422 and r.json()["error"]["mensaje"].startswith("Dos columnas se llaman «codigo»")

    r = cuentas.cliente.put("/api/v1/empresa/formato-oc", json={"formato": generica}, headers=vigente)
    assert r.status_code == 200, r.text
    assert r.json()["es_por_defecto"] is False and r.json()["revision"] == inicial["revision"] + 1
    (registro,) = [
        a
        for a in cuentas.auditoria(empresa)
        if a.accion == "empresa.datos_actualizados" and "formato_oc_sistema" in (a.despues or {})
    ]
    assert registro.despues["formato_oc_sistema"]["separador"] == ","

    # Las descargas usan el formato nuevo.
    orden_id = _ordenes(cuentas, cab)["A1"]
    _aprobar(cuentas, cab, orden_id)
    encabezado, *_ = _csv(_bajar(cuentas, cab, f"ordenes/{orden_id}/sistema"), separador=",")
    assert encabezado[:2] == ["numero_oc", "fecha_oc"]

    r = cuentas.cliente.put(
        "/api/v1/empresa/formato-oc", json={"formato": None}, headers={**cab, "If-Match": f'"{r.json()["revision"]}"'}
    )
    assert r.status_code == 200 and r.json()["es_por_defecto"] is True
    assert r.json()["formato"] == inicial["plantillas"]["chile"]


@pytest.mark.bd
def test_las_planillas_cargan_el_rut_y_el_codigo_en_el_proveedor(cuentas: Any) -> None:
    persona = cuentas.persona("sistema5@abasto.test")
    empresa = cuentas.empresa(persona, "Para Sistema Cinco")
    cab = cuentas.cabeceras(persona, empresa)
    proveedores = _xlsx(
        ["Código", "RUT", "Nombre", "Plazo"], [["PV1", "76.123.451-k", "Proveedor Uno", 5], ["PV2", None, "Proveedor Dos", 3]]
    )
    assert _subir(cuentas, cab, "proveedores", proveedores)["aceptada"]
    solo_rut = _xlsx(["RUT", "Nombre", "Plazo"], [["77.654.321-7", "Proveedor Tres", 4]])
    assert _subir(cuentas, cab, "proveedores", solo_rut)["aceptada"]
    assert cuentas.filas("SELECT codigo, rut FROM abasto.proveedor WHERE empresa_id = %(e)s ORDER BY codigo", e=empresa) == [
        ("77.654.321-7", "77654321-7"),
        ("PV1", "76123451-K"),
        ("PV2", None),
    ]
    productos = _xlsx(
        ["Código producto", "Descripción", "Costo", "Proveedor", "Código en el proveedor"],
        [["A1", "Producto A", 1000, "PV1", "FD-9"], ["B1", "Producto B", 500, "PV2", None]],
    )
    assert _subir(cuentas, cab, "productos", productos)["aceptada"]
    consulta = (
        "SELECT p.codigo, pp.codigo_proveedor FROM abasto.producto_proveedor pp JOIN abasto.producto p ON p.id = pp.producto_id "
        "WHERE pp.empresa_id = %(e)s ORDER BY p.codigo"
    )
    assert cuentas.filas(consulta, e=empresa) == [("A1", "FD-9"), ("B1", None)]
    # Sin la columna, el código en el proveedor se queda.
    sin_columna = _xlsx(["Código producto", "Descripción", "Costo", "Proveedor"], [["A1", "Producto A", 1100, "PV1"]])
    assert _subir(cuentas, cab, "productos", sin_columna)["aceptada"]
    assert cuentas.filas(consulta, e=empresa)[0] == ("A1", "FD-9")
