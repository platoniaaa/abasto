"""Quitar el ejemplo solo toca la empresa del contexto (paquete «Ejemplo y datos»).

A y B tienen el mismo ejemplo (los mismos códigos `EJEMPLO-`) y un producto propio, con ventas, stock, una corrida del motor y
una orden borrador con el ejemplo. Quitar el ejemplo en A, con el rol `abasto_api` y la RLS de A, deja a B exactamente igual:
su ejemplo, sus datos propios, su corrida y su orden. Una orden de B que ya salió no frena a A. Datos sintéticos.
"""

from datetime import date, timedelta
from typing import Any
from uuid import UUID

import psycopg
import pytest
from utiles_planes import EmpresaC6, EntornoC6, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.compras import ejemplo, servicio
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_motor.reposicion import Parametros

DIA = date(2026, 3, 18)
_TABLAS = ("venta", "foto_stock", "corrida_motor", "resultado_motor", "orden_compra", "orden_compra_linea", "auditoria")


def _sembrar(con: psycopg.Connection[Any], empresa: EmpresaC6) -> None:
    """Proveedores `EJEMPLO-FP1` y `PV1`, productos `EJEMPLO-F001` y `A1`, 10 días de ventas y una foto de stock de cada uno."""
    fijar_contexto(con, empresa_id=empresa.id)
    proveedores = {}
    for codigo in ("EJEMPLO-FP1", "PV1"):
        fila = con.execute(
            "INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
            "VALUES (%s, %s, %s, 5) RETURNING id",
            (empresa.id, codigo, f"Proveedor {codigo}"),
        ).fetchone()
        assert fila is not None
        proveedores[codigo] = fila[0]
    for codigo, proveedor in (("EJEMPLO-F001", "EJEMPLO-FP1"), ("A1", "PV1")):
        fila = con.execute(
            "INSERT INTO abasto.producto (empresa_id, codigo, descripcion, costo_unitario_clp) "
            "VALUES (%s, %s, %s, 100) RETURNING id",
            (empresa.id, codigo, f"Producto {codigo}"),
        ).fetchone()
        assert fila is not None
        con.execute(
            "INSERT INTO abasto.producto_proveedor (empresa_id, producto_id, proveedor_id) VALUES (%s, %s, %s)",
            (empresa.id, fila[0], proveedores[proveedor]),
        )
        for i in range(10):
            con.execute(
                "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) VALUES (%s, %s, %s, %s, 4)",
                (empresa.id, empresa.sucursal_principal_id, fila[0], DIA - timedelta(days=i)),
            )
        con.execute(
            "INSERT INTO abasto.foto_stock (empresa_id, sucursal_id, producto_id, fecha_datos, stock_fisico) "
            "VALUES (%s, %s, %s, %s, 1)",
            (empresa.id, empresa.sucursal_principal_id, fila[0], DIA),
        )


def _orden_con_ejemplo(con: psycopg.Connection[Any], empresa: EmpresaC6, numero: int) -> UUID:
    fijar_contexto(con, empresa_id=empresa.id)
    fila = con.execute(
        "INSERT INTO abasto.orden_compra (empresa_id, numero, proveedor_id, sucursal_destino_id) "
        "SELECT %s, %s, id, %s FROM abasto.proveedor WHERE empresa_id = %s AND codigo = 'EJEMPLO-FP1' RETURNING id",
        (empresa.id, numero, empresa.sucursal_principal_id, empresa.id),
    ).fetchone()
    assert fila is not None
    con.execute(
        "INSERT INTO abasto.orden_compra_linea (empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp) "
        "SELECT %s, %s, id, 3, 100 FROM abasto.producto WHERE empresa_id = %s AND codigo = 'EJEMPLO-F001'",
        (empresa.id, fila[0], empresa.id),
    )
    return UUID(str(fila[0]))


def _huella(con: psycopg.Connection[Any], empresa: EmpresaC6) -> dict[str, Any]:
    """Todo lo de la empresa que el ejemplo puede tocar, leído como administrador de la base (sin RLS)."""
    huella: dict[str, Any] = {
        t: con.execute(f"SELECT count(*) FROM abasto.{t} WHERE empresa_id = %s", (empresa.id,)).fetchone()
        for t in _TABLAS  # noqa: S608
    }
    for tabla in ("producto", "proveedor", "producto_proveedor"):
        huella[tabla] = con.execute(
            f"SELECT md5(string_agg(t::text, '' ORDER BY t.id)) FROM abasto.{tabla} t WHERE empresa_id = %s",  # noqa: S608
            (empresa.id,),
        ).fetchone()
    return huella


@pytest.mark.bd
async def test_quitar_el_ejemplo_en_a_no_toca_b(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        for empresa in (a, b):
            with con.transaction():
                _sembrar(con, empresa)
    for empresa in (a, b):
        async with sesion_de_empresa(entorno_c6.motores.api, empresa.contexto()) as s:
            await servicio.correr_calculo(s, Parametros(0.95, 90, 14))
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        for empresa in (a, b):
            with con.transaction():
                _orden_con_ejemplo(con, empresa, 1)
        # Una orden de B con el ejemplo que ya salió: en A no se ve, así que no frena a A.
        with con.transaction():
            enviada = _orden_con_ejemplo(con, b, 2)
            con.execute("UPDATE abasto.orden_compra SET enviada_en = now() WHERE id = %s", (enviada,))
        assert con.execute("SELECT count(*) FROM abasto.resultado_motor WHERE empresa_id = %s", (b.id,)).fetchone() == (2,)
        antes_b = _huella(con, b)

    async with sesion_de_empresa(entorno_c6.motores.api, a.contexto()) as s:
        quitado = await ejemplo.quitar_ejemplo(s)
    assert quitado is not None
    assert (quitado["productos"], quitado["proveedores"], quitado["ventas"], quitado["ordenes_compra"]) == (1, 1, 10, 1)

    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        assert _huella(con, b) == antes_b
        vigentes_a = con.execute(
            "SELECT codigo FROM abasto.producto WHERE empresa_id = %s AND eliminado_en IS NULL ORDER BY codigo", (a.id,)
        ).fetchall()
        assert vigentes_a == [("A1",)]
        assert con.execute("SELECT count(*) FROM abasto.venta WHERE empresa_id = %s", (a.id,)).fetchone() == (10,)
        assert con.execute("SELECT count(*) FROM abasto.orden_compra WHERE empresa_id = %s", (a.id,)).fetchone() == (0,)

    # En B el ejemplo sigue y su orden enviada lo frena; repetir en A no hace nada.
    async with sesion_de_empresa(entorno_c6.motores.api, a.contexto()) as s:
        assert await ejemplo.quitar_ejemplo(s) is None
    async with sesion_de_empresa(entorno_c6.motores.api, b.contexto()) as s:
        with pytest.raises(ErrorAbasto) as error:
            await ejemplo.quitar_ejemplo(s)
    assert error.value.codigo is CodigoError.EJEMPLO_EN_USO
