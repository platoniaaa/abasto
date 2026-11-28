"""La prueba con el pasado (T5 de confianza) solo simula la empresa del contexto y no escribe.

A y B tienen cada una un producto con 10 meses de ventas y fotos de los últimos 3 meses. En el contexto de A la simulación solo
trae el producto de A, y en el de B solo el de B. La herramienta de Abastín corre en una transacción de solo lectura.

Dentro de una empresa, ventas, fotos y OC se filtran por sucursal (RLS): la caché no le pasa a un Encargado de una sucursal
lo que simuló un Administrador con todas, ni al revés.
"""

from typing import Any
from uuid import UUID

import psycopg
import pytest
from utiles_planes import EmpresaC6, EntornoC6, agregar_membresia, agregar_sucursal, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.abastin import herramientas
from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.compras import simulacion


def _datos(con: psycopg.Connection[Any], empresa: EmpresaC6, codigo: str, sucursal: UUID | None = None) -> UUID:
    # Días como `date + entero`, no `generate_series(date, date, '1 day')`: esa serie es timestamptz y en una sesión con
    # America/Santiago el cambio de hora de septiembre (medianoche inexistente) corre los días a la 01:00 y se pierde el
    # último (29-10 en vez de 30-10). En CI la sesión va en UTC: los datos deben ser los mismos en cualquier zona.
    sucursal = sucursal or empresa.sucursal_principal_id
    fijar_contexto(con, empresa_id=empresa.id)
    fila = con.execute(
        "INSERT INTO abasto.producto (empresa_id, codigo, descripcion, costo_unitario_clp) "
        "VALUES (%s, %s, 'Producto Uno', 1000) RETURNING id",
        (empresa.id, codigo),
    ).fetchone()
    assert fila is not None
    con.execute(
        "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) "
        "SELECT %s, %s, %s, d, 3 FROM generate_series(0, '2026-10-30'::date - '2026-01-05'::date) i, "
        "LATERAL (SELECT '2026-01-05'::date + i AS d) f WHERE extract(isodow FROM d) < 6",
        (empresa.id, sucursal, fila[0]),
    )
    con.execute(
        "INSERT INTO abasto.foto_stock (empresa_id, sucursal_id, producto_id, fecha_datos, stock_fisico) "
        "SELECT %s, %s, %s, d, 40 FROM generate_series(0, '2026-10-30'::date - '2026-07-27'::date) i, "
        "LATERAL (SELECT '2026-07-27'::date + i AS d) f WHERE extract(isodow FROM d) < 6",
        (empresa.id, sucursal, fila[0]),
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


@pytest.mark.bd
async def test_la_cache_no_cruza_sucursales(entorno_c6: EntornoC6) -> None:
    a = crear_empresa_c6(entorno_c6.base)
    otra = agregar_sucursal(entorno_c6.base, a)
    encargado = agregar_membresia(entorno_c6.base, a, rol="encargado_sucursal")  # solo la sucursal principal
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        with con.transaction():
            principal = _datos(con, a, "PP")
        with con.transaction():
            de_otra = _datos(con, a, "PO", otra)
    del_encargado = a.contexto(encargado, "encargado_sucursal", (a.sucursal_principal_id,))
    for orden in ((a.contexto(), del_encargado), (del_encargado, a.contexto())):
        simulacion.vaciar_cache()
        vistos: dict[str, tuple[set[str], set[str], Any]] = {}
        for contexto in orden:
            async with sesion_de_empresa(entorno_c6.motores.api, contexto) as s:
                r = await simulacion.correr_simulacion(s)
                assert await simulacion.en_cache(s) is r
                datos = await herramientas.ejecutar(s, "ver_prueba_con_el_pasado", {})
            vistos[contexto.rol.value] = ({p.sucursal_id for p in r.productos}, {p.producto_id for p in r.productos}, datos)
        assert vistos["administrador"][:2] == ({str(a.sucursal_principal_id), str(otra)}, {str(principal), str(de_otra)})
        assert vistos["encargado_sucursal"][:2] == ({str(a.sucursal_principal_id)}, {str(principal)})
        assert {p["codigo"] for p in vistos["encargado_sucursal"][2]["destacados"]} <= {"PP"}
