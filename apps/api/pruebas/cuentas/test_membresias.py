"""Listar, cambiar, desactivar y reactivar membresías (Tarea 12 de B1; 01 RF-PLAT-033 y RF-PLAT-034; 07 RF-API-008)."""

import json
from typing import Any
from uuid import uuid4

import pytest
from cuentas.utiles_equipo import (
    aceptar,
    activar,
    admin_y_empresa,
    cambiar,
    con_limite_usuarios,
    desactivar,
    error,
    invitar,
    listar_invitaciones,
    listar_membresias,
    membresia_de,
    revocar,
    token_de,
    uso_de_usuarios,
    vaciar_cola,
)

from infra.rutas import RAIZ_REPO


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA1")
def test_lista_de_membresias(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    con_limite_usuarios(cuentas, a, 5)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, carla, "comprador", estado="desactivada")
    cuentas.ejecutar(
        "UPDATE abasto.usuario SET ultimo_acceso_en = '2026-11-02T10:00:00-03:00' WHERE id = %(u)s", u=beto.usuario_id
    )
    r = listar_membresias(cuentas, ana, a)
    datos = r.json()["datos"]
    assert [(d["usuario"]["nombre"], d["usuario"]["correo"], d["rol"], d["estado"], d["sucursal_ids"]) for d in datos] == [
        ("Ana Prueba", "ana@abasto.test", "administrador", "activa", []),
        ("Beto Prueba", "beto@abasto.test", "encargado_sucursal", "activa", [str(s2)]),
        ("Carla Prueba", "carla@abasto.test", "comprador", "desactivada", []),
    ]
    assert datos[1]["usuario"]["ultimo_acceso_en"] == "2026-11-02T10:00:00-03:00" and "tiene_2fa" not in datos[1]["usuario"]
    assert (r.json()["pagina"]["total"], r.headers.get("ETag")) == (3, None)
    assert [d["usuario"]["nombre"] for d in listar_membresias(cuentas, ana, a, rol="encargado_sucursal").json()["datos"]] == [
        "Beto Prueba"
    ]
    assert [d["usuario"]["nombre"] for d in listar_membresias(cuentas, ana, a, estado="desactivada").json()["datos"]] == [
        "Carla Prueba"
    ]
    assert error(listar_membresias(cuentas, beto, a)) == (403, "SIN_PERMISO")


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA2")
def test_cambiar_rol_y_sucursales_rige_desde_la_siguiente_peticion(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    principal, s2 = cuentas.sucursal_principal(a), cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "comprador")
    m = membresia_de(cuentas, a, beto)
    r = cambiar(cuentas, ana, a, m, {"rol": "encargado_sucursal", "sucursal_ids": [str(s2)]})
    assert (r.status_code, r.json()["rol"], r.json()["sucursal_ids"], r.json()["revision"], r.headers["ETag"]) == (
        200,
        "encargado_sucursal",
        [str(s2)],
        2,
        '"2"',
    )
    activa = cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(beto, a, con_clave=False)).json()["empresa_activa"]
    assert (activa["rol"], activa["sucursal_ids"]) == ("encargado_sucursal", [str(s2)])

    def sin_id(d: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in d.items() if k != "id"}

    filas = [f for f in cuentas.auditoria(a) if f.accion.startswith("membresia.")]
    # las dos filas de una misma transacción comparten `instante` (`now()`): se comparan por acción, no por orden de llegada
    assert [(f.accion, sin_id(f.antes), sin_id(f.despues)) for f in sorted(filas, key=lambda f: f.accion)] == [
        ("membresia.rol_cambiado", {"rol": "comprador"}, {"rol": "encargado_sucursal"}),
        ("membresia.sucursales_cambiadas", {"sucursal_ids": []}, {"sucursal_ids": [str(s2)]}),
    ]
    r = cambiar(cuentas, ana, a, m, {"sucursal_ids": [str(s2), str(principal)]})
    assert (r.json()["sucursal_ids"], r.json()["revision"]) == ([str(principal), str(s2)], 3)  # por código
    assert [f.accion for f in cuentas.auditoria(a) if f.accion.startswith("membresia.")][-1] == "membresia.sucursales_cambiadas"
    r = cambiar(cuentas, ana, a, m, {"rol": "comprador"})
    assert (r.json()["rol"], r.json()["sucursal_ids"]) == ("comprador", [])
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia_sucursal WHERE membresia_id = %(m)s", m=m) == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA2")
def test_cambiar_exige_if_match_revision_y_cuerpo(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "comprador")
    m = membresia_de(cuentas, a, beto)
    r = cuentas.cliente.patch(f"/api/v1/membresias/{m}", json={"rol": "encargado_sucursal"}, headers=cuentas.cabeceras(ana, a))
    assert error(r) == (428, "REVISION_REQUERIDA")
    r = cambiar(cuentas, ana, a, m, {})
    assert (error(r), sorted(c["campo"] for c in r.json()["error"]["campos"])) == ((422, "VALIDACION"), ["rol", "sucursal_ids"])
    r = cambiar(
        cuentas, ana, a, m, {"rol": "encargado_sucursal", "sucursal_ids": [str(cuentas.sucursal_principal(a))]}, revision=5
    )
    assert (r.status_code, r.json()["error"]["detalle"]) == (412, {"revision_actual": 1})
    assert error(cambiar(cuentas, ana, a, uuid4(), {"rol": "comprador"}, revision=1)) == (404, "NO_ENCONTRADO")


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA3")
def test_no_puedes_cambiar_tu_propio_rol(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    cuentas.miembro(a, cuentas.persona("beto@abasto.test", "Beto Prueba"), "administrador")
    propia = membresia_de(cuentas, a, ana)
    r = cambiar(cuentas, ana, a, propia, {"rol": "comprador"})
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        409,
        "ACCION_SOBRE_SI_MISMO",
        "No puedes cambiar tu propio rol. Pídeselo a otro Administrador.",
    )
    assert cuentas.valor("SELECT rol FROM abasto.membresia WHERE id = %(m)s", m=propia) == "administrador"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-033.CA5")
