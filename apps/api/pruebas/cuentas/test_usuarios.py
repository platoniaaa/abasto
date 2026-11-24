"""Términos y nombre de la cuenta propia (Tarea 10 de B1; 01 RF-PLAT-006.CA2, RF-PLAT-007)."""

import pytest


@pytest.mark.criterio("RF-PLAT-007.CA2")
@pytest.mark.bd
def test_aceptar_terminos(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba", terminos_version="0")
    assert cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(ana)).json()["terminos_pendientes"] is True
    r = cuentas.cliente.post(
        "/api/v1/usuarios/yo/aceptar_terminos", json={"terminos_version": "2"}, headers=cuentas.cabeceras(ana)
    )
    assert (r.status_code, r.json()["id"]) == (200, str(ana.usuario_id))
    version, aceptados_en = cuentas.fila(
        "SELECT terminos_version, terminos_aceptados_en FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id
    )
    assert version == "1" and aceptados_en is not None
    assert cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(ana)).json()["terminos_pendientes"] is False


@pytest.mark.criterio("RF-PLAT-007.CA2")
@pytest.mark.bd
def test_aceptar_otra_version_de_los_terminos(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba", terminos_version="0")
    r = cuentas.cliente.post(
        "/api/v1/usuarios/yo/aceptar_terminos", json={"terminos_version": "0"}, headers=cuentas.cabeceras(ana)
    )
    assert (r.status_code, r.json()["error"]["codigo"]) == (422, "VALIDACION")
    assert {k: r.json()["error"]["campos"][0][k] for k in ("campo", "codigo")} == {
        "campo": "terminos_version",
        "codigo": "VALOR_NO_PERMITIDO",
    }


@pytest.mark.criterio("RF-PLAT-013.CA1")
@pytest.mark.bd
def test_aceptar_terminos_audita_en_cada_empresa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    cuentas.ejecutar("UPDATE abasto.usuario SET terminos_version = '0' WHERE id = %(u)s", u=ana.usuario_id)
    cuentas.cliente.post(
        "/api/v1/usuarios/yo/aceptar_terminos", json={"terminos_version": "2"}, headers=cuentas.cabeceras(ana, a)
    )
    assert [(f.accion, f.actor_tipo, f.entidad_id) for f in cuentas.auditoria(a) if f.accion == "usuario.terminos_aceptados"] == [
        ("usuario.terminos_aceptados", "usuario", ana.usuario_id)
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-006.CA2")
def test_cambiar_nombre_se_ve_en_todas_las_empresas(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    c = cuentas.empresa(carla, "Comercial Prueba SpA")
    cuentas.miembro(c, ana, "comprador")
    r = cuentas.cliente.patch(
        "/api/v1/usuarios/yo", json={"nombre": "  Ana María Prueba "}, headers={**cuentas.cabeceras(ana, a), "If-Match": '"1"'}
    )
    assert (r.status_code, r.json()["nombre"], r.json()["revision"], r.headers["ETag"]) == (200, "Ana María Prueba", 2, '"2"')
    assert cuentas.valor('SELECT name FROM better_auth."user" WHERE id = %(a)s', a=ana.auth_user_id) == "Ana María Prueba"
    assert (
        cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(ana, c)).json()["usuario"]["nombre"] == "Ana María Prueba"
    )
    for empresa_id in (a, c):
        assert ("usuario.nombre_cambiado", ana.usuario_id) in [(f.accion, f.entidad_id) for f in cuentas.auditoria(empresa_id)]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-006.CA2")
def test_cambiar_nombre_sin_if_match_o_con_revision_vieja(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = cuentas.cliente.patch("/api/v1/usuarios/yo", json={"nombre": "Ana María"}, headers=cuentas.cabeceras(ana))
    assert (r.status_code, r.json()["error"]["codigo"]) == (428, "REVISION_REQUERIDA")
    r = cuentas.cliente.patch(
        "/api/v1/usuarios/yo", json={"nombre": "Ana María"}, headers={**cuentas.cabeceras(ana), "If-Match": '"7"'}
    )
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        412,
        "REVISION_DESACTUALIZADA",
        {"revision_actual": 1},
    )
    assert cuentas.valor("SELECT nombre FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) == "Ana Prueba"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-006.CA2")
@pytest.mark.parametrize("nombre", ["A", "   ", "x" * 81])
def test_nombre_fuera_de_largo(cuentas, nombre: str) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = cuentas.cliente.patch(
        "/api/v1/usuarios/yo", json={"nombre": nombre}, headers={**cuentas.cabeceras(ana), "If-Match": '"1"'}
    )
    assert (r.status_code, r.json()["error"]["campos"][0]["campo"], r.json()["error"]["campos"][0]["codigo"]) == (
        422,
        "nombre",
        "FORMATO_INVALIDO",
    )


@pytest.mark.criterio("RF-PLAT-006.CA2", "RF-PLAT-007.CA2")
@pytest.mark.bd
def test_cambiar_nombre_no_revierte_los_terminos_aceptados(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba", terminos_version="0")
    cuentas.cliente.post("/api/v1/usuarios/yo/aceptar_terminos", json={"terminos_version": "2"}, headers=cuentas.cabeceras(ana))
    cuentas.cliente.patch(
        "/api/v1/usuarios/yo", json={"nombre": "Ana María"}, headers={**cuentas.cabeceras(ana), "If-Match": '"1"'}
    )
    assert cuentas.valor("SELECT terminos_version FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id) == "2"
