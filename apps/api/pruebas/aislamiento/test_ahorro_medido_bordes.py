"""Bordes del ahorro medido (spec 2026-11-27) que no deben mostrar un ahorro que no existe.

Datos sintéticos con el armado de las pruebas de aislamiento: productos con venta 3 por día hábil desde el 05-01 y stock 40 en
fotos diarias del 27-07 al 30-10-2026; el primer pedido desde sugerencias es del 28-09.

1. Una sucursal que no sube foto algunos días no baja el inventario de la empresa: cada sucursal se promedia en sus días con foto.
2. Un borrador que Abastín armó solo (o uno que nadie aprobó) no es uso real: no corta la línea base ni suma horas ahorradas.
"""

from typing import Any
from uuid import UUID

import psycopg
import pytest
from aislamiento.test_ahorro_medido_por_empresa import _pedido_desde_sugerencia
from aislamiento.test_simulacion_por_empresa import _datos
from utiles_planes import EmpresaC6, EntornoC6, agregar_sucursal, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.compras import ahorro_medido


async def _medir(entorno: EntornoC6, empresa: EmpresaC6) -> dict[str, Any]:
    async with sesion_de_empresa(entorno.motores.api, empresa.contexto()) as s:
        return ahorro_medido.salida(*await ahorro_medido.medir(s))


def _otra_orden(
    con: psycopg.Connection[Any], empresa: EmpresaC6, base: UUID, numero: int, *, estado: str, origen: str, creada: str
) -> None:
    """Copia la OC `base` (mismo proveedor, sucursal y línea desde sugerencia) con otro número, estado, origen y fecha."""
    fijar_contexto(con, empresa_id=empresa.id)
    fila = con.execute(
        "INSERT INTO abasto.orden_compra (empresa_id, numero, proveedor_id, sucursal_destino_id, origen, creado_en) "
        "SELECT empresa_id, %s, proveedor_id, sucursal_destino_id, %s, %s FROM abasto.orden_compra WHERE id = %s "
        "RETURNING id",
        (numero, origen, creada, base),
    ).fetchone()
    assert fila is not None
    con.execute(
        "INSERT INTO abasto.orden_compra_linea (empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp, "
        "cantidad_sugerida, resultado_motor_id) SELECT empresa_id, %s, producto_id, cantidad, costo_unitario_clp, "
        "cantidad_sugerida, resultado_motor_id FROM abasto.orden_compra_linea WHERE orden_compra_id = %s",
        (fila[0], base),
    )
    if estado != "borrador":  # nace en borrador, como toda OC
        con.execute("UPDATE abasto.orden_compra SET estado = %s WHERE id = %s", (estado, fila[0]))


@pytest.mark.bd
async def test_sucursal_sin_foto_algunos_dias_no_inventa_plata_parada_de_menos(entorno_c6: EntornoC6) -> None:
    completa, con_huecos = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    for empresa in (completa, con_huecos):
        otra = agregar_sucursal(entorno_c6.base, empresa)
        with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con, con.transaction():
            producto = _datos(con, empresa, "PA")
            _datos(con, empresa, "PB", otra)
            _pedido_desde_sugerencia(con, empresa, producto)
            if empresa is con_huecos:
                # Lo único distinto: en "ahora" (28-09 al 30-10, 24 días hábiles: el 12-10 es feriado) la otra sucursal no subió
                # foto 4 viernes (09, 16, 23 y 30-10): 20 de 24 días, pasa el control del 80 %.
                con.execute(
                    "DELETE FROM abasto.foto_stock WHERE sucursal_id = %s AND fecha_datos >= '2026-10-05' "
                    "AND extract(isodow FROM fecha_datos) = 5",
                    (otra,),
                )
    sin_huecos, d = await _medir(entorno_c6, completa), await _medir(entorno_c6, con_huecos)
    assert d["estado"] == "medido" and d["supuestos"]["pares_panel"] == 2
    # Stock 40 a $1.000 en cada sucursal en los dos períodos: el inventario promedio es 2 × 40 × $1.000 en ambos.
    assert d["antes"]["inventario_promedio_clp"] == d["ahora"]["inventario_promedio_clp"] == 80_000
    # Las fotos que faltan no cambian nada: la plata parada y su costo de mantener son los mismos que con todas las fotos.
    partes, control = ({p["parte"]: p for p in m["partes"]} for m in (d, sin_huecos))
    for parte in ("inmovilizado", "costo_mantener"):
        assert (partes[parte]["valor"], partes[parte]["es_ahorro"]) == (control[parte]["valor"], control[parte]["es_ahorro"])
    assert d["ahora"]["dias_inventario"] == sin_huecos["ahora"]["dias_inventario"]


@pytest.mark.bd
async def test_borradores_de_abastin_no_cuentan_como_uso(entorno_c6: EntornoC6) -> None:
    a = crear_empresa_c6(entorno_c6.base)
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        with con.transaction():
            producto = _datos(con, a, "PA")
            borrador = _pedido_desde_sugerencia(con, a, producto, estado="borrador")
            con.execute("UPDATE abasto.orden_compra SET origen = 'abastin' WHERE id = %s", (borrador,))
            _otra_orden(con, a, borrador, 2, estado="por_aprobar", origen="abasto", creada="2026-09-29 12:00-03")
    sin_uso = await _medir(entorno_c6, a)
    assert sin_uso["estado"] == "sin_uso" and sin_uso["inicio_uso"] is None and sin_uso["partes"] == []

    # La persona aprobó una el 28-09: desde ahí hay uso. Los borradores de Abastín de "ahora" no suman horas.
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        with con.transaction():
            _otra_orden(con, a, borrador, 3, estado="aprobada", origen="abastin", creada="2026-09-28 08:00-03")
            _otra_orden(con, a, borrador, 4, estado="borrador", origen="abastin", creada="2026-10-15 08:00-03")
            _otra_orden(con, a, borrador, 5, estado="anulada", origen="abasto", creada="2026-10-16 08:00-03")
    d = await _medir(entorno_c6, a)
    assert d["estado"] == "medido" and str(d["inicio_uso"]) == "2026-09-28"
    horas = {p["parte"]: p for p in d["partes"]}["horas"]
    assert horas["formula_con_numeros"].startswith("(1 × 2 + 1 × 15) / 60 = ")
    assert "que aprobaste o enviaste" in horas["origen"]
