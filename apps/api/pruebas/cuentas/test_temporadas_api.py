"""Temporadas y fechas especiales por HTTP (spec 2026-11-27-temporadas): los meses fuertes del producto, el calendario de
fechas especiales de la empresa y la columna «Temporada» de la planilla de productos. Revisión, permisos, auditoría y
aislamiento entre empresas."""

import json
from typing import Any
from uuid import UUID

import pytest
from cuentas.test_abastin import _falso
from cuentas.test_ficha_proveedor import _empresa, _producto
from cuentas.test_flujo_compra import _calcular, _subir, _xlsx

from abasto_api.abastin import instrucciones

_RUTA = "/api/v1/fechas-especiales"
REGLA = (
    "Para las temporadas y fechas especiales, consulta ver_preguntas_temporada y haz una pregunta por mensaje, con su texto "
    "tal cual. Nunca calcules ni estimes cuánto sube un producto"
)


def _patch(cuentas: Any, cab: dict[str, str], producto: UUID, revision: int, cuerpo: dict[str, Any]) -> Any:
    return cuentas.cliente.patch(f"/api/v1/productos/{producto}", json=cuerpo, headers={**cab, "If-Match": f'"{revision}"'})


def _marcas(cuentas: Any, producto: UUID) -> tuple[bool, list[int], list[str], float | None]:
    fila = cuentas.fila(
        "SELECT es_estacional_declarado, meses_alta, fechas_alta, factor_alta_declarado FROM abasto.producto WHERE id = %(p)s",
        p=producto,
    )
    return fila[0], list(fila[1]), list(fila[2]), None if fila[3] is None else float(fila[3])


def _sin_id(valores: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in valores.items() if k != "id"}


def _fechas(cuentas: Any, cab: dict[str, str]) -> dict[str, Any]:
    r = cuentas.cliente.get(_RUTA, headers=cab)
    assert r.status_code == 200, r.text
    assert r.headers["ETag"] == f'"{r.json()["revision"]}"'
    datos: dict[str, Any] = r.json()
    return datos


def _put(cuentas: Any, cab: dict[str, str], revision: int, fechas: Any) -> Any:
    return cuentas.cliente.put(_RUTA, json={"fechas": fechas}, headers={**cab, "If-Match": f'"{revision}"'})


