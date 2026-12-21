"""El reparto de una venta mensual suma exactamente el total (especificación del 26-11-2026, 7.2). Datos sintéticos."""

import calendar
import math
import tracemalloc
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from abasto_api.compras import lector
from abasto_motor.calendario import Calendario
from abasto_motor.demanda import HistoriaDia
from abasto_motor.motor import Entrada, Item, Proveedor, calcular

HOY = date(2026, 11, 4)
DIEZMILESIMA = Decimal("0.0001")


def _repartir(cantidad: str, mes: str) -> list[Decimal]:
    contenido = f"Mes;Código;Cantidad\n{mes};A1;{cantidad}\n".encode()
    analisis = lector.analizar("ventas", contenido, "v.csv", hoy=HOY)
    assert analisis.lectura.errores == []
    (fila,) = [f for _, f in analisis.lectura.filas]  # una fila por mes: los días se arman al guardar (cuarta vuelta)
    return [cantidad for _, cantidad in lector.dias_de_venta(fila)]


@pytest.mark.parametrize(("mes", "dias"), [("2026-02", 28), ("2026-09", 30), ("2026-08", 31)])
@pytest.mark.parametrize("total", ["100", "-100", "12,341", "1000000", "0,0016", "-0,0016", "0,0001", "0"])
def test_las_partes_tienen_4_decimales_y_suman_el_total(total: str, mes: str, dias: int) -> None:
    partes = _repartir(total, mes)
    esperado = Decimal(total.replace(",", "."))
    assert len(partes) == dias
    assert sum(partes) == esperado
    assert all(p == p.quantize(DIEZMILESIMA) for p in partes)  # la columna guarda 4: la base no vuelve a redondear
    assert len(set(partes[:-1])) == 1
    # Redondeo hacia cero: ni una parte ni el resto del último día cambian de signo (no se inventa una devolución).
    assert all(p * esperado >= 0 for p in partes)
    assert abs(partes[0]) <= abs(partes[-1])
    assert not any(p.is_zero() and p.is_signed() for p in partes)  # sin «-0» en la vista previa


@pytest.mark.parametrize(("total", "guardado"), [("1,00005", "1.0001"), ("-1,00005", "-1.0001"), ("2,00004", "2.0000")])
def test_un_total_con_mas_de_4_decimales_queda_como_lo_guardaria_la_base(total: str, guardado: str) -> None:
    assert sum(_repartir(total, "2026-09")) == Decimal(guardado)


def _fila_del_motor(ventas: dict[date, float]) -> dict[str, Any]:
    historia = HistoriaDia(ventas_base=ventas, meses_resumidos=frozenset((d.year, d.month) for d in ventas))
    item = Item("A1", "s", "A1", historia, 20.0, proveedor_id="v", multiplo=1, moq=1, costo=1000.0)
    proveedor = Proveedor("v", "Proveedor Uno", plazo_declarado_dias_corridos=7)
    (fila,) = calcular(Entrada(date(2026, 10, 31), [item], {"v": proveedor}, {"s": Calendario()}, min(ventas)))
    return fila


def _iguales(a: Any, b: Any, ruta: str = "fila") -> None:
    if isinstance(a, dict):
        assert a.keys() == b.keys(), ruta
        for clave in a:
            _iguales(a[clave], b[clave], f"{ruta}.{clave}")
    elif isinstance(a, list | tuple):
        assert len(a) == len(b), ruta
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            _iguales(x, y, f"{ruta}[{i}]")
    elif isinstance(a, float):
        assert math.isclose(a, b, rel_tol=0, abs_tol=0.001), (ruta, a, b)
    else:
        assert a == b, ruta


def test_el_motor_da_igual_que_con_partes_iguales_exactas() -> None:
    """Cargar el resto en el último día no mueve ningún número del motor en más de 0,001."""
    nuevo: dict[date, float] = {}
    exacto: dict[date, float] = {}
    for mes in range(1, 11):
        total = 100 + mes
        dias = calendar.monthrange(2026, mes)[1]
        for dia, parte in enumerate(_repartir(str(total), f"2026-{mes:02d}"), start=1):
            nuevo[date(2026, mes, dia)] = float(parte)
            exacto[date(2026, mes, dia)] = total / dias
    assert nuevo != exacto
    fila = _fila_del_motor(nuevo)
    assert fila["dd"] > 0 and fila["sugerido"] > 0
    _iguales(fila, _fila_del_motor(exacto))


@pytest.mark.parametrize(
    "cantidad", ["1e30", "-1e30", "10000000000", "-10000000000", "9999999999.99995", "1e1000000", "-1e999999999"]
)
def test_una_cantidad_que_no_cabe_en_la_base_es_un_error_de_su_fila(cantidad: str) -> None:
    contenido = f"Mes;Código;Cantidad\n2026-09;A1;{cantidad}\n2026-09;B2;30\n".encode()
    analisis = lector.analizar("ventas", contenido, "v.csv", hoy=HOY)
    (error,) = analisis.lectura.errores
    assert (error.fila, error.columna, error.mensaje) == (2, "Cantidad", "Cantidad: es un número demasiado grande.")
    # La fila mala no se reparte (sin fecha no se guarda) y la otra se lee igual.
    assert [f.get("fecha") for n, f in analisis.lectura.filas if n == 2] == [None]
    assert sum(f["cantidad"] for n, f in analisis.lectura.filas if n == 3) == Decimal(30)


def test_la_mayor_cantidad_que_cabe_se_reparte_exacta() -> None:
    assert sum(_repartir("9999999999.9999", "2026-09")) == Decimal("9999999999.9999")


def test_las_ventas_mensuales_no_multiplican_las_filas_en_memoria() -> None:
    """Cuarta vuelta (12-12-2026): un CSV legítimo de 1 MB (2.500 productos × 12 meses) eran 912.500 filas repartidas y
    +360 MB al leerlo. Ahora queda una fila por mes y los días se arman al guardar, de a un lote."""
    lineas = ["Codigo;Descripcion;Mes;Cantidad"]
    lineas += [f"P{p:05d};Producto {p};2025-{m:02d};{(p * m) % 500 + 1}" for p in range(2_500) for m in range(1, 13)]
    contenido = ("\n".join(lineas) + "\n").encode()
    assert len(contenido) > 900_000
    tracemalloc.start()
    try:
        analisis = lector.analizar("ventas", contenido, "v.csv", hoy=HOY)
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert analisis.lectura.errores == []
    assert len(analisis.lectura.filas) == 30_000
    assert analisis.limpieza.meses_repartidos == 30_000
    assert pico < 100 * 1024 * 1024, f"{pico / 1024 / 1024:.0f} MB"
    dias = sum(1 for _, f in analisis.lectura.filas for _ in lector.dias_de_venta(f))
    assert dias == 2_500 * 365
