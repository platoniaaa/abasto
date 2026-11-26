"""La ficha del proveedor (T3 de confianza) solo ve y cambia la empresa del contexto.

B tiene un proveedor con contacto y costo de pedir. En el contexto de A no existe (404) ni se puede cambiar, ni la herramienta
de Abastín lo encuentra; en el de B se lee completo.
"""

import psycopg
import pytest
from utiles_planes import EntornoC6, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.abastin import herramientas
from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.compras import proveedores
from abasto_api.errores import CodigoError, ErrorAbasto


@pytest.mark.bd
async def test_la_ficha_es_de_su_empresa(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con, con.transaction():
        fijar_contexto(con, empresa_id=b.id)
        fila = con.execute(
            "INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos, contacto_nombre, "
            "costo_flete_clp) VALUES (%s, 'PV1', 'Proveedor Uno', 5, 'Ana Demo', 9000) RETURNING id",
            (b.id,),
        ).fetchone()
        assert fila is not None
    proveedor_id = fila[0]
    async with sesion_de_empresa(entorno_c6.motores.api, a.contexto()) as s:
        with pytest.raises(ErrorAbasto) as error:
            await proveedores.proveedor(s, proveedor_id)
        assert error.value.codigo is CodigoError.NO_ENCONTRADO
        with pytest.raises(ErrorAbasto):
            await proveedores.cambiar(s, proveedor_id, 1, proveedores.CambioProveedor(forma_envio="retiro"))
        assert await proveedores.todos(s) == []
        respuesta = await herramientas.ejecutar(s, "ver_faltantes_proveedor", {"proveedor_id": str(proveedor_id)})
        assert respuesta == {"error": "No encontré ese proveedor."}
    async with sesion_de_empresa(entorno_c6.motores.api, b.contexto()) as s:
        ficha = await proveedores.proveedor(s, proveedor_id)
        assert (ficha["contacto_nombre"], ficha["costo_flete_clp"]) == ("Ana Demo", 9000)
