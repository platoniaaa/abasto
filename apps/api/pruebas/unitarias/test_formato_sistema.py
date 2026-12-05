"""Las OC «en formato para tu sistema» sin base de datos: configuración, CSV, Excel, JSON y avisos (bloque 5)."""

import io
import json
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest
from openpyxl import load_workbook
from pydantic import ValidationError

from abasto_api.compras.formato_sistema import (
    AVISO_FORMULA,
    AVISO_SIN_CODIGO_PROVEEDOR,
    AVISO_SIN_RUT,
    CLAVES,
    PLANTILLA_CHILE,
    PLANTILLA_GENERICA,
    TEXTO_COMA_Y_COMA,
    ColumnaFormatoOC,
    FilaSistema,
    FormatoOC,
    a_csv,
    a_json,
    a_xlsx,
    avisos_de_datos,
    problema_del_formato,
    rango_santiago,
    validar_rango,
)
from abasto_api.errores import ErrorAbasto
from abasto_api.esquemas.tipos import ZONA_SANTIAGO


def _fila(**cambios: object) -> FilaSistema:
    base = FilaSistema(
        numero_oc=101,
        fecha_oc=date(2026, 12, 3),
        sucursal_codigo="S01",
        sucursal_nombre="Casa matriz",
        proveedor_rut="76123451-K",
        proveedor_codigo="PRV-1",
        proveedor_nombre="Ferretera Demo SpA",
        producto_codigo="000123",
        codigo_proveedor="FD-9",
        descripcion="Tornillo 3/8",
        unidad="unidad",
        cantidad=Decimal("12.500"),
        precio_unitario_neto=Decimal("1500.00"),
        total_neto=Decimal("18750.00"),
        fecha_esperada=date(2026, 12, 10),
        observacion=None,
    )
    fila = replace(base, **cambios)  # type: ignore[arg-type]
    return replace(fila, avisos=avisos_de_datos(fila.proveedor_rut, fila.codigo_proveedor))


def _formato(**cambios: object) -> FormatoOC:
    return PLANTILLA_CHILE.model_copy(update=cambios)


def _lineas(contenido: bytes) -> list[str]:
    texto = contenido.decode("utf-8")
    assert texto.startswith("\ufeff")
    assert texto.endswith("\r\n")
    return texto[1:].split("\r\n")[:-1]


# --- Configuración ---------------------------------------------------------------------------------------------------------


def test_las_plantillas_traen_las_17_columnas_y_no_nombran_sistemas() -> None:
    assert [c.clave for c in PLANTILLA_CHILE.columnas] == list(CLAVES)
    assert len(CLAVES) == 17
    assert PLANTILLA_CHILE.columnas[0].nombre == "N° OC"
    assert (PLANTILLA_CHILE.separador, PLANTILLA_CHILE.formato_fecha, PLANTILLA_CHILE.separador_decimal) == (
        ";",
        "dd-mm-aaaa",
        ",",
    )
    assert [c.nombre for c in PLANTILLA_GENERICA.columnas] == list(CLAVES)
    assert (PLANTILLA_GENERICA.separador, PLANTILLA_GENERICA.formato_fecha, PLANTILLA_GENERICA.separador_decimal) == (
        ",",
        "aaaa-mm-dd",
        ".",
    )
    assert problema_del_formato(PLANTILLA_CHILE) is None
    assert problema_del_formato(PLANTILLA_GENERICA) is None


def test_coma_con_coma_se_rechaza() -> None:
    assert problema_del_formato(_formato(separador=",", separador_decimal=",")) == TEXTO_COMA_Y_COMA


def test_columnas_obligatorias_y_repetidas() -> None:
    sin_cantidad = [c for c in PLANTILLA_CHILE.columnas if c.clave != "cantidad"]
    assert "siempre van" in (problema_del_formato(_formato(columnas=sin_cantidad)) or "")
    repetida = [*PLANTILLA_CHILE.columnas, ColumnaFormatoOC(clave="cantidad", nombre="Otra cantidad")]
    assert "repetida" in (problema_del_formato(_formato(columnas=repetida)) or "")


@pytest.mark.parametrize("nombre", ["x" * 41, "", "   ", "con\nsalto"])
def test_nombre_de_columna_invalido(nombre: str) -> None:
    with pytest.raises(ValidationError):
        ColumnaFormatoOC(clave="cantidad", nombre=nombre)


def test_la_configuracion_rechaza_claves_y_valores_desconocidos() -> None:
    datos = PLANTILLA_CHILE.model_dump(mode="json")
    with pytest.raises(ValidationError):
        FormatoOC.model_validate(datos | {"separador": "|"})
    with pytest.raises(ValidationError):
        FormatoOC.model_validate(datos | {"otra": 1})
    with pytest.raises(ValidationError):
        FormatoOC.model_validate(datos | {"columnas": [{"clave": "precio_venta", "nombre": "x"}] * 3})


