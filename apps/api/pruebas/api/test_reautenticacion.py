"""Reautenticación de las acciones sensibles (Tarea 8 de B1; 06 RF-SEG-012.CA2 y CA3, D15)."""

from datetime import timedelta

import pytest
from utiles_auth import ahora

from abasto_api.esquemas.tipos import ZONA_SANTIAGO


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-012.CA2")
@pytest.mark.parametrize("hace", [None, timedelta(minutes=10, seconds=1), timedelta(hours=2)])
def test_reautenticacion_vencida(mundo_auth, hace) -> None:
    token = mundo_auth.token(mundo_auth.administrador, reauth_en=None if hace is None else ahora() - hace)
    r = mundo_auth.post("/api/v1/pruebas_auth/accion_sensible", token=token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        403,
        "REAUTENTICACION_REQUERIDA",
        "Vuelve a escribir tu contraseña para confirmar esta acción.",
    )
    assert mundo_auth.auditoria("membresia.rol_cambiado") == []


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-012.CA3")
def test_reautenticacion_reciente_queda_en_la_auditoria(mundo_auth) -> None:
    instante = ahora() - timedelta(minutes=9)
    token = mundo_auth.token(mundo_auth.administrador, reauth_en=instante)
    assert mundo_auth.post("/api/v1/pruebas_auth/accion_sensible", token=token).status_code == 200
    [fila] = mundo_auth.auditoria("membresia.rol_cambiado")
    assert fila.detalle["reautenticado_en"] == instante.astimezone(ZONA_SANTIAGO).isoformat(timespec="seconds")
