"""Quitar el ejemplo de la empresa por HTTP (`POST /api/v1/cargas/ejemplo/quitar`, paquete «Ejemplo y datos»).

El ejemplo es lo que tiene código `EJEMPLO-` (apps/web/src/lib/ejemplo/marca.ts). Se carga con las mismas rutas que usa la web,
junto con datos propios de la misma empresa (código `PV1` y `A1`), se calcula y se arma la orden, y se quita: lo del ejemplo
desaparece y lo propio queda igual. Datos sintéticos.
"""

import io
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from cuentas.caso_a1 import AYER, permitir_historia_corta_de
from openpyxl import Workbook

RUTA = "/api/v1/cargas/ejemplo/quitar"
EJEMPLO = ("EJEMPLO-F001", "EJEMPLO-F002")


def _xlsx(encabezados: list[str], filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.append(encabezados)
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _subir(cuentas: Any, cab: dict[str, str], tipo: str, contenido: bytes) -> None:
    r = cuentas.cliente.post(f"/api/v1/cargas/{tipo}", content=contenido, headers=cab)
    assert r.status_code == 200 and r.json()["aceptada"], r.text


def _empresa(cuentas: Any, correo: str, *, propios: bool) -> tuple[dict[str, str], UUID]:
    """Una empresa con el ejemplo (dos productos de `EJEMPLO-FP1`) y, con `propios`, el producto `A1` de `PV1`; ya calculada."""
    persona = cuentas.persona(correo)
    empresa = cuentas.empresa(persona, f"Empresa {correo.split('@')[0]}")
    cuentas.ver_historial_completo(empresa)
    cab = cuentas.cabeceras(persona, empresa)
    proveedores = [["EJEMPLO-FP1", "Proveedor de ejemplo", 9, 1, 1]] + ([["PV1", "Proveedor propio", 9, 1, 1]] if propios else [])
    _subir(cuentas, cab, "proveedores", _xlsx(["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo"], proveedores))
    productos = [[c, f"Producto {c}", 1000, "EJEMPLO-FP1"] for c in EJEMPLO] + ([["A1", "Propio", 500, "PV1"]] if propios else [])
    _subir(cuentas, cab, "productos", _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], productos))
    codigos = [p[0] for p in productos]
    ventas = [[c, "", AYER - timedelta(days=i), 3 if i % 2 == 0 else 5] for c in codigos for i in range(10)]
    _subir(cuentas, cab, "ventas", _xlsx(["Producto", "Local", "Fecha", "Unidades"], ventas))
    permitir_historia_corta_de(cuentas, cab)
    _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], [[c, 1, AYER] for c in codigos]))
    r = cuentas.cliente.post("/api/v1/calculos", json={"dias_recientes": 10, "dias_cobertura": 7}, headers=cab)
    assert r.status_code == 200, r.text
    return cab, empresa


def _conteo(cuentas: Any, empresa: UUID, tabla: str, donde: str = "true") -> int:
    return int(cuentas.valor(f"SELECT count(*) FROM abasto.{tabla} WHERE empresa_id = %(e)s AND {donde}", e=empresa))  # noqa: S608


def _huella(cuentas: Any, empresa: UUID) -> dict[str, int]:
    tablas = ("venta", "foto_stock", "corrida_motor", "resultado_motor", "ajuste_manual", "orden_compra", "orden_compra_linea")
    huella = {t: _conteo(cuentas, empresa, t) for t in tablas}
    for t in ("producto", "proveedor", "producto_proveedor"):
        huella[t] = _conteo(cuentas, empresa, t, "eliminado_en IS NULL")
    return huella


def _ajustar_y_armar(cuentas: Any, cab: dict[str, str]) -> list[str]:
    sugerencias = cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]
    del_ejemplo = next(s for s in sugerencias if s["codigo"].startswith("EJEMPLO-"))
    r = cuentas.cliente.post(
        f"/api/v1/sugerencias/{del_ejemplo['id']}/ajuste", json={"cantidad": "9", "motivo": "Prueba"}, headers=cab
    )
    assert r.status_code == 204, r.text
    r = cuentas.cliente.post("/api/v1/ordenes", headers=cab)
    assert r.status_code == 200, r.text
    return list(r.json()["ordenes"])


