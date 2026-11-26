"""Lo que habrías ahorrado (T6 de confianza) solo cuenta lo de la empresa del contexto y no escribe.

A tiene un producto con 10 meses de ventas, fotos de los últimos 3 meses y una OC armada hoy; B no tiene nada. En el contexto de
B no aparece la simulación ni la OC de A (aunque la de A ya esté en caché), y la herramienta de Abastín corre en solo lectura.
"""

from typing import Any

import psycopg
import pytest
from aislamiento.test_simulacion_por_empresa import _datos
from utiles_planes import EmpresaC6, EntornoC6, crear_empresa_c6
from utiles_puerta import fijar_contexto

from abasto_api.abastin import herramientas
from abasto_api.bd.adaptador import sesion_de_empresa
from abasto_api.compras import ahorro, simulacion


def _orden(con: psycopg.Connection[Any], empresa: EmpresaC6) -> None:
    fijar_contexto(con, empresa_id=empresa.id)
    fila = con.execute(
        "INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
        "VALUES (%s, 'PV1', 'Proveedor Uno', 7) RETURNING id",
        (empresa.id,),
    ).fetchone()
    assert fila is not None
    con.execute(
        "INSERT INTO abasto.orden_compra (empresa_id, numero, proveedor_id, sucursal_destino_id) VALUES (%s, 1, %s, %s)",
        (empresa.id, fila[0], empresa.sucursal_principal_id),
    )


@pytest.mark.bd
async def test_cada_empresa_ve_solo_su_ahorro(entorno_c6: EntornoC6) -> None:
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con:
        with con.transaction():
            _datos(con, a, "PA")
        with con.transaction():
            _orden(con, a)
    simulacion.vaciar_cache()
    async with sesion_de_empresa(entorno_c6.motores.api, a.contexto()) as s:
        resultado = await ahorro.ahorro(s)
    assert resultado is not None
    de_a, sim_a = resultado
    assert sim_a is not None and sim_a.suficiente
    assert de_a.detalle[0]["pedidos"] == 1 and de_a.horas_mes == 0.25
    assert de_a.quiebres_evitados_dias is not None
    async with sesion_de_empresa(entorno_c6.motores.api, b.contexto()) as s:
        assert await ahorro.ahorro(s, calcular=False) is None  # la caché de A no le sirve a B
        datos = await herramientas.ejecutar(s, "ver_ahorro", {})  # en solo lectura: no puede escribir
    assert datos["disponible"] is True and datos["horas_mes"] == 0
    assert datos["quiebres_evitados_dias"] is None and datos["inmovilizado_liberado_clp"] is None
    assert datos["partes_sin_dato"] == ["historia", "costo_pedir"]
    assert datos["partes"][0]["formula_con_numeros"] == "(0 × 2 + 0 × 15) / 60 = 0 horas al mes"
