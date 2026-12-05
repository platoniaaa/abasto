"""Cargas que no traban la puesta en marcha (04-12-2026): problemas agrupados, orden de las planillas, ventas sin Cantidad,
letras mal guardadas, plantillas con * y el mensaje del libro demasiado grande. Datos sintéticos, sin base de datos."""

import io
import zipfile
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from openpyxl import Workbook, load_workbook

from abasto_api.compras import lector, xls
from abasto_api.compras.planillas import CAMPOS, ErrorFila, plantilla

HOY = date(2026, 12, 4)


def _xlsx(filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


# --- Letras mal guardadas ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("BODEGA DAÃ‘ADOS", "BODEGA DAÑADOS"),
        ("CÃ³digo producto", "Código producto"),
        ("NÂ° documento", "N° documento"),
        ("Ã\x81RIDOS", "ÁRIDOS"),  # 0x81 no existe en Windows-1252: quedó como su código
        ("CAÃ‘ERÃA", None),  # la vuelta no da un UTF-8 válido: no se toca
        ("Ã", None),
        ("BODEGA DAÑADOS", None),
        ("TORNILLO 3/8", None),
    ],
)
def test_reparar_texto_solo_cuando_la_vuelta_es_exacta(texto: str, esperado: str | None) -> None:
    assert lector.reparar_texto(texto) == esperado


def test_csv_con_letras_mal_guardadas_se_corrige_y_se_dice() -> None:
    contenido = "Código producto;Sucursal;Stock\nA1;BODEGA DAÃ‘ADOS;3\nA2;CENTRAL;4\n".encode()
    analisis = lector.analizar("stock", contenido, "stock.csv", hoy=HOY)
    assert [f["sucursal"] for _, f in analisis.lectura.filas] == ["BODEGA DAÑADOS", "CENTRAL"]
    assert analisis.limpieza.textos_reparados == 1
    assert any("«BODEGA DAÃ‘ADOS» → «BODEGA DAÑADOS»" in frase for frase in analisis.resumen())


def test_xlsx_con_encabezado_mal_guardado_se_reconoce() -> None:
    analisis = lector.analizar("stock", _xlsx([["CÃ³digo producto", "Stock"], ["A1", 3]]), "s.xlsx", hoy=HOY)
    assert not analisis.faltantes
    assert analisis.columnas[0].encabezado == "Código producto"
    assert analisis.columnas[0].campo == "codigo_producto"


# --- Ventas sin Cantidad -------------------------------------------------------------------------------------------------------

_VENTAS: list[list[Any]] = [
    ["Código producto", "Fecha", "Cantidad"],
    ["A1", "01-11-2026", 3],
    ["A2", "02-11-2026", None],
    ["A3", "03-11-2026", 5],
]


def test_ventas_sin_cantidad_por_omision_del_lector_son_error() -> None:
    """Los conectores y la carga directa siguen como antes: una venta sin Cantidad es error de su fila."""
    analisis = lector.analizar("ventas", _xlsx(_VENTAS), "v.xlsx", hoy=HOY)
    assert [(e.fila, e.mensaje) for e in analisis.lectura.errores] == [(3, "Falta Cantidad.")]


def test_ventas_sin_cantidad_omitidas() -> None:
    analisis = lector.analizar("ventas", _xlsx(_VENTAS), "v.xlsx", hoy=HOY, sin_cantidad="omitir")
    assert analisis.lectura.errores == []
    assert [f["codigo_producto"] for _, f in analisis.lectura.filas] == ["A1", "A3"]
    assert analisis.a_json()["sin_cantidad"] == {"filas": 1, "eleccion": "omitir"}
    assert "Omitimos 1 fila de ventas sin Cantidad (la fila 3): esas filas no se guardan." in analisis.resumen()


def test_ventas_sin_cantidad_en_cero() -> None:
    analisis = lector.analizar("ventas", _xlsx(_VENTAS), "v.xlsx", hoy=HOY, sin_cantidad="cero")
    assert analisis.lectura.errores == []
    assert [f["cantidad"] for _, f in analisis.lectura.filas] == [Decimal(3), Decimal(0), Decimal(5)]
    assert "Dejamos en cero 1 fila de ventas sin Cantidad (la fila 3)." in analisis.resumen()


def test_una_fila_omitida_no_arrastra_sus_otros_problemas() -> None:
    filas: list[list[Any]] = [["Código producto", "Fecha", "Cantidad"], ["A1", "no es fecha", None], ["A2", "02-11-2026", 1]]
    analisis = lector.analizar("ventas", _xlsx(filas), "v.xlsx", hoy=HOY, sin_cantidad="omitir")
    assert analisis.lectura.errores == []
    assert len(analisis.lectura.filas) == 1


def test_si_ninguna_venta_trae_cantidad_se_explica() -> None:
    filas: list[list[Any]] = [["Código producto", "Fecha", "Cantidad"], ["A1", "01-11-2026", None]]
    analisis = lector.analizar("ventas", _xlsx(filas), "v.xlsx", hoy=HOY, sin_cantidad="omitir")
    assert analisis.lectura.errores[0].mensaje.startswith("Ninguna fila trae Cantidad")


def test_el_stock_sin_stock_sigue_siendo_error() -> None:
    filas: list[list[Any]] = [["Código producto", "Stock"], ["A1", None]]
    analisis = lector.analizar("stock", _xlsx(filas), "s.xlsx", hoy=HOY, sin_cantidad="omitir")
    assert [e.mensaje for e in analisis.lectura.errores] == ["Falta Stock."]


