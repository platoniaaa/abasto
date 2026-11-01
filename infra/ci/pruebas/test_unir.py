"""Único camino de unión (06 RF-PRU-006.CA2, 08 RF-MET-005; D4): `unir.py` exige lo que GitHub Free no impone."""

from dataclasses import replace
from typing import Any

import pytest

from infra.ci.pruebas.gh_falso import GhFalso, revision_de
from infra.ci.unir import EstadoPr, leer_estado_pr, motivos_para_no_unir
from infra.ci.verificaciones import VERIFICACIONES

VERDE = EstadoPr(
    7, "a" * 40, False, dict.fromkeys(VERIFICACIONES, "SUCCESS"), True, frozenset({"revision-aprobada"}), True, False
)


@pytest.mark.criterio("RF-PRU-006.CA1", "RF-PRU-006.CA2", "RF-MET-005.CA1", "RF-MET-005.CA2", "RF-MET-005.CA3")
@pytest.mark.parametrize(
    ("cambio", "motivo"),
    [
        ({}, None),
        (
            {"verificaciones": dict.fromkeys(VERIFICACIONES, "SUCCESS") | {"aislamiento": "FAILURE"}},
            "La verificación aislamiento no está en verde (FAILURE)",
        ),
        ({"verificaciones": {k: "SUCCESS" for k in VERIFICACIONES if k != "web"}}, "Falta la verificación web"),
        ({"al_dia": False}, "La rama no está al día con main"),
        ({"etiquetas": frozenset()}, "Falta la revisión aprobada (etiqueta revision-aprobada)"),
        (
            {"revision_posterior": False},
            "Falta el comentario de revisión independiente de la cabeza actual (línea Cabeza: <sha>)",
        ),
        (
            {"revision_posterior": False, "cabeza_revisada": "b" * 40},
            f"La revisión es de otra cabeza: {'b' * 40} y el PR está en {'a' * 40}",
        ),
        ({"principal_en_rojo": True}, "main está en rojo: primero se corrige o se revierte"),
        ({"es_borrador": True}, "El PR es un borrador"),
    ],
)
def test_motivos_para_no_unir(cambio: dict[str, Any], motivo: str | None) -> None:
    assert motivos_para_no_unir(replace(VERDE, **cambio)) == ([] if motivo is None else [motivo])


@pytest.mark.criterio("RF-PRU-006.CA2", "RF-MET-005.CA3", "RF-MET-004.CA1")
def test_leer_estado_pr_con_rama_atrasada_y_clean() -> None:
    gh = GhFalso(
        merge_state="CLEAN",
        behind_by=2,
        ultimo_commit_en="2026-11-02T09:00:00Z",
        comentarios=[revision_de("a" * 40)],
    )
    estado = leer_estado_pr(7, gh)
    assert (estado.al_dia, estado.revision_posterior) == (False, True)
    assert motivos_para_no_unir(estado) == ["La rama no está al día con main"]
