"""Genera las planillas sintéticas difíciles de `docs/datos_prueba/dificiles/` (02 RF-DAT-032, 041, 052 y 053).

Todo es inventado: ninguna fila viene de un cliente. Cada archivo junta los problemas de una exportación real de pyme:

- `01_productos_titulo_y_totales.xlsx`: título, fecha y fila en blanco antes del encabezado (fila 5), encabezados que no son los
  de la plantilla («Cód. Artículo», «Detalle», «Costo Neto $», «Unidad de venta» sin alias), costos como texto a la chilena
  (`1.234,5`, `$ 2.990`), códigos con ceros a la izquierda (`000123`), filas vacías y una fila de TOTAL.
- `02_ventas_hojas_y_combinadas.xlsx`: tres hojas (una de resumen, la de detalle y una de notas), sucursal en celdas
  combinadas en vertical, fechas como fecha de Excel, `dd/mm/aaaa`, `aaaa-mm-dd`, `5 nov 2026` y número de serie, cantidades
  `3,5` y un subtotal por día.
- `03_ventas_mensuales_latin1.csv`: punto y coma, Latin-1 (tildes de Windows), ventas resumidas por mes (`2026-08`, `sep-2026`,
  `10/2026`) y miles con punto.
- `04_stock_bom_coma.csv`: UTF-8 con BOM, separado por coma, números `"1.234,5"` entre comillas y una columna desconocida
  («Unid. físicas en bodega») que la persona debe mapear.
- `05_productos_casi_duplicados.xlsx`: el mismo código escrito `AB-100`, `ab100`, ` AB100 ` y `00AB100`, y códigos que Excel
  guardó como número (se perdieron los ceros).
- `06_proveedores_utf8.csv`: UTF-8 sin BOM, punto y coma, encabezados con sufijos («Proveedor (cód.)», «Razón social proveedor»,
  «Lead time días»).

Uso: `python -m infra.local.planillas_dificiles` (reescribe la carpeta). Las fechas se fijan en noviembre de 2026 y antes, y los
meses en agosto a octubre de 2026: las pruebas las leen con `hoy` = 19-11-2026.
"""

import csv
import io
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook

from infra.rutas import RAIZ_REPO

CARPETA = RAIZ_REPO / "docs" / "datos_prueba" / "dificiles"


def _guardar(libro: Workbook, nombre: str) -> None:
    libro.properties.creator = "Abasto (datos sintéticos)"
    libro.properties.created = datetime(2026, 11, 19)
    libro.properties.modified = datetime(2026, 11, 19)
    libro.save(CARPETA / nombre)


def productos_titulo_y_totales() -> None:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.title = "Productos"
    hoja.append(["Ferretería Sintética Los Quillayes SpA"])
    hoja.append(["Reporte de productos al 19-11-2026"])
    hoja.append([])
    hoja.append(["Filtro: todas las familias", None, None, None])
    hoja.append(["Cód. Artículo", "Detalle", "Costo Neto $", "Unidad de venta"])
    hoja.append(["000123", "Tornillo zincado 6x1", "1.234,5", "caja"])
    hoja.append(["000124", "  Tarugo plástico 8 mm ", "$ 2.990", "bolsa"])
    hoja.append([])
    hoja.append(["CL-7", "Clavo corriente 2 pulgadas", 850, "kilo"])
    hoja.append(["LJ-80", "Lija al agua grano 80", "490", "unidad"])
    hoja.append([None, None, None, None])
    hoja.append(["TOTAL", None, "5.564,5", None])
    _guardar(libro, "01_productos_titulo_y_totales.xlsx")


