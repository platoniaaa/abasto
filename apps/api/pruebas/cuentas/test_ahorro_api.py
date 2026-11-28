"""Lo que habrías ahorrado por HTTP (confianza T6): coincide con la prueba con el pasado (T5) y la frecuencia óptima (T3).

Datos sintéticos: la misma empresa de la prueba con el pasado ("Proveedor Uno", A1 sin stock los últimos dos meses y B1 con
400 u paradas en bodega). El costo de pedir y cada cuánto se pide hoy se ponen a mano.
"""

import json
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from cuentas.test_abastin import _falso
from cuentas.test_aprobacion_canal import _config
from cuentas.test_canales_plan_y_matutino import _revision_diaria
from cuentas.test_flujo_compra import _calcular
from cuentas.test_simulacion_api import _cuenta, _empresa, _simular

from abasto_api.abastin import instrucciones, matutino
from abasto_api.canales.mensajeria import WhatsAppSimulado
from abasto_api.compras import comprador, servicio, simulacion

REGLA = (
    "Nunca inventes ni estimes ahorros. Solo menciona los que entrega la herramienta ver_ahorro, con sus números exactos y "
    "diciendo que es una simulación. Si una parte no tiene dato, pide el dato que falta."
)


def _ahorro(cuentas: Any, cab: dict[str, str], *, en_cache: bool = False) -> dict[str, Any]:
    r = cuentas.cliente.get("/api/v1/ahorro" + ("?en_cache=true" if en_cache else ""), headers=cab)
    assert r.status_code == 200, r.text
    datos: dict[str, Any] = r.json()
    return datos


