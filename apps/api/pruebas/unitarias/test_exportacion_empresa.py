"""Las celdas, las columnas y la cobertura de la exportación completa (06 RF-SEG-016.CA1 y RF-SEG-032.CA4)."""

import io
import zipfile
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from abasto_api.empresas.exportacion import (
    TABLAS_EXPORTADAS,
    TABLAS_FUERA,
    TablaExportada,
    _EscritorCsv,
    celda,
    columnas_que_salen,
)


@pytest.mark.criterio("RF-SEG-016.CA1", "RF-SEG-016.CA6")
@pytest.mark.parametrize(
    "texto",
    ['=HYPERLINK("http://x","y")', "+1", "-1+2", "@SUM(A1)", "\t=1", "\r=1", "\n=1", "  =1+1", "＝1", "＋1", "－1", "＠x"],
)
def test_un_texto_con_forma_de_formula_lleva_apostrofo(texto: str) -> None:
    assert celda(texto) == f"'{texto}"


@pytest.mark.criterio("RF-SEG-016.CA1")
def test_los_demas_valores_no_cambian() -> None:
    assert [celda(v) for v in (None, "", "Clavo 2-1", "http://x", True, False)] == ["", "", "Clavo 2-1", "http://x", "sí", "no"]
    assert (celda(Decimal("-5.50")), celda(-3), celda(1.5)) == ("-5,50", "-3", "1,5")
    assert celda(date(2026, 11, 24)) == "2026-11-24"
    assert celda(datetime(2026, 11, 24, 15, 0, tzinfo=UTC)) == "2026-11-24 12:00:00-03:00"
    assert celda({"a": "ñ"}) == '{"a": "ñ"}' and celda(["=1", None]) == "'=1, "
    assert celda("a\x00b") == "ab"


@pytest.mark.criterio("RF-SEG-032.CA4")
def test_las_columnas_reservadas_no_salen_aunque_nadie_las_nombre() -> None:
    columnas = [
        (n, "text")
        for n in (
            "id token_hash aprobacion_token_hash proveedor_enlace_hash credenciales_pista clave_idempotencia clave_auth "
            "clave_p256dh endpoint codigo_hash contrasena secreto_cliente huella nombre"
        ).split()
    ] + [("contenido", "bytea"), ("credenciales_cifradas", "bytea"), ("notas", "text")]  # fmt: skip
    assert columnas_que_salen(columnas, TablaExportada("x", frozenset({"notas"}))) == ["id", "nombre"]


def test_el_csv_lleva_bom_y_escapa_los_separadores() -> None:
    bruto = io.BytesIO()
    with zipfile.ZipFile(bruto, "w") as z:
        escritor = _EscritorCsv(z, "a.csv")
        escritor.filas([["a", "b"], ['di "hola"; x', "línea\nnueva"]])
        escritor.cerrar()
    with zipfile.ZipFile(bruto) as z:
        assert z.read("a.csv").decode("utf-8") == '﻿a;b\r\n"di ""hola""; x";"línea\nnueva"\r\n'


def test_ninguna_tabla_esta_en_las_dos_listas() -> None:
    nombres = [t.tabla for t in TABLAS_EXPORTADAS]
    assert len(nombres) == len(set(nombres)) and set(nombres).isdisjoint(TABLAS_FUERA)
    assert len({t.nombre for t in TABLAS_EXPORTADAS}) == len(nombres)
    assert all(m.strip() for m in TABLAS_FUERA.values())
