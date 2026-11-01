"""Generadores de datos sintéticos y cargador de conjuntos (06 RF-PRU-010.CA1, RF-ARQ-011.CA2 y CA3)."""

import random
import re

import pytest
from hypothesis import given
from hypothesis import strategies as st

from infra.seeds.cargar import CONJUNTOS, cargar
from infra.seeds.sinteticos import correo_sintetico, digito_verificador, generar_rut, nombre_producto


@pytest.mark.criterio("RF-PRU-010.CA1")
@pytest.mark.parametrize(("numero", "dv"), [(12345678, "5"), (11111111, "1"), (23, "K"), (14, "0")])
def test_digito_verificador(numero: int, dv: str) -> None:
    assert digito_verificador(numero) == dv


@pytest.mark.criterio("RF-PRU-010.CA1")
@given(st.integers(min_value=0, max_value=2**32))
def test_rut_generado_valido(semilla: int) -> None:
    rut = generar_rut(random.Random(semilla))
    assert re.fullmatch(r"[0-9]{7,8}-[0-9K]", rut) and digito_verificador(int(rut[:-2])) == rut[-1]


@pytest.mark.criterio("RF-PRU-010.CA1", "RF-ARQ-011.CA2")
def test_correos_y_productos() -> None:
    assert correo_sintetico(1) == "usuario0001@abasto.test"
    assert nombre_producto(1, random.Random(0)).startswith("Producto 0001 · ")
    assert nombre_producto(7, random.Random(3)) == nombre_producto(7, random.Random(3))


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_cargar_sin_conjuntos_devuelve_0() -> None:
    assert CONJUNTOS == {} and cargar("postgresql://x@127.0.0.1:1/x", "local", 20261101) == 0
