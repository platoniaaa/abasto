"""`ClavesPlataforma.con_valores`: sobreescribe las propias, ignora las ajenas y rechaza tipos erróneos (Tarea 9)."""

import pytest
from pydantic import ValidationError

from abasto_api.claves import ClavesPlataforma


def test_con_valores_aplica_encima_y_deja_el_resto() -> None:
    base = ClavesPlataforma.por_defecto()
    nuevas = base.con_valores({"api_pagina_max": base.api_pagina_max + 1})
    assert nuevas.api_pagina_max == base.api_pagina_max + 1
    assert nuevas.model_copy(update={"api_pagina_max": base.api_pagina_max}) == base  # lo demás no cambia
    assert base.api_pagina_max == nuevas.api_pagina_max - 1  # el original es inmutable


def test_con_valores_ignora_claves_ajenas() -> None:
    base = ClavesPlataforma.por_defecto()
    assert base.con_valores({"tasa_iva": 19, "otra_cosa": "x"}) == base


@pytest.mark.parametrize("valor", ["quinientos", 1.5, None, True])
def test_con_valores_rechaza_tipo_erroneo(valor: object) -> None:
    with pytest.raises(ValidationError):
        ClavesPlataforma.por_defecto().con_valores({"api_pagina_max": valor})


@pytest.mark.criterio("RF-ARQ-010.CA4")
def test_las_claves_traen_el_maximo_de_reintentos_del_correo() -> None:
    assert ClavesPlataforma.por_defecto().correo_reintentos_max == 5
