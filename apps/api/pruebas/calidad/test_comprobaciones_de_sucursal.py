"""Los registros de datos que bloquean eliminar una sucursal crecen con su tabla (decisión T11-6; mismo patrón de D21 y D22)."""

import pytest

from abasto_api.sucursales import comprobaciones
from abasto_api.sucursales.comprobaciones import (
    COMPROBACIONES_DE_DATOS,
    TABLAS_CON_DATOS_DE_SUCURSAL,
    registrar_comprobacion_de_datos,
)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-022.CA7", "RF-PLAT-022.CA8")
def test_cada_tabla_con_datos_de_sucursal_tiene_comprobacion_cuando_existe(conexion_migrada) -> None:
    existentes = {
        tabla
        for tabla in TABLAS_CON_DATOS_DE_SUCURSAL
        if conexion_migrada.execute("SELECT to_regclass(%s)", (f"abasto.{tabla}",)).fetchone()[0] is not None
    }
    assert set(COMPROBACIONES_DE_DATOS) == existentes, (
        "Cada bloque registra su comprobación junto con su tabla: faltan "
        f"{sorted(existentes - set(COMPROBACIONES_DE_DATOS))} y sobran {sorted(set(COMPROBACIONES_DE_DATOS) - existentes)}."
    )


def test_registrar_comprobaciones(monkeypatch) -> None:
    monkeypatch.setattr(comprobaciones, "COMPROBACIONES_DE_DATOS", {})

    async def sin_datos(sesion, sucursal_id) -> bool:
        return False

    registrar_comprobacion_de_datos("venta", sin_datos)
    with pytest.raises(ValueError):
        registrar_comprobacion_de_datos("venta", sin_datos)
    registrar_comprobacion_de_datos("venta", sin_datos, reemplazar=True)
    with pytest.raises(ValueError):
        registrar_comprobacion_de_datos("tabla_inventada", sin_datos)
