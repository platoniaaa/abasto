"""Las vistas de Stock, Ventas y Compras (especificación del 26-11-2026) no cruzan empresas ni sucursales.

La frescura: A y B tienen sus sucursales, su stock, sus ventas y su conector, con fechas y nombres distintos. En el contexto de
cada una solo sale lo suyo. La tabla `sucursal` y las de conectores no se filtran por sucursal en la base: un Encargado de una de
varias sucursales no ve ni el nombre ni las fechas de las demás, y pedir una que no es suya da el mismo 404 que una inexistente.
"""

from datetime import date
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg.types.json import Jsonb
from utiles_planes import EmpresaC6, EntornoC6, agregar_membresia, agregar_sucursal, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.bd.adaptador import ContextoC7, sesion_de_lectura
from abasto_api.compras.frescura import Frescura, frescura
from abasto_api.errores import CodigoError, ErrorAbasto

HOY = date(2026, 11, 23)


def _datos(con: psycopg.Connection[Any], empresa: EmpresaC6, sucursal: UUID, producto: UUID, fecha: date) -> None:
    fijar_contexto(con, empresa_id=empresa.id)
    con.execute(
        "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) VALUES (%s, %s, %s, %s, 1)",
        (empresa.id, sucursal, producto, fecha),
    )
    con.execute(
        "INSERT INTO abasto.foto_stock (empresa_id, sucursal_id, producto_id, fecha_datos, stock_fisico) "
        "VALUES (%s, %s, %s, %s, 1)",
        (empresa.id, sucursal, producto, fecha),
    )


def _producto(con: psycopg.Connection[Any], empresa: EmpresaC6) -> UUID:
    fijar_contexto(con, empresa_id=empresa.id)
    fila = con.execute(
        "INSERT INTO abasto.producto (empresa_id, codigo, descripcion) VALUES (%s, 'P', 'Producto') RETURNING id",
        (empresa.id,),
    ).fetchone()
    assert fila is not None
    return UUID(str(fila[0]))


def _conector(con: psycopg.Connection[Any], empresa: EmpresaC6, nombre: str) -> None:
    fijar_contexto(con, empresa_id=empresa.id)
    conector = uuid4()
    con.execute(
        "INSERT INTO abasto.conector (id, empresa_id, tipo, nombre, activo) VALUES (%s, %s, 'webhook', %s, false)",
        (conector, empresa.id, nombre),
    )
    detalle = {"tipos": [{"tipo": "ventas", "omitidas": 1, "errores": [], "avisos": [f"Detalle de {nombre}"]}]}
    con.execute(
        "INSERT INTO abasto.conector_ejecucion (empresa_id, conector_id, disparo, resultado, terminada_en, detalle) "
        "VALUES (%s, %s, 'webhook', 'parcial', now(), %s)",
        (empresa.id, conector, Jsonb(detalle)),
    )


async def _ver(entorno: EntornoC6, contexto: ContextoC7, pedidas: list[UUID] | None = None) -> Frescura:
    async with sesion_de_lectura(entorno.motores.api, contexto) as sesion:
        return await frescura(sesion, HOY, pedidas)


@pytest.mark.bd
async def test_la_frescura_no_cruza_empresas_ni_sucursales(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    norte = agregar_sucursal(entorno_c6.base, a)
    sur = agregar_sucursal(entorno_c6.base, a)
    encargado = agregar_membresia(entorno_c6.base, a, rol="encargado_sucursal")  # solo la sucursal principal
    principal = a.sucursal_principal_id
    fechas = {principal: date(2026, 11, 2), norte: date(2026, 11, 10), sur: date(2026, 11, 20)}
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        with con.transaction():
            de_a = _producto(con, a)
        with con.transaction():
            de_b = _producto(con, b)
        for sucursal, fecha in fechas.items():
            with con.transaction():
                _datos(con, a, sucursal, de_a, fecha)
        with con.transaction():
            _datos(con, b, b.sucursal_principal_id, de_b, date(2026, 11, 22))
        with con.transaction():
            _conector(con, a, "Receptor de A")
        with con.transaction():
            _conector(con, b, "Receptor de B")

    todo = await _ver(entorno_c6, a.contexto())
    assert {s.sucursal_id: (s.stock_fecha, s.ventas_hasta) for s in todo.sucursales} == {s: (f, f) for s, f in fechas.items()}
    assert {s.conector for s in todo.sincronizaciones} == {"Receptor de A"}

    de_b_visto = await _ver(entorno_c6, b.contexto())
    assert [(s.sucursal_id, s.stock_fecha) for s in de_b_visto.sucursales] == [(b.sucursal_principal_id, date(2026, 11, 22))]
    assert {s.conector for s in de_b_visto.sincronizaciones} == {"Receptor de B"}
    for oculto in (*(str(s) for s in fechas), "Receptor de A"):
        assert oculto not in de_b_visto.model_dump_json()

    del_encargado = a.contexto(encargado, "encargado_sucursal", (principal,))
    suyo = await _ver(entorno_c6, del_encargado)
    assert [(s.sucursal_id, s.stock_fecha, s.ventas_hasta, s.stock_con_foto) for s in suyo.sucursales] == [
        (principal, fechas[principal], fechas[principal], 1)
    ]
    assert {x.sucursal_id for x in suyo.avisos} == {principal, None}
    for oculto in (str(norte), str(sur), f"Sucursal s{norte.hex[:8]}", f"Sucursal s{sur.hex[:8]}", "Detalle de", "de B"):
        assert oculto not in suyo.model_dump_json()

    sin_sucursales = await _ver(entorno_c6, a.contexto(encargado, "encargado_sucursal", ()))
    assert sin_sucursales.sucursales == []

    ajenas = [
        (del_encargado, [norte]),
        (del_encargado, [principal, sur]),
        (a.contexto(), [b.sucursal_principal_id]),
        (b.contexto(), [principal]),
        (a.contexto(), [uuid4()]),
    ]
    for contexto, pedidas in ajenas:
        with pytest.raises(ErrorAbasto) as error:
            await _ver(entorno_c6, contexto, pedidas)
        assert error.value.codigo is CodigoError.NO_ENCONTRADO
