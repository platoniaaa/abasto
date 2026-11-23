"""Las marcas que usa el motor de 03 llegan por las planillas (02 T3, T4 y T5): lectores, alias y guardado que no borra.

Datos sintéticos escritos aquí; ningún dato es de un cliente.
"""

import io
from typing import Any

import pytest
from cuentas.test_carga_robusta import _empresa, _paso, _subir
from openpyxl import Workbook

from abasto_api.compras import lector
from abasto_api.compras.planillas import (
    DiasPedido,
    ValorInvalido,
    leer_dias_pedido,
    leer_estado_ciclo_vida,
    leer_planilla,
    leer_region,
    leer_si_no,
)


def _xlsx(filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("Sí", True), ("si", True), ("X", True), (1, True), ("No", False), ("0", False), (False, False)],
)
def test_si_no(texto: Any, esperado: bool) -> None:
    assert leer_si_no(texto) is esperado


def test_si_no_rechaza_lo_que_no_calza() -> None:
    with pytest.raises(ValorInvalido, match="no es Sí ni No"):
        leer_si_no("tal vez")


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Activo", "activo"),
        ("Descontinuado", "descontinuado"),
        ("En liquidación", "liquidacion"),
        ("Solo a pedido", "solo_a_pedido"),
    ],
)
def test_estado_ciclo_vida(texto: str, esperado: str) -> None:
    assert leer_estado_ciclo_vida(texto) == esperado


@pytest.mark.criterio("RF-DAT-017.CA5")
@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("lun, mié, vie", DiasPedido(dias=(1, 3, 5))),
        ("Martes y Jueves", DiasPedido(dias=(2, 4))),
        ("sáb", DiasPedido(dias=(6,))),
        ("cualquier día", DiasPedido()),
        ("cada 7", DiasPedido(cada=7)),
    ],
)
def test_dias_de_pedido(texto: str, esperado: DiasPedido) -> None:
    assert leer_dias_pedido(texto) == esperado


def test_dias_de_pedido_no_reconocidos() -> None:
    with pytest.raises(ValorInvalido, match="no son días de pedido"):
        leer_dias_pedido("feriados")


@pytest.mark.parametrize(
    ("texto", "esperado"), [("CL-RM", "CL-RM"), ("Metropolitana", "CL-RM"), ("Región de Valparaíso", "CL-VS"), ("Ñuble", "CL-NB")]
)
def test_region(texto: str, esperado: str) -> None:
    assert leer_region(texto) == esperado


def test_region_desconocida() -> None:
    with pytest.raises(ValorInvalido, match="no es una región"):
        leer_region("Patagonia norte")


def test_productos_reconoce_las_marcas_por_alias() -> None:
    contenido = _xlsx(
        [
            ["SKU", "Glosa", "Costo", "Proveedor principal", "Formato compra", "Unidades por caja", "Es crítico", "Vigencia",
             "Vida útil", "A granel"],
            ["A1", "Clavo", 10, "P1", "Caja", 12, "Sí", "Descontinuado", 90, "No"],
            ["A2", "Cable", 20, "P1", "", "", "", "", "", "si"],
        ]
    )  # fmt: skip
    lectura = leer_planilla("productos", contenido)
    assert lectura.errores == []
    primera, segunda = (f for _, f in lectura.filas)
    assert (primera["unidad_compra"], primera["factor"], primera["critico"], primera["estado"]) == (
        "Caja",
        12,
        True,
        "descontinuado",
    )
    assert (primera["vida_util"], primera["fraccionable"]) == (90, False)
    assert segunda.get("critico") is None and segunda["fraccionable"] is True


def test_el_lector_nuevo_propone_las_columnas_nuevas() -> None:
    contenido = _xlsx(
        [["Código proveedor", "Nombre", "Plazo", "Monto mínimo", "Días de pedido"], ["P1", "Uno", 3, 150000, "lun y jue"]]
    )
    analisis = lector.analizar("proveedores", contenido, "p.xlsx")
    propuestos = {c.encabezado: c.campo for c in analisis.columnas}
    assert propuestos["Monto mínimo"] == "monto_minimo"
    assert propuestos["Días de pedido"] == "dias_pedido"


