"""Consultar y aceptar una invitación (Tarea 12 de B1; 01 RF-PLAT-031; 07 RF-API-008.CA4)."""

import hashlib
from uuid import UUID

import pytest
from cuentas.utiles_equipo import (
    aceptar,
    admin_y_empresa,
    con_limite_usuarios,
    consultar,
    error,
    invitado,
    invitar,
    poner_en_estado,
    revocar,
    token_de,
    vaciar_cola,
    vencer,
)

from abasto_api.equipo import invitaciones


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA1")
def test_consultar_la_invitacion_sin_sesion(cuentas) -> None:
    inv = invitado(cuentas)
    r = consultar(cuentas, inv.token)
    assert (r.status_code, r.json()) == (
        200,
        {
            "correo": "beto@abasto.test",
            "rol": "comprador",
            "empresa_nombre": "Ferretería Prueba Uno SpA",
            "invitada_por_nombre": "Ana Prueba",
            "vence_en": inv.vence_en,
        },
    )
    assert error(consultar(cuentas, "x" * 43)) == (409, "INVITACION_NO_VIGENTE")
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA1")
def test_buscar_invitacion_trae_los_datos_de_la_pagina(cuentas) -> None:
    inv = invitado(cuentas)
    vence_en = cuentas.valor("SELECT vence_en FROM abasto.invitacion WHERE id = %(i)s", i=inv.id)
    fila = cuentas.fila("SELECT * FROM app.buscar_invitacion(%(h)s)", h=hashlib.sha256(inv.token.encode()).hexdigest())
    assert tuple(fila) == (
        inv.id,
        inv.empresa_id,
        "beto@abasto.test",
        "comprador",
        "Ferretería Prueba Uno SpA",
        "Ana Prueba",
        vence_en,
    )
    assert cuentas.valor("SELECT has_function_privilege('abasto_api', 'app.buscar_invitacion(text)', 'EXECUTE')") is True
    assert cuentas.valor("SELECT has_function_privilege('abasto_worker', 'app.buscar_invitacion(text)', 'EXECUTE')") is False


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA2", "RF-API-008.CA4")
def test_aceptar_con_otro_correo(cuentas) -> None:
    inv = invitado(cuentas)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    r = aceptar(cuentas, carla, inv.token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        403,
        "CORREO_NO_COINCIDE",
        "Esta invitación no es para esta cuenta. Entra con el correo al que te llegó.",
    )
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=carla.usuario_id) == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA3", "RF-API-008.CA4")
def test_aceptar_crea_la_membresia_en_una_transaccion(cuentas) -> None:
    inv = invitado(cuentas)
    a, beto = inv.empresa_id, inv.persona
    r = aceptar(cuentas, beto, inv.token)
    assert (r.status_code, r.headers["Location"], r.json()["empresa_id"]) == (201, "/api/v1/sesion", str(a))
    m = r.json()["membresia"]
    assert {k: m[k] for k in ("rol", "estado", "sucursal_ids", "revision")} == {
        "rol": "comprador",
        "estado": "activa",
        "sucursal_ids": [],
        "revision": 1,
    }
    assert {k: m["usuario"][k] for k in ("id", "nombre", "correo")} == {
        "id": str(beto.usuario_id),
        "nombre": "Beto Prueba",
        "correo": "beto@abasto.test",
    }
    estado, aceptada_en, aceptada_por, membresia_id = cuentas.fila(
        "SELECT estado, aceptada_en, aceptada_por, membresia_id FROM abasto.invitacion WHERE id = %(i)s", i=inv.id
    )
    assert (estado, aceptada_por, membresia_id) == ("aceptada", beto.usuario_id, UUID(m["id"])) and aceptada_en is not None
    assert cuentas.valor("SELECT invitacion_id FROM abasto.membresia WHERE id = %(m)s", m=m["id"]) == inv.id
    assert [
        (f.actor_tipo, f.actor_usuario_id, f.entidad_id) for f in cuentas.auditoria(a) if f.accion == "invitacion.aceptada"
    ] == [("usuario", beto.usuario_id, inv.id)]
    assert cuentas.filas("SELECT evento FROM abasto.notificacion WHERE usuario_id = %(u)s", u=inv.admin.usuario_id) == [
        ("invitacion.aceptada",)
    ]
    assert (
        cuentas.valor(
            'SELECT count(*) FROM better_auth.member WHERE "organizationId" = %(a)s AND "userId" = %(b)s',
            a=str(a),
            b=beto.auth_user_id,
        )
        == 1
    )
    assert cuentas.valor("SELECT ultima_empresa_id FROM abasto.usuario WHERE id = %(u)s", u=beto.usuario_id) == a
    assert cuentas.valor("SELECT count(*) FROM abasto.empresa") == 1  # aceptar no crea empresa (aporta a RF-PLAT-031.CA8)
    sesion = cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(beto, a, con_clave=False)).json()
    assert sesion["empresa_activa"]["rol"] == "comprador"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA3")
