"""El último acceso de la persona según la resolución de 15 minutos (Tarea 8 de B1; 07 RF-API-002.CA8)."""

from datetime import timedelta

import pytest
from utiles_auth import ahora

from abasto_api.autenticacion.token import TOLERANCIA_RELOJ_SEGUNDOS


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA8")
@pytest.mark.parametrize(("hace_minutos", "se_actualiza"), [(16, True), (14, False), (None, True)])
def test_ultimo_acceso_segun_resolucion(mundo_auth, hace_minutos, se_actualiza) -> None:
    antes = mundo_auth.fijar_ultimo_acceso(mundo_auth.comprador, hace_minutos)
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa", mundo_auth.comprador).status_code == 200
    despues = mundo_auth.ultimo_acceso(mundo_auth.comprador)
    assert (despues != antes) is se_actualiza
    assert not se_actualiza or despues >= ahora() - timedelta(seconds=TOLERANCIA_RELOJ_SEGUNDOS)


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA8")
def test_ultimo_acceso_no_cambia_si_la_solicitud_falla(mundo_auth) -> None:
    antes = mundo_auth.fijar_ultimo_acceso(mundo_auth.encargado, 16)
    r = mundo_auth.post("/api/v1/pruebas_auth/empresa/editar", mundo_auth.encargado, json={"nombre": "Ferretería Prueba Uno SpA"})
    assert r.status_code == 403
    assert mundo_auth.ultimo_acceso(mundo_auth.encargado) == antes