def test_vida_util_menor_a_un_dia() -> None:
    lectura = leer_planilla("productos", _xlsx([["SKU", "Glosa", "Costo", "Vida útil (días)"], ["A1", "Leche", 900, 0]]))
    assert [e.columna for e in lectura.errores] == ["Vida útil (días)"]


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-017.CA5", "RF-DAT-022.CA5")
def test_las_marcas_se_guardan_y_una_celda_vacia_no_borra(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "marcas@abasto.test", "Marcas del motor")

    def cargar(tipo: str, filas: list[list[Any]]) -> dict[str, Any]:
        carga = _subir(cuentas, cab, tipo, f"{tipo}.xlsx", _xlsx(filas))
        analisis = _paso(cuentas, cab, carga, "analizar")["analisis"]
        assert analisis["lista_para_confirmar"], analisis
        resultado: dict[str, Any] = _paso(cuentas, cab, carga, "confirmar")["resultado"]
        assert resultado["aceptada"], resultado
        return resultado

    cargar(
        "proveedores",
        [
            ["Código proveedor", "Nombre", "Plazo (días)", "Monto mínimo de pedido", "Días de pedido"],
            ["P1", "Uno", 3, 150000, "lun, jue"],
        ],
    )
    proveedor = (
        "SELECT monto_minimo_clp::int, dias_pedido::text, cada_dias_habiles FROM abasto.proveedor"
        " WHERE codigo = 'P1' AND empresa_id = %(e)s"
    )
    assert cuentas.fila(proveedor, e=empresa) == (150000, "{1,4}", None)
    cargar("proveedores", [["Código proveedor", "Nombre", "Plazo (días)", "Días de pedido"], ["P1", "Uno", 3, "cada 5"]])
    assert cuentas.fila(proveedor, e=empresa) == (150000, None, 5)

    cargar(
        "productos",
        [
            ["Código producto", "Descripción", "Costo unitario", "Proveedor", "Unidad de compra", "Unidades por unidad de compra",
             "Crítico", "Estado", "Vida útil (días)", "Se vende fraccionado"],
            ["A1", "Clavo", 10, "P1", "Caja", 12, "Sí", "En liquidación", 30, "Sí"],
        ],
    )  # fmt: skip
    producto = (
        "SELECT p.es_critico, p.estado_ciclo_vida, p.vida_util_dias_corridos, p.es_fraccionable, pp.unidad_compra, pp.factor::int"
        "  FROM abasto.producto p JOIN abasto.producto_proveedor pp ON pp.producto_id = p.id WHERE p.codigo = 'A1'"
        " AND p.empresa_id = %(e)s"
    )
    assert cuentas.fila(producto, e=empresa) == (True, "liquidacion", 30, True, "Caja", 12)
    cargar("productos", [["Código producto", "Descripción", "Costo unitario", "Proveedor"], ["A1", "Clavo", 11, "P1"]])
    assert cuentas.fila(producto, e=empresa) == (True, "liquidacion", 30, True, "Caja", 12)  # sin las columnas, nada se borra

    sucursal = cuentas.valor("SELECT codigo FROM abasto.sucursal WHERE empresa_id = %(e)s ORDER BY creado_en LIMIT 1", e=empresa)
    cargar("stock", [["Código producto", "Sucursal", "Stock", "Región", "Comuna"], ["A1", sucursal, 5, "Biobío", "Concepción"]])
    ubicacion = "SELECT region_codigo, comuna FROM abasto.sucursal WHERE empresa_id = %(e)s AND codigo = %(c)s"
    assert cuentas.fila(ubicacion, e=empresa, c=sucursal) == ("CL-BI", "Concepción")
