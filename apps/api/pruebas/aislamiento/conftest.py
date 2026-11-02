"""Las pruebas de esta carpeta no admiten saltos (06 RF-PRU-003.CA7; ID de B1, se cierra allá).

Una prueba que termina saltada, en `xfail` (marca o `pytest.xfail`) o en `cuarentena` falla. En concreto:
- `pytest.skip` o `pytest.xfail` dentro del cuerpo, y las marcas `xfail` y `cuarentena`: la prueba queda `failed`.
- Las marcas `skip` y `skipif` se resuelven al preparar la prueba: pytest la cuenta como `error` y la corrida termina en rojo.
- `pytest.skip(allow_module_level=True)` y `pytest.importorskip` a nivel de módulo se resuelven al recolectar: el módulo
  queda con un `error` de recolección y la corrida termina en rojo.
Este archivo no mira el nombre de la carpeta, así que funciona igual copiado por `pytester`.
"""

from typing import Any

import pytest


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]) -> Any:
    resultado = yield
    informe: pytest.TestReport = resultado.get_result()
    if informe.skipped:
        motivo = "saltada o en xfail"
    elif informe.when == "call" and informe.passed and (hasattr(informe, "wasxfail") or _tiene_marca_de_excepcion(item)):
        motivo = "marcada xfail o en cuarentena"
    else:
        return
    informe.outcome = "failed"
    informe.longrepr = f"{item.nodeid}: una prueba de aislamiento no puede quedar {motivo} (06 RF-PRU-003.CA7)."
    if hasattr(informe, "wasxfail"):
        del informe.wasxfail


@pytest.hookimpl(hookwrapper=True)
def pytest_collectreport(report: pytest.CollectReport) -> Any:
    """Un módulo que se salta al recolectar (skip o importorskip de módulo) cuenta como error de recolección."""
    if report.skipped:
        report.outcome = "failed"
        report.longrepr = f"{report.nodeid}: un módulo de aislamiento no puede saltarse (06 RF-PRU-003.CA7)."
    yield


def _tiene_marca_de_excepcion(item: pytest.Item) -> bool:
    return any(item.get_closest_marker(nombre) is not None for nombre in ("xfail", "cuarentena"))
