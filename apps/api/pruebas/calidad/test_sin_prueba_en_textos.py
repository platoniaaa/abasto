"""Gratis para siempre (25-11-2026): ningún texto que se envía o se muestra habla de una prueba gratis con días.

Se revisan las plantillas de correo que se envían (no las tres retiradas de la prueba, que siguen registradas), `planes.py` y
`rutas/precios.py`. La web tiene su propia prueba (`apps/web/src/lib/sin_prueba.test.ts`). No se busca «30 días» a secas: hay
usos legítimos.
"""

import re

import pytest

from abasto_api.correo.plantillas import PLANTILLAS, PLANTILLAS_RETIRADAS
from infra.rutas import RAIZ_REPO

FRASES = re.compile(r"prueba gratis|días gratis|prueba de 30 días|días de prueba|tu prueba|la prueba vence", re.IGNORECASE)


@pytest.mark.parametrize("codigo", sorted(set(PLANTILLAS) - PLANTILLAS_RETIRADAS))
def test_las_plantillas_que_se_envian_no_hablan_de_prueba(codigo: str) -> None:
    plantilla = PLANTILLAS[codigo]
    for texto in (plantilla.asunto, plantilla.texto, plantilla.html):
        assert FRASES.search(texto) is None, f"{codigo}: {FRASES.search(texto)}"


def test_las_retiradas_siguen_registradas() -> None:
    assert PLANTILLAS_RETIRADAS <= set(PLANTILLAS)
    assert "bienvenida_gratis" in PLANTILLAS
    assert PLANTILLAS["bienvenida_gratis"].asunto == "Bienvenido a Abasto"


@pytest.mark.parametrize("ruta", ["apps/api/src/abasto_api/planes.py", "apps/api/src/abasto_api/rutas/precios.py"])
def test_planes_y_precios_no_hablan_de_prueba(ruta: str) -> None:
    texto = (RAIZ_REPO / ruta).read_text(encoding="utf-8")
    assert FRASES.search(texto) is None, FRASES.search(texto)
