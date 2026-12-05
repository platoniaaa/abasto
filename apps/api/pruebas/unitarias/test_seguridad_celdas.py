"""La regla común contra fórmulas en planillas (06 RF-SEG-016.CA1): la misma que la exportación completa aplica en SQL."""

import pytest

from abasto_api.seguridad_celdas import (
    empieza_como_formula,
    parece_formula,
    sin_caracteres_de_control,
    texto_seguro,
    texto_seguro_al_inicio,
    tiene_caracteres_de_control,
)


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("=1+1", "'=1+1"),
        ("+56912345678", "'+56912345678"),
        ("-0012", "'-0012"),
        ("@x", "'@x"),
        ('＝HYPERLINK("http://x")', '\'＝HYPERLINK("http://x")'),
        ("＋1", "'＋1"),
        ("－1", "'－1"),
        ("＠x", "'＠x"),
        ('  "=x', "'  \"=x"),
        ("\t=x", "'\t'=x"),
        ("\rabc", "'\rabc"),
        ("\nabc", "'\nabc"),
        ("a;=b", "a;'=b"),
        ("a, -b", "a, '-b"),
        ("a\n@b", "a\n'@b"),
    ],
)
def test_neutraliza_lo_que_una_planilla_leeria_como_formula(valor: str, esperado: str) -> None:
    assert parece_formula(valor)
    assert texto_seguro(valor) == esperado


@pytest.mark.parametrize("valor", ["abc", "12", "Tornillo 3/8", "A-12", "x=y", "1+1", "", "pedidos@proveedor.cl"])
def test_un_texto_normal_sale_igual(valor: str) -> None:
    assert not parece_formula(valor)
    assert texto_seguro(valor) == valor


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("=1+1", "'=1+1"),
        ("-0045", "'-0045"),
        ('  "@x', "'  \"@x"),
        ("Manguera 3/4, -10C a 60C", "Manguera 3/4, -10C a 60C"),
        ("Precio, +IVA", "Precio, +IVA"),
        ("a;=b", "a;=b"),
    ],
)
def test_al_inicio_solo_toca_el_comienzo_de_la_celda(valor: str, esperado: str) -> None:
    assert texto_seguro_al_inicio(valor) == esperado
    assert empieza_como_formula(valor) == (valor != esperado)


def test_quita_los_caracteres_de_control_que_rompen_un_excel() -> None:
    sucio = "a" + chr(0x0B) + "b" + chr(0x1F) + chr(0) + "c\td\re\nf"
    assert tiene_caracteres_de_control(sucio)
    assert sin_caracteres_de_control(sucio) == "abc\td\re\nf"
    assert not tiene_caracteres_de_control("Tornillo\t3/8\r\n")