@pytest.mark.bd
def test_quita_el_ejemplo_y_deja_lo_propio(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "mixta@abasto.test", propios=True)
    assert len(_ajustar_y_armar(cuentas, cab)) == 2  # una orden borrador por proveedor: la del ejemplo y la propia
    propia = cuentas.fila(
        "SELECT o.id, o.corrida_id FROM abasto.orden_compra o JOIN abasto.proveedor pv ON pv.id = o.proveedor_id "
        "WHERE o.empresa_id = %(e)s AND pv.codigo = 'PV1'",
        e=empresa,
    )

    r = cuentas.cliente.post(RUTA, headers=cab)
    assert r.status_code == 204, r.text

    resumen = cuentas.cliente.get("/api/v1/cargas/resumen", headers=cab).json()
    assert (resumen["proveedores"], resumen["productos"], resumen["ventas"], resumen["stock"]) == (1, 1, 10, 1)
    productos = cuentas.cliente.get("/api/v1/productos", headers=cab).json()["datos"]
    assert [p["codigo"] for p in productos] == ["A1"]
    assert [p["codigo"] for p in cuentas.cliente.get("/api/v1/proveedores", headers=cab).json()] == ["PV1"]
    # Lo del ejemplo queda marcado eliminado; sus ventas, stock, resultados, ajustes y su orden borrador, borrados.
    assert _conteo(cuentas, empresa, "producto", "eliminado_en IS NULL AND codigo LIKE 'EJEMPLO-%%'") == 0
    assert _conteo(cuentas, empresa, "producto", "eliminado_en IS NOT NULL") == 2
    assert _conteo(cuentas, empresa, "proveedor", "eliminado_en IS NOT NULL") == 1
    assert _conteo(cuentas, empresa, "producto_proveedor", "eliminado_en IS NULL") == 1
    assert _conteo(cuentas, empresa, "ajuste_manual") == 0
    assert [f[0] for f in cuentas.filas("SELECT id FROM abasto.orden_compra WHERE empresa_id = %(e)s", e=empresa)] == [propia[0]]
    # La orden propia apunta a la corrida: la corrida queda, solo con la fila del producto propio.
    codigos = cuentas.filas(
        "SELECT p.codigo FROM abasto.resultado_motor r JOIN abasto.producto p ON p.id = r.producto_id WHERE r.corrida_id = %(c)s",
        c=propia[1],
    )
    assert codigos == [("A1",)]
    sugerencias = cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]
    assert [s["codigo"] for s in sugerencias] == ["A1"]
    [fila] = [f for f in cuentas.auditoria(empresa) if f.accion == "empresa.ejemplo_quitado"]
    assert (fila.entidad, fila.entidad_id) == ("empresa", empresa)
    assert (fila.detalle["productos"], fila.detalle["proveedores"], fila.detalle["ventas"]) == (2, 1, 20)

    # Repetirlo no hace nada: ni cambia datos ni deja otra auditoría.
    antes = _huella(cuentas, empresa)
    assert cuentas.cliente.post(RUTA, headers=cab).status_code == 204
    assert _huella(cuentas, empresa) == antes
    assert len([f for f in cuentas.auditoria(empresa) if f.accion == "empresa.ejemplo_quitado"]) == 1

    # Los mismos códigos se pueden volver a subir.
    _subir(cuentas, cab, "productos", _xlsx(["SKU", "Glosa", "Costo"], [["EJEMPLO-F001", "De nuevo", 10]]))
    assert cuentas.cliente.get("/api/v1/cargas/resumen", headers=cab).json()["productos"] == 2


@pytest.mark.bd
def test_solo_ejemplo_deja_la_empresa_vacia_y_se_suben_planillas_propias(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "solo@abasto.test", propios=False)
    _ajustar_y_armar(cuentas, cab)
    assert cuentas.cliente.post(RUTA, headers=cab).status_code == 204
    assert {t: n for t, n in _huella(cuentas, empresa).items() if n} == {}
    resumen = cuentas.cliente.get("/api/v1/cargas/resumen", headers=cab).json()
    assert (resumen["proveedores"], resumen["productos"], resumen["ventas"], resumen["stock"]) == (0, 0, 0, 0)
    _subir(cuentas, cab, "productos", _xlsx(["SKU", "Glosa", "Costo"], [["B1", "Mío", 10]]))
    assert cuentas.cliente.get("/api/v1/cargas/resumen", headers=cab).json()["productos"] == 1


