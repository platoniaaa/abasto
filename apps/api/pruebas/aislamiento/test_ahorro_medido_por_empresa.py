"""El ahorro medido (spec 2026-11-27) solo cuenta lo de la empresa y las sucursales del contexto, y no escribe.

A tiene un producto con ventas, fotos del 27-07 al 30-10-2026 y un pedido desde sugerencias del 28-09; B tiene los mismos
datos pero ningún pedido. En el contexto de B el pedido de A no existe (`sin_uso`). Dentro de A, el Encargado de la sucursal
principal no ve las fotos ni el pedido de la otra. La herramienta de Abastín corre en solo lectura.
"""

from typing import Any
from uuid import UUID

import psycopg
import pytest
from aislamiento.test_simulacion_por_empresa import _datos
from utiles_planes import EmpresaC6, EntornoC6, agregar_membresia, agregar_sucursal, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.abastin import herramientas
from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.compras import ahorro_medido


def _pedido_desde_sugerencia(
    con: psycopg.Connection[Any],
    empresa: EmpresaC6,
    producto: UUID,
    sucursal: UUID | None = None,
    *,
    estado: str = "aprobada",
) -> UUID:
    """Una OC del 28-09 con una línea desde una sugerencia; por defecto aprobada (un borrador sin aprobar no es uso)."""
    fijar_contexto(con, empresa_id=empresa.id)
    sucursal = sucursal or empresa.sucursal_principal_id

    def uno(sql: str, *p: object) -> Any:
        fila = con.execute(sql, p).fetchone()
        assert fila is not None
        return fila[0]

    proveedor = uno(
        "INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
        "VALUES (%s, 'PV1', 'Proveedor Uno', 7) RETURNING id",
        empresa.id,
    )
    corrida = uno(
        "INSERT INTO abasto.corrida_motor (empresa_id, fecha_corte, dias_ventana, nivel_servicio, dias_recientes, "
        "dias_cobertura) VALUES (%s, '2026-09-28', 90, 0.95, 28, 14) RETURNING id",
        empresa.id,
    )
    resultado = uno(
        "INSERT INTO abasto.resultado_motor (empresa_id, corrida_id, producto_id, sucursal_id, dd, sigma, transito, "
        "posicion_inventario, stock_seguridad, punto_pedido, nivel_objetivo, q_bruta, sugerido, moq, multiplo, "
        "es_riesgo_quiebre, exceso, motivo, explicacion) "
        "VALUES (%s, %s, %s, %s, 1, 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, false, 0, 'reponer', ARRAY['prueba']) RETURNING id",
        empresa.id,
        corrida,
        producto,
        sucursal,
    )
    orden = uno(
        "INSERT INTO abasto.orden_compra (empresa_id, numero, proveedor_id, sucursal_destino_id, creado_en) "
        "VALUES (%s, 1, %s, %s, '2026-09-28 12:00-03') RETURNING id",
        empresa.id,
        proveedor,
        sucursal,
    )
    con.execute(
        "INSERT INTO abasto.orden_compra_linea (empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp, "
        "cantidad_sugerida, resultado_motor_id) VALUES (%s, %s, %s, 10, 1000, 10, %s)",
        (empresa.id, orden, producto, resultado),
    )
    if estado != "borrador":  # nace en borrador, como toda OC
        con.execute("UPDATE abasto.orden_compra SET estado = %s WHERE id = %s", (estado, orden))
    return UUID(str(orden))


async def _medir(entorno: EntornoC6, contexto: Any) -> dict[str, Any]:
    async with sesion_de_empresa(entorno.motores.api, contexto) as s:
        return ahorro_medido.salida(*await ahorro_medido.medir(s))


@pytest.mark.bd
async def test_cada_empresa_mide_solo_lo_suyo(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        with con.transaction():
            producto = _datos(con, a, "PA")
            _pedido_desde_sugerencia(con, a, producto)
        with con.transaction():
            _datos(con, b, "PB")
    de_a = await _medir(entorno_c6, a.contexto())
    assert de_a["estado"] == "medido" and str(de_a["inicio_uso"]) == "2026-09-28"
    assert de_a["supuestos"]["pares_panel"] == 1
    de_b = await _medir(entorno_c6, b.contexto())
    assert de_b["estado"] == "sin_uso" and de_b["partes"] == []
    async with sesion_de_empresa(entorno_c6.motores.api, b.contexto()) as s:
        datos = await herramientas.ejecutar(s, "ver_ahorro_medido", {})  # en solo lectura: no puede escribir
    assert datos["estado"] == "sin_uso"


@pytest.mark.bd
async def test_un_encargado_solo_mide_sus_sucursales(entorno_c6: EntornoC6) -> None:
    a = crear_empresa_c6(entorno_c6.base)
    otra = agregar_sucursal(entorno_c6.base, a)
    encargado = agregar_membresia(entorno_c6.base, a, rol="encargado_sucursal")  # solo la sucursal principal
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        with con.transaction():
            producto = _datos(con, a, "PO", otra)
            _pedido_desde_sugerencia(con, a, producto, otra)
    assert (await _medir(entorno_c6, a.contexto()))["estado"] == "medido"
    del_encargado = await _medir(entorno_c6, a.contexto(encargado, "encargado_sucursal", (a.sucursal_principal_id,)))
    assert del_encargado["estado"] == "sin_uso" and del_encargado["supuestos"] is None
