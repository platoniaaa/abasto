"""Las vistas de Stock, Ventas y Compras (especificación del 26-11-2026) no cruzan empresas ni sucursales.

La frescura: A y B tienen sus sucursales, su stock, sus ventas y su conector, con fechas y nombres distintos. En el contexto de
cada una solo sale lo suyo. La tabla `sucursal` y las de conectores no se filtran por sucursal en la base: un Encargado de una de
varias sucursales no ve ni el nombre ni las fechas de las demás, y pedir una que no es suya da el mismo 404 que una inexistente.

El stock: las filas, los totales, los conteos de lo que no se muestra y la fecha del cálculo son solo de la empresa y de las
sucursales de quien pregunta.

Las ventas: lo mismo para las filas, el resumen, los totales, los huecos, las fechas de los datos y el detalle de un producto.
Un `producto_id` de otra empresa da el mismo 404 que uno inexistente.

Las compras y las recepciones: las órdenes, las líneas, las recepciones, sus montos y totales y las órdenes sin enviar son
solo de la empresa y de las sucursales de quien pregunta. Un `proveedor_id` de otra empresa da el mismo 404 que uno
inexistente.
"""

from collections.abc import Awaitable, Callable
from datetime import date
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg.types.json import Jsonb
from utiles_planes import EmpresaC6, EntornoC6, agregar_membresia, agregar_sucursal, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.bd.adaptador import ContextoC7, sesion_de_lectura
from abasto_api.claves import ClavesPlataforma
from abasto_api.compras.frescura import Frescura, frescura
from abasto_api.compras.ver import StockSalida, parametros_de_stock, stock
from abasto_api.compras.ver_compras import (
    ESPECIFICACION_COMPRAS,
    ESPECIFICACION_LINEAS,
    ESPECIFICACION_RECEPCIONES,
    compras,
    lineas,
    parametros_de_compras,
    recepciones,
)
from abasto_api.compras.ver_ventas import (
    VentaProductoSalida,
    VentasSalida,
    parametros_de_venta_producto,
    parametros_de_ventas,
    venta_de_producto,
    ventas,
)
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.paginacion import EspecificacionLista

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


def _stock_de(
    con: psycopg.Connection[Any], empresa: EmpresaC6, sucursal: UUID, codigo: str, cantidad: str, *, eliminado: bool = False
) -> None:
    """Un producto nuevo con su foto de stock en `sucursal`."""
    fijar_contexto(con, empresa_id=empresa.id)
    fila = con.execute(
        "INSERT INTO abasto.producto (empresa_id, codigo, descripcion, eliminado_en) "
        "VALUES (%s, %s, %s, CASE WHEN %s THEN now() END) RETURNING id",
        (empresa.id, codigo, f"Producto {codigo}", eliminado),
    ).fetchone()
    assert fila is not None
    con.execute(
        "INSERT INTO abasto.foto_stock (empresa_id, sucursal_id, producto_id, fecha_datos, stock_fisico) "
        "VALUES (%s, %s, %s, %s, %s)",
        (empresa.id, sucursal, fila[0], HOY, cantidad),
    )


def _sin_datos(con: psycopg.Connection[Any], empresa: EmpresaC6, codigo: str) -> None:
    fijar_contexto(con, empresa_id=empresa.id)
    con.execute("INSERT INTO abasto.producto (empresa_id, codigo) VALUES (%s, %s)", (empresa.id, codigo))


async def _ver_stock(entorno: EntornoC6, contexto: ContextoC7, **consulta: str) -> StockSalida:
    parametros = parametros_de_stock(consulta, ClavesPlataforma.por_defecto())
    async with sesion_de_lectura(entorno.motores.api, contexto) as sesion:
        return await stock(sesion, HOY, parametros, b"clave-de-prueba")


