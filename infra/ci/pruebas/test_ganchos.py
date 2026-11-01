"""Gancho previo al empuje (06 RF-PRU-006.CA3, RF-SEG-014.CA3; D4 y D5): sin empujes a main, sin empujes forzados y sin flujos que
reciban los secretos del repositorio desde otra rama."""

import pytest

from infra.ci.ganchos import previo_al_empuje

CERO = "0" * 40


@pytest.mark.criterio("RF-PRU-006.CA3")
@pytest.mark.parametrize(
    ("linea", "ancestro", "esperado"),
    [
        (
            f"refs/heads/b0/t01 {'a' * 40} refs/heads/main {'b' * 40}",
            True,
            (1, "No se empuja a main: abre un PR y únelo con infra/ci/unir.py"),
        ),
        (f"refs/heads/main {'a' * 40} refs/heads/main {CERO}", True, (0, "")),  # primer empuje: main aún no existe en GitHub
        (f"refs/heads/b0/t01 {'a' * 40} refs/heads/b0/t01 {'b' * 40}", False, (1, "No se permiten empujes forzados")),
        (f"refs/heads/b0/t01 {'a' * 40} refs/heads/b0/t01 {'b' * 40}", True, (0, "")),
    ],
)
def test_previo_al_empuje(linea: str, ancestro: bool, esperado: tuple[int, str]) -> None:
    assert previo_al_empuje([linea], lambda base, cabeza: ancestro, lambda base, cabeza: {}) == esperado


@pytest.mark.criterio("RF-SEG-014.CA3")
def test_previo_al_empuje_rechaza_flujo_con_push_fuera_de_main() -> None:
    flujos = {".github/workflows/x.yml": "on:\n  push:\n    branches: [b0/t01]\n"}
    linea = f"refs/heads/b0/t01 {'a' * 40} refs/heads/b0/t01 {'b' * 40}"
    assert previo_al_empuje([linea], lambda base, cabeza: True, lambda base, cabeza: flujos) == (
        1,
        "El flujo .github/workflows/x.yml se dispara con push fuera de main",
    )
