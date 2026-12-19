"""Invitar, listar, reenviar y revocar invitaciones (Tarea 12 de B1; 01 RF-PLAT-030 y RF-PLAT-032; 07 RF-API-008)."""

import hashlib
import json
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from cuentas.utiles_equipo import (
    aceptar,
    admin_y_empresa,
    buzon_que_falla,
    con_limite_usuarios,
    consultar,
    error,
    fijar_tasa,
    invitado,
    invitar,
    listar_invitaciones,
    membresia_de,
    obtener,
    reenviar,
    revision_de,
    revocar,
    texto_del_correo,
    token_de,
    trabajos_de_correo,
    uso_de_usuarios,
    vaciar_cola,
    vencer,
)

from abasto_api.correo import plantillas
from abasto_api.correo.buzon import BuzonArchivos


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA1")
def test_invitar_crea_la_invitacion_pendiente(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    r = invitar(cuentas, ana, a, correo="  Beto@Abasto.TEST ")
    i = r.json()
    assert (r.status_code, r.headers["Location"], r.headers["ETag"]) == (201, f"/api/v1/invitaciones/{i['id']}", '"1"')
    assert {
        k: i[k]
        for k in ("correo", "rol", "sucursal_ids", "estado", "correo_estado", "correo_enviado_en", "invitada_por", "revision")
    } == {
        "correo": "beto@abasto.test",
        "rol": "comprador",
        "sucursal_ids": [],
        "estado": "pendiente",
        "correo_estado": "pendiente",
        "correo_enviado_en": None,
        "invitada_por": {"id": str(ana.usuario_id), "nombre": "Ana Prueba"},
        "revision": 1,
    }
    assert not {"token", "token_hash", "correo_error"} & set(i)
    creado_en, vence_en, invitada_por = cuentas.fila(
        "SELECT creado_en, vence_en, invitada_por FROM abasto.invitacion WHERE id = %(i)s", i=i["id"]
    )
    assert (vence_en - creado_en, invitada_por) == (timedelta(days=7), ana.usuario_id)
    [fila] = [f for f in cuentas.auditoria(a) if f.accion == "invitacion.creada"]
    assert (fila.actor_tipo, fila.actor_usuario_id, fila.entidad, fila.entidad_id) == (
        "usuario",
        ana.usuario_id,
        "invitacion",
        UUID(i["id"]),
    )
    assert "beto@abasto.test" not in json.dumps([fila.antes, fila.despues, fila.detalle])


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA2", "RF-SEG-033.CA3")
def test_invitar_encola_correo_enviar_y_el_correo_lleva_el_enlace(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    i = invitar(cuentas, ana, a).json()
    assert [(t.task_name, t.args, t.queueing_lock) for t in trabajos_de_correo(cuentas)] == [
        (
            "correo.enviar",
            {"tipo": "invitacion", "referencia_id": i["id"], "empresa_id": str(a)},
            f"correo:invitacion:{i['id']}",
        )
    ]
    assert cuentas.correos() == []  # nada sale dentro de la solicitud
    vaciar_cola(cuentas)
    [correo] = [c for c in cuentas.correos() if c["tipo"] == "invitacion"]
    assert (correo["destinatario"], correo["asunto"]) == (
        "beto@abasto.test",
        "Ana Prueba te invitó a Ferretería Prueba Uno SpA en Abasto como Comprador",
    )
    token = token_de(cuentas, "beto@abasto.test")
    token_hash, enviado_en, vence_en = cuentas.fila(
        "SELECT token_hash, correo_enviado_en, vence_en FROM abasto.invitacion WHERE id = %(i)s", i=i["id"]
    )
    assert token_hash == hashlib.sha256(token.encode()).hexdigest() and enviado_en is not None
    assert plantillas.texto_de_instante(vence_en) in texto_del_correo(cuentas, correo)
    assert token not in json.dumps([t.args for t in trabajos_de_correo(cuentas)])


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA2")
@pytest.mark.parametrize(
    ("rol", "palabra"), [("administrador", "Administrador"), ("encargado_sucursal", "Encargado de sucursal")]
)
def test_asunto_segun_el_rol(cuentas, rol: str, palabra: str) -> None:
    ana, a = admin_y_empresa(cuentas)
    sucursales = [cuentas.sucursal_principal(a)] if rol == "encargado_sucursal" else []
    assert invitar(cuentas, ana, a, rol=rol, sucursal_ids=sucursales).status_code == 201
    vaciar_cola(cuentas)
    assert [c["asunto"] for c in cuentas.correos() if c["tipo"] == "invitacion"] == [
        f"Ana Prueba te invitó a Ferretería Prueba Uno SpA en Abasto como {palabra}"
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA3")
def test_invitar_a_quien_ya_es_miembro(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "comprador")
    m = membresia_de(cuentas, a, beto)
    r = invitar(cuentas, ana, a, correo="Beto@abasto.test")
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"], r.json()["error"]["detalle"]) == (
        409,
        "YA_ES_MIEMBRO",
        "beto@abasto.test ya es parte de Ferretería Prueba Uno SpA.",
        {"membresia_id": str(m), "estado": "activa"},
    )
    cuentas.ejecutar("UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now() WHERE id = %(m)s", m=m)
    r = invitar(cuentas, ana, a)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        409,
        "YA_ES_MIEMBRO",
        {"membresia_id": str(m), "estado": "desactivada"},
    )
    assert r.json()["error"]["mensaje"] == (
        "beto@abasto.test ya es parte de Ferretería Prueba Uno SpA, pero su acceso está desactivado. "
        "Puedes reactivarlo en la lista de usuarios."
    )
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion") == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA4")
def test_invitacion_pendiente_repetida(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    primera = invitar(cuentas, ana, a).json()
    r = invitar(cuentas, ana, a, correo="BETO@abasto.test")  # uso = 2 = límite: el 409 de estado va antes que el de límite
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"], r.json()["error"]["detalle"]) == (
        409,
        "INVITACION_PENDIENTE_EXISTE",
        "Ya hay una invitación pendiente para beto@abasto.test. Puedes reenviarla.",
        {"invitacion_id": primera["id"]},
    )
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion") == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA4")
def test_invitacion_vencida_no_cuenta_y_se_puede_invitar_de_nuevo(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    vieja = invitar(cuentas, ana, a).json()
    assert uso_de_usuarios(cuentas, ana, a) == 2
    vencer(cuentas, vieja["id"])
    assert uso_de_usuarios(cuentas, ana, a) == 1
    assert [(x["id"], x["estado"]) for x in listar_invitaciones(cuentas, ana, a).json()["datos"]] == [(vieja["id"], "vencida")]
    assert listar_invitaciones(cuentas, ana, a, estado="pendiente").json()["datos"] == []
    assert (
        cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=vieja["id"]) == "pendiente"
    )  # sin la tarea diaria (B3)
    r = revocar(cuentas, ana, a, vieja["id"])
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        409,
        "TRANSICION_NO_PERMITIDA",
        {"estado_actual": "vencida", "accion": "revocar"},
    )
    nueva = invitar(cuentas, ana, a)
    assert nueva.status_code == 201
    assert cuentas.filas("SELECT id, estado FROM abasto.invitacion ORDER BY creado_en, id") == [
        (UUID(vieja["id"]), "vencida"),
        (UUID(nueva.json()["id"]), "pendiente"),
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA5")
@pytest.mark.parametrize("caso", ["ninguna", "inactiva", "de_otra_empresa"])
def test_encargado_sin_sucursal_activa(cuentas, caso: str) -> None:
    ana, a = admin_y_empresa(cuentas)
    if caso == "ninguna":
        pedidas = []
    elif caso == "inactiva":
        s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
        cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s2)
        pedidas = [s2]
    else:
        pedidas = [
            cuentas.sucursal_principal(
                cuentas.empresa(cuentas.persona("carla@abasto.test", "Carla Prueba"), "Comercial Prueba SpA")
            )
        ]
    r = invitar(cuentas, ana, a, rol="encargado_sucursal", sucursal_ids=pedidas)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["mensaje"]) == (
        422,
        "ENCARGADO_SIN_SUCURSAL",
        "Elige al menos una sucursal para este Encargado.",
    )
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion WHERE empresa_id = %(a)s", a=a) == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA5")
@pytest.mark.parametrize("rol", ["encargado_sucursal", "comprador"])
def test_sucursales_que_no_corresponden(cuentas, rol: str) -> None:
    ana, a = admin_y_empresa(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s2)
    r = invitar(cuentas, ana, a, rol=rol, sucursal_ids=[principal, s2] if rol == "encargado_sucursal" else [principal])
    assert (r.status_code, r.json()["error"]["codigo"]) == (422, "VALIDACION")
    assert {k: r.json()["error"]["campos"][0][k] for k in ("campo", "codigo")} == {
        "campo": "sucursal_ids",
        "codigo": "VALOR_NO_PERMITIDO",
    }


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA6")
def test_correo_que_no_sale_deja_la_invitacion_pendiente(cuentas, monkeypatch) -> None:
    ana, a = admin_y_empresa(cuentas)
    i = invitar(cuentas, ana, a).json()
    with monkeypatch.context() as parche:
        parche.setattr(BuzonArchivos, "enviar", buzon_que_falla)
        vaciar_cola(cuentas)
    [fila] = listar_invitaciones(cuentas, ana, a).json()["datos"]
    assert (fila["id"], fila["estado"], fila["correo_estado"]) == (i["id"], "pendiente", "fallido")
    assert cuentas.correos() == []
    r = reenviar(cuentas, ana, a, i["id"])
    assert (r.status_code, r.json()["correo_estado"]) == (200, "pendiente")
    vaciar_cola(cuentas)
    assert listar_invitaciones(cuentas, ana, a).json()["datos"][0]["correo_estado"] == "enviado"
    assert [c["destinatario"] for c in cuentas.correos() if c["tipo"] == "invitacion"] == ["beto@abasto.test"]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA7", "RF-PLAT-032.CA5")
