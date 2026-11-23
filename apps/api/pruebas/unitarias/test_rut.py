"""RUT chileno: módulo 11 y forma normalizada (01 RF-PLAT-011.CA2 y CA3)."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from abasto_api.rut import RutInvalido, digito_verificador, normalizar_rut, rut_valido


@pytest.mark.criterio("RF-PLAT-011.CA2")
@pytest.mark.parametrize(
    ("cuerpo", "esperado"),
    [
        ("76123456", "0"),
        ("76123451", "K"),
        ("12345678", "5"),
        ("12345670", "K"),
        ("1000000", "9"),
        ("11111111", "1"),
        ("99999999", "9"),
        ("77654321", "7"),
    ],
)
def test_digito_verificador_por_modulo_11(cuerpo: str, esperado: str) -> None:
    assert digito_verificador(cuerpo) == esperado


@pytest.mark.criterio("RF-PLAT-011.CA2")
@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("76.123.451-k", "76123451-K"),
        ("76123451K", "76123451-K"),
        ("76123451-K", "76123451-K"),
        (" 12.345.678-5 ", "12345678-5"),
        ("1.000.000-9", "1000000-9"),
        ("12345670-k", "12345670-K"),
        ("76.123.456-0", "76123456-0"),
    ],
)
def test_normaliza_con_o_sin_puntos_y_guion(texto: str, esperado: str) -> None:
    assert normalizar_rut(texto) == esperado
    assert rut_valido(texto) is True


@pytest.mark.criterio("RF-PLAT-011.CA3")
@pytest.mark.parametrize(
    "texto",
    ["76123456-K", "76.123.456-1", "12345678-9", "", "abc", "123456-5", "123456789-0", "76-123-451-K", "76123451--K"],
)
def test_rechaza_digito_incorrecto_y_formas_raras(texto: str) -> None:
    assert rut_valido(texto) is False
    with pytest.raises(RutInvalido):
        normalizar_rut(texto)


@pytest.mark.criterio("RF-PLAT-011.CA2", "RF-PLAT-011.CA3")
@given(cuerpo=st.integers(min_value=1_000_000, max_value=99_999_999))
def test_el_digito_calculado_siempre_valida_y_cualquier_otro_no(cuerpo: int) -> None:
    dv = digito_verificador(str(cuerpo))
    con_puntos = f"{cuerpo:,}".replace(",", ".")
    assert normalizar_rut(f"{con_puntos}-{dv.lower()}") == f"{cuerpo}-{dv}"
    otro = next(d for d in "0123456789K" if d != dv)
    assert rut_valido(f"{cuerpo}-{otro}") is False