# --- Problemas agrupados y orden de las planillas ------------------------------------------------------------------------------


def _sin_producto(fila: int, codigo: str) -> ErrorFila:
    return ErrorFila(fila, "Código producto", f"El producto {codigo} no existe. Súbelo primero en la planilla de productos.")


def test_miles_de_problemas_quedan_en_pocos_grupos() -> None:
    errores = [_sin_producto(n, f"P{n % 300}") for n in range(2, 5002)]
    errores += [ErrorFila(n, "Sucursal", "No encontramos la sucursal AUTOPARK.") for n in range(2, 1002)]
    errores += [ErrorFila(n, "Cantidad", "Falta Cantidad.") for n in (72, 80, 95)]
    errores.append(ErrorFila(9, "Cantidad", "Cantidad: «abc» no es un número."))
    grupos = lector.agrupar_errores(errores)
    assert [(g["tipo"], g["cantidad"], g["distintos"]) for g in grupos] == [
        ("producto", 5000, 300),
        ("sucursal", 1000, 1),
        ("falta", 3, 1),
        ("valor", 1, 1),
    ]
    producto, sucursal, falta, valor = grupos
    assert producto["filas"] == [2, 3, 4, 5, 6]
    assert producto["texto"].startswith("5.000 filas con 300 códigos que todavía no están en tus productos, por ejemplo «P2»")
    assert "«AUTOPARK»" in sucursal["texto"] and "Configuración › Sucursales" in sucursal["texto"]
    assert (falta["titulo"], falta["texto"]) == ("Falta Cantidad", "3 filas sin Cantidad (por ejemplo las filas 72, 80 y 95).")
    assert valor["texto"] == "1 fila (la fila 9). Por ejemplo: fila 9: «abc» no es un número."


def test_a_json_trae_los_grupos_de_todos_los_problemas_no_solo_los_primeros() -> None:
    filas: list[list[Any]] = [["Código producto", "Fecha", "Cantidad"]] + [[f"A{n}", "01-11-2026", None] for n in range(300)]
    datos = lector.analizar("ventas", _xlsx(filas), "v.xlsx", hoy=HOY).a_json()
    assert len(datos["errores"]) == lector.MAX_ERRORES_ANALISIS
    assert datos["grupos_errores"][0]["cantidad"] == 300


def test_sin_productos_el_aviso_dice_el_orden() -> None:
    errores = [_sin_producto(n, f"P{n}") for n in range(2, 12)]
    aviso = lector.aviso_de_orden("stock", errores, 10, productos=0, proveedores=0)
    assert aviso is not None
    assert aviso["titulo"] == "Primero sube tus productos"
    assert aviso["pasos"][0].startswith("Sucursales")
    assert aviso["pasos"][1:] == ["Proveedores.", "Productos.", "Ventas.", "Stock."]


def test_con_productos_el_aviso_sale_solo_si_falla_la_mitad_o_mas() -> None:
    pocos = [_sin_producto(2, "P1")]
    assert lector.aviso_de_orden("ventas", pocos, 10, productos=50, proveedores=3) is None
    muchos = [_sin_producto(n, "P1") for n in range(2, 8)] + [ErrorFila(9, "Sucursal", "No encontramos la sucursal X.")]
    aviso = lector.aviso_de_orden("ventas", muchos, 10, productos=50, proveedores=3)
    assert aviso is not None and aviso["filas"] == 7
    assert lector.aviso_de_orden("ventas", [ErrorFila(2, "Cantidad", "Falta Cantidad.")], 1, productos=0, proveedores=0) is None


def test_productos_sin_proveedores_piden_subir_proveedores_primero() -> None:
    errores = [ErrorFila(2, "Proveedor", "El proveedor PR1 no existe. Sube primero la planilla de proveedores.")]
    aviso = lector.aviso_de_orden("productos", errores, 5, productos=0, proveedores=0)
    assert aviso is not None and aviso["titulo"] == "Primero sube tus proveedores"
    assert lector.aviso_de_orden("proveedores", errores, 5, productos=0, proveedores=0) is None


# --- Plantillas con * -----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("tipo", ["proveedores", "productos", "ventas", "stock"])
def test_la_plantilla_marca_las_obligatorias_y_se_reconoce_con_o_sin_asterisco(tipo: str) -> None:
    libro = load_workbook(io.BytesIO(plantilla(tipo)))  # type: ignore[arg-type]
    encabezados = [c.value for c in next(libro.worksheets[0].iter_rows(max_row=1))]
    assert encabezados == [c.encabezado + (" *" if c.obligatorio else "") for c in CAMPOS[tipo]]  # type: ignore[index]
    sin_marca: list[Any] = [str(e).removesuffix(" *") for e in encabezados]
    for fila in (list(encabezados), sin_marca):
        analisis = lector.analizar(tipo, _xlsx([fila]), "p.xlsx", hoy=HOY)  # type: ignore[arg-type]
        assert analisis.faltantes == []
        assert all(c.origen == "plantilla" for c in analisis.columnas)


# --- Libro demasiado grande -----------------------------------------------------------------------------------------------------


def test_el_libro_demasiado_grande_explica_como_dividirlo() -> None:
    bomba = io.BytesIO()
    with zipfile.ZipFile(bomba, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", b"0" * (5 * 1024 * 1024))
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.analizar("ventas", bomba.getvalue(), "v.xlsx")
    assert str(error.value) == xls.MENSAJE_LIBRO_GRANDE
    assert "3 en 3 meses" in str(error.value) and ".csv" not in str(error.value)
