"""El piloto se dice igual en los correos y en la web."""

import re

from abasto_api.correo.plantillas import PLANTILLAS, renderizar
from abasto_api.piloto import AVISO_SIN_COBRO, EN_PILOTO, detalle_de_solicitud, titulo_de_solicitud
from abasto_api.ubicaciones import RAIZ_REPO


def test_el_piloto_es_el_mismo_de_la_web() -> None:
    web = (RAIZ_REPO / "apps/web/src/lib/piloto.ts").read_text(encoding="utf-8")
    encontrado = re.search(r"EN_PILOTO: boolean = (true|false);", web)
    assert encontrado is not None and (encontrado.group(1) == "true") is EN_PILOTO


def test_el_correo_de_una_solicitud_no_dice_que_se_contrato_ni_pide_pagar() -> None:
    datos = {"titulo": titulo_de_solicitud("Premium"), "empresa": "Empresa Prueba", "detalle": detalle_de_solicitud("Mensual.")}
    asunto, texto, _html = renderizar("contratacion", datos)
    assert asunto == "[Abasto] Registramos tu solicitud del plan Premium: Empresa Prueba"
    assert AVISO_SIN_COBRO in texto and "transfer" not in texto.lower() and "contrataste" not in texto.lower()


def test_ningun_correo_dice_cumplir_una_ley_sin_revision() -> None:
    for plantilla in PLANTILLAS.values():
        assert "21.719" not in plantilla.texto + plantilla.html, plantilla.codigo