def test_rango_de_fechas() -> None:
    validar_rango(date(2026, 1, 1), date(2026, 4, 2))  # 92 días
    with pytest.raises(ErrorAbasto) as error:
        validar_rango(date(2026, 1, 1), date(2026, 4, 3))
    assert error.value.mensaje == "El rango máximo es de 3 meses."
    with pytest.raises(ErrorAbasto) as error:
        validar_rango(date(2026, 2, 1), date(2026, 1, 31))
    assert error.value.mensaje == "La fecha de inicio debe ser anterior a la de término."
    inicio, fin = rango_santiago(date(2026, 12, 1), date(2026, 12, 31))
    assert inicio == datetime(2026, 12, 1, tzinfo=ZONA_SANTIAGO)
    assert fin == datetime(2027, 1, 1, tzinfo=ZONA_SANTIAGO)


# --- CSV -------------------------------------------------------------------------------------------------------------------


def test_csv_chile_por_defecto() -> None:
    lineas = _lineas(a_csv([_fila()], PLANTILLA_CHILE))
    assert lineas[0].split(";")[:3] == ["N° OC", "Fecha OC", "Código sucursal"]
    assert lineas[1] == (
        "101;03-12-2026;S01;Casa matriz;76123451-K;PRV-1;Ferretera Demo SpA;000123;FD-9;Tornillo 3/8;unidad;12,5;1500;18750;"
        "10-12-2026;;"
    )


def test_csv_generico_con_coma_punto_y_fechas_iso() -> None:
    lineas = _lineas(a_csv([_fila()], PLANTILLA_GENERICA))
    assert lineas[0].startswith("numero_oc,fecha_oc,")
    assert lineas[1].startswith("101,2026-12-03,S01,")
    assert ",12.5,1500,18750,2026-12-10,," in lineas[1]


def test_csv_punto_y_coma_con_punto_decimal_y_sin_encabezado() -> None:
    formato = _formato(separador_decimal=".", formato_fecha="aaaa-mm-dd", encabezado=False)
    lineas = _lineas(a_csv([_fila()], formato))
    assert len(lineas) == 1
    assert lineas[0].startswith("101;2026-12-03;")
    assert ";12.5;1500;18750;" in lineas[0]


def test_csv_con_columnas_renombradas_y_reordenadas() -> None:
    columnas = [
        ColumnaFormatoOC(clave="cantidad", nombre="Cant"),
        ColumnaFormatoOC(clave="producto_codigo", nombre="SKU"),
        ColumnaFormatoOC(clave="numero_oc", nombre="OC"),
    ]
    lineas = _lineas(a_csv([_fila()], _formato(columnas=columnas)))
    assert lineas == ["Cant;SKU;OC", "12,5;000123;101"]


def test_csv_pone_comillas_cuando_el_texto_trae_el_separador_o_comillas() -> None:
    fila = _fila(descripcion='Caja; 10 "grandes"', observacion="línea 1\nlínea 2")
    texto = a_csv([fila], _formato(encabezado=False)).decode("utf-8")
    assert '"Caja; 10 ""grandes"""' in texto
    assert '"línea 1\nlínea 2"' in texto


def test_csv_neutraliza_textos_y_nombres_pero_no_numeros_negativos() -> None:
    fila = _fila(producto_codigo="=1+1", descripcion="@SUMA", cantidad=Decimal("-5"), total_neto=Decimal("-7500"))
    columnas = [
        ColumnaFormatoOC(clave="numero_oc", nombre="=x"),
        ColumnaFormatoOC(clave="producto_codigo", nombre="Código"),
        ColumnaFormatoOC(clave="descripcion", nombre="Descripción"),
        ColumnaFormatoOC(clave="cantidad", nombre="Cantidad"),
        ColumnaFormatoOC(clave="total_neto", nombre="Total"),
        ColumnaFormatoOC(clave="aviso", nombre="Aviso"),
    ]
    lineas = _lineas(a_csv([fila], _formato(columnas=columnas)))
    assert lineas[0] == "'=x;Código;Descripción;Cantidad;Total;Aviso"
    assert lineas[1] == f"101;'=1+1;'@SUMA;-5;-7500;{AVISO_FORMULA}"


def test_montos_salen_tal_cual_aunque_no_cuadren() -> None:
    fila = _fila(cantidad=Decimal("3"), precio_unitario_neto=Decimal("10"), total_neto=Decimal("1234.5678"))
    texto = a_csv([fila], _formato(encabezado=False)).decode("utf-8")
    assert ";3;10;1234,5678;" in texto


