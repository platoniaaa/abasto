"""Entradas del motor que la empresa ingresa a mano, por HTTP sobre la base real (trabajo nocturno del 20-11-2026).

Políticas por alcance (03 RF-MOT-076), equivalencias con ciclos (02 RF-DAT-012, 03 RF-MOT-031.CA4), versiones de la
configuración con vista previa (RF-MOT-140 a RF-MOT-142), la gracia de las OC por empresa (04 RF-COM-020) y la columna de
comprometido de la planilla de stock (02 RF-DAT-110). Los números salen del motor: la prueba compara la vista previa con la
corrida que se hace después con la versión confirmada, y el caso A1 de caso_a1.py (DD 5, S 60, compra 36) donde hace falta.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from cuentas.test_flujo_compra import _calcular, _empresa_con_datos, _subir, _xlsx

from abasto_api.compras.configuracion_motor import valores_iniciales


def _empresa(cuentas: Any, nombre: str) -> tuple[UUID, dict[str, str]]:
    cab = _empresa_con_datos(cuentas, nombre, f"{nombre.lower().replace(' ', '')}@abasto.test")
    return cuentas.valor("SELECT id FROM abasto.empresa WHERE nombre_fantasia = %(n)s", n=nombre), cab


def _con(cab: dict[str, str], revision: int | None = None) -> dict[str, str]:
    salida = {**cab, "Idempotency-Key": str(uuid4())}
    if revision is not None:
        salida["If-Match"] = f'"{revision}"'
    return salida


def _fila(cuentas: Any, cab: dict[str, str], codigo: str = "A1") -> Any:
    filas = cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]
    return next(f for f in filas if f["codigo"] == codigo)


def _post(cuentas: Any, cab: dict[str, str], ruta: str, cuerpo: Any, revision: int | None = None) -> Any:
    return cuentas.cliente.post(f"/api/v1/{ruta}", json=cuerpo, headers=_con(cab, revision))


@pytest.mark.bd
@pytest.mark.criterio("RF-MOT-140.CA1", "RF-MOT-140.CA2", "RF-MOT-140.CA3", "RF-MOT-140.CA4", "RF-MOT-142.CA4")
def test_versiones_de_la_configuracion_con_vista_previa(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Configura Uno")
    # La versión 1 nace con la empresa, con los valores por defecto (RF-MOT-140.CA1).
    assert cuentas.filas("SELECT version, motivo FROM abasto.configuracion_motor WHERE empresa_id = %(e)s", e=empresa) == [
        (1, "valores iniciales")
    ]
    config = cuentas.cliente.get("/api/v1/motor/configuracion", headers=cab).json()
    assert (config["version_vigente"], config["tiene_corrida"]) == (1, False)
    valores = {p["clave"]: p["valor"] for p in config["parametros"]}
    assert valores == valores_iniciales()

    # Fuera de rango: se rechaza el cambio completo con el texto de RF-MOT-140.CA3.
    r = _post(
        cuentas, cab, "motor/configuracion/versiones", {"parametros": {"lote_cobertura_dias_habiles": 99}, "motivo": "prueba"}
    )
    assert (r.status_code, r.json()["error"]["mensaje"]) == (
        422,
        "El valor de lote_cobertura_dias_habiles debe estar entre 1 y 60.",
    ), r.text
    r = _post(cuentas, cab, "motor/configuracion/versiones", {"parametros": {"no_existe": 1}, "motivo": "prueba"})
    assert r.status_code == 422

    # Sin corrida, la versión se crea con la confirmación (RF-MOT-141.CA4).
    r = _post(
        cuentas, cab, "motor/configuracion/versiones", {"parametros": {"lote_cobertura_dias_habiles": 6}, "motivo": "onboarding"}
    )
    assert (r.status_code, r.json()) == (201, {"version": 2}), r.text

    _calcular(cuentas, cab)
    assert _fila(cuentas, cab)["sugerido"] == 36  # caso A1
    assert cuentas.valor("SELECT configuracion_version FROM abasto.corrida_motor WHERE empresa_id = %(e)s", e=empresa) == 2

    # Con corrida, un cambio que altera el cálculo pide su vista previa.
    cambio = {"lote_cobertura_dias_habiles": 30}
    r = _post(cuentas, cab, "motor/configuracion/versiones", {"parametros": cambio, "motivo": "pedidos más grandes"})
    assert (r.status_code, r.json()["error"]["codigo"]) == (409, "VISTA_PREVIA_REQUERIDA")
    previa = cuentas.cliente.post("/api/v1/motor/configuracion/vista_previa", json={"parametros": cambio}, headers=cab).json()
    assert previa["version_vigente"] == 2 and previa["con_datos"] and previa["productos"] == 1
    assert [(c["clave"], c["antes"], c["despues"]) for c in previa["cambios"]] == [("lote_cobertura_dias_habiles", 6, 30)]
    assert previa["antes"]["monto_sugerido_clp"] == 36000  # lo vigente es lo que ya mostró la corrida
    # La vista previa no deja corrida ni versión (RF-MOT-142.CA6).
    assert cuentas.valor("SELECT count(*) FROM abasto.corrida_motor WHERE empresa_id = %(e)s", e=empresa) == 1
    assert cuentas.valor("SELECT max(version) FROM abasto.configuracion_motor WHERE empresa_id = %(e)s", e=empresa) == 2

    # Se confirma con la huella de la prueba, y la corrida con la versión 3 da lo que mostró la vista previa.
    confirmar = {
        "parametros": cambio,
        "motivo": "pedidos más grandes",
        "huella": previa["huella"],
        "huella_datos": previa["huella_datos"],
    }
    r = _post(cuentas, cab, "motor/configuracion/versiones", {**confirmar, "huella": "otra"})
    assert r.json()["error"]["codigo"] == "VISTA_PREVIA_REQUERIDA"
    r = _post(cuentas, cab, "motor/configuracion/versiones", confirmar)
    assert (r.status_code, r.json()) == (201, {"version": 3}), r.text
    _calcular(cuentas, cab)
    fila = _fila(cuentas, cab)
    assert fila["sugerido"] * 1000 == previa["despues"]["monto_sugerido_clp"]

    # La gracia de las OC no altera el cálculo: no pide vista previa.
    r = _post(
        cuentas,
        cab,
        "motor/configuracion/versiones",
        {"parametros": {"oc_gracia_min_dias_habiles": 5}, "motivo": "proveedores lentos"},
    )
    assert (r.status_code, r.json()) == (201, {"version": 4}), r.text

    # Volver a la versión 2 copia sus parámetros en una versión nueva (RF-MOT-140.CA4), con su vista previa. Si llegan datos
    # nuevos entre la prueba y la confirmación (RF-MOT-142.CA4), se avisa y se puede confirmar igual.
    previa = cuentas.cliente.post("/api/v1/motor/configuracion/vista_previa", json={"desde_version": 2}, headers=cab).json()
    assert _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], [["A1", 31, "2026-03-18"]]))["aceptada"]
    volver = {"desde_version": 2, "motivo": "no convenció", "huella": previa["huella"], "huella_datos": previa["huella_datos"]}
    r = _post(cuentas, cab, "motor/configuracion/versiones", volver)
    assert (r.status_code, r.json()["error"]["codigo"]) == (409, "CONFIRMACION_REQUERIDA"), r.text
    assert "Llegaron datos nuevos" in r.json()["error"]["mensaje"]
    r = _post(cuentas, cab, "motor/configuracion/versiones", {**volver, "confirmar_con_datos_nuevos": True})
    assert (r.status_code, r.json()) == (201, {"version": 5}), r.text
    config = cuentas.cliente.get("/api/v1/motor/configuracion", headers=cab).json()
    ultima = config["versiones"][0]
    assert (ultima["version"], ultima["motivo"]) == (5, "vuelta a la versión 2: no convenció")
    assert {(c["clave"], c["antes"], c["despues"]) for c in ultima["cambios"]} == {
        ("lote_cobertura_dias_habiles", 30, 6),
        ("oc_gracia_min_dias_habiles", 5, 3),
    }
    assert [v["version"] for v in config["versiones"]] == [5, 4, 3, 2, 1]
    acciones = [a.accion for a in cuentas.auditoria(empresa)]
    assert acciones.count("configuracion_motor.version_creada") == 4  # la versión 1 es parte del alta


@pytest.mark.bd
@pytest.mark.criterio("RF-MOT-076.CA1", "RF-MOT-076.CA2", "RF-MOT-076.CA3", "RF-MOT-076.CA4", "RF-MOT-075.CA1")
def test_politicas_por_alcance(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Politica Uno")
    sucursal = cuentas.sucursal_principal(empresa)
    carla, elsa = cuentas.persona("carla@abasto.test", "Carla"), cuentas.persona("elsa@abasto.test", "Elsa")
    cuentas.miembro(empresa, carla, "comprador")
    cuentas.miembro(empresa, elsa, "encargado_sucursal", [sucursal])
    cab_c, cab_e = cuentas.cabeceras(carla, empresa), cuentas.cabeceras(elsa, empresa)
    _calcular(cuentas, cab)
    assert cuentas.cliente.get("/api/v1/politicas", headers=cab).json() == {"datos": []}

    # RF-MOT-076.CA2: cada regla mal formada se rechaza con el campo que falla.
    malas = [
        ({"alcance": "empresa", "sucursal_id": str(sucursal), "csl_objetivo": "0.9", "motivo": "x"}, "sucursal_id"),
        ({"alcance": "empresa", "csl_objetivo": "0.999", "motivo": "x"}, "csl_objetivo"),
        ({"alcance": "producto", "producto_codigo": "A1", "modo": "minimo_fijo", "motivo": "x"}, "minimo_fijo"),
        ({"alcance": "producto", "producto_codigo": "A1", "piso": "3", "motivo": ""}, "motivo"),
        ({"alcance": "producto", "producto_codigo": "ZZ", "piso": "3", "motivo": "x"}, "producto_codigo"),
        ({"alcance": "segmento", "segmento_codigo": "FZ_VA", "modo": "periodico", "motivo": "x"}, "segmento_codigo"),
        ({"alcance": "proveedor", "proveedor_codigo": "PV1", "motivo": "x"}, "modo"),
    ]
    for cuerpo, campo in malas:
        r = _post(cuentas, cab, "politicas", cuerpo)
        assert (r.status_code, r.json()["error"]["campos"][0]["campo"]) == (422, campo), (cuerpo, r.text)

    # El Comprador ve y no cambia; el Encargado no ve (CA1).
    regla = {
        "alcance": "producto",
        "producto_codigo": "a1",
        "modo": "minimo_fijo",
        "minimo_fijo": "50",
        "motivo": "stock pactado",
    }
    assert _post(cuentas, cab_c, "politicas", regla).json()["error"]["codigo"] == "SIN_PERMISO"
    assert cuentas.cliente.get("/api/v1/politicas", headers=cab_e).status_code == 403

    # CA3: 1.000 unidades con DD 5 son 200 días hábiles (> 90): se pide confirmarlo.
    r = _post(cuentas, cab, "politicas", {**regla, "minimo_fijo": "1000"})
    assert (r.status_code, r.json()["error"]["mensaje"]) == (409, "Ojo: 1.000 unidades son 200 días hábiles de venta."), r.text
    r = _post(cuentas, cab, "politicas", regla)
    assert r.status_code == 201, r.text
    politica = r.json()["id"]
    lista = cuentas.cliente.get("/api/v1/politicas", headers=cab_c).json()["datos"]
    assert [(p["alcance"], p["producto_codigo"], p["modo"], p["minimo_fijo"], p["motivo"]) for p in lista] == [
        ("producto", "A1", "minimo_fijo", 50, "stock pactado")
    ]
    _calcular(cuentas, cab)
    fila = _fila(cuentas, cab)
    assert (fila["modo"], fila["origen_politica"]) == ("minimo_fijo", "producto")

    # Cambiar con la revisión; con una revisión vieja, 412.
    assert (
        cuentas.cliente.patch(f"/api/v1/politicas/{politica}", json={"minimo_fijo": "60"}, headers=_con(cab, 9)).status_code
        == 412
    )
    r = cuentas.cliente.patch(
        f"/api/v1/politicas/{politica}", json={"minimo_fijo": "60", "motivo": "más stock"}, headers=_con(cab, 1)
    )
    assert r.status_code == 204, r.text
    assert cuentas.cliente.get("/api/v1/politicas", headers=cab).json()["datos"][0]["minimo_fijo"] == 60
    # Una regla de empresa y otra de segmento conviven; el modo de producto sigue ganando (RF-MOT-075).
    assert _post(cuentas, cab, "politicas", {"alcance": "empresa", "csl_objetivo": "0.9", "motivo": "base"}).status_code == 201
    assert (
        _post(
            cuentas, cab, "politicas", {"alcance": "segmento", "segmento_codigo": "critico", "modo": "periodico", "motivo": "x"}
        ).status_code
        == 201
    )
    _calcular(cuentas, cab)
    assert _fila(cuentas, cab)["modo"] == "minimo_fijo"

    assert _post(cuentas, cab, f"politicas/{politica}/borrar", None, revision=2).status_code == 204
    assert _post(cuentas, cab, f"politicas/{politica}/borrar", None, revision=3).status_code == 404
    _calcular(cuentas, cab)
    assert _fila(cuentas, cab)["modo"] != "minimo_fijo"
    acciones = [a.accion for a in cuentas.auditoria(empresa)]
    for accion in ("politica_asignada.creada", "politica_asignada.cambiada", "politica_asignada.borrada"):
        assert accion in acciones


@pytest.mark.bd
@pytest.mark.criterio("RF-MOT-031.CA4")
def test_equivalencias_rechazan_ciclos_y_los_que_existen_llevan_reemplazo_ciclo(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Equivale Uno")
    productos = [["A1", "Producto A", 1000, "PV1"], ["B1", "Producto B", 1000, "PV1"], ["C1", "Producto C", 1000, "PV1"]]
    assert _subir(cuentas, cab, "productos", _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], productos))["aceptada"]
    stock = [["A1", 30, "2026-03-18"], ["B1", 10, "2026-03-18"], ["C1", 10, "2026-03-18"]]
    assert _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], stock))["aceptada"]
    carla = cuentas.persona("carla@abasto.test", "Carla")
    cuentas.miembro(empresa, carla, "comprador")
    cab_c = cuentas.cabeceras(carla, empresa)

    nueva = {"producto_antiguo_codigo": "A1", "producto_nuevo_codigo": "B1", "factor": "2"}
    assert _post(cuentas, cab_c, "equivalencias", nueva).json()["error"]["codigo"] == "SIN_PERMISO"
    assert _post(cuentas, cab, "equivalencias", {**nueva, "producto_nuevo_codigo": "A1"}).status_code == 422
    r = _post(cuentas, cab, "equivalencias", nueva)
    assert r.status_code == 201, r.text
    assert _post(cuentas, cab, "equivalencias", {**nueva, "producto_nuevo_codigo": "C1"}).status_code == 409  # ya tiene reemplazo
    assert (
        _post(cuentas, cab, "equivalencias", {"producto_antiguo_codigo": "B1", "producto_nuevo_codigo": "C1"}).status_code == 201
    )
    r = _post(cuentas, cab, "equivalencias", {"producto_antiguo_codigo": "C1", "producto_nuevo_codigo": "A1"})
    assert (r.status_code, r.json()["error"]["campos"][0]["campo"]) == (422, "producto_nuevo_codigo"), r.text
    assert "cierra un ciclo (C1 → A1 → B1 → C1)" in r.json()["error"]["mensaje"]
    lista = cuentas.cliente.get("/api/v1/equivalencias", headers=cab_c).json()
    assert lista["en_ciclo"] == 0 and [(e["antiguo_codigo"], e["nuevo_codigo"], e["factor"]) for e in lista["datos"]] == [
        ("A1", "B1", 2),
        ("B1", "C1", 1),
    ]
    _calcular(cuentas, cab)
    assert _fila(cuentas, cab, "A1")["motivo"] == "NO_COMPRAR_CICLO_VIDA"  # A1 → B1 → C1: todo se acumula en C1

    # Un ciclo que llegó a la base por otro camino: la lista lo marca y el motor pone REEMPLAZO_CICLO en esas filas.
    ids = {
        c: cuentas.valor("SELECT id FROM abasto.producto WHERE empresa_id = %(e)s AND codigo = %(c)s", e=empresa, c=c)
        for c in ("A1", "C1")
    }
    cuentas.ejecutar(
        "INSERT INTO abasto.producto_equivalencia (empresa_id, producto_antiguo_id, producto_nuevo_id) "
        "VALUES (%(e)s, %(c)s, %(a)s)",
        e=empresa,
        c=ids["C1"],
        a=ids["A1"],
    )
    lista = cuentas.cliente.get("/api/v1/equivalencias", headers=cab).json()
    assert lista["en_ciclo"] == 3 and all(e["banderas"] == ["REEMPLAZO_CICLO"] for e in lista["datos"])
    _calcular(cuentas, cab)
    for codigo in ("A1", "B1", "C1"):
        fila = _fila(cuentas, cab, codigo)
        assert "REEMPLAZO_CICLO" in fila["banderas"], fila
    # Borrar una relación rompe el ciclo.
    c1 = next(e for e in lista["datos"] if e["antiguo_codigo"] == "C1")
    assert _post(cuentas, cab, f"equivalencias/{c1['id']}/borrar", None, revision=c1["revision"]).status_code == 204
    assert cuentas.cliente.get("/api/v1/equivalencias", headers=cab).json()["en_ciclo"] == 0
    acciones = [a.accion for a in cuentas.auditoria(empresa)]
    assert "producto_equivalencia.creada" in acciones and "producto_equivalencia.borrada" in acciones


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-110.CA2")
def test_la_planilla_de_stock_trae_el_comprometido(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Comprometido Uno")
    _calcular(cuentas, cab)
    sin = _fila(cuentas, cab)
    assert sin["sugerido"] == 36  # caso A1: S 60, stock 30
    planilla = _xlsx(["Producto", "Existencia", "Comprometido", "Fecha"], [["A1", 30, 15, "2026-03-18"]])
    assert _subir(cuentas, cab, "stock", planilla)["aceptada"]
    assert cuentas.filas("SELECT cantidad FROM abasto.comprometido WHERE empresa_id = %(e)s", e=empresa) == [(15,)]
    _calcular(cuentas, cab)
    # Disponible 30 − 15 = 15: faltan 60 − 15 = 45 → 48 (múltiplo 12).
    assert _fila(cuentas, cab)["sugerido"] == 48
    r = cuentas.cliente.post(
        "/api/v1/cargas/stock", content=_xlsx(["Producto", "Existencia", "Comprometido"], [["A1", 30, -1]]), headers=cab
    )
    assert not r.json()["aceptada"] and "negativo" in r.json()["errores"][0]["mensaje"]


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-003.CA2")
def test_una_empresa_no_ve_ni_toca_las_entradas_del_motor_de_otra(cuentas: Any) -> None:
    empresa_a, cab_a = _empresa(cuentas, "Aislada A")
    _calcular(cuentas, cab_a)
    assert _subir(cuentas, cab_a, "productos", _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], [["B1", "B", 10, "PV1"]]))[
        "aceptada"
    ]
    politica = _post(cuentas, cab_a, "politicas", {"alcance": "empresa", "csl_objetivo": "0.9", "motivo": "base A"}).json()["id"]
    equivalencia = _post(
        cuentas, cab_a, "equivalencias", {"producto_antiguo_codigo": "A1", "producto_nuevo_codigo": "B1"}
    ).json()["id"]
    previa = cuentas.cliente.post(
        "/api/v1/motor/configuracion/vista_previa", json={"parametros": {"redondeo_umbral_b": 0.3}}, headers=cab_a
    ).json()
    confirmar = {
        "parametros": {"redondeo_umbral_b": 0.3},
        "motivo": "de A",
        "huella": previa["huella"],
        "huella_datos": previa["huella_datos"],
    }
    assert _post(cuentas, cab_a, "motor/configuracion/versiones", confirmar).status_code == 201

    beto = cuentas.persona("beto@abasto.test", "Beto")
    empresa_b = cuentas.empresa(beto, "Aislada B")
    cab_b = cuentas.cabeceras(beto, empresa_b)
    assert cuentas.cliente.get("/api/v1/politicas", headers=cab_b).json() == {"datos": []}
    assert cuentas.cliente.get("/api/v1/equivalencias", headers=cab_b).json() == {"datos": [], "en_ciclo": 0}
    config_b = cuentas.cliente.get("/api/v1/motor/configuracion", headers=cab_b).json()
    assert [v["version"] for v in config_b["versiones"]] == [1] and "de A" not in str(config_b)
    previa_b = cuentas.cliente.post("/api/v1/motor/configuracion/vista_previa", json={}, headers=cab_b).json()
    assert (previa_b["con_datos"], previa_b["productos"], previa_b["version_vigente"]) == (False, 0, 1)
    assert (
        cuentas.cliente.patch(f"/api/v1/politicas/{politica}", json={"motivo": "intruso"}, headers=_con(cab_b, 1)).status_code
        == 404
    )
    assert _post(cuentas, cab_b, f"politicas/{politica}/borrar", None, revision=1).status_code == 404
    assert _post(cuentas, cab_b, f"equivalencias/{equivalencia}/borrar", None, revision=1).status_code == 404
    # B no puede apuntar a productos de A por su código: no existen en B.
    r = _post(cuentas, cab_b, "politicas", {"alcance": "producto", "producto_codigo": "A1", "piso": "1", "motivo": "x"})
    assert (r.status_code, r.json()["error"]["campos"][0]["campo"]) == (422, "producto_codigo")
    assert len(cuentas.cliente.get("/api/v1/politicas", headers=cab_a).json()["datos"]) == 1
    assert cuentas.valor("SELECT max(version) FROM abasto.configuracion_motor WHERE empresa_id = %(e)s", e=empresa_a) == 2
