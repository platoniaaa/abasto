"""Los contadores de los límites suaves de Gratis (T2 de confianza, 25-11-2026) cuentan solo la empresa del contexto.

B tiene productos, proveedores, cargas confirmadas, mensajes con Abastín y ventas viejas; A no tiene nada. En el contexto de A
todos los cupos dan 0 (y A no ve el aviso de límite de B), y en el de B cuentan lo suyo.
"""

from datetime import date, timedelta

import psycopg
import pytest
from utiles_planes import EntornoC6, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.planes import CLAVES_SUAVES, ClaveLimite, cupos_del_plan


@pytest.mark.bd
async def test_cada_empresa_cuenta_solo_lo_suyo(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con, con.transaction():
        fijar_contexto(con, empresa_id=b.id)
        proveedor = con.execute(
            "INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
            "VALUES (%s, 'PV1', 'Proveedor Uno', 5) RETURNING id",
            (b.id,),
        ).fetchone()
        assert proveedor is not None
        producto = con.execute(
            "INSERT INTO abasto.producto (empresa_id, codigo) VALUES (%s, 'P1') RETURNING id", (b.id,)
        ).fetchone()
        assert producto is not None
        con.execute(
            "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) VALUES (%s, %s, %s, %s, 1)",
            (b.id, b.sucursal_principal_id, producto[0], date.today() - timedelta(days=200)),
        )
        carga = con.execute(
            "INSERT INTO abasto.carga_previa (empresa_id, tipo, nombre_archivo, tamano_bytes, partes_esperadas) "
            "VALUES (%s, 'ventas', 'ventas.xlsx', 10, 1) RETURNING id",
            (b.id,),
        ).fetchone()
        assert carga is not None
        for estado in ("analizando", "lista", "confirmando", "confirmada"):  # las transiciones permitidas
            con.execute("UPDATE abasto.carga_previa SET estado = %s WHERE id = %s", (estado, carga[0]))
        conversacion = con.execute(
            "INSERT INTO abasto.conversacion (empresa_id, usuario_id, tipo, titulo, instrucciones_version, herramientas_version) "
            "VALUES (%s, %s, 'asesor', 'De B', 'x', 'x') RETURNING id",
            (b.id, b.administradores[0]),
        ).fetchone()
        assert conversacion is not None
        con.execute(
            "INSERT INTO abasto.mensaje (empresa_id, conversacion_id, rol, contenido) VALUES (%s, %s, 'usuario', 'Hola')",
            (b.id, conversacion[0]),
        )
        con.execute("UPDATE abasto.empresa SET creado_en = now() - interval '30 days' WHERE id = %s", (b.id,))
    async with sesion_de_empresa(entorno_c6.motores.api, a.contexto()) as s:
        de_a = {c.clave: c.usado for c in await cupos_del_plan(s)}
    async with sesion_de_empresa(entorno_c6.motores.api, b.contexto()) as s:
        de_b = {c.clave: c.usado for c in await cupos_del_plan(s)}
    assert list(de_a) == list(CLAVES_SUAVES)
    assert de_a == {
        ClaveLimite.LIMITE_SUCURSALES: 1,
        ClaveLimite.LIMITE_USUARIOS: 1,
        ClaveLimite.LIMITE_PRODUCTOS: 0,
        ClaveLimite.LIMITE_PROVEEDORES: 0,
        ClaveLimite.LIMITE_CARGAS_MES: 0,
        ClaveLimite.LIMITE_MENSAJES_ABASTIN_MES: 0,
        ClaveLimite.HISTORIAL_MESES: 0,
    }
    assert de_b[ClaveLimite.LIMITE_PRODUCTOS] == 1
    assert de_b[ClaveLimite.LIMITE_PROVEEDORES] == 1
    assert de_b[ClaveLimite.LIMITE_CARGAS_MES] == 1
    assert de_b[ClaveLimite.LIMITE_MENSAJES_ABASTIN_MES] == 1
    assert de_b[ClaveLimite.HISTORIAL_MESES] >= 7