@pytest.mark.bd
def test_sin_ejemplo_no_hace_nada(cuentas: Any) -> None:
    persona = cuentas.persona("vacia@abasto.test")
    empresa = cuentas.empresa(persona, "Vacía")
    cab = cuentas.cabeceras(persona, empresa)
    _subir(
        cuentas,
        cab,
        "productos",
        _xlsx(["SKU", "Glosa", "Costo"], [["EJEMPLOS1", "Sin guion", 10], ["X-EJEMPLO-1", "No empieza", 10]]),
    )
    assert cuentas.cliente.post(RUTA, headers=cab).status_code == 204
    assert _conteo(cuentas, empresa, "producto", "eliminado_en IS NULL") == 2
    assert [f for f in cuentas.auditoria(empresa) if f.accion == "empresa.ejemplo_quitado"] == []


@pytest.mark.bd
def test_una_orden_enviada_con_el_ejemplo_impide_quitarlo(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "enviada@abasto.test", propios=False)
    [orden] = _ajustar_y_armar(cuentas, cab)
    assert cuentas.cliente.post(f"/api/v1/ordenes/{orden}/aprobar", headers=cab).status_code == 204
    assert cuentas.cliente.post(f"/api/v1/ordenes/{orden}/marcar_enviada", headers=cab).status_code == 204
    numero = cuentas.valor("SELECT numero FROM abasto.orden_compra WHERE id = %(o)s", o=orden)
    antes = _huella(cuentas, empresa)

    r = cuentas.cliente.post(RUTA, headers=cab)
    assert r.status_code == 409, r.text
    error = r.json()["error"]
    assert error["codigo"] == "EJEMPLO_EN_USO"
    assert error["detalle"] == {"ordenes_compra": [numero], "traslados": []}
    assert f"la orden de compra N° {numero} ya salió" in error["mensaje"]
    assert _huella(cuentas, empresa) == antes
    assert [f for f in cuentas.auditoria(empresa) if f.accion == "empresa.ejemplo_quitado"] == []


@pytest.mark.bd
def test_el_comprador_no_puede_quitar_el_ejemplo(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "admin-ej@abasto.test", propios=False)
    carla = cuentas.persona("carla-ej@abasto.test")
    cuentas.miembro(empresa, carla, "comprador")
    antes = _huella(cuentas, empresa)
    r = cuentas.cliente.post(RUTA, headers=cuentas.cabeceras(carla, empresa))
    assert r.status_code == 403, r.text
    assert r.json()["error"]["codigo"] == "SIN_PERMISO"
    assert _huella(cuentas, empresa) == antes


def _sugerencia(cuentas: Any, cab: dict[str, str], codigo: str) -> dict[str, Any]:
    sugerencias = cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]
    return next(s for s in sugerencias if s["codigo"] == codigo)


@pytest.mark.bd
def test_una_corrida_mezclada_sin_ordenes_conserva_lo_propio_y_sus_ajustes(cuentas: Any) -> None:
    """Ejemplo cargado y planillas propias subidas encima: la corrida mezcla los dos. Quitar el ejemplo no la borra entera."""
    cab, empresa = _empresa(cuentas, "corrida-mixta@abasto.test", propios=True)
    propia = _sugerencia(cuentas, cab, "A1")
    r = cuentas.cliente.post(f"/api/v1/sugerencias/{propia['id']}/ajuste", json={"cantidad": "7", "motivo": "Mío"}, headers=cab)
    assert r.status_code == 204, r.text
    corrida = cuentas.valor("SELECT corrida_id FROM abasto.resultado_motor WHERE id = %(r)s", r=propia["id"])

    assert cuentas.cliente.post(RUTA, headers=cab).status_code == 204

    assert cuentas.valor("SELECT count(*) FROM abasto.corrida_motor WHERE id = %(c)s", c=corrida) == 1
    codigos = cuentas.filas(
        "SELECT p.codigo FROM abasto.resultado_motor r JOIN abasto.producto p ON p.id = r.producto_id WHERE r.corrida_id = %(c)s",
        c=corrida,
    )
    assert codigos == [("A1",)]
    # El ajuste hecho sobre el producto propio sigue ahí.
    assert _conteo(cuentas, empresa, "ajuste_manual") == 1
    assert [s["codigo"] for s in cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]] == ["A1"]


