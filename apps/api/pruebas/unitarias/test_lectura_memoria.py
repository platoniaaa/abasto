"""Un archivo chico no puede pedir gigas de memoria al leerse (revisión 12-12-2026 #4), sin base de datos."""

import io
import time

import pytest
from openpyxl import Workbook
from openpyxl.styles import Font

from abasto_api.compras import lector


def _xlsx(celdas: dict[str, object], con_formato: tuple[str, ...] = ()) -> bytes:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    for ref, valor in celdas.items():
        hoja[ref] = valor
    for ref in con_formato:
        hoja[ref].font = Font(bold=True)  # celda con formato, sin valor
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def test_un_xlsx_diminuto_con_una_celda_lejana_se_rechaza_sin_inflar_la_memoria() -> None:
    contenido = _xlsx({"A1": "Código", "IV1": "x", "A1048576": "y"})
    assert len(contenido) < 10_000
    inicio = time.monotonic()
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(contenido, "ventas.xlsx", tipo="ventas")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert time.monotonic() - inicio < 60


def test_las_filas_vacias_del_final_no_se_guardan() -> None:
    """Una fila con formato al final de la hoja (algo común en planillas reales) ya no estira la hoja hasta ella."""
    contenido = _xlsx({"A1": "Código", "B1": "Cantidad", "A2": "P-1", "B2": 3, "A4": "P-2", "B4": 5}, con_formato=("T50000",))
    (hoja,), _ = lector.abrir(contenido, "ventas.xlsx", tipo="ventas")
    assert hoja.filas == [("Código", "Cantidad"), ("P-1", 3), (None, None), ("P-2", 5)]


def test_un_csv_con_demasiadas_celdas_se_rechaza(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lector, "MAX_CELDAS_LIBRO", 100)
    contenido = ("codigo;cantidad\n" + "P-1;1\n" * 60).encode()
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(contenido, "ventas.csv", tipo="ventas")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert "Este archivo" in str(error.value)
    (hoja,), _ = lector.abrir(("codigo;cantidad\n" + "P-1;1\n" * 40).encode(), "ventas.csv", tipo="ventas")
    assert len(hoja.filas) == 41


def test_un_csv_de_mas_de_40_mb_se_rechaza_antes_de_leerlo() -> None:
    with pytest.raises(lector.ArchivoInvalido) as error:
        lector.abrir(b"a;b\n" * (lector.CSV_MAX_BYTES // 4 + 1), "ventas.csv", tipo="ventas")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"


def test_varias_hojas_suman_al_tope(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lector, "MAX_CELDAS_LIBRO", 25)  # 3 hojas de 5 × 2 = 30 celdas
    libro = Workbook()
    for n in range(3):
        hoja = libro.active if n == 0 else libro.create_sheet(f"H{n}")
        assert hoja is not None
        for fila in range(1, 6):
            hoja.append([f"a{fila}", fila])
    salida = io.BytesIO()
    libro.save(salida)
    with pytest.raises(lector.ArchivoInvalido):
        lector.abrir(salida.getvalue(), "libro.xlsx")
