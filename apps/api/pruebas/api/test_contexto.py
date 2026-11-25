"""El contexto C7 por solicitud: rol, sucursales, estado de la empresa, términos y plataforma (Tarea 8 de B1; 07 RF-API-002)."""

import pytest
from utiles_auth import admite_terminos_pendientes, bearer, rutas_de, usa_dependencia

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.autenticacion.contexto import (
    RUTAS_CON_TERMINOS_PENDIENTES,
    contexto_de_plataforma,
    contexto_de_sesion,
    contexto_de_usuario_con_terminos_pendientes,
)


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA2", "RF-SEG-003.CA3", "RF-PLAT-042.CA1", "RF-PLAT-040.CA1")
@pytest.mark.parametrize(
    ("nombre", "rol", "sucursales"),
    [
        ("administrador", "administrador", "todas"),
        ("comprador", "comprador", "todas"),
        ("encargado", "encargado_sucursal", ["a1"]),
        ("encargado_sin_sucursales", "encargado_sucursal", []),
    ],
)
def test_contexto_por_rol(mundo_auth, nombre, rol, sucursales) -> None:
    actor = getattr(mundo_auth, nombre)
    esperado = sucursales if sucursales == "todas" else [str(mundo_auth.a1)] if sucursales else []  # A3 está inactiva: no entra
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa", actor).json() == {
        "empresa_id": str(mundo_auth.empresa_a),
        "usuario_id": str(actor.usuario.usuario_id),
        "rol": rol,
        "sucursal_ids": esperado,
        "acceso_soporte_id": None,
        "es_plataforma": False,
        "actor_tipo": "usuario",
        "empresa_en_bd": str(mundo_auth.empresa_a),
    }


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA2", "RF-SEG-003.CA3")
@pytest.mark.parametrize(
    ("nombre", "codigo"),
    [("sin_empresa", "SIN_EMPRESA_ACTIVA"), ("desactivado", "MEMBRESIA_DESACTIVADA"), ("admin_eliminada", "SIN_EMPRESA_ACTIVA")],
)
def test_sin_membresia_activa(mundo_auth, nombre, codigo) -> None:
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", getattr(mundo_auth, nombre))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (403, codigo, {})


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA2")
def test_super_admin_con_empresa_en_el_token(mundo_auth) -> None:  # el modo soporte (X-Abasto-Acceso-Soporte) llega en B2
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=mundo_auth.token(mundo_auth.super_admin_con_empresa))
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SIN_PERMISO")  # T12-9: antes respondía SIN_EMPRESA_ACTIVA


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA6", "RF-SEG-003.CA3")
def test_empresa_suspendida_o_por_eliminar(mundo_auth) -> None:
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", mundo_auth.admin_suspendida)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        403,
        "EMPRESA_SUSPENDIDA",
        {"estado": "suspendida"},
    )
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", mundo_auth.admin_por_eliminar)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "EMPRESA_POR_ELIMINAR")
    assert r.json()["error"]["detalle"] == {
        "estado": "por_eliminar",
        "eliminacion_programada_en": mundo_auth.eliminacion_programada_en_texto,
    }


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA6")
def test_estados_admitidos_por_ruta(mundo_auth) -> None:
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa_por_eliminar", mundo_auth.admin_por_eliminar).status_code == 200
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa_por_eliminar", mundo_auth.comprador_por_eliminar)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "EMPRESA_POR_ELIMINAR")


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA6", "RF-API-002.CA5")
def test_sesion_ve_la_empresa_suspendida(mundo_auth) -> None:
    assert mundo_auth.get("/api/v1/pruebas_auth/sesion", mundo_auth.admin_suspendida).json() == {
        "empresa_estado": "suspendida",
        "terminos_pendientes": False,
    }


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA5", "RF-PLAT-007.CA3")
def test_terminos_pendientes(mundo_auth) -> None:
    actor = mundo_auth.crear_actor(terminos="pendientes", empresa="activa", rol="comprador")
    for metodo, ruta in (
        ("GET", "/api/v1/pruebas_auth/empresa"),
        ("GET", "/api/v1/pruebas_auth/usuario"),
        ("POST", "/api/v1/pruebas_auth/usuario"),
    ):
        r = mundo_auth.cliente.request(metodo, ruta, headers=bearer(mundo_auth.token(actor)))
        assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
            403,
            "TERMINOS_PENDIENTES",
            {"terminos_version_vigente": "1"},
        )
    assert mundo_auth.post("/api/v1/pruebas_auth/terminos", actor).status_code == 200
    assert mundo_auth.get("/api/v1/pruebas_auth/sesion", actor).json()["terminos_pendientes"] is True


