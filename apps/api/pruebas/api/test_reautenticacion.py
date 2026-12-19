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


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-012.CA2")
def test_con_segunda_clave_activa_la_accion_sensible_pide_el_codigo(mundo_auth) -> None:
    """B10: las rutas con `reautenticar=True` (controles.py) usan la reautenticación con código, no la contraseña."""
    actor = mundo_auth.administrador
    mundo_auth._auth.execute(
        'UPDATE better_auth."user" SET "twoFactorEnabled" = true WHERE id = %s', (actor.usuario.auth_user_id,)
    )
    try:
        sin_codigo = mundo_auth.token(actor, reauth_en=ahora() - timedelta(minutes=1))
        r = mundo_auth.post("/api/v1/pruebas_auth/accion_sensible", token=sin_codigo)
        # Revisión 12-12-2026 #12: con la segunda clave activa, una sesión sin el código no entra (ingreso con Google).
        assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SEGUNDO_FACTOR_REQUERIDO")
        viejo = (ahora() - timedelta(minutes=30)).replace(microsecond=0)
        mundo_auth._auth.execute(
            "UPDATE better_auth.session SET segundo_factor_verificado_en = %s WHERE id = %s", (viejo, actor.sesion.sid)
        )
        con_contrasena = mundo_auth.token(actor, reauth_en=ahora() - timedelta(minutes=1), mfa=True, mfa_en=viejo)
        r = mundo_auth.post("/api/v1/pruebas_auth/accion_sensible", token=con_contrasena)
        assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
            403,
            "REAUTENTICACION_REQUERIDA",
            {"metodo": "codigo"},
        )
        assert mundo_auth.auditoria("membresia.rol_cambiado") == []
        instante = (ahora() - timedelta(minutes=2)).replace(microsecond=0)
        mundo_auth._auth.execute(
            "UPDATE better_auth.session SET segundo_factor_verificado_en = %s WHERE id = %s", (instante, actor.sesion.sid)
        )
        con_codigo = mundo_auth.token(actor, reauth_en=None, mfa=True, mfa_en=instante)
        assert mundo_auth.post("/api/v1/pruebas_auth/accion_sensible", token=con_codigo).status_code == 200
        [fila] = mundo_auth.auditoria("membresia.rol_cambiado")
        assert fila.detalle["reautenticado_en"] == instante.astimezone(ZONA_SANTIAGO).isoformat(timespec="seconds")
    finally:
        mundo_auth._auth.execute(
            'UPDATE better_auth."user" SET "twoFactorEnabled" = false WHERE id = %s', (actor.usuario.auth_user_id,)
        )
        mundo_auth._auth.execute(
            "UPDATE better_auth.session SET segundo_factor_verificado_en = NULL WHERE id = %s", (actor.sesion.sid,)
        )
