"""«¿Por qué esta cantidad?» y el selector de modelo con vista previa por HTTP (confianza T4), con el caso A1."""

from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from cuentas.test_configuracion_motor import _empresa, _fila, _post
from cuentas.test_flujo_compra import _calcular

PIE = "Sin contar el mínimo de compra del proveedor ni traslados entre sucursales."


def _producto(cuentas: Any, empresa: UUID, codigo: str = "A1") -> str:
    return str(cuentas.valor("SELECT id FROM abasto.producto WHERE empresa_id = %(e)s AND codigo = %(c)s", e=empresa, c=codigo))


_COLUMNAS = ("alcance", "modo", "piso", "minimo_fijo", "origen", "motivo", "borrada")


def _politicas(cuentas: Any, empresa: UUID) -> list[SimpleNamespace]:
    filas = cuentas.filas(
        "SELECT alcance, modo, piso, minimo_fijo, origen, motivo, eliminado_en IS NOT NULL AS borrada "
        "FROM abasto.politica_asignada WHERE empresa_id = %(e)s ORDER BY creado_en",
        e=empresa,
    )
    return [SimpleNamespace(**dict(zip(_COLUMNAS, f, strict=True))) for f in filas]


def _cuenta(cuentas: Any, empresa: UUID) -> tuple[int, int]:
    return (
        cuentas.valor("SELECT count(*) FROM abasto.politica_asignada WHERE empresa_id = %(e)s", e=empresa),
        cuentas.valor("SELECT count(*) FROM abasto.resultado_motor WHERE empresa_id = %(e)s", e=empresa),
    )


def _vista(cuentas: Any, cab: dict[str, str], cuerpo: dict[str, Any]) -> dict[str, Any]:
    r = _post(cuentas, cab, "modelos/vista_previa", cuerpo)
    assert r.status_code == 200, r.text
    datos: dict[str, Any] = r.json()
    return datos


def _elegir(cuentas: Any, cab: dict[str, str], cuerpo: dict[str, Any]) -> Any:
    return _post(cuentas, cab, "modelos/elegir", cuerpo)


def _detalle(cuentas: Any, cab: dict[str, str], codigo: str = "A1") -> dict[str, Any]:
    r = cuentas.cliente.get(f"/api/v1/sugerencias/{_fila(cuentas, cab, codigo)['id']}", headers=cab)
    assert r.status_code == 200, r.text
    datos: dict[str, Any] = r.json()
    return datos