@pytest.mark.bd
@pytest.mark.criterio("RF-API-007.CA1", "RF-PLAT-007.CA3")
@pytest.mark.parametrize(
    ("emp_en_el_token", "super_admin"),
    [(False, False), (True, False), (False, True), (True, True)],
    ids=["sin_emp", "emp_sin_membresia", "super_admin_sin_emp", "super_admin_con_emp"],
)
def test_terminos_pendientes_ganan_a_la_empresa_activa(mundo_auth, emp_en_el_token, super_admin) -> None:
    """07 RF-API-007.CA1: términos antes que empresa activa, también sin `emp` y con un super-admin (D35)."""
    actor = mundo_auth.crear_actor_sin_membresia(terminos="pendientes", emp_en_el_token=emp_en_el_token, super_admin=super_admin)
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", actor)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        403,
        "TERMINOS_PENDIENTES",
        {"terminos_version_vigente": "1"},
    )
    al_dia = mundo_auth.crear_actor_sin_membresia(terminos="al_dia", emp_en_el_token=emp_en_el_token, super_admin=super_admin)
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", al_dia)
    esperado = "SIN_PERMISO" if emp_en_el_token and super_admin else "SIN_EMPRESA_ACTIVA"  # T12-9
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, esperado)


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA2", "RF-SEG-003.CA3")
def test_el_encargado_se_resuelve_sin_el_rol_sistema(mundo_auth, transacciones) -> None:
    """Las sucursales del Encargado se leen con su propio rol, nunca con `sistema` (07 RF-BD-004)."""
    transacciones.clear()
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa", mundo_auth.encargado).status_code == 200
    assert transacciones[:3] == [
        ("usuario", None),
        ("encargado_sucursal", mundo_auth.empresa_a),
        ("encargado_sucursal", mundo_auth.empresa_a),
    ]
    assert "sistema" not in {rol for rol, _ in transacciones}


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-007.CA4", "RF-SEG-026.CA4")
def test_version_nueva_rige_desde_la_siguiente_peticion(mundo_auth) -> None:
    token = mundo_auth.token(mundo_auth.administrador)
    assert mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token).status_code == 200
    mundo_auth.fijar_configuracion("terminos_version_vigente", "2")
    r = mundo_auth.get("/api/v1/pruebas_auth/empresa", token=token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        403,
        "TERMINOS_PENDIENTES",
        {"terminos_version_vigente": "2"},
    )


@pytest.mark.criterio("RF-API-002.CA5")
def test_solo_estas_rutas_admiten_terminos_pendientes(config_pruebas) -> None:
    app = crear_aplicacion(config_pruebas)
    con_pendientes = {
        (m, r)
        for m, r in rutas_de(app)
        if usa_dependencia(app, m, r, contexto_de_usuario_con_terminos_pendientes, contexto_de_sesion)
        or admite_terminos_pendientes(app, m, r)
    }
    assert con_pendientes == RUTAS_CON_TERMINOS_PENDIENTES and len(RUTAS_CON_TERMINOS_PENDIENTES) == 6


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA4", "RF-ADM-001.CA3")
@pytest.mark.parametrize("nombre", ["administrador", "comprador", "encargado", "sin_empresa"])
def test_plataforma_sin_permiso(mundo_auth, nombre) -> None:
    r = mundo_auth.get("/api/v1/plataforma/pruebas", getattr(mundo_auth, nombre))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        403,
        "SIN_PERMISO",
        "No tienes permiso para ver esta página.",
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA4", "RF-ADM-001.CA3")
def test_plataforma_para_el_super_admin(mundo_auth) -> None:
    c = mundo_auth.get("/api/v1/plataforma/pruebas", mundo_auth.super_admin).json()
    assert (c["empresa_id"], c["rol"], c["sucursal_ids"], c["es_plataforma"], c["actor_tipo"]) == (
        None,
        "plataforma",
        "todas",
        True,
        "super_admin",
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA3")
def test_toda_ruta_de_plataforma_exige_super_admin(mundo_auth) -> None:
    rutas = [(m, r) for m, r in rutas_de(mundo_auth.app) if r.startswith("/api/v1/plataforma/")]
    assert rutas and all(usa_dependencia(mundo_auth.app, m, r, contexto_de_plataforma) for m, r in rutas)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-042.CA3", "RF-PLAT-042.CA1")
def test_encargado_no_ve_otra_sucursal(mundo_auth) -> None:
    assert mundo_auth.get(f"/api/v1/pruebas_auth/sucursales/{mundo_auth.a1}", mundo_auth.encargado).status_code == 200
    r = mundo_auth.get(f"/api/v1/pruebas_auth/sucursales/{mundo_auth.a2}", mundo_auth.encargado)
    assert (r.status_code, r.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO")
    assert mundo_auth.get(f"/api/v1/pruebas_auth/sucursales/{mundo_auth.a2}", mundo_auth.administrador).status_code == 200


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-040.CA3")
def test_permisos_nuevos_desde_la_siguiente_peticion(mundo_auth) -> None:
    token, cuerpo = mundo_auth.token(mundo_auth.comprador), {"nombre": "Ferretería Prueba Uno SpA"}
    assert mundo_auth.post("/api/v1/pruebas_auth/empresa/editar", token=token, json=cuerpo).status_code == 403
    mundo_auth.cambiar_rol(mundo_auth.comprador, "administrador")
    assert mundo_auth.post("/api/v1/pruebas_auth/empresa/editar", token=token, json=cuerpo).status_code == 200


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-040.CA1")
def test_sin_permiso_sin_datos(mundo_auth) -> None:
    r = mundo_auth.post("/api/v1/pruebas_auth/empresa/editar", mundo_auth.encargado, json={"nombre": "Ferretería Prueba Uno SpA"})
    assert r.status_code == 403 and set(r.json()) == {"error"}
    assert (r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == ("SIN_PERMISO", {"accion": "empresa.editar"})
    assert (
        r.json()["error"]["mensaje"]
        == "No tienes permiso para editar los datos de la empresa. Pídeselo a un Administrador de tu empresa."
    )