def ventas_hojas_y_combinadas() -> None:
    libro = Workbook()
    resumen = libro.active
    assert resumen is not None
    resumen.title = "Resumen"
    resumen.append(["Ventas de noviembre", None])
    resumen.append(["Total unidades", 42])
    detalle = libro.create_sheet("Detalle")
    detalle.append(["Informe de ventas por local"])
    detalle.append([])
    detalle.append(["Local", "Fecha", "Código", "Glosa", "Unidades"])
    filas = [
        ("Casa Matriz", datetime(2026, 11, 3), "000123", "Tornillo", 3),
        ("Casa Matriz", "04/11/2026", "000124", "Tarugo", "2,5"),
        ("Casa Matriz", "2026-11-05", "CL-7", "Clavo", "1.000"),
        ("Casa Matriz", "6 nov 2026", "LJ-80", "Lija", 4),
        ("Casa Matriz", 46333, "000123", "Tornillo", -1),
    ]
    for fila in filas:
        detalle.append(list(fila))
    detalle.merge_cells("A4:A8")
    detalle.append([None, None, "Subtotal día", None, 1009.5])
    detalle.append([None, None, None, None, None])
    notas = libro.create_sheet("Notas")
    notas.append(["Exportado del sistema de caja"])
    _guardar(libro, "02_ventas_hojas_y_combinadas.xlsx")


def ventas_mensuales_latin1() -> None:
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=";", lineterminator="\r\n")
    escritor.writerow(["Mes", "Código", "Descripción", "Unidades vendidas"])
    escritor.writerow(["2026-08", "000123", "Tornillo zincado", "1.240"])
    escritor.writerow(["sep-2026", "000123", "Tornillo zincado", "1.302"])
    escritor.writerow(["10/2026", "000123", "Tornillo zincado", "1.178"])
    escritor.writerow(["2026-08", "CL-7", "Clavo corriente", "62"])
    escritor.writerow(["sep-2026", "CL-7", "Clavo corriente", "58,5"])
    escritor.writerow(["", "", "", ""])
    escritor.writerow(["Total general", "", "", "3.840,5"])
    (CARPETA / "03_ventas_mensuales_latin1.csv").write_bytes(salida.getvalue().encode("cp1252"))


def stock_bom_coma() -> None:
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=",", lineterminator="\n")
    escritor.writerow(["SKU", "Descripción", "Unid. físicas en bodega", "Fecha"])
    escritor.writerow(["000123", "Tornillo zincado", "1.234,5", "18-11-2026"])
    escritor.writerow(["000124", "Tarugo plástico", "35", "18-11-2026"])
    escritor.writerow(["CL-7", "Clavo", "0", "18-11-2026"])
    escritor.writerow(["LJ-80", "Lija", "-2", "18-11-2026"])
    (CARPETA / "04_stock_bom_coma.csv").write_bytes(b"\xef\xbb\xbf" + salida.getvalue().encode("utf-8"))


def productos_casi_duplicados() -> None:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.title = "Maestro"
    hoja.append(["Código producto", "Descripción", "Costo unitario"])
    hoja.append(["AB-100", "Brocha 2 pulgadas", 1990])
    hoja.append(["ab100", 'Brocha 2"', 1990])
    hoja.append([" AB100 ", "BROCHA 2 PULGADAS", 1990])
    hoja.append(["00AB100", "Brocha dos pulgadas", 2000])
    hoja.append(["CD-200", "Rodillo 9 pulgadas", 3490])
    hoja.append([4567, "Huincha 5 m (código numérico)", 2590])
    hoja.append(["004567", "Huincha 5 metros", 2590])
    _guardar(libro, "05_productos_casi_duplicados.xlsx")


def proveedores_utf8() -> None:
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=";", lineterminator="\n")
    escritor.writerow(["Proveedor (cód.)", "Razón social proveedor", "Lead time días", "Pedido mínimo"])
    escritor.writerow(["PV-01", "Distribuidora Ñandú Ltda.", "7", "1.000"])
    escritor.writerow(["PV-02", "Importadora Sintética Él y Ella", "15", "0"])
    (CARPETA / "06_proveedores_utf8.csv").write_bytes(salida.getvalue().encode("utf-8"))


def generar() -> Path:
    CARPETA.mkdir(parents=True, exist_ok=True)
    productos_titulo_y_totales()
    ventas_hojas_y_combinadas()
    ventas_mensuales_latin1()
    stock_bom_coma()
    productos_casi_duplicados()
    proveedores_utf8()
    return CARPETA


HOY_DE_LAS_PRUEBAS = date(2026, 11, 19)

if __name__ == "__main__":
    print(generar())
