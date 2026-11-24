"""Reglas de importación de la API (06 RF-ARQ-011.CA4, D9: nada llama a Claude fuera de su adaptador)."""

import pytest

from infra.ci.importaciones import importaciones_prohibidas
from infra.rutas import RAIZ_REPO


@pytest.mark.criterio("RF-ARQ-011.CA4")
def test_anthropic_solo_en_el_adaptador_de_claude() -> None:
    assert importaciones_prohibidas(RAIZ_REPO / "apps/api/src/abasto_api", ("anthropic",), excluir=("adaptadores/claude",)) == []


def test_gemini_solo_se_llama_desde_su_adaptador() -> None:
    raiz = RAIZ_REPO / "apps/api/src/abasto_api"
    usan = {p.relative_to(raiz).as_posix() for p in raiz.rglob("*.py") if "generativelanguage" in p.read_text(encoding="utf-8")}
    assert usan == {"adaptadores/gemini/conversacion.py"}