@pytest.mark.parametrize("caso", ["comprador_sin_sucursales", "lista_vacia", "solo_inactiva"])
def test_encargado_sin_sucursal_al_cambiar(cuentas, caso: str) -> None:
    ana, a = admin_y_empresa(cuentas)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    s3 = cuentas.sucursal(a, "s3", "Sucursal Tres")
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s3)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuerpo: dict[str, Any]
    if caso == "comprador_sin_sucursales":
        cuentas.miembro(a, beto, "comprador")
        cuerpo = {"rol": "encargado_sucursal"}
    else:
        cuentas.miembro(a, beto, "encargado_sucursal", [s2])
        cuerpo = {"sucursal_ids": [] if caso == "lista_vacia" else [str(s3)]}
    m = membresia_de(cuentas, a, beto)
    r = cambiar(cuentas, ana, a, m, cuerpo)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        422,
        "ENCARGADO_SIN_SUCURSAL",
        "Elige al menos una sucursal para este Encargado.",
    )
    assert cuentas.valor("SELECT revision FROM abasto.membresia WHERE id = %(m)s", m=m) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA1")
def test_desactivar_corta_el_acceso_desde_la_siguiente_peticion(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "comprador")
    m = membresia_de(cuentas, a, beto)
    assert error(listar_invitaciones(cuentas, beto, a)) == (403, "SIN_PERMISO") and uso_de_usuarios(cuentas, ana, a) == 2
    r = desactivar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["estado"], r.json()["revision"]) == (200, "desactivada", 2)
    assert r.json()["desactivada_en"] is not None
    assert error(listar_invitaciones(cuentas, beto, a)) == (403, "MEMBRESIA_DESACTIVADA")
    assert uso_de_usuarios(cuentas, ana, a) == 1
    assert cuentas.valor('SELECT count(*) FROM better_auth.member WHERE "userId" = %(b)s', b=beto.auth_user_id) == 0
    assert [(f.accion, f.entidad_id) for f in cuentas.auditoria(a) if f.accion == "membresia.desactivada"] == [
        ("membresia.desactivada", m)
    ]
    r = desactivar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        409,
        "TRANSICION_NO_PERMITIDA",
        {"estado_actual": "desactivada", "accion": "desactivar"},
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA2")
def test_no_puedes_desactivarte(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    cuentas.miembro(a, cuentas.persona("beto@abasto.test", "Beto Prueba"), "administrador")
    r = desactivar(cuentas, ana, a, membresia_de(cuentas, a, ana))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        409,
        "ACCION_SOBRE_SI_MISMO",
        "No puedes desactivarte a ti mismo. Pídeselo a otro Administrador.",
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA4")
def test_reactivar_verifica_el_cupo(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "comprador", estado="desactivada")
    m = membresia_de(cuentas, a, beto)
    otra = invitar(cuentas, ana, a, correo="carla@abasto.test").json()  # uso = 2
    r = activar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        409,
        "LIMITE_PLAN_EXCEDIDO",
        {"clave": "limite_usuarios", "limite": 2, "uso": 2},
    )
    revocar(cuentas, ana, a, otra["id"])
    r = activar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["estado"], r.json()["desactivada_en"]) == (200, "activa", None)
    assert cuentas.valor('SELECT count(*) FROM better_auth.member WHERE "userId" = %(b)s', b=beto.auth_user_id) == 1
    assert [f.entidad_id for f in cuentas.auditoria(a) if f.accion == "membresia.reactivada"] == [m]
    r = activar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        409,
        "TRANSICION_NO_PERMITIDA",
        {"estado_actual": "activa", "accion": "activar"},
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA4")
def test_reactivar_un_encargado_sin_sucursales_activas(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2], estado="desactivada")
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s2)
    assert error(activar(cuentas, ana, a, membresia_de(cuentas, a, beto))) == (422, "ENCARGADO_SIN_SUCURSAL")


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA4")
def test_no_se_reactiva_una_cuenta_eliminada(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "comprador")
    m = membresia_de(cuentas, a, beto)
    assert cuentas.cliente.post("/api/v1/usuarios/yo/eliminar", headers=cuentas.cabeceras(beto)).status_code == 202
    r = activar(cuentas, ana, a, m)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        409,
        "TRANSICION_NO_PERMITIDA",
        "Esta persona eliminó su cuenta, así que no se puede reactivar.",
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA5")
def test_no_hay_forma_de_borrar_una_membresia(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "comprador")
    m = membresia_de(cuentas, a, beto)
    assert error(cuentas.cliente.delete(f"/api/v1/membresias/{m}", headers=cuentas.cabeceras(ana, a))) == (404, "NO_ENCONTRADO")
    contrato = json.loads((RAIZ_REPO / "apps" / "api" / "openapi.json").read_text(encoding="utf-8"))
    assert [
        (ruta, metodo)
        for ruta, ops in contrato["paths"].items()
        if ruta.startswith(("/api/v1/membresias", "/api/v1/invitaciones"))
        for metodo in ops
        if metodo == "delete"
    ] == []
    desactivar(cuentas, ana, a, m)
    assert [d["usuario"]["nombre"] for d in listar_membresias(cuentas, ana, a, estado="desactivada").json()["datos"]] == [
        "Beto Prueba"
    ]
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE id = %(m)s", m=m) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA6")
def test_membresia_desactivada_no_recibe_avisos(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    con_limite_usuarios(cuentas, a, 5)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "administrador")
    i = invitar(cuentas, beto, a, correo="carla@abasto.test").json()
    vaciar_cola(cuentas)
    desactivar(cuentas, ana, a, membresia_de(cuentas, a, beto))
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    assert aceptar(cuentas, carla, token_de(cuentas, "carla@abasto.test")).status_code == 201
    assert cuentas.valor("SELECT invitada_por FROM abasto.invitacion WHERE id = %(i)s", i=i["id"]) == beto.usuario_id
    assert cuentas.valor("SELECT count(*) FROM abasto.notificacion WHERE usuario_id = %(u)s", u=beto.usuario_id) == 0
