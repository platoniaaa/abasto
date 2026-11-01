"""Bordes de los generadores sintéticos: determinismo, largo de los RUT y entradas fuera de rango (06 RF-PRU-010.CA1)."""

import random

import pytest

from infra.seeds.sinteticos import NOMBRES_GENERICOS, correo_sintetico, digito_verificador, generar_rut, nombre_producto


@pytest.mark.criterio("RF-PRU-010.CA1")
def test_rut_es_determinista_por_semilla_y_cambia_con_ella() -> None:
    assert generar_rut(random.Random(7)) == generar_rut(random.Random(7))
    assert len({generar_rut(random.Random(semilla)) for semilla in range(50)}) > 1


@pytest.mark.criterio("RF-PRU-010.CA1")
def test_los_rut_tienen_siete_u_ocho_digitos_y_salen_de_los_dos_largos() -> None:
    azar = random.Random(20261101)
    largos = {len(generar_rut(azar).split("-")[0]) for _ in range(500)}
    assert largos == {7, 8}


@pytest.mark.criterio("RF-PRU-010.CA1")
def test_el_digito_verificador_rechaza_un_numero_negativo() -> None:
    with pytest.raises(ValueError, match="negativo"):
        digito_verificador(-1)


@pytest.mark.criterio("RF-PRU-010.CA1", "RF-ARQ-011.CA2")
def test_correos_con_el_dominio_reservado_y_numeracion_de_cuatro_cifras() -> None:
    assert correo_sintetico(1234) == "usuario1234@abasto.test"
    assert correo_sintetico(12345) == "usuario12345@abasto.test"
    with pytest.raises(ValueError, match="negativo"):
        correo_sintetico(-1)


@pytest.mark.criterio("RF-PRU-010.CA1")
def test_nombres_de_producto_genericos_de_la_lista_fija() -> None:
    nombres = {nombre_producto(1, random.Random(semilla)).removeprefix("Producto 0001 · ") for semilla in range(200)}
    assert nombres <= set(NOMBRES_GENERICOS) and len(nombres) > 1
    assert len(NOMBRES_GENERICOS) == len(set(NOMBRES_GENERICOS))
    assert nombre_producto(12345, random.Random(0)).startswith("Producto 12345 · ")
    with pytest.raises(ValueError, match="negativo"):
        nombre_producto(-1, random.Random(0))
