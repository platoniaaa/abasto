"""Historia mínima por HTTP (confianza T1): las sugerencias provisionales no entran solas a una orden y Abastín nunca las marca.

Datos sintéticos: "Proveedor Uno", A1 con 14 meses de ventas (verde) y R1 con 2 meses (rojo: provisional).
"""

from datetime import date, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from cuentas.test_flujo_compra import _subir, _xlsx

from abasto_api.compras.cargas_previas import aviso_de_meses, meses_continuos, meses_de_ventas, meses_entre, tramos_por_mes
from abasto_api.compras.servicio import MENSAJE_FALTA_PROVISIONAL

AYER = date(2026, 3, 18)


def _dias(desde: date) -> list[date]:
    return [desde + timedelta(days=i) for i in range((AYER - desde).days + 1) if (desde + timedelta(days=i)).weekday() < 5]


def _empresa(cuentas: Any, nombre: str, correo: str) -> tuple[UUID, dict[str, str]]:
    admin = cuentas.persona(correo)
    empresa = cuentas.empresa(admin, nombre)
    cab = cuentas.cabeceras(admin, empresa)
    proveedores = _xlsx(["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo"], [["PV1", "Proveedor Uno", 9, 1, 1]])
    assert _subir(cuentas, cab, "proveedores", proveedores)["aceptada"]
    productos = [["A1", "Producto A", 1000, "PV1"], ["R1", "Producto R", 500, "PV1"]]
    assert _subir(cuentas, cab, "productos", _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], productos))["aceptada"]
    ventas = [["A1", "", d, 3] for d in _dias(date(2025, 1, 1))] + [["R1", "", d, 2] for d in _dias(date(2026, 1, 1))]
    assert _subir(cuentas, cab, "ventas", _xlsx(["Producto", "Local", "Fecha", "Unidades"], ventas))["aceptada"]
    stock = _xlsx(["Producto", "Existencia", "Fecha"], [["A1", 0, AYER], ["R1", 0, AYER]])
    assert _subir(cuentas, cab, "stock", stock)["aceptada"]
    r = cuentas.cliente.post("/api/v1/calculos", json={"dias_recientes": 10, "dias_cobertura": 7}, headers=cab)
    assert r.status_code == 200, r.text
    return empresa, cab


def _sugerencias(cuentas: Any, cab: dict[str, str]) -> dict[str, Any]:
    return {s["codigo"]: s for s in cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]}


def _ordenes(cuentas: Any, cab: dict[str, str], cuerpo: Any = None) -> Any:
    return cuentas.cliente.post("/api/v1/ordenes", json=cuerpo, headers={**cab, "Idempotency-Key": str(uuid4())})


def _lineas(cuentas: Any, empresa: UUID, origen: str) -> dict[str, bool]:
    filas = cuentas.filas(
        "SELECT p.codigo, l.provisional_entendida FROM abasto.orden_compra_linea l "
        "JOIN abasto.orden_compra o ON o.id = l.orden_compra_id JOIN abasto.producto p ON p.id = l.producto_id "
        "WHERE o.empresa_id = %(e)s AND o.origen = %(o)s AND o.estado = 'borrador'",
        e=empresa,
        o=origen,
    )
    return dict(filas)