@pytest.mark.bd
def test_una_orden_propia_con_una_linea_del_ejemplo_pierde_solo_esa_linea(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "orden-mixta@abasto.test", propios=True)
    _ajustar_y_armar(cuentas, cab)
    propia, total_propio = cuentas.fila(
        "SELECT o.id, o.monto_total_clp FROM abasto.orden_compra o JOIN abasto.proveedor pv ON pv.id = o.proveedor_id "
        "WHERE o.empresa_id = %(e)s AND pv.codigo = 'PV1'",
        e=empresa,
    )
    # La persona agregó a mano un producto del ejemplo a su orden propia: se copia la línea propia con ese producto.
    columnas = [
        c
        for (c,) in cuentas.filas(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = 'abasto' "
            "AND table_name = 'orden_compra_linea' AND is_generated = 'NEVER' AND column_name NOT IN ('id', 'producto_id') "
            "ORDER BY ordinal_position"
        )
    ]
    lista = ", ".join(columnas)
    cuentas.ejecutar(
        f"INSERT INTO abasto.orden_compra_linea ({lista}, producto_id) "  # noqa: S608
        f"SELECT {lista}, (SELECT id FROM abasto.producto WHERE empresa_id = %(e)s AND codigo = 'EJEMPLO-F001') "
        "FROM abasto.orden_compra_linea WHERE orden_compra_id = %(o)s LIMIT 1",
        e=empresa,
        o=propia,
    )
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET monto_total_clp = (SELECT sum(monto_linea_clp) FROM abasto.orden_compra_linea "
        "WHERE orden_compra_id = %(o)s) WHERE id = %(o)s",
        o=propia,
    )
    assert cuentas.valor("SELECT count(*) FROM abasto.orden_compra_linea WHERE orden_compra_id = %(o)s", o=propia) == 2

    assert cuentas.cliente.post(RUTA, headers=cab).status_code == 204

    lineas = cuentas.filas(
        "SELECT p.codigo FROM abasto.orden_compra_linea l JOIN abasto.producto p ON p.id = l.producto_id "
        "WHERE l.orden_compra_id = %(o)s",
        o=propia,
    )
    assert lineas == [("A1",)]
    assert cuentas.valor("SELECT monto_total_clp FROM abasto.orden_compra WHERE id = %(o)s", o=propia) == total_propio
    [fila] = [f for f in cuentas.auditoria(empresa) if f.accion == "empresa.ejemplo_quitado"]
    assert fila.detalle["lineas_de_ordenes_propias"] == 1


@pytest.mark.bd
def test_un_producto_propio_sin_proveedor_cuenta_como_propio_en_la_corrida(cuentas: Any) -> None:
    """El motor deja `proveedor_id` en NULL para un producto sin proveedor: igual es propio y su ajuste no se pierde."""
    persona = cuentas.persona("sin-proveedor@abasto.test")
    empresa = cuentas.empresa(persona, "Empresa sin proveedor")
    cuentas.ver_historial_completo(empresa)
    cab = cuentas.cabeceras(persona, empresa)
    _subir(
        cuentas,
        cab,
        "proveedores",
        _xlsx(["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo"], [["EJEMPLO-FP1", "De ejemplo", 9, 1, 1]]),
    )
    productos = [[c, f"Producto {c}", 1000, "EJEMPLO-FP1"] for c in EJEMPLO] + [["A2", "Propio sin proveedor", 700, None]]
    _subir(cuentas, cab, "productos", _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], productos))
    codigos = [p[0] for p in productos]
    ventas = [[c, "", AYER - timedelta(days=i), 3 if i % 2 == 0 else 5] for c in codigos for i in range(10)]
    _subir(cuentas, cab, "ventas", _xlsx(["Producto", "Local", "Fecha", "Unidades"], ventas))
    permitir_historia_corta_de(cuentas, cab)
    _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], [[c, 1, AYER] for c in codigos]))
    r = cuentas.cliente.post("/api/v1/calculos", json={"dias_recientes": 10, "dias_cobertura": 7}, headers=cab)
    assert r.status_code == 200, r.text
    propia = _sugerencia(cuentas, cab, "A2")
    assert cuentas.valor("SELECT proveedor_id FROM abasto.resultado_motor WHERE id = %(r)s", r=propia["id"]) is None
    r = cuentas.cliente.post(f"/api/v1/sugerencias/{propia['id']}/ajuste", json={"cantidad": "5", "motivo": "Mío"}, headers=cab)
    assert r.status_code == 204, r.text

    assert cuentas.cliente.post(RUTA, headers=cab).status_code == 204

    assert cuentas.valor("SELECT count(*) FROM abasto.resultado_motor WHERE id = %(r)s", r=propia["id"]) == 1
    assert _conteo(cuentas, empresa, "ajuste_manual") == 1


