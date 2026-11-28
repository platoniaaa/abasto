"""Lo que Abastín lee de traslados y de la fecha de los datos (05 L01, L15; RF-ABA-060) es solo de la empresa y las sucursales
del contexto.

A tiene la red de sucursales del plan, tres sucursales y dos traslados en borrador: uno de la principal a la norte y otro de
la norte a la sur. En el contexto de B, `ver_traslados` y `ver_frescura_datos` no ven nada de A. Un Encargado de la sucursal
principal ve solo el traslado que la toca y solo la fecha de los datos de su sucursal.
"""

from datetime import timedelta
from typing import Any
from uuid import UUID

import psycopg
import pytest
from utiles_planes import EntornoC6, agregar_membresia, agregar_sucursal, ahora, crear_empresa_c6, nueva_version_de_plan
from utiles_puerta import fijar_contexto

from abasto_api.abastin import herramientas
from abasto_api.bd.adaptador import ContextoC7, sesion_de_empresa


async def _ejecutar(entorno: EntornoC6, contexto: ContextoC7, nombre: str) -> Any:
    async with sesion_de_empresa(entorno.motores.api, contexto) as s:
        return await herramientas.ejecutar(s, nombre, {})


def _traslado(con: psycopg.Connection[Any], empresa_id: UUID, numero: int, origen: UUID, destino: UUID) -> None:
    con.execute(
        "INSERT INTO abasto.traslado (empresa_id, numero, sucursal_origen_id, sucursal_destino_id, estado, tipo) "
        "VALUES (%s, %s, %s, %s, 'borrador', 'entre_sucursales')",
        (empresa_id, numero, origen, destino),
    )


@pytest.mark.bd
async def test_abastin_lee_traslados_y_fecha_de_datos_solo_de_su_empresa_y_sucursales(entorno_c6: EntornoC6) -> None:
    nueva_version_de_plan(entorno_c6.base, "gratis", vigente_desde=ahora() - timedelta(minutes=1), red_multisucursal=True)
    a, b = crear_empresa_c6(entorno_c6.base), crear_empresa_c6(entorno_c6.base)
    norte, sur = agregar_sucursal(entorno_c6.base, a), agregar_sucursal(entorno_c6.base, a)
    encargado = agregar_membresia(entorno_c6.base, a, rol="encargado_sucursal")  # solo la sucursal principal
    with psycopg.connect(entorno_c6.base.admin, autocommit=True) as con, con.transaction():
        fijar_contexto(con, empresa_id=a.id)
        _traslado(con, a.id, 1, a.sucursal_principal_id, norte)
        _traslado(con, a.id, 2, norte, sur)

    de_a = await _ejecutar(entorno_c6, a.contexto(), "ver_traslados")
    assert [t["numero"] for t in de_a["en_curso"]["traslados"]] == [2, 1]
    assert (await _ejecutar(entorno_c6, a.contexto(), "ver_frescura_datos"))["total"] == 3

    de_b = await _ejecutar(entorno_c6, b.contexto(), "ver_traslados")
    assert de_b["en_curso"] == {"total": 0, "hay_mas": False, "traslados": []}
    assert de_b["sugeridos"]["total"] == 0
    frescura_b = await _ejecutar(entorno_c6, b.contexto(), "ver_frescura_datos")
    assert frescura_b["total"] == 1
    assert "Sucursal s" not in repr(frescura_b)  # los nombres de las sucursales de A

    del_encargado = a.contexto(encargado, "encargado_sucursal", (a.sucursal_principal_id,))
    assert [t["numero"] for t in (await _ejecutar(entorno_c6, del_encargado, "ver_traslados"))["en_curso"]["traslados"]] == [1]
    frescura_encargado = await _ejecutar(entorno_c6, del_encargado, "ver_frescura_datos")
    assert [s["sucursal"] for s in frescura_encargado["sucursales"]] == ["Casa Matriz"]


@pytest.mark.bd
async def test_sin_la_red_del_plan_abastin_no_lee_traslados(entorno_c6: EntornoC6) -> None:
    a = crear_empresa_c6(entorno_c6.base)
    assert await _ejecutar(entorno_c6, a.contexto(), "ver_traslados") == {
        "error": "Tu plan no incluye traslados entre sucursales."
    }