def test_sin_rut_ni_codigo_del_proveedor_la_fila_sale_igual_con_aviso() -> None:
    filas = [_fila(), _fila(proveedor_rut=None, producto_codigo="B"), _fila(codigo_proveedor=None, producto_codigo="C")]
    lineas = _lineas(a_csv(filas, _formato(encabezado=False)))
    assert len(lineas) == len(filas)
    assert lineas[0].endswith(";")
    assert lineas[1].endswith(f";{AVISO_SIN_RUT}")
    assert lineas[2].endswith(f";{AVISO_SIN_CODIGO_PROVEEDOR}")
    ambos = _lineas(a_csv([_fila(proveedor_rut=None, codigo_proveedor=None)], _formato(encabezado=False)))
    assert ambos[0].endswith(f";{AVISO_SIN_RUT} · {AVISO_SIN_CODIGO_PROVEEDOR}")


# --- Excel -----------------------------------------------------------------------------------------------------------------


def test_xlsx_numeros_fechas_codigos_y_avisos() -> None:
    filas = [_fila(), _fila(producto_codigo='=HYPERLINK("http://x")', proveedor_rut=None, total_neto=Decimal("1234.5678"))]
    libro = load_workbook(io.BytesIO(a_xlsx(filas, PLANTILLA_CHILE)))
    hoja = libro["Órdenes"]
    encabezado = [c.value for c in hoja[1]]
    assert encabezado[0] == "N° OC"
    col = {nombre: i for i, nombre in enumerate(encabezado)}
    primera, segunda = list(hoja.iter_rows(min_row=2))
    assert primera[col["N° OC"]].value == 101
    assert primera[col["Cantidad"]].data_type == "n"
    assert primera[col["Cantidad"]].value == 12.5
    assert segunda[col["Total neto"]].value == pytest.approx(1234.5678)
    assert primera[col["Código producto"]].value == "000123"
    assert primera[col["Código producto"]].data_type == "s"
    assert primera[col["Fecha OC"]].is_date
    assert primera[col["Fecha OC"]].number_format == "DD-MM-YYYY"
    formula = segunda[col["Código producto"]]
    assert formula.data_type == "s"
    assert formula.value == '\'=HYPERLINK("http://x")'
    assert AVISO_SIN_RUT in segunda[col["Aviso"]].value
    avisos = [[c.value for c in f] for f in libro["Avisos"].iter_rows()]
    assert avisos[0] == ["N° OC", "Código producto", "Aviso"]
    assert [101, '\'=HYPERLINK("http://x")', AVISO_SIN_RUT] in avisos
    assert [101, '\'=HYPERLINK("http://x")', AVISO_FORMULA] in avisos


def test_xlsx_sin_avisos_lo_dice() -> None:
    libro = load_workbook(io.BytesIO(a_xlsx([_fila()], _formato(formato_fecha="aaaa-mm-dd", encabezado=False))))
    hoja = libro["Órdenes"]
    assert hoja.max_row == 1
    assert hoja["B1"].number_format == "YYYY-MM-DD"
    assert libro["Avisos"]["A1"].value == "Todas las líneas salieron completas."


# --- JSON ------------------------------------------------------------------------------------------------------------------


def test_json_agrupa_por_orden_con_numeros_como_texto_y_fechas_iso() -> None:
    filas = [_fila(), _fila(producto_codigo="000124", proveedor_rut=None), _fila(numero_oc=102, fecha_esperada=None)]
    documento = json.loads(a_json(filas, datetime(2026, 12, 5, 9, 0, tzinfo=ZONA_SANTIAGO)))
    assert documento["generado_en"].startswith("2026-12-05T09:00:00")
    assert [o["numero_oc"] for o in documento["ordenes"]] == [101, 102]
    primera = documento["ordenes"][0]
    assert primera["fecha_oc"] == "2026-12-03"
    assert primera["sucursal"] == {"codigo": "S01", "nombre": "Casa matriz"}
    assert primera["proveedor"] == {"rut": "76123451-K", "codigo": "PRV-1", "nombre": "Ferretera Demo SpA"}
    linea = primera["lineas"][0]
    assert linea["cantidad"] == "12.5"
    assert linea["precio_unitario_neto"] == "1500"
    assert linea["total_neto"] == "18750"
    assert linea["fecha_esperada"] == "2026-12-10"
    assert linea["avisos"] == []
    assert primera["lineas"][1]["avisos"] == [AVISO_SIN_RUT]
    assert documento["ordenes"][1]["lineas"][0]["fecha_esperada"] is None
    assert documento["avisos"] == 1
    assert sum(len(o["lineas"]) for o in documento["ordenes"]) == len(filas)