@pytest.mark.parametrize("rol", ["comprador", "encargado_sucursal"])
@pytest.mark.parametrize("accion", ["listar", "invitar", "reenviar", "revocar"])
def test_solo_el_administrador_gestiona_invitaciones(cuentas, rol: str, accion: str) -> None:
    ana, a = admin_y_empresa(cuentas)
    con_limite_usuarios(cuentas, a, 5)
    i = invitar(cuentas, ana, a, correo="carla@abasto.test").json()
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, rol, [cuentas.sucursal_principal(a)] if rol == "encargado_sucursal" else [])
    llamadas = {
        "listar": lambda: listar_invitaciones(cuentas, beto, a),
        "invitar": lambda: invitar(cuentas, beto, a, correo="dario@abasto.test"),
        "reenviar": lambda: reenviar(cuentas, beto, a, i["id"]),
        "revocar": lambda: revocar(cuentas, beto, a, i["id"]),
    }
    assert error(llamadas[accion]()) == (403, "SIN_PERMISO")
    assert cuentas.filas("SELECT correo, estado, revision FROM abasto.invitacion") == [("carla@abasto.test", "pendiente", 1)]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-030.CA7", "RF-PLAT-032.CA5")
def test_super_admin_no_invita(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    assert error(invitar(cuentas, fundador, a)) == (403, "SIN_PERMISO")
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion") == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA1")
def test_lista_de_invitaciones(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    con_limite_usuarios(cuentas, a, 5)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = invitar(cuentas, ana, a).json()
    carla = invitar(cuentas, ana, a, correo="carla@abasto.test", rol="encargado_sucursal", sucursal_ids=[s2]).json()
    revocar(cuentas, ana, a, beto["id"])
    r = listar_invitaciones(cuentas, ana, a, estado="pendiente")
    [fila] = r.json()["datos"]
    assert {
        k: fila[k] for k in ("id", "correo", "rol", "sucursal_ids", "estado", "correo_estado", "invitada_por", "vence_en")
    } == {
        "id": carla["id"],
        "correo": "carla@abasto.test",
        "rol": "encargado_sucursal",
        "sucursal_ids": [str(s2)],
        "estado": "pendiente",
        "correo_estado": "pendiente",
        "invitada_por": {"id": str(ana.usuario_id), "nombre": "Ana Prueba"},
        "vence_en": carla["vence_en"],
    }
    assert r.json()["pagina"]["total"] == 1
    assert [x["estado"] for x in listar_invitaciones(cuentas, ana, a).json()["datos"]] == [
        "pendiente",
        "revocada",
    ]  # lo más nuevo primero
    assert obtener(cuentas, ana, a, carla["id"]).json() == fila
    otra = cuentas.empresa(cuentas.persona("dario@abasto.test", "Darío Prueba"), "Comercial Prueba SpA")
    assert error(obtener(cuentas, ana, otra, carla["id"])) == (403, "SIN_EMPRESA_ACTIVA")
    assert error(obtener(cuentas, ana, a, uuid4())) == (404, "NO_ENCONTRADO")


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2")
def test_reenviar_invalida_el_enlace_anterior_y_corre_el_vencimiento(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    i = invitar(cuentas, ana, a).json()
    vaciar_cola(cuentas)
    token_viejo = token_de(cuentas, "beto@abasto.test")
    cuentas.ejecutar("UPDATE abasto.invitacion SET vence_en = now() + interval '1 day' WHERE id = %(i)s", i=i["id"])
    revision = revision_de(cuentas, "invitacion", i["id"])
    r = reenviar(cuentas, ana, a, i["id"], revision=revision)
    assert (r.status_code, r.json()["id"], r.json()["revision"], r.headers["ETag"]) == (
        200,
        i["id"],
        revision + 1,
        f'"{revision + 1}"',
    )
    vence_en, enviado_en, ahora = cuentas.fila(
        "SELECT vence_en, correo_enviado_en, now() FROM abasto.invitacion WHERE id = %(i)s", i=i["id"]
    )
    assert timedelta(days=6, hours=23) < vence_en - ahora <= timedelta(days=7) and enviado_en is None
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    assert error(aceptar(cuentas, beto, token_viejo)) == (409, "INVITACION_NO_VIGENTE")  # deja de servir al reenviar
    vaciar_cola(cuentas)
    token_nuevo = token_de(cuentas, "beto@abasto.test")
    assert token_nuevo != token_viejo and aceptar(cuentas, beto, token_nuevo).status_code == 201
    assert [f.accion for f in cuentas.auditoria(a) if f.accion.startswith("invitacion.")] == [
        "invitacion.creada",
        "invitacion.reenviada",
        "invitacion.aceptada",
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2")
def test_reenviar_exige_if_match_y_la_revision_al_dia(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    i = invitar(cuentas, ana, a).json()
    r = cuentas.cliente.post(f"/api/v1/invitaciones/{i['id']}/reenviar", headers=cuentas.cabeceras(ana, a))
    assert error(r) == (428, "REVISION_REQUERIDA")
    r = reenviar(cuentas, ana, a, i["id"], revision=7)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        412,
        "REVISION_DESACTUALIZADA",
        {"revision_actual": 1},
    )
    assert trabajos_de_correo(cuentas)[-1].args["referencia_id"] == i["id"] and len(trabajos_de_correo(cuentas)) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2")
def test_reenviar_con_un_trabajo_en_espera_no_cancela_ni_encola_otro(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    i = invitar(cuentas, ana, a).json()  # sin vaciar la cola: su trabajo sigue esperando
    assert reenviar(cuentas, ana, a, i["id"]).status_code == 200
    trabajos = trabajos_de_correo(cuentas)
    assert [(t.args["referencia_id"], t.queueing_lock) for t in trabajos] == [
        (i["id"], f"correo:invitacion:{i['id']}")
    ]  # el mismo trabajo enviará el token nuevo (D25)
    assert cuentas.valor("SELECT correo_enviado_en IS NULL FROM abasto.invitacion WHERE id = %(i)s", i=i["id"]) is True


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2", "RF-PLAT-032.CA4")
def test_reenviar_una_vencida_vuelve_a_contar_en_el_limite(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    vieja = invitar(cuentas, ana, a).json()
    vencer(cuentas, vieja["id"])
    otra = invitar(cuentas, ana, a, correo="carla@abasto.test").json()  # uso = 2 = límite de Gratis
    r = reenviar(cuentas, ana, a, vieja["id"])
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        409,
        "LIMITE_PLAN_EXCEDIDO",
        {"clave": "limite_usuarios", "limite": 2, "uso": 2},
    )
    revocar(cuentas, ana, a, otra["id"])
    r = reenviar(cuentas, ana, a, vieja["id"])
    assert (r.status_code, r.json()["id"], r.json()["estado"]) == (200, vieja["id"], "pendiente")


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2")
def test_reenviar_una_vencida_por_la_tarea_diaria_crea_otra(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    vieja = invitar(cuentas, ana, a).json()
    vencer(cuentas, vieja["id"], en_la_base=True)
    r = reenviar(cuentas, ana, a, vieja["id"])
    nueva = r.json()
    assert (r.status_code, r.headers["Location"]) == (201, f"/api/v1/invitaciones/{nueva['id']}")
    assert nueva["id"] != vieja["id"] and (nueva["correo"], nueva["rol"], nueva["estado"]) == (
        "beto@abasto.test",
        "comprador",
        "pendiente",
    )
    assert cuentas.valor("SELECT estado FROM abasto.invitacion WHERE id = %(i)s", i=vieja["id"]) == "vencida"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA2")
@pytest.mark.parametrize("estado", ["revocada", "aceptada"])
def test_no_se_reenvia_una_invitacion_terminada(cuentas, estado: str) -> None:
    inv = invitado(cuentas)
    if estado == "revocada":
        revocar(cuentas, inv.admin, inv.empresa_id, inv.id)
    else:
        assert aceptar(cuentas, inv.persona, inv.token).status_code == 201
    r = reenviar(cuentas, inv.admin, inv.empresa_id, inv.id)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        409,
        "TRANSICION_NO_PERMITIDA",
        {"estado_actual": estado, "accion": "reenviar"},
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-032.CA3")
def test_revocar_libera_el_cupo_e_invalida_el_enlace(cuentas) -> None:
    inv = invitado(cuentas)
    assert uso_de_usuarios(cuentas, inv.admin, inv.empresa_id) == 2
    r = revocar(cuentas, inv.admin, inv.empresa_id, inv.id)
    assert (r.status_code, r.json()["estado"]) == (200, "revocada") and r.json()["revocada_en"] is not None
    assert cuentas.valor("SELECT revocada_por FROM abasto.invitacion WHERE id = %(i)s", i=inv.id) == inv.admin.usuario_id
    assert uso_de_usuarios(cuentas, inv.admin, inv.empresa_id) == 1
    assert error(consultar(cuentas, inv.token)) == (409, "INVITACION_NO_VIGENTE")
    assert [(f.accion, f.entidad_id) for f in cuentas.auditoria(inv.empresa_id) if f.accion == "invitacion.revocada"] == [
        ("invitacion.revocada", inv.id)
    ]
    r = revocar(cuentas, inv.admin, inv.empresa_id, inv.id)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        409,
        "TRANSICION_NO_PERMITIDA",
        {"estado_actual": "revocada", "accion": "revocar"},
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-017.CA3")
def test_tasa_de_invitaciones_por_dia(cuentas) -> None:
    ana, a = admin_y_empresa(cuentas)
    con_limite_usuarios(cuentas, a, 10)
    fijar_tasa(cuentas, "tasa_invitaciones_por_dia", 2)
    assert error(invitar(cuentas, ana, a, rol="encargado_sucursal")) == (
        422,
        "ENCARGADO_SIN_SUCURSAL",
    )  # un rechazo no gasta cupo
    uno = invitar(cuentas, ana, a).json()
    assert reenviar(cuentas, ana, a, uno["id"]).status_code == 200  # reenviar también cuenta
    assert revocar(cuentas, ana, a, uno["id"]).status_code == 200  # revocar no devuelve cupo
    r = invitar(cuentas, ana, a, correo="carla@abasto.test")
    assert (r.status_code, r.json()["error"]["codigo"], "Retry-After" in r.headers) == (429, "DEMASIADAS_SOLICITUDES", True)
    assert cuentas.valor("SELECT count(*) FROM abasto.invitacion WHERE correo = 'carla@abasto.test'") == 0


@pytest.mark.bd
def test_reenviar_una_invitacion_de_administrador_pide_reautenticacion(cuentas) -> None:
    """Revisión 12-12-2026 #38: reenviar abre otra vez la puerta al rol más alto, así que pide lo mismo que crearla."""
    ana, a = admin_y_empresa(cuentas)
    i = invitar(cuentas, ana, a, correo="otra.admin@abasto.test", rol="administrador").json()
    r = reenviar(cuentas, ana, a, i["id"], reautenticado_hace=None)
    assert r.status_code == 403, r.text
    assert r.json()["error"]["codigo"] == "REAUTENTICACION_REQUERIDA"
    assert reenviar(cuentas, ana, a, i["id"]).status_code == 200  # recién reautenticada, pasa
