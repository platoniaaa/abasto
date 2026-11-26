"""El motor lee las políticas asignadas, el comprometido, las equivalencias y la configuración versionada de la empresa."""

import json
from typing import Any

import pytest
from cuentas.caso_a1 import HISTORIA_CORTA_PERMITIDA
from cuentas.test_flujo_compra import _calcular, _empresa_con_datos


def _fila(cuentas: Any, cab: dict[str, str]) -> Any:
    return cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"][0]


@pytest.mark.bd
def test_politica_comprometido_y_version_de_configuracion(cuentas: Any) -> None:
    cab = _empresa_con_datos(cuentas, "Entradas", "entradas@abasto.test")
    empresa = cuentas.valor("SELECT id FROM abasto.empresa WHERE nombre_fantasia = 'Entradas'")
    producto = cuentas.valor("SELECT id FROM abasto.producto WHERE empresa_id = %(e)s AND codigo = 'A1'", e=empresa)
    sucursal = cuentas.valor("SELECT id FROM abasto.sucursal WHERE empresa_id = %(e)s LIMIT 1", e=empresa)
    cuentas.ejecutar(
        "INSERT INTO abasto.politica_asignada (empresa_id, alcance, producto_id, modo, minimo_fijo, motivo) "
        "VALUES (%(e)s, 'producto', %(p)s, 'minimo_fijo', 50, 'stock base pactado')",
        e=empresa,
        p=producto,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.configuracion_motor (empresa_id, version, parametros, motivo) "
        "VALUES (%(e)s, 3, %(j)s, 'cambio de prueba')",
        e=empresa,
        j=json.dumps({**HISTORIA_CORTA_PERMITIDA, "poisson_lambda_max": 10}),  # la 2 es la del caso A1
    )
    _calcular(cuentas, cab)
    con_politica = _fila(cuentas, cab)
    assert con_politica["modo"] == "minimo_fijo"
    assert con_politica["sugerido"] > 0
    assert (
        cuentas.valor(
            "SELECT configuracion_version FROM abasto.corrida_motor WHERE empresa_id = %(e)s ORDER BY creado_en DESC LIMIT 1",
            e=empresa,
        )
        == 3  # la versión 1 nace con la empresa (RF-MOT-140.CA1) y la 2 es la del caso A1
    )

    cuentas.ejecutar(
        "INSERT INTO abasto.comprometido (empresa_id, sucursal_id, producto_id, fecha_datos, cantidad) "
        "SELECT %(e)s, %(s)s, %(p)s, max(fecha_datos), 15 FROM abasto.foto_stock WHERE empresa_id = %(e)s",
        e=empresa,
        s=sucursal,
        p=producto,
    )
    _calcular(cuentas, cab)
    assert _fila(cuentas, cab)["sugerido"] > con_politica["sugerido"]  # 15 comprometidas bajan la posición