@pytest.mark.bd
def test_la_provisional_entra_solo_si_la_persona_la_marca(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ferretería Demo", "historia@abasto.test")
    sug = _sugerencias(cuentas, cab)
    a1, r1 = sug["A1"], sug["R1"]
    assert (a1["banda_historia"], a1["es_referencial"]) == ("verde", False)
    assert (r1["banda_historia"], r1["es_referencial"], r1["historia_meses"]) == ("rojo", True, 2)
    assert a1["sugerido"] > 0 and r1["sugerido"] > 0

    # Armar todo: la roja nunca entra sola.
    r = _ordenes(cuentas, cab)
    assert r.status_code == 200, r.text
    assert r.json()["pendientes_provisional"] == [r1["id"]]
    assert _lineas(cuentas, empresa, "abasto") == {"A1": False}

    # Elegirla sin marcar: error claro; marcada, entra con la marca guardada.
    r = _ordenes(cuentas, cab, {"sugerencia_ids": [r1["id"]]})
    assert r.status_code >= 400 and r.json()["error"]["mensaje"] == MENSAJE_FALTA_PROVISIONAL
    r = _ordenes(cuentas, cab, {"sugerencia_ids": [r1["id"]], "provisionales_entendidas": [r1["id"]]})
    assert r.status_code == 200, r.text
    assert r.json()["pendientes_provisional"] == []
    assert _lineas(cuentas, empresa, "abasto") == {"A1": False, "R1": True}

    # Armar todo de nuevo rehace el borrador, pero no borra la provisional que la persona ya confirmó.
    r = _ordenes(cuentas, cab)
    assert r.status_code == 200, r.text
    assert r.json()["pendientes_provisional"] == []
    assert _lineas(cuentas, empresa, "abasto") == {"A1": False, "R1": True}


@pytest.mark.bd
def test_abastin_nunca_incluye_una_provisional(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ferretería Demo Dos", "historia2@abasto.test")
    r = cuentas.cliente.post("/api/v1/abastin/revision", headers=cab)
    assert r.status_code == 200, r.text
    assert _lineas(cuentas, empresa, "abastin") == {"A1": False}


@pytest.mark.bd
def test_un_ajuste_sobre_el_tope_se_marca_como_decision_tuya(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ferretería Demo Tres", "historia3@abasto.test")
    a1 = _sugerencias(cuentas, cab)["A1"]
    tope = cuentas.valor("SELECT tope_unidades FROM abasto.resultado_motor WHERE id = %(r)s", r=a1["id"])
    assert tope is not None and a1["tope_unidades"] == float(tope)
    cuerpo = {"cantidad": str(int(tope) + 50), "motivo": "Pedido de un cliente"}
    assert cuentas.cliente.post(f"/api/v1/sugerencias/{a1['id']}/ajuste", json=cuerpo, headers=cab).status_code == 204
    assert "TOPE_SUPERADO_POR_TI" in _sugerencias(cuentas, cab)["A1"]["banderas"]
    assert cuentas.valor("SELECT banda_historia FROM abasto.resultado_motor WHERE id = %(r)s", r=a1["id"]) == "verde"
    assert empresa


def _corridos(desde: date, hasta: date) -> list[date]:
    return [desde + timedelta(days=i) for i in range((hasta - desde).days + 1)]


@pytest.mark.parametrize(
    ("desde", "hasta", "meses", "aviso"),
    [
        (date(2026, 3, 1), date(2026, 3, 15), 0, "muy_corto"),
        (date(2026, 1, 1), date(2026, 2, 28), 2, "provisional"),
        (date(2025, 9, 1), date(2026, 2, 28), 6, "sin_temporada"),
        (date(2025, 1, 15), date(2026, 2, 14), 13, "ok"),
        (date(2024, 1, 1), date(2026, 1, 31), 25, "ideal"),
    ],
)
def test_aviso_de_meses_de_ventas(desde: date, hasta: date, meses: int, aviso: str) -> None:
    assert meses_entre(desde, hasta) == meses
    assert aviso_de_meses(meses) == aviso
    datos = meses_de_ventas(tramos_por_mes(_corridos(desde, hasta)))
    assert (datos["meses_archivo"], datos["meses_total"], datos["aviso_meses"]) == (meses, meses, aviso)


def test_una_carga_de_un_mes_que_completa_24_es_ideal() -> None:
    datos = meses_de_ventas(
        tramos_por_mes(_corridos(date(2026, 1, 1), date(2026, 1, 31))), [(date(2024, 2, 1), date(2025, 12, 31))]
    )
    assert (datos["meses_archivo"], datos["meses_total"], datos["aviso_meses"]) == (1, 24, "ideal")
    assert datos["aviso_meses_texto"] == "Con esta carga tengo 24 meses de ventas. Con eso veo bien la temporada."


def test_los_huecos_no_cuentan_como_meses() -> None:
    # Dos meses guardados de 2024 y un archivo de dos meses de 2026: son 4 meses, no 26 ("ideal" sería falso).
    guardado = tramos_por_mes(_corridos(date(2024, 1, 1), date(2024, 2, 29)))
    datos = meses_de_ventas(tramos_por_mes(_corridos(date(2026, 1, 1), date(2026, 2, 28))), guardado)
    assert (datos["meses_archivo"], datos["meses_total"], datos["aviso_meses"]) == (2, 4, "sin_temporada")
    assert meses_continuos([(date(2025, 11, 3), date(2025, 11, 30)), (date(2025, 12, 1), date(2026, 1, 2))]) == 2
