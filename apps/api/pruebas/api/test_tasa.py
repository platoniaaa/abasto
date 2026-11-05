"""Los límites de tasa en la API con base real (Tarea 8 de B1; 06 RF-SEG-017.CA3 y CA4)."""

import pytest


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-017.CA3", "RF-SEG-017.CA4")
def test_tasa_de_escritura_y_lectura_por_usuario(mundo_auth) -> None:
    mundo_auth.fijar_configuracion("tasa_api_escritura_por_minuto", 2)
    for _ in range(2):
        assert mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.comprador).status_code == 200
    r = mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.comprador)
    assert (r.status_code, r.headers["Retry-After"], r.json()["error"]["codigo"]) == (429, "60", "DEMASIADAS_SOLICITUDES")
    assert r.json()["error"]["mensaje"] == "Hiciste muchas solicitudes seguidas. Espera 60 segundos y vuelve a intentar."
    assert mundo_auth.get("/api/v1/pruebas_auth/usuario", mundo_auth.comprador).status_code == 200  # lecturas: su propio contador
    assert mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.administrador).status_code == 200  # otro usuario


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-017.CA4")
def test_cambio_de_tasa_rige_en_5_minutos(mundo_auth) -> None:
    assert mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.comprador).status_code == 200  # carga 60
    mundo_auth.fijar_configuracion("tasa_api_escritura_por_minuto", 1)
    mundo_auth.reloj.avanzar(299)
    assert mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.comprador).status_code == 200  # aún rige 60
    mundo_auth.reloj.avanzar(1)
    r = mundo_auth.post("/api/v1/pruebas_auth/usuario", mundo_auth.comprador)
    assert (r.status_code, r.headers["Retry-After"]) == (429, "59")


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-017.CA3")
def test_tasa_por_empresa_la_comparten_sus_usuarios(mundo_auth) -> None:
    mundo_auth.fijar_configuracion("tasa_invitaciones_por_dia", 1)
    otro_admin = mundo_auth.crear_actor(terminos="al_dia", empresa="activa", rol="administrador")
    assert mundo_auth.post("/api/v1/pruebas_auth/invitar", mundo_auth.administrador).status_code == 200
    r = mundo_auth.post("/api/v1/pruebas_auth/invitar", otro_admin)
    assert (r.status_code, r.headers["Retry-After"]) == (429, "86400")
