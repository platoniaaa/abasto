"""La regla común contra fórmulas en planillas (06 RF-SEG-016.CA1): la misma que la exportación completa aplica en SQL."""

import pytest

from abasto_api.seguridad_celdas import parece_formula, texto_seguro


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