@pytest.mark.bd
async def test_el_stock_no_cruza_empresas_ni_sucursales(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    norte = agregar_sucursal(entorno_c6.base, a)
    cerrada = agregar_sucursal(entorno_c6.base, a, activa=False)
    encargado = agregar_membresia(entorno_c6.base, a, rol="encargado_sucursal")  # solo la sucursal principal
    principal = a.sucursal_principal_id
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        for empresa, sucursal, codigo, cantidad, eliminado in (
            (a, principal, "PROPIO", "1.5", False),
            (a, norte, "NORTE", "700.5", False),
            (a, norte, "BORRADO-NORTE", "700.5", True),
            (a, cerrada, "CERRADA", "800.5", False),
            (b, b.sucursal_principal_id, "DE-B", "900.5", False),
            (b, b.sucursal_principal_id, "BORRADO-B", "900.5", True),
        ):
            with con.transaction():
                _stock_de(con, empresa, sucursal, codigo, cantidad, eliminado=eliminado)
        for empresa, codigo in ((a, "VACIO-A"), (b, "VACIO-B"), (b, "VACIO-B2")):
            with con.transaction():
                _sin_datos(con, empresa, codigo)
        with con.transaction():
            fijar_contexto(con, empresa_id=b.id)
            con.execute(
                "INSERT INTO abasto.corrida_motor (empresa_id, fecha_corte, dias_ventana, nivel_servicio, dias_recientes, "
                "dias_cobertura) VALUES (%s, %s, 90, 0.95, 28, 14)",
                (b.id, HOY),
            )

    def resumen(r: StockSalida) -> tuple[Any, ...]:
        return (
            sorted(f.codigo for f in r.datos),
            r.totales.filas,
            r.pagina.total,
            [u.stock for u in r.totales.por_unidad],
            (r.eliminados_con_stock, r.productos_sin_datos, r.en_sucursales_inactivas),
            r.fecha_calculo,
        )

    de_a = await _ver_stock(entorno_c6, a.contexto())
    assert resumen(de_a) == (["NORTE", "PROPIO"], 2, 2, [702.0], (1, 1, 1), None)
    de_b_visto = await _ver_stock(entorno_c6, b.contexto())
    assert resumen(de_b_visto) == (["DE-B"], 1, 1, [900.5], (1, 2, 0), HOY)
    for oculto in (str(principal), str(norte), "PROPIO", "700.5", "800.5"):
        assert oculto not in de_b_visto.model_dump_json()

    del_encargado = a.contexto(encargado, "encargado_sucursal", (principal,))
    suyo = await _ver_stock(entorno_c6, del_encargado)
    # NORTE, BORRADO-NORTE y CERRADA son de otras sucursales: para él esos productos no tienen datos y no cuentan.
    assert resumen(suyo) == (["PROPIO"], 1, 1, [1.5], (0, 3, 0), None)
    for oculto in (str(norte), str(cerrada), "NORTE", "CERRADA", "700.5", "800.5", "DE-B"):
        assert oculto not in suyo.model_dump_json()
    nada = await _ver_stock(entorno_c6, a.contexto(encargado, "encargado_sucursal", ()))
    assert (nada.datos, nada.totales.filas, nada.eliminados_con_stock, nada.en_sucursales_inactivas) == ([], 0, 0, 0)

    ajenas = [
        (del_encargado, str(norte)),
        (del_encargado, f"{principal},{norte}"),
        (a.contexto(), str(b.sucursal_principal_id)),
        (b.contexto(), str(principal)),
        (a.contexto(), str(cerrada)),
        (a.contexto(), str(uuid4())),
    ]
    for contexto, pedida in ajenas:
        with pytest.raises(ErrorAbasto) as error:
            await _ver_stock(entorno_c6, contexto, sucursal_id=pedida)
        assert error.value.codigo is CodigoError.NO_ENCONTRADO


def _venta_de(con: psycopg.Connection[Any], empresa: EmpresaC6, sucursal: UUID, producto: UUID, cantidad: str) -> None:
    fijar_contexto(con, empresa_id=empresa.id)
    con.execute(
        "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) VALUES (%s, %s, %s, %s, %s)",
        (empresa.id, sucursal, producto, date(2026, 11, 3), cantidad),
    )


async def _ver_ventas(entorno: EntornoC6, contexto: ContextoC7, **consulta: str) -> VentasSalida:
    parametros = parametros_de_ventas(consulta, HOY, ClavesPlataforma.por_defecto())
    async with sesion_de_lectura(entorno.motores.api, contexto) as sesion:
        return await ventas(sesion, HOY, parametros, b"clave-de-prueba")


async def _ver_producto(entorno: EntornoC6, contexto: ContextoC7, producto: UUID, **consulta: str) -> VentaProductoSalida:
    parametros = parametros_de_venta_producto({"producto_id": str(producto), **consulta}, HOY)
    async with sesion_de_lectura(entorno.motores.api, contexto) as sesion:
        return await venta_de_producto(sesion, HOY, parametros)


@pytest.mark.bd
async def test_las_ventas_no_cruzan_empresas_ni_sucursales(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    norte = agregar_sucursal(entorno_c6.base, a)
    cerrada = agregar_sucursal(entorno_c6.base, a, activa=False)
    encargado = agregar_membresia(entorno_c6.base, a, rol="encargado_sucursal")  # solo la sucursal principal
    principal = a.sucursal_principal_id
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        with con.transaction():
            de_a = _producto(con, a)
        with con.transaction():
            de_b = _producto(con, b)
        for empresa, sucursal, producto, cantidad in (
            (a, principal, de_a, "1.5"),
            (a, norte, de_a, "700.5"),
            (a, cerrada, de_a, "800.5"),
            (b, b.sucursal_principal_id, de_b, "900.5"),
        ):
            with con.transaction():
                _venta_de(con, empresa, sucursal, producto, cantidad)

    def resumen(r: VentasSalida) -> tuple[Any, ...]:
        return (
            [(f.producto_id, f.netas) for f in r.datos],
            r.pagina.total,
            [t.netas for t in r.totales],
            {x.sucursal_id for x in r.resumen},
        )

    de_toda_a = await _ver_ventas(entorno_c6, a.contexto())
    assert resumen(de_toda_a) == ([(de_a, 1502.5)], 1, [1502.5], {principal, norte, cerrada})
    de_b_visto = await _ver_ventas(entorno_c6, b.contexto())
    assert resumen(de_b_visto) == ([(de_b, 900.5)], 1, [900.5], {b.sucursal_principal_id})
    for oculto in (str(principal), str(norte), str(de_a), "700.5", "800.5"):
        assert oculto not in de_b_visto.model_dump_json()

    del_encargado = a.contexto(encargado, "encargado_sucursal", (principal,))
    suyo = await _ver_ventas(entorno_c6, del_encargado)
    assert resumen(suyo) == ([(de_a, 1.5)], 1, [1.5], {principal})
    detalle = await _ver_producto(entorno_c6, del_encargado, de_a)
    assert ([(f.sucursal_id, f.netas) for f in detalle.filas], detalle.netas) == ([(principal, 1.5)], 1.5)
    for visto in (suyo.model_dump_json(), detalle.model_dump_json()):
        for oculto in (str(norte), str(cerrada), str(de_b), "700.5", "800.5", "900.5"):
            assert oculto not in visto
    sin = a.contexto(encargado, "encargado_sucursal", ())
    nada = await _ver_ventas(entorno_c6, sin)
    assert (nada.datos, nada.totales, nada.resumen, nada.huecos, nada.datos_desde, nada.datos_hasta) == (
        [],
        [],
        [],
        [],
        None,
        None,
    )
    assert (await _ver_producto(entorno_c6, sin, de_a)).filas == []

    ajenas = [
        (del_encargado, str(norte)),
        (del_encargado, f"{principal},{norte}"),
        (a.contexto(), str(b.sucursal_principal_id)),
        (b.contexto(), str(principal)),
        (a.contexto(), str(cerrada)),
        (a.contexto(), str(uuid4())),
    ]
    for contexto, pedida in ajenas:
        with pytest.raises(ErrorAbasto) as error:
            await _ver_ventas(entorno_c6, contexto, sucursal_id=pedida)
        assert error.value.codigo is CodigoError.NO_ENCONTRADO
        with pytest.raises(ErrorAbasto) as error:
            await _ver_producto(entorno_c6, contexto, de_b if contexto.empresa_id == b.id else de_a, sucursal_id=pedida)
        assert error.value.codigo is CodigoError.NO_ENCONTRADO
    for contexto, producto in ((a.contexto(), de_b), (b.contexto(), de_a), (del_encargado, de_b), (a.contexto(), uuid4())):
        with pytest.raises(ErrorAbasto) as error:
            await _ver_producto(entorno_c6, contexto, producto)
        assert error.value.codigo is CodigoError.NO_ENCONTRADO


def _compra_de(con: psycopg.Connection[Any], empresa: EmpresaC6, sucursal: UUID, producto: UUID, numero: int, costo: str) -> UUID:
    """Una orden enviada de una unidad con su recepción, y un borrador; devuelve el proveedor."""
    fijar_contexto(con, empresa_id=empresa.id)
    proveedor, orden, linea, recepcion = uuid4(), uuid4(), uuid4(), uuid4()
    con.execute(
        "INSERT INTO abasto.proveedor (id, empresa_id, codigo, nombre, plazo_declarado_dias_corridos) VALUES (%s, %s, %s, %s, 5)",
        (proveedor, empresa.id, f"PV{numero}", f"Proveedor {numero}"),
    )
    for id_, n, estado in ((orden, numero, "enviada"), (uuid4(), numero + 100, "borrador")):
        con.execute(
            "INSERT INTO abasto.orden_compra (id, empresa_id, numero, proveedor_id, sucursal_destino_id, estado, medio_envio, "
            "fecha_envio, monto_total_clp) VALUES (%s, %s, %s, %s, %s, %s, 'pdf', %s, %s)",
            (id_, empresa.id, n, proveedor, sucursal, estado, date(2026, 11, 3), costo),
        )
    con.execute(
        "INSERT INTO abasto.orden_compra_linea (id, empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp) "
        "VALUES (%s, %s, %s, %s, 1, %s)",
        (linea, empresa.id, orden, producto, costo),
    )
    con.execute(
        "INSERT INTO abasto.recepcion (id, empresa_id, orden_compra_id, sucursal_id, fecha_recepcion) "
        "VALUES (%s, %s, %s, %s, %s)",
        (recepcion, empresa.id, orden, sucursal, date(2026, 11, 4)),
    )
    con.execute(
        "INSERT INTO abasto.recepcion_linea (empresa_id, recepcion_id, orden_compra_linea_id, producto_id, cantidad) "
        "VALUES (%s, %s, %s, %s, 1)",
        (empresa.id, recepcion, linea, producto),
    )
    return proveedor


_LISTAS_DE_COMPRAS: tuple[tuple[Callable[..., Awaitable[Any]], EspecificacionLista], ...] = (
    (compras, ESPECIFICACION_COMPRAS),
    (lineas, ESPECIFICACION_LINEAS),
    (recepciones, ESPECIFICACION_RECEPCIONES),
)


async def _ver_compras(entorno: EntornoC6, contexto: ContextoC7, **consulta: str) -> list[Any]:
    """Órdenes, productos pedidos y recepciones con los mismos parámetros (`q` busca por proveedor en las órdenes)."""
    salidas = []
    for funcion, especificacion in _LISTAS_DE_COMPRAS:
        propia = {**consulta, "q": "Proveedor"} if funcion is compras and "q" in consulta else consulta
        parametros = parametros_de_compras(propia, especificacion, ClavesPlataforma.por_defecto())
        async with sesion_de_lectura(entorno.motores.api, contexto) as sesion:
            salidas.append(await funcion(sesion, parametros, b"clave-de-prueba"))
    return salidas


@pytest.mark.bd
async def test_las_compras_no_cruzan_empresas_ni_sucursales(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    norte = agregar_sucursal(entorno_c6.base, a)
    cerrada = agregar_sucursal(entorno_c6.base, a, activa=False)
    encargado = agregar_membresia(entorno_c6.base, a, rol="encargado_sucursal")  # solo la sucursal principal
    principal = a.sucursal_principal_id
    proveedores: dict[str, UUID] = {}
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        with con.transaction():
            de_a = _producto(con, a)
        with con.transaction():
            de_b = _producto(con, b)
        for nombre, empresa, sucursal, producto, numero, costo in (
            ("principal", a, principal, de_a, 1, "111.5"),
            ("norte", a, norte, de_a, 2, "700.5"),
            ("cerrada", a, cerrada, de_a, 3, "800.5"),
            ("de_b", b, b.sucursal_principal_id, de_b, 1, "900.5"),
        ):
            with con.transaction():
                proveedores[nombre] = _compra_de(con, empresa, sucursal, producto, numero, costo)

    def resumen(salidas: list[Any]) -> tuple[Any, ...]:
        ordenes, pedidas, recibidas = salidas
        return (
            sorted(f.monto_estimado_clp for f in ordenes.datos),
            (ordenes.totales.ordenes, ordenes.totales.monto_estimado_clp, ordenes.sin_enviar, ordenes.pagina.total),
            (len(pedidas.datos), pedidas.monto_estimado_clp, [t.pedido for t in pedidas.totales], pedidas.pagina.total),
            (len(recibidas.datos), recibidas.total_recepciones, recibidas.pagina.total),
        )

    de_toda_a = await _ver_compras(entorno_c6, a.contexto())
    assert resumen(de_toda_a) == ([111.5, 700.5, 800.5], (3, 1612.5, 3, 3), (3, 1612.5, [3.0], 3), (3, 3, 3))
    de_b_visto = await _ver_compras(entorno_c6, b.contexto())
    assert resumen(de_b_visto) == ([900.5], (1, 900.5, 1, 1), (1, 900.5, [1.0], 1), (1, 1, 1))
    for salida in de_b_visto:
        for oculto in (str(principal), str(norte), str(de_a), "111.5", "700.5", "800.5"):
            assert oculto not in salida.model_dump_json()

    del_encargado = a.contexto(encargado, "encargado_sucursal", (principal,))
    consultas: list[dict[str, str]] = [{}, {"q": "Producto"}, {"sucursal_id": str(principal)}]
    for consulta in consultas:
        suyo = await _ver_compras(entorno_c6, del_encargado, **consulta)
        assert resumen(suyo) == ([111.5], (1, 111.5, 1, 1), (1, 111.5, [1.0], 1), (1, 1, 1))
        for salida in suyo:
            for oculto in (str(norte), str(cerrada), str(de_b), "700.5", "800.5", "900.5"):
                assert oculto not in salida.model_dump_json()
    # El proveedor de una orden de otra sucursal es de la empresa: se puede pedir y no trae nada.
    nada: tuple[Any, ...] = ([], (0, 0.0, 1, 0), (0, 0.0, [], 0), (0, 0, 0))
    assert resumen(await _ver_compras(entorno_c6, del_encargado, proveedor_id=str(proveedores["norte"]))) == nada
    sin_sucursales = await _ver_compras(entorno_c6, a.contexto(encargado, "encargado_sucursal", ()))
    assert resumen(sin_sucursales) == ([], (0, 0.0, 0, 0), (0, 0.0, [], 0), (0, 0, 0))

    ajenas: list[tuple[ContextoC7, dict[str, str]]] = [
        (del_encargado, {"sucursal_id": str(norte)}),
        (del_encargado, {"sucursal_id": f"{principal},{norte}"}),
        (a.contexto(), {"sucursal_id": str(b.sucursal_principal_id)}),
        (b.contexto(), {"sucursal_id": str(principal)}),
        (a.contexto(), {"sucursal_id": str(cerrada)}),
        (a.contexto(), {"sucursal_id": str(uuid4())}),
        (a.contexto(), {"proveedor_id": str(proveedores["de_b"])}),
        (b.contexto(), {"proveedor_id": f"{proveedores['de_b']},{proveedores['principal']}"}),
        (del_encargado, {"proveedor_id": str(proveedores["de_b"])}),
        (a.contexto(), {"proveedor_id": str(uuid4())}),
    ]
    for contexto, consulta in ajenas:
        for funcion, especificacion in _LISTAS_DE_COMPRAS:
            parametros = parametros_de_compras(consulta, especificacion, ClavesPlataforma.por_defecto())
            with pytest.raises(ErrorAbasto) as error:
                async with sesion_de_lectura(entorno_c6.motores.api, contexto) as sesion:
                    await funcion(sesion, parametros, b"clave-de-prueba")
            assert error.value.codigo is CodigoError.NO_ENCONTRADO
