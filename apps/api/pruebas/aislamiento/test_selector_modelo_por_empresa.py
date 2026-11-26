"""El selector de modelo (T4 de confianza) solo ve y cambia la empresa del contexto.

B tiene un producto y un proveedor. En el contexto de A no existen: la vista previa y la elección responden 404 y no se crea
ninguna regla; en el de B se encuentran (sin ventas cargadas, la vista previa pide subirlas).
"""

import psycopg
import pytest
from utiles_planes import EntornoC6, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.compras import modelos
from abasto_api.errores import CodigoError, ErrorAbasto


@pytest.mark.bd
async def test_la_vista_previa_y_la_eleccion_son_de_su_empresa(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con, con.transaction():
        fijar_contexto(con, empresa_id=b.id)
        producto = con.execute(
            "INSERT INTO abasto.producto (empresa_id, codigo, descripcion) VALUES (%s, 'A1', 'Producto Uno') RETURNING id",
            (b.id,),
        ).fetchone()
        proveedor = con.execute(
            "INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
            "VALUES (%s, 'PV1', 'Proveedor Uno', 5) RETURNING id",
            (b.id,),
        ).fetchone()
        assert producto is not None and proveedor is not None
    del_producto = modelos.Seleccion("producto", (producto[0],))
    del_proveedor = modelos.Seleccion("proveedor", proveedor_id=proveedor[0])
    async with sesion_de_empresa(entorno_c6.motores.api, a.contexto()) as s:
        for seleccion in (del_producto, del_proveedor):
            with pytest.raises(ErrorAbasto) as error:
                await modelos.vista_previa_modelos(s, seleccion)
            assert error.value.codigo is CodigoError.NO_ENCONTRADO
            with pytest.raises(ErrorAbasto) as error:
                await modelos.elegir_modelo(s, seleccion, "contra_pedido", None)
            assert error.value.codigo is CodigoError.NO_ENCONTRADO
            with pytest.raises(ErrorAbasto) as error:
                await modelos.elegir_modelo(s, seleccion, None, None)
            assert error.value.codigo is CodigoError.NO_ENCONTRADO
    async with sesion_de_empresa(entorno_c6.motores.api, b.contexto()) as s:
        with pytest.raises(ErrorAbasto) as error:
            await modelos.vista_previa_modelos(s, del_producto)
        assert error.value.codigo is CodigoError.VALIDACION  # lo encuentra; falta subir las ventas
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        assert con.execute(
            "SELECT count(*) FROM abasto.politica_asignada WHERE empresa_id IN (%s, %s)", (a.id, b.id)
        ).fetchone() == (0,)
