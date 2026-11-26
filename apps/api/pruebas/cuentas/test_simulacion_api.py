"""Prueba con el pasado por HTTP (confianza T5): «Si hubieras seguido a Abasto los últimos 3 meses».

Datos sintéticos: "Proveedor Uno" y dos productos con ventas de enero a octubre de 2026 y fotos de stock diarias de los últimos
3 meses. A1 pasó los últimos dos meses sin stock; B1 tuvo 400 u paradas en bodega.
"""

from datetime import date, timedelta
from typing import Any
from uuid import UUID

import pytest
from cuentas.test_flujo_compra import _subir, _xlsx

from abasto_api.compras import simulacion

HASTA = date(2026, 10, 30)
DESDE = date(2026, 7, 30)
NOTA = (
    "Es una simulación con tus ventas reales. Los días que no tuviste stock estimo lo que habrías vendido, salvo que hayas "
    "estado sin stock casi todo el tiempo: ahí cuento solo lo que vendiste, y eso me favorece. No sabe de ofertas ni de "
    "problemas del proveedor, así que tómala como referencia."
)
INSUFICIENTE = (
    "Todavía no tengo historia suficiente para probar con el pasado: necesito al menos 6 meses de ventas y una foto de stock "
    "de hace 3 meses. Súbelos y lo hago."
)


def _habiles(desde: date, hasta: date = HASTA) -> list[date]:
    return [desde + timedelta(days=i) for i in range((hasta - desde).days + 1) if (desde + timedelta(days=i)).weekday() < 5]


def _empresa(cuentas: Any, nombre: str, *, inicio_ventas: date = date(2026, 1, 5)) -> tuple[UUID, dict[str, str]]:
    admin = cuentas.persona(f"{nombre.lower().replace(' ', '')}@abasto.test")
    empresa = cuentas.empresa(admin, nombre)
    cuentas.ver_historial_completo(empresa)
    cab = cuentas.cabeceras(admin, empresa)
    proveedores = _xlsx(["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo"], [["PV1", "Proveedor Uno", 7, 1, 1]])
    assert _subir(cuentas, cab, "proveedores", proveedores)["aceptada"]
    productos = [["A1", "Producto A", 1000, "PV1"], ["B1", "Producto B", 2000, "PV1"]]
    assert _subir(cuentas, cab, "productos", _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], productos))["aceptada"]
    corte = date(2026, 9, 1)  # A1 se quedó sin stock desde aquí: no vendió más
    ventas = [["A1", "", d, 3] for d in _habiles(inicio_ventas) if d < corte]
    ventas += [["B1", "", d, 2] for d in _habiles(inicio_ventas)]
    assert _subir(cuentas, cab, "ventas", _xlsx(["Producto", "Local", "Fecha", "Unidades"], ventas))["aceptada"]
    fotos = [["A1", 0 if d >= corte else 60, d] for d in _habiles(DESDE)]
    fotos += [["B1", 400, d] for d in _habiles(DESDE)]
    assert _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], fotos))["aceptada"]
    return empresa, cab


def _cuenta(cuentas: Any, empresa: UUID) -> tuple[int, ...]:
    tablas = ("corrida_motor", "resultado_motor", "notificacion", "orden_compra", "politica_asignada", "configuracion_motor")
    return tuple(
        cuentas.valor(f"SELECT count(*) FROM abasto.{t} WHERE empresa_id = %(e)s", e=empresa)  # noqa: S608 -- nombres fijos
        for t in tablas
    ) + (len(cuentas.auditoria(empresa)),)


def _simular(cuentas: Any, cab: dict[str, str], meses: int | None = None) -> Any:
    ruta = "/api/v1/simulacion" if meses is None else f"/api/v1/simulacion?meses={meses}"
    return cuentas.cliente.get(ruta, headers=cab)


@pytest.mark.bd
def test_compara_lo_que_paso_con_lo_que_habria_pasado_y_no_guarda_nada(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Pasado Uno")
    antes = _cuenta(cuentas, empresa)
    r = _simular(cuentas, cab)
    assert r.status_code == 200, r.text
    d = r.json()
    assert _cuenta(cuentas, empresa) == antes
    assert d["titulo"] == "Si hubieras seguido a Abasto los últimos 3 meses"
    assert (d["suficiente"], d["texto_insuficiente"], d["nota"]) == (True, None, NOTA)
    assert (d["desde"], d["hasta"]) == (DESDE.isoformat(), HASTA.isoformat())
    assert (d["n_total"], d["n_evaluables"]) == (2, 2)
    assert d["dias_quiebre_abasto"] < d["dias_quiebre_real"]
    assert d["inmovilizado_abasto_clp"] < d["inmovilizado_real_clp"]
    assert d["pedidos_reales"] is None
    assert d["texto_sin_pedidos"] == "No sé cuántos pedidos hiciste: no los registraste en Abasto."
    por_codigo = {p["codigo"]: p for p in d["destacados"]}
    assert por_codigo["A1"]["descripcion"] == "Producto A" and por_codigo["A1"]["dias_quiebre_real"] > 30
    assert por_codigo["B1"]["inmovilizado_real_clp"] == 400 * 2000
    assert d["destacados"][0]["codigo"] == "A1"  # más días sin stock de diferencia primero
    # La segunda vez sale de la caché: el mismo resultado.
    assert _simular(cuentas, cab).json() == d


@pytest.mark.bd
def test_sin_historia_suficiente_lo_dice(cuentas: Any) -> None:
    _empresa_id, cab = _empresa(cuentas, "Pasado Corto", inicio_ventas=date(2026, 6, 1))
    d = _simular(cuentas, cab).json()
    assert (d["suficiente"], d["texto_insuficiente"]) == (False, INSUFICIENTE)
    assert (d["n_total"], d["destacados"]) == (0, [])


@pytest.mark.bd
def test_respeta_el_maximo_de_productos(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Pasado Tope")
    assert _simular(cuentas, cab).json()["n_total"] == 2
    cuentas.ejecutar(
        "INSERT INTO abasto.configuracion_motor (empresa_id, version, parametros, motivo) "
        "SELECT empresa_id, version + 1, parametros || '{\"simulacion_max_productos\": 1}'::jsonb, 'prueba del tope' "
        "FROM abasto.configuracion_motor WHERE empresa_id = %(e)s ORDER BY version DESC LIMIT 1",
        e=empresa,
    )
    d = _simular(cuentas, cab).json()  # sin vaciar la caché: la versión nueva de la configuración no usa la vieja
    assert d["n_total"] == 1
    assert simulacion.MESES_PERMITIDOS == (3,)


@pytest.mark.bd
def test_solo_tres_meses_por_ahora(cuentas: Any) -> None:
    _empresa_id, cab = _empresa(cuentas, "Pasado Seis")
    r = _simular(cuentas, cab, 6)
    assert r.status_code >= 400
    assert r.json()["error"]["mensaje"] == "Por ahora la prueba con el pasado es de los últimos 3 meses."


@pytest.mark.bd
def test_sin_ventas_pide_subirlas(cuentas: Any) -> None:
    admin = cuentas.persona("pasadovacio@abasto.test")
    cab = cuentas.cabeceras(admin, cuentas.empresa(admin, "Pasado Vacío"))
    r = _simular(cuentas, cab)
    assert r.status_code >= 400 and r.json()["error"]["mensaje"] == "Sube la planilla de ventas para probar con el pasado."