def _partes(d: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {p["parte"]: p for p in d["partes"]}


def _con_costo_de_pedir(cuentas: Any, empresa: UUID) -> UUID:
    proveedor: UUID = cuentas.valor("SELECT id FROM abasto.proveedor WHERE empresa_id = %(e)s", e=empresa)
    cuentas.ejecutar("UPDATE abasto.proveedor SET costo_flete_clp = 10000, cada_dias_habiles = 20 WHERE id = %(p)s", p=proveedor)
    return proveedor


@pytest.mark.bd
def test_coincide_con_la_prueba_con_el_pasado_y_la_frecuencia(cuentas: Any) -> None:
    simulacion.vaciar_cache()
    empresa, cab = _empresa(cuentas, "Ahorro Uno")
    _calcular(cuentas, cab)
    proveedor = _con_costo_de_pedir(cuentas, empresa)
    # El tablero no dispara la prueba con el pasado: sin caché, el botón.
    vacio = _ahorro(cuentas, cab, en_cache=True)
    assert vacio["disponible"] is False and vacio["partes"] == []
    assert vacio["leyenda"] == "Son estimaciones de Abasto con tus datos. Tú decides qué hacer."
    antes = _cuenta(cuentas, empresa)
    d = _ahorro(cuentas, cab)
    assert _cuenta(cuentas, empresa) == antes  # no guarda nada
    assert d["disponible"] is True and d["partes_sin_dato"] == []
    sim = _simular(cuentas, cab).json()
    assert d["quiebres_evitados_dias"] == max(0, sim["dias_quiebre_real"] - sim["dias_quiebre_abasto"]) > 0
    assert d["inmovilizado_liberado_clp"] == max(0, sim["inmovilizado_real_clp"] - sim["inmovilizado_abasto_clp"]) > 0
    assert (d["desde"], d["hasta"]) == (sim["desde"], sim["hasta"])
    ficha = cuentas.cliente.get(f"/api/v1/proveedores/{proveedor}/ficha", headers=cab).json()
    assert d["costo_pedidos_ahorro_anual_clp"] == round(ficha["frecuencia"]["ahorro_anual_clp"])
    productos = cuentas.valor(
        "SELECT count(DISTINCT (producto_id, sucursal_id)) FROM abasto.resultado_motor WHERE empresa_id = %(e)s AND sugerido > 0",
        e=empresa,
    )
    assert (d["minutos_por_producto"], d["minutos_por_pedido"]) == (2.0, 15.0)
    assert d["horas_mes"] == round(productos * 2 / 60, 1)
    partes = _partes(d)
    assert list(partes) == ["horas", "quiebres", "inmovilizado", "costo_pedidos"]
    assert partes["quiebres"]["formula_con_numeros"].startswith(f"{sim['dias_quiebre_real']} − ")
    assert all(p["falta"] is None and p["texto_falta"] is None for p in partes.values())
    # Ya en caché: el tablero lo muestra igual sin volver a simular.
    assert _ahorro(cuentas, cab, en_cache=True) == d


@pytest.mark.bd
def test_sin_ventas_ni_costo_de_pedir_pide_los_datos(cuentas: Any) -> None:
    simulacion.vaciar_cache()
    admin = cuentas.persona("ahorrovacio@abasto.test")
    cab = cuentas.cabeceras(admin, cuentas.empresa(admin, "Ahorro Vacío"))
    d = _ahorro(cuentas, cab)
    assert d["disponible"] is True and d["horas_mes"] == 0
    assert d["partes_sin_dato"] == ["historia", "costo_pedir"]
    assert d["quiebres_evitados_dias"] is None and d["inmovilizado_liberado_clp"] is None
    assert d["costo_pedidos_ahorro_anual_clp"] is None
    partes = _partes(d)
    assert partes["quiebres"]["texto_falta"] == "Necesito más historia para calcular esto."
    assert partes["costo_pedidos"]["texto_falta"] == "Pon el costo de pedir de tus proveedores para ver este ahorro."


@pytest.mark.bd
def test_abastin_solo_usa_ver_ahorro_y_sin_dato_no_dice_montos(cuentas: Any) -> None:
    simulacion.vaciar_cache()
    admin = cuentas.persona("ahorroabastin@abasto.test")
    cab = cuentas.cabeceras(admin, cuentas.empresa(admin, "Ahorro Abastín"))
    assert REGLA in instrucciones.SISTEMA and "No prometas ahorros" not in instrucciones.SISTEMA
    mensajes = _falso(cuentas, "ver_ahorro")
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Cuánto habría ahorrado?"}, headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["herramientas"] == ["ver_ahorro"]
    primera = mensajes.llamadas[0]
    assert REGLA in json.dumps(primera["system"], ensure_ascii=False)
    nombres = [h["name"] for h in primera["tools"]]
    assert [h for h in nombres if "ahorro" in h] == ["ver_ahorro", "ver_ahorro_medido"]
    texto = r.json()["texto"]
    datos = json.loads(texto)
    assert datos["costo_pedidos_ahorro_anual_clp"] is None and datos["inmovilizado_liberado_clp"] is None
    assert "$" not in texto  # sin dato, ningún monto


@pytest.mark.bd
def test_el_resumen_del_lunes_trae_el_ahorro_solo_si_esta_en_cache(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    simulacion.vaciar_cache()
    empresa, cab = _empresa(cuentas, "Ahorro Lunes")
    _calcular(cuentas, cab)
    _con_costo_de_pedir(cuentas, empresa)
    lunes, martes = date(2026, 11, 23), date(2026, 11, 24)
    assert lunes.weekday() == matutino.DIA_DEL_AHORRO != martes.weekday()

    def _resumen(dia: date) -> dict[str, Any]:
        monkeypatch.setattr(servicio, "hoy", lambda: dia)
        r = cuentas.cliente.get("/api/v1/abastin/matutino", headers=cab)
        assert r.status_code == 200, r.text
        datos: dict[str, Any] = r.json()
        return datos

    assert _resumen(lunes)["ahorro"] is None  # sin caché no la calcula
    assert _ahorro(cuentas, cab, en_cache=True)["disponible"] is False
    d = _ahorro(cuentas, cab)  # ahora la prueba con el pasado queda en caché
    resumen = _resumen(lunes)
    dias = d["quiebres_evitados_dias"]
    assert resumen["ahorro"] is not None and f"{dias} días sin stock evitados" in resumen["ahorro"]
    assert "es una simulación" in resumen["ahorro"] and resumen["ahorro"] in resumen["texto"]
    assert _resumen(martes)["ahorro"] is None


@pytest.mark.bd
def test_las_ordenes_anuladas_no_suman_horas(cuentas: Any) -> None:
    simulacion.vaciar_cache()
    empresa, cab = _empresa(cuentas, "Ahorro Anuladas")
    _calcular(cuentas, cab)
    r = cuentas.cliente.post("/api/v1/ordenes", headers=cab)
    assert r.status_code == 200, r.text
    ordenes = r.json()["ordenes"]
    assert len(ordenes) >= 1
    productos = cuentas.valor(
        "SELECT count(DISTINCT (producto_id, sucursal_id)) FROM abasto.resultado_motor WHERE empresa_id = %(e)s AND sugerido > 0",
        e=empresa,
    )
    assert _ahorro(cuentas, cab)["horas_mes"] == round((productos * 2 + len(ordenes) * 15) / 60, 1)
    # Una orden descartada o un borrador de Abastín que quedó sin compra no es un pedido: no ahorra tiempo.
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET estado = 'anulada', motivo_rechazo = %(m)s WHERE empresa_id = %(e)s",
        m=comprador.MOTIVO_SIN_COMPRA,
        e=empresa,
    )
    simulacion.vaciar_cache()
    assert _ahorro(cuentas, cab)["horas_mes"] == round(productos * 2 / 60, 1)


@pytest.fixture
def whatsapp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> WhatsAppSimulado:
    carpeta = tmp_path / "whatsapp"
    monkeypatch.setenv("ABASTO_WHATSAPP_DIR", str(carpeta))
    return WhatsAppSimulado(carpeta)


@pytest.mark.bd
def test_el_mensaje_del_lunes_por_whatsapp_trae_el_ahorro(
    cuentas: Any, whatsapp: WhatsAppSimulado, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El trabajador arma el mensaje en otro proceso y tras una corrida nueva: la caché de la API no le sirve, así que la
    calcula él (y no la deja en su caché)."""
    simulacion.vaciar_cache()
    empresa, cab = _empresa(cuentas, "Ahorro Canal")
    _calcular(cuentas, cab)
    _con_costo_de_pedir(cuentas, empresa)
    cuentas.cambiar_plan(empresa, "pago")
    assert _config(cuentas, cab, canal="whatsapp", hora=0).status_code == 200
    monkeypatch.setattr(servicio, "hoy", lambda: date(2026, 11, 23))  # un lunes
    assert _revision_diaria(cuentas, tmp_path / "buzon")["fallidas"] == 0
    (mensaje,) = [m for m in whatsapp.leer(empresa) if "Buenos días" in m["texto"]]
    assert "Lo que habrías ahorrado con Abasto (es una simulación con tus datos)" in mensaje["texto"]
    assert "días sin stock evitados" in mensaje["texto"]
    assert not [k for k in simulacion._CACHE if k[0] == str(empresa)]  # noqa: SLF001
    # Los números son los mismos que muestra la pantalla.
    d = _ahorro(cuentas, cab)
    assert f"{d['quiebres_evitados_dias']} días sin stock evitados" in mensaje["texto"]