@pytest.mark.bd
def test_meses_fuertes_del_producto_con_revision_y_auditoria(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Alta Demo", "altademo@abasto.test")
    producto = _producto(cuentas, empresa, "A1")
    ficha = cuentas.cliente.get(f"/api/v1/productos/{producto}", headers=cab).json()
    assert (ficha["meses_alta"], ficha["factor_alta_declarado"]) == ([], None)
    assert _patch(cuentas, cab, producto, ficha["revision"], {}).status_code == 422
    assert _patch(cuentas, cab, producto, ficha["revision"], {"meses_alta": [13]}).status_code == 422
    assert _patch(cuentas, cab, producto, ficha["revision"], {"factor_alta_declarado": 1}).status_code == 422
    r = _patch(cuentas, cab, producto, ficha["revision"], {"meses_alta": [12, 9, 9], "factor_alta_declarado": "2,5"})
    assert r.status_code == 200, r.text
    assert (r.json()["meses_alta"], r.json()["factor_alta_declarado"]) == ([9, 12], 2.5)
    assert _marcas(cuentas, producto) == (False, [9, 12], [], 2.5)
    r = _patch(cuentas, cab, producto, r.json()["revision"], {"meses_alta": [], "factor_alta_declarado": None})
    assert r.status_code == 200 and _marcas(cuentas, producto) == (False, [], [], None)
    filas = [a for a in cuentas.auditoria(empresa) if a.accion == "producto.temporada_cambiada"]
    assert [(_sin_id(f.antes), _sin_id(f.despues)) for f in filas] == [
        ({"meses_alta": [], "factor_alta_declarado": None}, {"meses_alta": [9, 12], "factor_alta_declarado": 2.5}),
        ({"meses_alta": [9, 12], "factor_alta_declarado": 2.5}, {"meses_alta": [], "factor_alta_declarado": None}),
    ]


@pytest.mark.bd
def test_calendario_de_fechas_especiales_editable(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Fechas Demo", "fechasdemo@abasto.test")
    datos = _fechas(cuentas, cab)
    assert datos["es_de_chile"] is True
    assert {"nombre": "Fiestas Patrias", "mes": 9, "movil": None} in datos["fechas"] and datos["fechas"] == datos["chile"]
    # Semana Santa cambia de mes: la próxima (2027) cae en marzo, con el Viernes Santo el 26-03-2027.
    santa = next(f for f in datos["fechas"] if f["nombre"] == "Semana Santa")
    assert santa["movil"] == "semana_santa" and santa["mes"] in (3, 4)
    propias = [{"nombre": "Fiestas Patrias", "mes": 9}, {"nombre": " Aniversario de la comuna ", "mes": 11}]
    assert cuentas.cliente.put(_RUTA, json={"fechas": propias}, headers=cab).status_code == 428
    assert _put(cuentas, cab, datos["revision"], [{"nombre": "", "mes": 3}]).status_code == 422
    assert _put(cuentas, cab, datos["revision"], [{"nombre": "Feria", "mes": 0}]).status_code == 422
    repetida = [{"nombre": "Feria", "mes": 3}, {"nombre": "feria", "mes": 4}]
    assert _put(cuentas, cab, datos["revision"], repetida).status_code == 422
    assert _put(cuentas, cab, datos["revision"], [{"nombre": f"F{i}", "mes": 1} for i in range(31)]).status_code == 422
    r = _put(cuentas, cab, datos["revision"], propias)
    assert r.status_code == 200, r.text
    nuevo = r.json()
    assert nuevo["es_de_chile"] is False and nuevo["revision"] == datos["revision"] + 1
    assert nuevo["fechas"] == [
        {"nombre": "Fiestas Patrias", "mes": 9, "movil": None},
        {"nombre": "Aniversario de la comuna", "mes": 11, "movil": None},
    ]
    assert _put(cuentas, cab, datos["revision"], None).status_code == 412
    r = _put(cuentas, cab, nuevo["revision"], None)
    assert r.status_code == 200 and r.json()["es_de_chile"] is True
    filas = [a for a in cuentas.auditoria(empresa) if a.accion == "empresa.fechas_especiales_cambiadas"]
    assert len(filas) == 2 and filas[0].antes["fechas_especiales"] is None
    assert filas[0].despues["fechas_especiales"] == [
        {"nombre": "Fiestas Patrias", "mes": 9},
        {"nombre": "Aniversario de la comuna", "mes": 11},
    ]
    assert filas[1].despues["fechas_especiales"] is None


@pytest.mark.bd
def test_fechas_especiales_por_rol_y_por_empresa(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Fechas Rol", "fechasrol@abasto.test")
    compradora = cuentas.persona("fechascompradora@abasto.test")
    cuentas.miembro(empresa, compradora, "comprador")
    cab_c = cuentas.cabeceras(compradora, empresa)
    datos = _fechas(cuentas, cab_c)  # el Comprador la ve
    assert _put(cuentas, cab_c, datos["revision"], []).status_code == 403
    _, otra = _empresa(cuentas, "Fechas Otra", "fechasotra@abasto.test")
    r = _put(cuentas, cab, datos["revision"], [{"nombre": "Feria del libro", "mes": 8}])
    assert r.status_code == 200, r.text
    assert _fechas(cuentas, otra)["es_de_chile"] is True  # lo de una empresa no llega a la otra


@pytest.mark.bd
def test_planilla_de_productos_lee_la_columna_temporada(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Planilla Alta", "planillaalta@abasto.test")
    datos = _fechas(cuentas, cab)
    propias = [*datos["chile"], {"nombre": "Aniversario de la comuna", "mes": 11}]
    assert _put(cuentas, cab, datos["revision"], propias).status_code == 200
    encabezado = ["SKU", "Glosa", "Costo", "Temporada"]
    filas = [
        ["A1", "Pipeño", 1000, "Fiestas Patrias x2"],
        ["B1", "Pan de pascua", 500, "Sí"],
        ["C1", "Volantín", 800, "sep, Aniversario de la comuna"],
        ["D1", "Vino", 900, ""],
    ]
    r = _subir(cuentas, cab, "productos", _xlsx(encabezado, filas))
    assert r["aceptada"], r
    # Las fechas quedan por nombre, para que sigan al calendario si la empresa las mueve.
    assert _marcas(cuentas, _producto(cuentas, empresa, "A1")) == (False, [], ["Fiestas Patrias"], 2.0)
    assert _marcas(cuentas, _producto(cuentas, empresa, "B1")) == (True, [], [], None)
    assert _marcas(cuentas, _producto(cuentas, empresa, "C1")) == (False, [9], ["Aniversario de la comuna"], None)
    assert _marcas(cuentas, _producto(cuentas, empresa, "D1")) == (False, [], [], None)
    auditadas = [a for a in cuentas.auditoria(empresa) if a.accion == "producto.temporada_cambiada"]
    assert len(auditadas) == 3
    # Vacía deja lo que tenía; «No» lo quita.
    r = _subir(cuentas, cab, "productos", _xlsx(encabezado, [["A1", "Pipeño", 1000, ""], ["B1", "Pan de pascua", 500, "No"]]))
    assert r["aceptada"], r
    assert _marcas(cuentas, _producto(cuentas, empresa, "A1")) == (False, [], ["Fiestas Patrias"], 2.0)
    assert _marcas(cuentas, _producto(cuentas, empresa, "B1")) == (False, [], [], None)
    # Una palabra que no se entiende es error de su fila y no se guarda nada.
    r = _subir(cuentas, cab, "productos", _xlsx(encabezado, [["A1", "Pipeño", 1000, "carnaval"]]))
    assert not r["aceptada"]
    assert any("carnaval" in e["mensaje"] for e in r["errores"]), r
    assert _marcas(cuentas, _producto(cuentas, empresa, "A1")) == (False, [], ["Fiestas Patrias"], 2.0)


@pytest.mark.bd
def test_el_calculo_guarda_la_pregunta_y_abastin_la_trae_tal_cual(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Alta Abastín", "altaabastin@abasto.test")
    producto = _producto(cuentas, empresa, "A1")
    revision = cuentas.cliente.get(f"/api/v1/productos/{producto}", headers=cab).json()["revision"]
    assert _patch(cuentas, cab, producto, revision, {"meses_alta": [9]}).status_code == 200
    _calcular(cuentas, cab)
    guardada = cuentas.valor(
        "SELECT temporada_alta FROM abasto.resultado_motor WHERE producto_id = %(p)s LIMIT 1",
        p=producto,
    )
    assert guardada["sin_factor"] == [9] and guardada["preguntas"]
    assert REGLA in instrucciones.SISTEMA
    _falso(cuentas, "ver_preguntas_temporada")
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Qué me quieres preguntar?"}, headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["herramientas"] == ["ver_preguntas_temporada"]
    datos = json.loads(r.json()["texto"])
    assert datos["preguntas"] == [{"codigo": "A1", "descripcion": "Producto A", "preguntas": guardada["preguntas"]}]
    assert datos["texto_proxima_fecha"].startswith("La próxima fecha especial es ")
    # Otra empresa no ve las preguntas de esta.
    _, otra = _empresa(cuentas, "Alta Otra", "altaotra@abasto.test")
    _calcular(cuentas, otra)
    _falso(cuentas, "ver_preguntas_temporada")
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Qué me quieres preguntar?"}, headers=otra)
    assert json.loads(r.json()["texto"])["preguntas"] == []


@pytest.mark.bd
def test_fechas_marcadas_siguen_al_calendario_y_no_se_pueden_quitar_en_uso(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Fechas Marcadas", "fechasmarcadas@abasto.test")
    producto = _producto(cuentas, empresa, "A1")
    revision = cuentas.cliente.get(f"/api/v1/productos/{producto}", headers=cab).json()["revision"]
    r = _patch(cuentas, cab, producto, revision, {"fechas_alta": ["Carnaval"]})
    assert r.status_code == 422 and "Carnaval" in r.json()["error"]["mensaje"]
    r = _patch(cuentas, cab, producto, revision, {"fechas_alta": ["fiestas patrias", "Fiestas Patrias"]})
    assert r.status_code == 200, r.text
    assert r.json()["fechas_alta"] == ["Fiestas Patrias"]  # con el nombre del calendario, una vez
    assert _marcas(cuentas, producto) == (False, [], ["Fiestas Patrias"], None)
    auditada = [a for a in cuentas.auditoria(empresa) if a.accion == "producto.temporada_cambiada"][-1]
    assert (_sin_id(auditada.antes), _sin_id(auditada.despues)) == ({"fechas_alta": []}, {"fechas_alta": ["Fiestas Patrias"]})
    # El cálculo la busca en el calendario: Fiestas Patrias es septiembre (sin factor ni un año de ventas, pregunta).
    _calcular(cuentas, cab)
    guardada = cuentas.valor("SELECT temporada_alta FROM abasto.resultado_motor WHERE producto_id = %(p)s LIMIT 1", p=producto)
    assert guardada["sin_factor"] == [9]
    # Quitarla (o volver a un calendario que no la tiene) dejaría al producto sin su fecha: se rechaza y no cambia nada.
    datos = _fechas(cuentas, cab)
    sin_ella = [f for f in datos["chile"] if f["nombre"] != "Fiestas Patrias"]
    r = _put(cuentas, cab, datos["revision"], sin_ella)
    assert r.status_code == 422 and "Fiestas Patrias" in r.json()["error"]["mensaje"]
    assert _fechas(cuentas, cab)["es_de_chile"] is True
    # Moverla de mes sí se puede, y el próximo cálculo la sigue.
    movida = [{**f, "mes": 10} if f["nombre"] == "Fiestas Patrias" else f for f in datos["chile"]]
    assert _put(cuentas, cab, datos["revision"], movida).status_code == 200
    _calcular(cuentas, cab)
    guardada = cuentas.valor(
        "SELECT r.temporada_alta FROM abasto.resultado_motor r JOIN abasto.corrida_motor c ON c.id = r.corrida_id"
        " WHERE r.producto_id = %(p)s ORDER BY c.creado_en DESC LIMIT 1",
        p=producto,
    )
    assert guardada["sin_factor"] == [10]
