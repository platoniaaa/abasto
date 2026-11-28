"""Ahorro medido por HTTP (spec 2026-11-27): lo que de verdad cambió desde el primer pedido desde sugerencias.

Datos sintéticos: la empresa de la prueba con el pasado ("Proveedor Uno"; fotos diarias del 30-07 al 30-10-2026; A1 sin stock
desde el 01-09 y B1 con 400 u paradas). El primer pedido desde sugerencias es del 28-09: la línea base va del 03-08 al 27-09 y
"ahora" del 28-09 al 30-10. Con estos datos A1 siguió sin stock y el inventario no bajó: la medición lo dice y no muestra
ningún ahorro inventado.
"""

from typing import Any
from uuid import UUID

import pytest
from cuentas.test_flujo_compra import _calcular
from cuentas.test_simulacion_api import _cuenta, _empresa


def _medido(cuentas: Any, cab: dict[str, str]) -> dict[str, Any]:
    r = cuentas.cliente.get("/api/v1/ahorro/medido", headers=cab)
    assert r.status_code == 200, r.text
    datos: dict[str, Any] = r.json()
    return datos


def _orden(cuentas: Any, empresa: UUID, numero: int, creada: str, *, desde_sugerencia: bool, estado: str = "borrador") -> UUID:
    proveedor = cuentas.valor("SELECT id FROM abasto.proveedor WHERE empresa_id = %(e)s", e=empresa)
    sucursal = cuentas.valor("SELECT id FROM abasto.sucursal WHERE empresa_id = %(e)s ORDER BY creado_en LIMIT 1", e=empresa)
    producto, resultado = cuentas.fila(
        "SELECT p.id, r.id FROM abasto.producto p JOIN abasto.resultado_motor r ON r.producto_id = p.id "
        "WHERE p.empresa_id = %(e)s AND p.codigo = 'A1' LIMIT 1",
        e=empresa,
    )
    orden: UUID = cuentas.valor(
        "INSERT INTO abasto.orden_compra (empresa_id, numero, proveedor_id, sucursal_destino_id, creado_en, actualizado_en) "
        "VALUES (%(e)s, %(n)s, %(v)s, %(s)s, %(c)s, %(c)s) RETURNING id",
        e=empresa,
        n=numero,
        v=proveedor,
        s=sucursal,
        c=creada,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.orden_compra_linea (empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp, "
        "cantidad_sugerida, resultado_motor_id) VALUES (%(e)s, %(o)s, %(p)s, 10, 1000, %(q)s, %(r)s)",
        e=empresa,
        o=orden,
        p=producto,
        q=10 if desde_sugerencia else None,
        r=resultado if desde_sugerencia else None,
    )
    if estado != "borrador":
        cuentas.ejecutar("UPDATE abasto.orden_compra SET estado = %(t)s WHERE id = %(o)s", t=estado, o=orden)
    return orden


@pytest.mark.bd
def test_sin_pedidos_desde_sugerencias_no_hay_numeros(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Medido Uno")
    _calcular(cuentas, cab)
    _orden(cuentas, empresa, 1, "2026-09-10 12:00-03", desde_sugerencia=False)  # a mano: no cuenta como inicio
    _orden(cuentas, empresa, 2, "2026-09-15 12:00-03", desde_sugerencia=True, estado="anulada")  # anulada: tampoco
    _orden(cuentas, empresa, 3, "2026-09-16 12:00-03", desde_sugerencia=True)  # borrador sin aprobar: tampoco
    _orden(cuentas, empresa, 4, "2026-09-17 12:00-03", desde_sugerencia=True, estado="por_aprobar")  # esperando: tampoco
    d = _medido(cuentas, cab)
    assert d["estado"] == "sin_uso" and d["inicio_uso"] is None
    assert d["texto"] == (
        "Todavía no apruebas ni envías pedidos desde las sugerencias. Cuando lo hagas, mido la diferencia contra cómo "
        "comprabas antes."
    )
    assert d["partes"] == [] and d["antes"] is None and d["ahora"] is None and d["supuestos"] is None


@pytest.mark.bd
def test_mide_contra_la_linea_base_y_no_inventa_ahorro(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Medido Dos")
    _calcular(cuentas, cab)
    _orden(cuentas, empresa, 1, "2026-09-28 12:00-03", desde_sugerencia=True, estado="aprobada")
    antes = _cuenta(cuentas, empresa)
    d = _medido(cuentas, cab)
    assert _cuenta(cuentas, empresa) == antes  # no guarda nada ni deja auditoría
    assert d["estado"] == "medido" and d["texto"] is None and d["inicio_uso"] == "2026-09-28"
    assert (d["antes"]["desde"], d["antes"]["hasta"]) == ("2026-08-03", "2026-09-27")
    assert (d["ahora"]["desde"], d["ahora"]["hasta"]) == ("2026-09-28", "2026-10-30")
    # A1: 19 de 40 días sin stock antes y 25 de 25 ahora; B1 nunca. La disponibilidad va junto al inventario.
    assert (d["antes"]["disponibilidad"], d["ahora"]["disponibilidad"]) == (0.7625, 0.5)
    assert d["cambio_disponibilidad_pp"] < 0
    partes = {p["parte"]: p for p in d["partes"]}
    assert list(partes) == ["quiebres", "inmovilizado", "costo_mantener", "horas"]
    q = partes["quiebres"]
    assert (q["valor"], q["sin_ganancia"], q["es_ahorro"]) == (0, True, False)
    assert q["formula_con_numeros"] == "(23,8% − 50%) × 50 días medidos = −13 días"
    assert q["texto_aviso"] == "Tus días sin stock subieron: 13 días más que con tu forma de comprar de antes."
    inm = partes["inmovilizado"]
    assert (inm["valor"], inm["sin_ganancia"], inm["es_ahorro"]) == (0, True, False)
    assert inm["texto_aviso"].startswith("Comparado con tus ventas, tu inventario subió: hoy tienes $")
    assert partes["costo_mantener"]["valor"] is None
    h = partes["horas"]
    assert (h["valor"], h["rotulo"], h["estimado"]) == (0.3, "al mes", True)
    assert h["formula_con_numeros"] == "(1 × 2 + 1 × 15) / 60 = 0,3 horas en 33 días → 0,3 horas al mes"
    s = d["supuestos"]
    assert (s["pares_panel"], s["pares_con_venta"], s["pares_sin_costo"]) == (2, 2, 0)
    assert s["costo_mantener_por_defecto"] is True
    assert "Esto compara lo que pasó; no prueba que el cambio se deba solo a Abasto." in d["avisos"]
    assert d["avisos"][0].startswith("Tu línea base sale de tu historia de antes del 28-09-2026")


@pytest.mark.bd
def test_con_menos_de_4_semanas_de_uso_espera(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Medido Tres")
    _calcular(cuentas, cab)
    _orden(cuentas, empresa, 1, "2026-10-20 12:00-03", desde_sugerencia=True, estado="aprobada")
    d = _medido(cuentas, cab)
    assert d["estado"] == "poco_tiempo" and d["partes"] == []
    assert d["texto"] == "Llevas 11 días comprando con las sugerencias: necesito al menos 4 semanas para comparar."
