"""Crear y cambiar productos y proveedores desde la app solo ve y toca la empresa del contexto (especificación del 27-11-2026).

B tiene un proveedor y un producto. En el contexto de A no aparecen en la lista, no se ven ni se cambian (404), el proveedor de B
no sirve como proveedor de un producto de A, y el mismo código se puede crear en A sin chocar con el de B.
"""

from decimal import Decimal

import psycopg
import pytest
from utiles_planes import EntornoC6, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.compras import productos, proveedores
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.paginacion import ParametrosLista

_TODOS = ParametrosLista(limite=50, cursor=None, orden="codigo", filtros={}, desde={}, hasta={}, q=None)


@pytest.mark.bd
async def test_el_catalogo_es_de_su_empresa(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con, con.transaction():
        fijar_contexto(con, empresa_id=b.id)
        proveedor = con.execute(
            "INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
            "VALUES (%s, 'PV1', 'Proveedor B', 5) RETURNING id",
            (b.id,),
        ).fetchone()
        producto = con.execute(
            "INSERT INTO abasto.producto (empresa_id, codigo, descripcion, costo_unitario_clp) "
            "VALUES (%s, 'A1', 'Producto B', 100) RETURNING id",
            (b.id,),
        ).fetchone()
        assert proveedor is not None and producto is not None
    proveedor_b, producto_b = proveedor[0], producto[0]
    clave = b"clave-de-prueba"
    async with sesion_de_empresa(entorno_c6.motores.api, a.contexto()) as s:
        assert (await productos.listar(s, _TODOS, clave)).datos == []
        with pytest.raises(ErrorAbasto) as error:
            await productos.producto(s, producto_b)
        assert error.value.codigo is CodigoError.NO_ENCONTRADO
        with pytest.raises(ErrorAbasto) as error:
            await productos.cambiar(s, producto_b, 1, productos.CambioProducto(descripcion="Pisado"))
        assert error.value.codigo is CodigoError.NO_ENCONTRADO
        # El proveedor de B no existe para A: no se puede usar como principal.
        with pytest.raises(ErrorAbasto) as error:
            await productos.crear(
                s,
                productos.NuevoProducto(codigo="Z1", descripcion="Z", costo_unitario_clp=Decimal(1), proveedor_id=proveedor_b),
            )
        assert error.value.codigo is CodigoError.VALIDACION
    # El mismo código que B se crea en A sin chocar (cada empresa tiene su catálogo).
    async with sesion_de_empresa(entorno_c6.motores.api, a.contexto()) as s:
        nuevo = await productos.crear(
            s, productos.NuevoProducto(codigo="A1", descripcion="Producto A", costo_unitario_clp=Decimal(5))
        )
        id_proveedor_a = await proveedores.crear(
            s, proveedores.NuevoProveedor(codigo="PV1", nombre="Proveedor A", plazo_declarado_dias_corridos=3)
        )
    async with sesion_de_empresa(entorno_c6.motores.api, b.contexto()) as s:
        assert [f.codigo for f in (await productos.listar(s, _TODOS, clave)).datos] == ["A1"]
        assert (await productos.producto(s, producto_b))["descripcion"] == "Producto B"
        with pytest.raises(ErrorAbasto):
            await productos.producto(s, nuevo.id)
        with pytest.raises(ErrorAbasto):
            await proveedores.proveedor(s, id_proveedor_a)
        assert [p["nombre"] for p in await proveedores.todos(s)] == ["Proveedor B"]
