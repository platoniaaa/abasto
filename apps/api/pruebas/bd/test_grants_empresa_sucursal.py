"""`abasto_api` puede hacer lo que escriben las rutas de empresa y sucursales, y nada más sobre `sucursal` (decisión T11-11)."""

import pytest

COLUMNAS_DE_EMPRESA = ("razon_social", "nombre_fantasia", "rut", "rubro", "sistema_ventas", "sistema_ventas_detalle")
COLUMNAS_DE_SUCURSAL = ("codigo", "nombre", "region_codigo", "vende_al_publico", "activa", "eliminado_en")


@pytest.mark.bd
def test_abasto_api_tiene_lo_que_escriben_las_rutas_de_empresa_y_sucursales(conexion_migrada) -> None:
    def puede(consulta: str, *args: str) -> bool:
        return bool(conexion_migrada.execute(consulta, args).fetchone()[0])

    for columna in COLUMNAS_DE_EMPRESA:
        assert puede("SELECT has_column_privilege('abasto_api', 'abasto.empresa', %s, 'UPDATE')", columna), columna
    for columna in COLUMNAS_DE_SUCURSAL:
        assert puede("SELECT has_column_privilege('abasto_api', 'abasto.sucursal', %s, 'UPDATE')", columna), columna
    assert puede("SELECT has_table_privilege('abasto_api', 'abasto.sucursal', 'SELECT')")
    assert puede("SELECT has_table_privilege('abasto_api', 'abasto.sucursal', 'INSERT')")
    assert not puede("SELECT has_table_privilege('abasto_api', 'abasto.sucursal', 'DELETE')")
