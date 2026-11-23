"""Token de la web, sesión viva y empresa del token (Tarea 8 de B1; 06 RF-ARQ-005, 07 RF-API-002.CA1)."""

import pytest
from utiles_auth import bearer, rutas_de

from abasto_api.autenticacion.contexto import RUTAS_PUBLICAS, rutas_publicas_con_token


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA1", "RF-ARQ-005.CA4")
def test_sin_token_no_toca_la_base(mundo_auth, transacciones) -> None:
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa")
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (401, "NO_AUTENTICADO", {})
    assert transacciones == []


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA1", "RF-ARQ-005.CA4")
def test_token_invalido_no_toca_la_base(mundo_auth, transacciones) -> None:
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=mundo_auth.token(mundo_auth.administrador, aud="otra-api"))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        401,
        "SESION_INVALIDA",
        "Tu sesión terminó. Vuelve a entrar.",
    )
    assert transacciones == []


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-005.CA5", "RF-ARQ-005.CA3", "RF-API-002.CA1")
def test_token_vigente_de_sesion_cerrada(mundo_auth, transacciones) -> None:
    token = mundo_auth.token(mundo_auth.administrador)
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token).status_code == 200
    mundo_auth.cerrar_sesion(mundo_auth.administrador)
    transacciones.clear()
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (401, "SESION_INVALIDA", {})
    assert transacciones == [("usuario", None)]  # solo la consulta de la sesión: ninguna transacción de negocio


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-005.CA3", "RF-API-002.CA1")
@pytest.mark.parametrize("caso", ["vencida", "otra_empresa", "otro_sub"])
def test_sesion_que_no_corresponde_al_token(mundo_auth, caso) -> None:
    actor = mundo_auth.administrador
    if caso == "vencida":
        mundo_auth.vencer_sesion(actor)
        token = mundo_auth.token(actor)
    elif caso == "otra_empresa":
        token = mundo_auth.token(actor, emp=mundo_auth.empresa_suspendida)  # la sesión tiene activa la empresa A
    else:
        token = mundo_auth.token(actor, sub=mundo_auth.comprador.usuario.auth_user_id)
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token)
    assert (r.status_code, r.json()["error"]["codigo"]) == (401, "SESION_INVALIDA")


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-005.CA5")
def test_sesiones_revocadas_por_el_super_admin(mundo_auth) -> None:
    token = mundo_auth.token(mundo_auth.comprador)
    mundo_auth.revocar_sesiones(mundo_auth.comprador)
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token).json()["error"]["codigo"] == "SESION_INVALIDA"


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-005.CA5", "RF-API-002.CA2", "RF-SEG-003.CA3")
def test_membresia_desactivada_con_token_vivo(mundo_auth, transacciones) -> None:
    token = mundo_auth.token(mundo_auth.comprador)
    mundo_auth.desactivar(mundo_auth.comprador)
    transacciones.clear()
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "MEMBRESIA_DESACTIVADA")
    assert transacciones == [("usuario", None), ("encargado_sucursal", mundo_auth.empresa_a)]  # sesión y membresía, nada más


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA1")
def test_toda_ruta_exige_token_salvo_las_publicas(mundo_auth) -> None:
    for metodo, ruta in rutas_de(mundo_auth.app):  # ayudante: (método, plantilla) de cada APIRoute
        if (metodo, ruta) in RUTAS_PUBLICAS | rutas_publicas_con_token():  # las "Público (token)" se controlan por su token
            continue
        r = mundo_auth.cliente.request(metodo, ruta.replace("{", "").replace("}", ""), json={})
        assert (r.status_code, r.json()["error"]["codigo"]) == (401, "NO_AUTENTICADO"), (metodo, ruta)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-012.CA4", "RF-SEG-003.CA2", "RF-API-002.CA1")
def test_la_empresa_sale_solo_del_token(mundo_auth) -> None:
    cabeceras = {**bearer(mundo_auth.token(mundo_auth.administrador)), "X-Abasto-Empresa": str(mundo_auth.empresa_suspendida)}
    r = mundo_auth.cliente.get("/api/v1/pruebas_auth/empresa", headers={**cabeceras, "Cookie": "better-auth.session_token=x"})
    assert r.json()["empresa_id"] == r.json()["empresa_en_bd"] == str(mundo_auth.empresa_a)
    r = mundo_auth.cliente.get(f"/api/v1/pruebas_auth/empresa?empresa_id={mundo_auth.empresa_suspendida}", headers=cabeceras)
    assert (r.status_code, r.json()["error"]["campos"][0]["codigo"]) == (422, "CAMPO_NO_PERMITIDO")
    r = mundo_auth.cliente.get("/api/v1/pruebas_auth/empresa", headers={"Cookie": "better-auth.session_token=x"})
    assert r.json()["error"]["codigo"] == "NO_AUTENTICADO"  # la API nunca lee la cookie de Better Auth