@pytest.mark.bd
def test_por_que_esta_cantidad_trae_formula_y_datos_usados(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Porque Uno")
    _calcular(cuentas, cab)
    d = _detalle(cuentas, cab)
    s = d["sugerencia"]
    assert d["formula"]["simbolica"].startswith("Q = S − IP")
    assert "Q = 60 − 30 = 30 → 36 u." in d["formula"]["con_numeros"]  # caso A1: S 60, IP 30, Q 30 → 36 (caja de 12)
    du = d["datos_usados"]
    assert (du["plazo_dias_habiles"], du["fuente_plazo"], du["stock"], du["transito"]) == (7, "declarado", 30, 0)
    assert du["fuente_plazo_texto"] == "el plazo que declaraste" and du["semaforo"] == s["semaforo"]
    assert [p["codigo_paso"] for p in d["explicacion_pasos"]][:2] == ["FORMULA", "DATOS_USADOS"]
    assert not any("Q = 60" in t for t in s["explicacion"])  # el texto corrido no repite la fórmula
    assert (d["origen_politica"], d["modelo_elegido_por_ti"], d["politica_elegida"], d["detalle_incompleto"]) == (
        "arbol", False, None, None
    )  # fmt: skip
    # Una corrida de antes de T4 no tiene la fórmula guardada: se pide recalcular.
    cuentas.ejecutar("UPDATE abasto.resultado_motor SET explicacion_pasos = '[]' WHERE empresa_id = %(e)s", e=empresa)
    viejo = _detalle(cuentas, cab)
    assert (viejo["formula"], viejo["datos_usados"]) == (None, None)
    assert viejo["detalle_incompleto"] == "Recalcula para ver el detalle completo."


@pytest.mark.bd
def test_vista_previa_no_guarda_nada_y_trae_los_cinco_modelos(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Vista Uno")
    _calcular(cuentas, cab)
    antes = _cuenta(cuentas, empresa)
    v = _vista(cuentas, cab, {"producto_ids": [_producto(cuentas, empresa)]})
    assert _cuenta(cuentas, empresa) == antes
    assert (v["n_productos"], v["n_filas"], v["pie"]) == (1, 1, PIE)
    assert v["leyenda"] == "Abasto sugiere, tú decides: nada se pide sin tu aprobación."
    modos = {o["modo"]: o for o in v["opciones"]}
    assert list(modos) == ["periodico", "minimo_maximo", "minimo_fijo", "contra_pedido", "no_comprar"]
    periodico = modos["periodico"]
    assert periodico["es_del_motor"] and periodico["es_actual"]
    assert (periodico["sugerido"], periodico["monto_clp"]) == (_fila(cuentas, cab)["sugerido"], 36 * 1000)
    assert periodico["cobertura_dias_habiles"] == pytest.approx((30 + 36) / 5, abs=0.05)
    assert (modos["no_comprar"]["sugerido"], modos["no_comprar"]["monto_clp"]) == (0, 0)
    assert v["filas"][0]["opciones"][0]["motivo"] == _fila(cuentas, cab)["motivo"]


@pytest.mark.bd
def test_elegir_crea_la_regla_del_producto_con_origen_usuario_y_la_corrida_la_usa(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Elige Uno")
    _calcular(cuentas, cab)
    r = _elegir(cuentas, cab, {"producto_ids": [_producto(cuentas, empresa)], "modo": "minimo_maximo"})
    assert r.status_code == 200, r.text
    assert r.json() == {
        "cambiadas": 1,
        "mensaje": "Desde ahora este producto usa mínimo y máximo revisado a diario. Queda registrado que lo decidiste tú.",
    }
    (p,) = _politicas(cuentas, empresa)
    assert (p.alcance, p.modo, p.origen, p.piso) == ("producto", "minimo_maximo", "usuario", None)
    assert p.motivo == "Elegiste el modelo mínimo y máximo revisado a diario viendo la vista previa."
    assert [f.accion for f in cuentas.auditoria(empresa) if f.entidad == "politica_asignada"] == ["politica_asignada.creada"]
    _calcular(cuentas, cab)
    d = _detalle(cuentas, cab)
    assert (d["sugerencia"]["modo"], d["origen_politica"], d["modelo_elegido_por_ti"]) == ("minimo_maximo", "producto", True)
    assert d["sugerencia"]["modelo_elegido_por_ti"] is True
    assert d["politica_elegida"]["motivo"] == p.motivo and d["formula"]["simbolica"].startswith("si IP ≤ s")


@pytest.mark.bd
def test_elegir_conserva_el_piso_y_volver_al_del_motor_no_lo_borra(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Piso Uno")
    _calcular(cuentas, cab)
    regla = {"alcance": "producto", "producto_codigo": "A1", "piso": "4", "motivo": "exhibición"}
    assert _post(cuentas, cab, "politicas", regla).status_code == 201
    producto = _producto(cuentas, empresa)
    r = _elegir(cuentas, cab, {"producto_ids": [producto], "modo": "contra_pedido", "motivo": "lo pido cuando me lo encargan"})
    assert r.status_code == 200, r.text
    (p,) = _politicas(cuentas, empresa)
    assert (p.modo, p.piso, p.motivo, p.borrada) == ("contra_pedido", 4, "lo pido cuando me lo encargan", False)
    assert _elegir(cuentas, cab, {"producto_ids": [producto], "modo": None}).json()["cambiadas"] == 1
    (p,) = _politicas(cuentas, empresa)
    assert (p.modo, p.piso, p.borrada, p.motivo) == (None, 4, False, "Volviste al modelo que sugiere Abasto.")
    assert _elegir(cuentas, cab, {"producto_ids": [producto], "modo": None}).json()["cambiadas"] == 0
    # Una regla que solo tenía el modo se borra al volver al del motor.
    _elegir(cuentas, cab, {"alcance": "segmento", "segmento": "FA_VA", "modo": "periodico"})
    assert _elegir(cuentas, cab, {"alcance": "segmento", "segmento": "FA_VA", "modo": None}).status_code == 200
    segmento = [x for x in _politicas(cuentas, empresa) if x.alcance == "segmento"]
    assert [(x.modo, x.borrada) for x in segmento] == [("periodico", True)]


@pytest.mark.bd
def test_minimo_fijo_sin_valor_guarda_el_de_la_vista_previa(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Minimo Uno")
    _calcular(cuentas, cab)
    producto = _producto(cuentas, empresa)
    opcion = next(
        o for o in _vista(cuentas, cab, {"producto_ids": [producto]})["filas"][0]["opciones"] if o["modo"] == "minimo_fijo"
    )
    assert opcion["minimo_fijo"] > 0 and "provisional" in opcion["nota"]
    assert _elegir(cuentas, cab, {"producto_ids": [producto], "modo": "minimo_fijo"}).status_code == 200
    (p,) = _politicas(cuentas, empresa)
    assert (p.modo, float(p.minimo_fijo)) == ("minimo_fijo", opcion["minimo_fijo"])


@pytest.mark.bd
def test_piso_que_cubre_de_mas_pide_confirmar(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Cubre Uno")
    _calcular(cuentas, cab)
    regla = {"alcance": "producto", "producto_codigo": "A1", "piso": "1000", "motivo": "bodega", "confirmar_cobertura": True}
    assert _post(cuentas, cab, "politicas", regla).status_code == 201
    producto = _producto(cuentas, empresa)
    r = _elegir(cuentas, cab, {"producto_ids": [producto], "modo": "periodico"})
    assert r.status_code == 409 and r.json()["error"]["codigo"] == "CONFIRMACION_REQUERIDA"
    assert "200 días hábiles" in r.json()["error"]["mensaje"]  # 1.000 u con DD 5
    assert _politicas(cuentas, empresa)[0].modo is None
    ok = _elegir(cuentas, cab, {"producto_ids": [producto], "modo": "periodico", "confirmar_cobertura": True})
    assert ok.status_code == 200, ok.text
    assert _politicas(cuentas, empresa)[0].modo == "periodico"


@pytest.mark.bd
def test_grupo_por_proveedor_y_validaciones(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Grupo Uno")
    _calcular(cuentas, cab)
    proveedor = str(cuentas.valor("SELECT id FROM abasto.proveedor WHERE empresa_id = %(e)s", e=empresa))
    v = _vista(cuentas, cab, {"alcance": "proveedor", "proveedor_id": proveedor})
    assert v["n_productos"] == 1 and v["filas"] != []
    minimo = next(o for o in v["opciones"] if o["modo"] == "minimo_fijo")
    assert minimo["bloqueado"] == "El mínimo fijo se elige producto por producto." and minimo["todas_bloqueadas"]
    r = _elegir(cuentas, cab, {"alcance": "proveedor", "proveedor_id": proveedor, "modo": "minimo_fijo"})
    assert r.status_code == 422 and "producto por producto" in r.json()["error"]["mensaje"]
    r = _elegir(cuentas, cab, {"alcance": "proveedor", "proveedor_id": proveedor, "modo": "minimo_maximo"})
    assert r.status_code == 200 and r.json()["mensaje"].startswith("Desde ahora los productos de este proveedor usan")
    assert [(p.alcance, p.modo) for p in _politicas(cuentas, empresa)] == [("proveedor", "minimo_maximo")]
    assert _vista(cuentas, cab, {"alcance": "segmento", "segmento": "FA_VA"})["alcance"] == "segmento"
    malo = _post(cuentas, cab, "modelos/vista_previa", {"alcance": "segmento", "segmento": "nada"})
    assert malo.status_code == 422
    assert _post(cuentas, cab, "modelos/vista_previa", {"producto_ids": []}).status_code == 422
