"""El catálogo de avisos de 01 §7.2 (Tarea 7a de B1, bloque C)."""

import re

import pytest
from utiles_especificacion import tabla_markdown

from abasto_api.avisos.catalogo import CATALOGO, Destino, DestinoNoDisponible, ErrorEventoDesconocido, verificar_destinos
from infra.rutas import RUTA_00, RUTAS_CAPITULOS

EVENTO = re.compile(r"`([a-z0-9_]+\.[a-z0-9_]+)`")


@pytest.mark.criterio("RF-PLAT-111.CA1")
def test_catalogo_igual_a_01_7_2() -> None:
    esperado: dict[str, tuple[bool, bool]] = {}
    for f in tabla_markdown(RUTAS_CAPITULOS["01"], "7.2 Catálogo de avisos y entrega por defecto"):
        if f["Evento"].startswith("Apertura"):
            continue  # las alertas de plataforma no son un evento de aviso
        for evento in EVENTO.findall(f["Evento"]):
            esperado[evento] = (f["Correo por defecto"] == "Sí", f["Obligatorio"] == "Sí")
    assert {e: (d.correo_por_defecto, d.obligatorio) for e, d in CATALOGO.items()} == esperado
    eventos_00 = {e for f in tabla_markdown(RUTA_00, "10.3 Eventos de dominio y avisos") for e in EVENTO.findall(f["Evento"])}
    assert set(CATALOGO) == eventos_00 and len(CATALOGO) == 42


@pytest.mark.criterio("RF-PLAT-113.CA1")
def test_destinos_de_cuenta_llegan_en_b2_y_b10() -> None:
    for evento in (
        "usuario.2fa_restablecida",
        "usuario.cambio_correo_pedido",
        "usuario.correo_cambiado",
        "solicitud_plan.actualizada",
    ):
        with pytest.raises(DestinoNoDisponible, match=evento):
            verificar_destinos(evento)
    with pytest.raises(ErrorEventoDesconocido):
        verificar_destinos("oc.inventada")
    assert verificar_destinos("oc.por_aprobar").destinos == (Destino.ADMINISTRADORES,)
