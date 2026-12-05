"""Los 7 indicadores de 04 §3.9 por HTTP: los que se pueden se calculan con números a mano; los que no, dicen qué falta y no
traen ningún número (RF-IND-010.CA4)."""

from datetime import date, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from cuentas.caso_a1 import AYER
from cuentas.test_flujo_compra import _calcular, _empresa_con_datos
from cuentas.test_recepcion_insistente import HOY, _en_trabajo, _enviada

from abasto_api.compras import indicadores_04
from abasto_api.compras.indicadores_04 import dias_habiles


def test_dias_habiles_sin_fines_de_semana_ni_feriados() -> None:
    # Lunes 2 a domingo 15 de noviembre de 2026: 10 días de semana, menos un feriado inventado para la prueba.
    assert dias_habiles(date(2026, 11, 2), date(2026, 11, 15), set()) == 10
    assert dias_habiles(date(2026, 11, 2), date(2026, 11, 15), {date(2026, 11, 4)}) == 9


@pytest.mark.bd
def test_los_siete_indicadores(cuentas: Any) -> None:
    cab = _empresa_con_datos(cuentas, "Indicadores", "indicadores@abasto.test")
    vacio = cuentas.cliente.get("/api/v1/indicadores/tablero", headers=cab).json()
    assert vacio["indicadores_04"] == []
    _calcular(cuentas, cab)
    tablero = cuentas.cliente.get("/api/v1/indicadores/tablero", headers=cab).json()
    por_clave = {i["clave"]: i for i in tablero["indicadores_04"]}
    assert list(por_clave) == [
        "disponibilidad_ab",
        "dias_inventario",
        "venta_perdida",
        "exceso",
        "sin_movimiento",
        "costo_mantener",
        "adherencia",
    ]
    for clave in ("disponibilidad_ab", "venta_perdida", "adherencia"):
        assert por_clave[clave]["estado"] == "faltan_datos"
        assert por_clave[clave]["valor"] is None and por_clave[clave]["motivo"]
    assert "Sin precios de venta" in por_clave["venta_perdida"]["motivo"]

    # A1: 30 u a $1.000 en la única foto (AYER); vende 3 y 5 u alternadas los 10 días hasta AYER.
    inicio = AYER.replace(day=1)
    feriados = {f[0] for f in cuentas.filas("SELECT fecha FROM abasto.feriado WHERE tipo <> 'regional'")}
    habiles = dias_habiles(inicio, AYER, feriados)
    cmv = sum((3 if i % 2 == 0 else 5) * 1000 for i in range(10) if AYER - timedelta(days=i) >= inicio)
    doi = por_clave["dias_inventario"]
    assert doi["estado"] == "calculado"
    assert doi["detalle"]["inventario_promedio_clp"] == 30000 and doi["detalle"]["cmv_clp"] == cmv
    assert doi["valor"] == round(30000 / (cmv / habiles), 1)

    mantener = por_clave["costo_mantener"]
    assert (mantener["valor"], mantener["detalle"]["rango_clp"], mantener["detalle"]["estimado"]) == (625, [375, 875], True)
    assert por_clave["exceso"]["valor"] == 0 and "drenado_motivo" in por_clave["exceso"]["detalle"]
    quieto = por_clave["sin_movimiento"]
    assert quieto["valor"] == 0 and "9 días" in quieto["texto"]


@pytest.mark.bd
def test_los_indicadores_son_de_cada_empresa(cuentas: Any) -> None:
    cab_a = _empresa_con_datos(cuentas, "Ind A", "inda@abasto.test")
    _calcular(cuentas, cab_a)
    persona = cuentas.persona("indb@abasto.test")
    cab_b = cuentas.cabeceras(persona, cuentas.empresa(persona, "Ind B"))
    assert cuentas.cliente.get("/api/v1/indicadores/tablero", headers=cab_b).json()["indicadores_04"] == []


@pytest.mark.bd
def test_la_adherencia_cuenta_las_oc_enviadas_este_mes_aunque_los_datos_sean_viejos(cuentas: Any) -> None:
    """El mes de la adherencia es el de hoy y no el de la última carga de datos (hallazgo 5 de la revisión general)."""
    empresa, _cab, orden_id = _enviada(cuentas, "Adherencia mes", "adherenciames@abasto.test")
    assert cuentas.valor("SELECT fecha_envio FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id) == HOY
    corrida = SimpleNamespace(id=uuid4(), fecha_corte=HOY - timedelta(days=45))  # los datos llegaron hace mes y medio
    indicadores = _en_trabajo(cuentas, empresa, lambda sesion: indicadores_04.calcular(sesion, corrida, 0))
    adherencia = next(i for i in indicadores if i["clave"] == "adherencia")
    assert adherencia["estado"] != "faltan_datos", adherencia
