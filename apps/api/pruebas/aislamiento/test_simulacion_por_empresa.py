"""La prueba con el pasado (T5 de confianza) solo simula la empresa del contexto y no escribe.

A y B tienen cada una un producto con 10 meses de ventas y fotos de los últimos 3 meses. En el contexto de A la simulación solo
trae el producto de A, y en el de B solo el de B. La herramienta de Abastín corre en una transacción de solo lectura.
"""

from typing import Any
from uuid import UUID

import psycopg
import pytest
from utiles_planes import EmpresaC6, EntornoC6, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.abastin import herramientas
from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.compras import simulacion


def _datos(con: psycopg.Connection[Any], empresa: EmpresaC6, codigo: str) -> UUID:
    fijar_contexto(con, empresa_id=empresa.id)
    fila = con.execute(
        "INSERT INTO abasto.producto (empresa_id, codigo, descripcion, costo_unitario_clp) "
        "VALUES (%s, %s, 'Producto Uno', 1000) RETURNING id",
        (empresa.id, codigo),
    ).fetchone()
    assert fila is not None
    con.execute(
        "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) "
        "SELECT %s, %s, %s, d::date, 3 FROM generate_series('2026-01-05'::date, '2026-10-30'::date, '1 day') d "
        "WHERE extract(isodow FROM d) < 6",
        (empresa.id, empresa.sucursal_principal_id, fila[0]),
    )
    con.execute(
        "INSERT INTO abasto.foto_stock (empresa_id, sucursal_id, producto_id, fecha_datos, stock_fisico) "
        "SELECT %s, %s, %s, d::date, 40 FROM generate_series('2026-07-27'::date, '2026-10-30'::date, '1 day') d "
        "WHERE extract(isodow FROM d) < 6",
        (empresa.id, empresa.sucursal_principal_id, fila[0]),
    )
    return UUID(str(fila[0]))


@pytest.mark.bd
async def test_cada_empresa_simula_solo_lo_suyo(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        with con.transaction():
            de_a = _datos(con, a, "PA")
        with con.transaction():
            de_b = _datos(con, b, "PB")
    simulacion.vaciar_cache()
    for empresa, propio in ((a, de_a), (b, de_b)):
        async with sesion_de_empresa(entorno_c6.motores.api, empresa.contexto()) as s:
            r = await simulacion.correr_simulacion(s)
        assert r.suficiente and {p.producto_id for p in r.productos} == {str(propio)}
    simulacion.vaciar_cache()
    async with sesion_de_empresa(entorno_c6.motores.api, b.contexto()) as s:
        datos = await herramientas.ejecutar(s, "ver_prueba_con_el_pasado", {})  # en solo lectura: no puede escribir
    assert datos["suficiente"] and [p["codigo"] for p in datos["destacados"]] in ([], ["PB"])
    assert "no_evaluables" not in datos
