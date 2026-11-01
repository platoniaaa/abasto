"""Una prueba en `cuarentena` vigente corre como `xfail(strict=False)` (06 RF-PRU-006.CA5); vencida, falla de verdad."""

import importlib.util
from datetime import date, timedelta
from types import ModuleType

import pytest

from infra.ci.cuarentena import marcar_cuarentenas_vigentes
from infra.rutas import RAIZ_REPO

MARCADOR = "markers =\n    cuarentena(aviso, desde, vence): prueba en cuarentena\n"


def fuente(hoy: date) -> str:
    def dia(dias: int) -> str:
        return (hoy + timedelta(days=dias)).isoformat()

    return (
        "import pytest\n"
        f'@pytest.mark.cuarentena(aviso=1, desde="{dia(-1)}", vence="{dia(1)}")\ndef test_vigente():\n    assert False\n'
        f'@pytest.mark.cuarentena(aviso=2, desde="{dia(0)}", vence="{dia(0)}")\ndef test_vigente_solo_hoy():\n    assert False\n'
        f'@pytest.mark.cuarentena(aviso=3, desde="{dia(-8)}", vence="{dia(-1)}")\ndef test_vencida():\n    assert False\n'
        f'@pytest.mark.cuarentena(aviso=4, desde="{dia(1)}", vence="{dia(3)}")\ndef test_aun_no_empieza():\n    assert False\n'
        '@pytest.mark.cuarentena(aviso="x")\ndef test_mal_escrita():\n    assert False\n'
        "def test_sin_cuarentena():\n    assert False\n"
    )


def con_xfail(items: list[pytest.Item]) -> dict[str, bool]:
    return {item.name: item.get_closest_marker("xfail") is not None for item in items}


ESPERADO = {
    "test_vigente": True,
    "test_vigente_solo_hoy": True,
    "test_vencida": False,
    "test_aun_no_empieza": False,
    "test_mal_escrita": False,
    "test_sin_cuarentena": False,
}


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_marcar_cuarentenas_vigentes(pytester: pytest.Pytester) -> None:
    pytester.makeini(f"[pytest]\n{MARCADOR}")
    hoy = date(2026, 11, 2)
    items = pytester.getitems(fuente(hoy))
    marcar_cuarentenas_vigentes(items, hoy)
    assert con_xfail(items) == ESPERADO
    xfail = items[0].get_closest_marker("xfail")
    assert xfail is not None and xfail.kwargs["strict"] is False and "aviso #1" in xfail.kwargs["reason"]


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_la_prueba_en_cuarentena_vigente_no_rompe_la_corrida(pytester: pytest.Pytester) -> None:
    pytester.makeini(f"[pytest]\n{MARCADOR}")
    hoy = date(2026, 11, 2)
    pytester.makeconftest(
        "from datetime import date\n"
        "from infra.ci.cuarentena import marcar_cuarentenas_vigentes\n"
        "def pytest_collection_modifyitems(items):\n"
        "    marcar_cuarentenas_vigentes(items, date(2026, 11, 2))\n"
    )
    pytester.makepyfile(fuente(hoy))
    resultado = pytester.runpytest_inprocess("-p", "no:cacheprovider")
    resultado.assert_outcomes(xfailed=2, failed=4)


def cargar_conftest_de_la_api() -> ModuleType:
    ruta = RAIZ_REPO / "apps" / "api" / "pruebas" / "conftest.py"
    especificacion = importlib.util.spec_from_file_location("conftest_de_la_api", ruta)
    assert especificacion is not None and especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


@pytest.mark.criterio("RF-PRU-006.CA5")
def test_el_conftest_de_la_api_marca_las_cuarentenas_vigentes(pytester: pytest.Pytester) -> None:
    pytester.makeini(f"[pytest]\n{MARCADOR}")
    items = pytester.getitems(fuente(date.today()))
    cargar_conftest_de_la_api().pytest_collection_modifyitems(items)
    assert con_xfail(items) == ESPERADO