def test_aceptar_que_falla_no_deja_nada(cuentas, monkeypatch, eventos_sentry) -> None:
    inv = invitado(cuentas)

    async def falla(*_a, **_k) -> None:
        raise RuntimeError("falla simulada")

    monkeypatch.setattr(invitaciones, "emitir_evento", falla)
    r = aceptar(cuentas, inv.persona, inv.token, cliente=cuentas.cliente_sin_relanzar)
    assert error(r) == (500, "ERROR_INTERNO")
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"
    for tabla in ("abasto.membresia WHERE rol = 'comprador'", "abasto.notificacion", 'better_auth.member WHERE "userId" = %(b)s'):
        assert cuentas.valor(f"SELECT count(*) FROM {tabla}", b=inv.persona.auth_user_id) == 0, tabla
    assert [f for f in cuentas.auditoria(inv.empresa_id) if f.accion == "invitacion.aceptada"] == [] and len(eventos_sentry) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA3", "RF-PLAT-031.CA7")
def test_encargado_queda_con_las_sucursales_que_siguen_activas(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    s3 = cuentas.sucursal(a, "s3", "Sucursal Tres")
    inv = invitado(cuentas, (ana, a), rol="encargado_sucursal", sucursal_ids=[s2, s3])
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s3)
    m = aceptar(cuentas, inv.persona, inv.token).json()["membresia"]
    assert (m["rol"], m["sucursal_ids"]) == ("encargado_sucursal", [str(s2)])
    assert cuentas.filas("SELECT sucursal_id FROM abasto.membresia_sucursal WHERE membresia_id = %(m)s", m=m["id"]) == [(s2,)]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA7")
def test_encargado_sin_sucursales_activas_no_acepta(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    inv = invitado(cuentas, (ana, a), rol="encargado_sucursal", sucursal_ids=[s2])
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s2)
    r = aceptar(cuentas, inv.persona, inv.token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"], r.json()["error"]["detalle"]) == (
        409,
        "INVITACION_NO_VIGENTE",
        "Las sucursales de tu invitación ya no están activas. Pide una invitación nueva.",
        {"motivo": "sucursales_inactivas"},
    )
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=inv.persona.usuario_id) == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA5", "RF-API-008.CA4", "RF-PLAT-032.CA4")
@pytest.mark.parametrize("estado", ["revocada", "vencida", "vencida_en_la_base", "aceptada"])
def test_invitacion_que_ya_no_sirve(cuentas, estado: str) -> None:
    inv = invitado(cuentas)
    if estado == "revocada":
        revocar(cuentas, inv.admin, inv.empresa_id, inv.id)
    elif estado.startswith("vencida"):
        vencer(cuentas, inv.id, en_la_base=estado == "vencida_en_la_base")
    else:
        assert aceptar(cuentas, inv.persona, inv.token).status_code == 201
    r = aceptar(cuentas, inv.persona, inv.token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        409,
        "INVITACION_NO_VIGENTE",
        "Esta invitación ya no sirve. Pídele a un Administrador de la empresa que te invite de nuevo.",
    )
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=inv.persona.usuario_id) == (
        1 if estado == "aceptada" else 0
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA6")
@pytest.mark.parametrize(("estado", "codigo"), [("suspendida", "EMPRESA_SUSPENDIDA"), ("por_eliminar", "EMPRESA_POR_ELIMINAR")])
def test_empresa_no_disponible_no_acepta(cuentas, estado: str, codigo: str) -> None:
    inv = invitado(cuentas)
    poner_en_estado(cuentas, inv.empresa_id, estado)
    r = aceptar(cuentas, inv.persona, inv.token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"], r.json()["error"]["detalle"]) == (
        403,
        codigo,
        "Por ahora no puedes unirte a Ferretería Prueba Uno SpA. Habla con quien te invitó.",
        {"estado": estado},
    )
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=inv.persona.usuario_id) == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-031.CA6")
def test_limite_bajado_despues_de_invitar(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    con_limite_usuarios(cuentas, a, 3)
    inv = invitado(cuentas, (ana, a))
    cuentas.miembro(a, cuentas.persona("carla@abasto.test", "Carla Prueba"), "comprador")  # activas: 2
    con_limite_usuarios(cuentas, a, 2)
    r = aceptar(cuentas, inv.persona, inv.token)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"], r.json()["error"]["detalle"]) == (
        409,
        "LIMITE_PLAN_EXCEDIDO",
        "Por ahora no puedes unirte a Ferretería Prueba Uno SpA. Habla con quien te invitó.",
        {"clave": "limite_usuarios", "limite": 2, "uso": 2},
    )
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == "pendiente"


@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA4")
def test_super_admin_no_acepta_invitaciones(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    i = invitar(cuentas, ana, a, correo="fundador@abasto.test").json()
    vaciar_cola(cuentas)
    r = aceptar(cuentas, fundador, token_de(cuentas, "fundador@abasto.test"))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        403,
        "SIN_PERMISO",
        "Esta cuenta administra la plataforma. Usa otro correo para entrar a una empresa.",
    )
    assert cuentas.valor("SELECT count(*) FROM abasto.membresia WHERE usuario_id = %(u)s", u=fundador.usuario_id) == 0
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=i["id"]) == "pendiente"
