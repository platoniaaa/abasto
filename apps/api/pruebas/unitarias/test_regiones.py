"""Las 16 regiones de Chile con su código ISO 3166-2:CL (01 RF-PLAT-020.CA2)."""

import re
from typing import get_args

import pytest

from abasto_api.esquemas.sucursales import CodigoRegion
from abasto_api.regiones import REGIONES_DE_CHILE


@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_son_las_16_regiones_con_su_codigo_iso() -> None:
    assert set(REGIONES_DE_CHILE) == {
        "CL-AP", "CL-TA", "CL-AN", "CL-AT", "CL-CO", "CL-VS", "CL-RM", "CL-LI",
        "CL-ML", "CL-NB", "CL-BI", "CL-AR", "CL-LR", "CL-LL", "CL-AI", "CL-MA",
    }  # fmt: skip
    assert len(set(REGIONES_DE_CHILE.values())) == 16 and all(REGIONES_DE_CHILE.values())
    assert all(re.fullmatch(r"CL-[A-Z]{2}", codigo) for codigo in REGIONES_DE_CHILE)  # cabe en el CHECK de 07: ^CL-[A-Z]{2,3}$


@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_el_tipo_de_la_entrada_acepta_exactamente_esas_regiones() -> None:
    assert set(get_args(CodigoRegion)) == set(REGIONES_DE_CHILE)
