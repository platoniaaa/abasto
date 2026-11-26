"""Lo guardado suma exactamente lo informado por mes y subir productos no borra la unidad (especificación del 26-11-2026,
secciones 7.2 y 7.4, tarea T2). Datos sintéticos.
"""

from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from cuentas.test_carga_robusta import _paso, _subir
from cuentas.test_reemplazo_de_ventas import _directo, _empresa, _ok, _xlsx

CON_UNIDAD = ["SKU", "Glosa", "Costo", "Unidad"]


def _cargar(cuentas: Any, cab: dict[str, str], tipo: str, contenido: bytes, dos_pasos: bool) -> None:
    """Por la vista previa de Datos (`dos_pasos`) o por el POST directo."""
    if dos_pasos:
        carga = _subir(cuentas, cab, tipo, f"{tipo}.xlsx", contenido)
        _paso(cuentas, cab, carga, "analizar")
        resultado = _paso(cuentas, cab, carga, "confirmar")["resultado"]
    else:
        resultado = _ok(_directo(cuentas, cab, contenido, tipo=tipo))
    assert resultado["aceptada"], resultado


@pytest.mark.bd
@pytest.mark.parametrize("dos_pasos", [False, True])
def test_tras_guardar_en_la_base_la_suma_del_mes_es_exacta(cuentas: Any, dos_pasos: bool) -> None:
    cab, empresa = _empresa(cuentas, "mensual@abasto.test", "Mensual", ("A", "B", "C", "D"))
    totales = {"A": "100", "B": "12.341", "C": "0.0016", "D": "-0.0016"}
    dias = {"2026-02": 28, "2026-08": 31, "2026-09": 30}
    contenido = _xlsx(["Mes", "Producto", "Unidades"], [[m, c, float(t)] for m in dias for c, t in totales.items()])
    _cargar(cuentas, cab, "ventas", contenido, dos_pasos)
    guardado = cuentas.filas(
        "SELECT p.codigo, to_char(v.fecha, 'YYYY-MM'), sum(v.cantidad), count(*), bool_and(v.granularidad = 'mes'), "
        "min(v.cantidad), max(v.cantidad) FROM abasto.venta v JOIN abasto.producto p ON p.id = v.producto_id "
        "WHERE v.empresa_id = %(e)s GROUP BY 1, 2 ORDER BY 1, 2",
        e=empresa,
    )
    assert [f[:5] for f in guardado] == [(c, m, Decimal(t), dias[m], True) for c, t in totales.items() for m in dias]
    for codigo, *_, minimo, maximo in guardado:
        assert minimo >= 0 if Decimal(totales[codigo]) > 0 else maximo <= 0


def _sin_productos(cuentas: Any, nombre: str) -> tuple[dict[str, str], UUID]:
    persona = cuentas.persona(f"{nombre}@abasto.test")
    empresa = cuentas.empresa(persona, nombre, plan="pago")
    return cuentas.cabeceras(persona, empresa), empresa


def _unidades(cuentas: Any, empresa: UUID) -> dict[str, str]:
    return dict(cuentas.filas("SELECT codigo, unidad_base FROM abasto.producto WHERE empresa_id = %(e)s", e=empresa))


@pytest.mark.bd
@pytest.mark.parametrize("dos_pasos", [False, True])
def test_subir_productos_sin_unidad_conserva_la_que_tenia(cuentas: Any, dos_pasos: bool) -> None:
    cab, empresa = _sin_productos(cuentas, "unidad")
    cab_b, empresa_b = _sin_productos(cuentas, "otraunidad")

    def productos(cabeceras: dict[str, str], encabezados: list[str], filas: list[list[Any]]) -> None:
        # Cada carga lleva su clave de idempotencia nueva.
        _cargar(cuentas, cabeceras, "productos", _xlsx(encabezados, filas), dos_pasos)

    productos(cab, CON_UNIDAD, [["CABLE", "Cable", 100, "metro"], ["CLAVO", "Clavo", 100, "kilo"]])
    productos(cab_b, CON_UNIDAD, [["CABLE", "Cable", 100, "rollo"]])

    # Sin la columna: lo que ya estaba conserva su unidad (aunque el código venga en minúsculas) y lo nuevo queda en `unidad`.
    sin_columna = [["cable", "Cable nuevo", 120], ["CLAVO", "Clavo", 130], ["LLAVE", "Llave", 90]]
    productos(cab, ["SKU", "Glosa", "Costo"], sin_columna)
    assert _unidades(cuentas, empresa) == {"CABLE": "metro", "CLAVO": "kilo", "LLAVE": "unidad"}
    descripcion = "SELECT descripcion FROM abasto.producto WHERE empresa_id = %(e)s AND codigo = 'CABLE'"
    assert cuentas.valor(descripcion, e=empresa) == "Cable nuevo"

    # Celda vacía: igual. Con dato: se cambia a propósito.
    filas = [["CABLE", "Cable", 100, ""], ["CLAVO", "Clavo", 100, "caja"], ["TUBO", "Tubo", 100, ""], ["SACO", "Saco", 1, "saco"]]
    productos(cab, CON_UNIDAD, filas)
    esperadas = {"CABLE": "metro", "CLAVO": "caja", "LLAVE": "unidad", "TUBO": "unidad", "SACO": "saco"}
    assert _unidades(cuentas, empresa) == esperadas
    assert _unidades(cuentas, empresa_b) == {"CABLE": "rollo"}  # la otra empresa, con el mismo código, no se toca
