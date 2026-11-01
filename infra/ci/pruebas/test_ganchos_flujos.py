"""Gancho previo al empuje, casos de borde: disparadores que exponen los secretos del repositorio (D5) y refs que revisa."""

import pytest

from infra.ci.ganchos import previo_al_empuje

CERO = "0" * 40
RUTA = ".github/workflows/x.yml"
LINEA = f"refs/heads/b0/t01 {'a' * 40} refs/heads/b0/t01 {'b' * 40}"
PUSH_FUERA_DE_MAIN = f"El flujo {RUTA} se dispara con push fuera de main"
PULL_REQUEST_TARGET = f"El flujo {RUTA} usa pull_request_target"


def empujar_con(texto: str) -> tuple[int, str]:
    return previo_al_empuje([LINEA], lambda base, cabeza: True, lambda base, cabeza: {RUTA: texto})


def no_consulta_ancestros(base: str, cabeza: str) -> bool:
    raise AssertionError("no se debía consultar git")


def no_consulta_flujos(base: str, cabeza: str) -> dict[str, str]:
    raise AssertionError("no se debía consultar git")


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "texto",
    [
        "on: push\n",
        "on: [push, pull_request]\n",
        "on:\n  push:\n",
        "on:\n  push:\n    branches: [main, 'release/**']\n",
        "on:\n  push:\n    branches-ignore: [wip]\n",
        "on:\n  push:\n    tags: ['v*']\n",
        "on:\n  push:\n    branches: [main]\n    tags: ['v*']\n",
        "on:\n  push:\n    paths: ['apps/**']\n",
    ],
)
def test_flujo_con_push_fuera_de_main_se_rechaza(texto: str) -> None:
    assert empujar_con(texto) == (1, PUSH_FUERA_DE_MAIN)


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "texto",
    [
        "on:\n  push:\n    branches: [main]\n",
        "on:\n  push:\n    branches: main\n",
        "on:\n  pull_request:\n    types: [opened, synchronize]\n  workflow_dispatch:\n",
        "on:\n  workflow_call:\n    inputs:\n      base:\n        type: string\n",
        "on: pull_request\n",
        "",
    ],
)
def test_flujo_sin_push_fuera_de_main_se_acepta(texto: str) -> None:
    assert empujar_con(texto) == (0, "")


@pytest.mark.criterio("RF-SEG-014.CA3")
@pytest.mark.parametrize(
    "texto",
    [
        "on: pull_request_target\n",
        "on: [pull_request, pull_request_target]\n",
        "on:\n  pull_request_target:\n    types: [opened]\n",
    ],
)
def test_flujo_con_pull_request_target_se_rechaza(texto: str) -> None:
    assert empujar_con(texto) == (1, PULL_REQUEST_TARGET)


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujo_con_los_dos_problemas_los_informa_ambos() -> None:
    assert empujar_con("on:\n  push:\n  pull_request_target:\n") == (1, f"{PUSH_FUERA_DE_MAIN}\n{PULL_REQUEST_TARGET}")


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_flujo_que_no_es_yaml_se_rechaza() -> None:
    assert empujar_con("on: [push\n") == (1, f"El flujo {RUTA} no es un YAML válido")


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_borrar_una_rama_no_revisa_ancestros_ni_flujos() -> None:
    linea = f"(delete) {CERO} refs/heads/b0/t01 {'b' * 40}"
    assert previo_al_empuje([linea], no_consulta_ancestros, no_consulta_flujos) == (0, "")


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_borrar_main_se_rechaza() -> None:
    linea = f"(delete) {CERO} refs/heads/main {'b' * 40}"
    assert previo_al_empuje([linea], no_consulta_ancestros, no_consulta_flujos) == (
        1,
        "No se empuja a main: abre un PR y únelo con infra/ci/unir.py",
    )


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_empuje_a_main_no_revisa_nada_mas() -> None:
    linea = f"refs/heads/b0/t01 {'a' * 40} refs/heads/main {'b' * 40}"
    assert previo_al_empuje([linea], no_consulta_ancestros, no_consulta_flujos)[0] == 1


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_varias_lineas_informan_cada_problema() -> None:
    forzado = f"refs/heads/b0/t02 {'a' * 40} refs/heads/b0/t02 {'c' * 40}"
    a_main = f"refs/heads/b0/t01 {'a' * 40} refs/heads/main {'b' * 40}"
    assert previo_al_empuje([a_main, forzado], lambda base, cabeza: False, lambda base, cabeza: {}) == (
        1,
        "No se empuja a main: abre un PR y únelo con infra/ci/unir.py\nNo se permiten empujes forzados",
    )


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_linea_de_empuje_mal_formada_se_rechaza() -> None:
    codigo, mensaje = previo_al_empuje(["refs/heads/x solo tres"], no_consulta_ancestros, no_consulta_flujos)
    assert codigo == 1 and mensaje.startswith("Línea de empuje no válida")


@pytest.mark.criterio("RF-PRU-006.CA3")
def test_lineas_vacias_se_ignoran() -> None:
    assert previo_al_empuje(["", "  "], no_consulta_ancestros, no_consulta_flujos) == (0, "")


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_rama_nueva_revisa_los_flujos_contra_el_sha_cero() -> None:
    llamadas: list[tuple[str, str]] = []

    def flujos_de(base: str, cabeza: str) -> dict[str, str]:
        llamadas.append((base, cabeza))
        return {}

    linea = f"refs/heads/b0/t01 {'a' * 40} refs/heads/b0/t01 {CERO}"
    assert previo_al_empuje([linea], no_consulta_ancestros, flujos_de) == (0, "")
    assert llamadas == [(CERO, "a" * 40)]