@pytest.mark.bd
def test_un_producto_propio_con_el_proveedor_del_ejemplo_conserva_su_ajuste(cuentas: Any) -> None:
    """Un producto propio al que la persona le puso el proveedor del ejemplo sigue siendo propio: su ajuste no se pierde."""
    persona = cuentas.persona("con-proveedor-ejemplo@abasto.test")
    empresa = cuentas.empresa(persona, "Empresa con proveedor de ejemplo")
    cuentas.ver_historial_completo(empresa)
    cab = cuentas.cabeceras(persona, empresa)
    _subir(
        cuentas,
        cab,
        "proveedores",
        _xlsx(["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo"], [["EJEMPLO-FP1", "De ejemplo", 9, 1, 1]]),
    )
    productos = [[c, f"Producto {c}", 1000, "EJEMPLO-FP1"] for c in EJEMPLO] + [
        ["A3", "Propio con proveedor de ejemplo", 700, "EJEMPLO-FP1"]
    ]
    _subir(cuentas, cab, "productos", _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], productos))
    codigos = [p[0] for p in productos]
    ventas = [[c, "", AYER - timedelta(days=i), 3 if i % 2 == 0 else 5] for c in codigos for i in range(10)]
    _subir(cuentas, cab, "ventas", _xlsx(["Producto", "Local", "Fecha", "Unidades"], ventas))
    permitir_historia_corta_de(cuentas, cab)
    _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], [[c, 1, AYER] for c in codigos]))
    r = cuentas.cliente.post("/api/v1/calculos", json={"dias_recientes": 10, "dias_cobertura": 7}, headers=cab)
    assert r.status_code == 200, r.text
    propia = _sugerencia(cuentas, cab, "A3")
    assert cuentas.valor("SELECT proveedor_id FROM abasto.resultado_motor WHERE id = %(r)s", r=propia["id"]) is not None
    r = cuentas.cliente.post(f"/api/v1/sugerencias/{propia['id']}/ajuste", json={"cantidad": "5", "motivo": "Mío"}, headers=cab)
    assert r.status_code == 204, r.text

    assert cuentas.cliente.post(RUTA, headers=cab).status_code == 204

    assert cuentas.valor("SELECT count(*) FROM abasto.resultado_motor WHERE id = %(r)s", r=propia["id"]) == 1
    assert _conteo(cuentas, empresa, "ajuste_manual") == 1


@pytest.mark.bd
def test_una_orden_con_su_correo_al_proveedor_pendiente_impide_quitarlo(cuentas: Any) -> None:
    """El trabajador manda el correo fuera de la transacción: una OC aprobada con el correo pendiente ya va saliendo."""
    cab, empresa = _empresa(cuentas, "correo-pendiente@abasto.test", propios=False)
    [orden] = _ajustar_y_armar(cuentas, cab)
    assert cuentas.cliente.post(f"/api/v1/ordenes/{orden}/aprobar", headers=cab).status_code == 204
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET correo_estado = 'pendiente', correo_para = 'pedidos@proveedor.test' WHERE id = %(o)s",
        o=orden,
    )
    antes = _huella(cuentas, empresa)
    r = cuentas.cliente.post(RUTA, headers=cab)
    assert r.status_code == 409, r.text
    assert r.json()["error"]["codigo"] == "EJEMPLO_EN_USO"
    assert _huella(cuentas, empresa) == antes
