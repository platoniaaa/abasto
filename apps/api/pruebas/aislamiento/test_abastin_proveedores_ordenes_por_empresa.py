"""Lo que Abastín lee de proveedores y órdenes (05 RF-ABA-060 y 061) es solo de la empresa y las sucursales del contexto.

A tiene un proveedor con contacto, una OC a su sucursal principal y otra a una segunda sucursal. En el contexto de B,
`ver_proveedores`, `ver_ordenes` y `ver_orden` no ven nada de A (el número de A da el mismo error que uno inexistente). Un
Encargado de la sucursal principal ve solo su OC. Nadie recibe el contacto del proveedor.
"""

from datetime import date
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from utiles_planes import EntornoC6, agregar_membresia, agregar_sucursal, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.abastin import herramientas
from abasto_api.bd.adaptador import ContextoC7, sesion_de_empresa

NO_ENCONTRADA = {"error": "No encontré una orden de compra con ese número."}


def _orden(con: psycopg.Connection[Any], empresa_id: UUID, proveedor: UUID, producto: UUID, sucursal: UUID, n: int) -> None:
    orden = uuid4()
    con.execute(
        "INSERT INTO abasto.orden_compra (id, empresa_id, numero, proveedor_id, sucursal_destino_id, estado, medio_envio, "
        "fecha_envio, monto_total_clp) VALUES (%s, %s, %s, %s, %s, 'enviada', 'pdf', %s, 3000)",
        (orden, empresa_id, n, proveedor, sucursal, date(2026, 11, 20)),
    )
    con.execute(
        "INSERT INTO abasto.orden_compra_linea (empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp) "
        "VALUES (%s, %s, %s, 3, 1000)",
        (empresa_id, orden, producto),
    )


async def _ejecutar(entorno: EntornoC6, contexto: ContextoC7, nombre: str, entrada: dict[str, Any] | None = None) -> Any:
    async with sesion_de_empresa(entorno.motores.api, contexto) as s:
        return await herramientas.ejecutar(s, nombre, entrada or {})


@pytest.mark.bd
async def test_abastin_lee_proveedores_y_ordenes_solo_de_su_empresa_y_sucursales(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    norte = agregar_sucursal(entorno_c6.base, a)
    encargado = agregar_membresia(entorno_c6.base, a, rol="encargado_sucursal")  # solo la sucursal principal
    proveedor, producto = uuid4(), uuid4()
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con, con.transaction():
        fijar_contexto(con, empresa_id=a.id)
        con.execute(
            "INSERT INTO abasto.proveedor (id, empresa_id, codigo, nombre, plazo_declarado_dias_corridos, contacto_nombre, "
            "contacto_telefono, correo_pedidos) VALUES (%s, %s, 'PVA', 'Proveedor de A', 5, 'Contacto Demo', '+56 9 8765 4321', "
            "'pedidos@a.example')",
            (proveedor, a.id),
        )
        con.execute(
            "INSERT INTO abasto.producto (id, empresa_id, codigo, descripcion) VALUES (%s, %s, 'PA1', 'Producto de A')",
            (producto, a.id),
        )
        _orden(con, a.id, proveedor, producto, a.sucursal_principal_id, 7)
        _orden(con, a.id, proveedor, producto, norte, 8)

    de_a = await _ejecutar(entorno_c6, a.contexto(), "ver_proveedores")
    assert [p["nombre"] for p in de_a["proveedores"]] == ["Proveedor de A"]
    assert de_a["proveedores"][0]["proveedor_id"] == str(proveedor)
    for personal in ("Contacto Demo", "8765", "pedidos@a"):
        assert personal not in repr(de_a)
    assert {o["numero"] for o in (await _ejecutar(entorno_c6, a.contexto(), "ver_ordenes"))["ordenes"]} == {7, 8}
    orden = await _ejecutar(entorno_c6, a.contexto(), "ver_orden", {"numero_oc": 7})
    assert (orden["proveedor"], orden["fecha_envio"]) == ("Proveedor de A", "20-11-2026")
    assert [(x["codigo"], x["cantidad"], x["recibido"], x["saldo_por_llegar"]) for x in orden["lineas"]] == [
        ("PA1", 3.0, 0.0, 3.0)
    ]

    assert await _ejecutar(entorno_c6, b.contexto(), "ver_proveedores") == {"total": 0, "hay_mas": False, "proveedores": []}
    assert await _ejecutar(entorno_c6, b.contexto(), "ver_ordenes") == {"total": 0, "hay_mas": False, "ordenes": []}
    for numero in (7, 8):
        assert await _ejecutar(entorno_c6, b.contexto(), "ver_orden", {"numero_oc": numero}) == NO_ENCONTRADA

    del_encargado = a.contexto(encargado, "encargado_sucursal", (a.sucursal_principal_id,))
    assert [o["numero"] for o in (await _ejecutar(entorno_c6, del_encargado, "ver_ordenes"))["ordenes"]] == [7]
    assert (await _ejecutar(entorno_c6, del_encargado, "ver_orden", {"numero_oc": 7}))["numero_oc"] == 7
    assert await _ejecutar(entorno_c6, del_encargado, "ver_orden", {"numero_oc": 8}) == NO_ENCONTRADA
