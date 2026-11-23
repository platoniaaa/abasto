"""`POST /api/v1/usuarios/yo/eliminar` (Tarea 10 de B1; 01 RF-PLAT-008)."""

from datetime import timedelta
from typing import Any

import pytest


def eliminar(cuentas, persona, empresa_id=None, **opciones) -> Any:
    return cuentas.cliente.post("/api/v1/usuarios/yo/eliminar", headers=cuentas.cabeceras(persona, empresa_id, **opciones))


def intacta(cuentas, persona) -> bool:
    nombre, eliminado_en = cuentas.fila("SELECT nombre, eliminado_en FROM abasto.usuario WHERE id = %(u)s", u=persona.usuario_id)
    cuentas_ba = cuentas.valor('SELECT count(*) FROM better_auth.account WHERE "userId" = %(a)s', a=persona.auth_user_id)
    return (nombre, eliminado_en, cuentas_ba) == (persona.nombre, None, 1)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA1", "RF-PLAT-008.CA4")
def test_baja_completa_conserva_el_id(cuentas) -> None:
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    c = cuentas.empresa(carla, "Comercial Prueba SpA")
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    cuentas.miembro(c, ana, "comprador")
    cabeceras = cuentas.cabeceras(ana, c)
    r = cuentas.cliente.post("/api/v1/usuarios/yo/eliminar", headers=cabeceras)
    assert (r.status_code, r.json()["usuario_id"], "Location" in r.headers) == (202, str(ana.usuario_id), False)
    nombre, correo, eliminado_en = cuentas.fila(
        "SELECT nombre, correo, eliminado_en FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id
    )
    assert nombre == "Usuario eliminado" and "ana@abasto.test" not in correo and eliminado_en is not None
    assert (
        cuentas.valor(
            "SELECT estado FROM abasto.membresia WHERE empresa_id = %(c)s AND usuario_id = %(u)s", c=c, u=ana.usuario_id
        )
        == "desactivada"
    )
    for tabla in ("account", "session", "member"):
        assert cuentas.valor(f'SELECT count(*) FROM better_auth.{tabla} WHERE "userId" = %(a)s', a=ana.auth_user_id) == 0
    r = cuentas.cliente.get("/api/v1/sesion", headers={k: v for k, v in cabeceras.items() if k != "Idempotency-Key"})
    assert (r.status_code, r.json()["error"]["codigo"]) == (401, "SESION_INVALIDA")
    assert ("usuario.eliminado", "usuario", ana.usuario_id) in [
        (f.accion, f.actor_tipo, f.actor_usuario_id) for f in cuentas.auditoria(c)
    ]
    assert (
        cuentas.valor(
            "SELECT count(*) FROM abasto.auditoria WHERE empresa_id IS NULL AND accion = 'usuario.eliminado' "
            "AND entidad_id = %(u)s",
            u=ana.usuario_id,
        )
        == 1
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA5")
def test_baja_avisa_antes_al_correo_original(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    al_enviar: list[object] = []
    cuentas.espiar_correo(
        lambda _m: al_enviar.append(cuentas.valor("SELECT eliminado_en FROM abasto.usuario WHERE id = %(u)s", u=ana.usuario_id))
    )
    assert eliminar(cuentas, ana).status_code == 202
    assert al_enviar == [None]
    [correo] = [c for c in cuentas.correos() if c["tipo"] == "cuenta_eliminada"]
    assert (correo["destinatario"], correo["asunto"]) == ("ana@abasto.test", "Tu cuenta de Abasto fue eliminada")


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA5")
def test_baja_sin_correo_no_cambia_nada(cuentas, eventos_sentry) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    cuentas.correo_que_falla()
    r = eliminar(cuentas, ana)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        503,
        "SERVICIO_NO_DISPONIBLE",
        {"servicio": "correo"},
    )
    assert intacta(cuentas, ana)
    assert len(eventos_sentry) == 1  # la falla del correo de baja deja rastro en el monitoreo


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA2")
@pytest.mark.parametrize("estado", ["activa", "suspendida", "por_eliminar"])
def test_ultimo_administrador_no_se_da_de_baja(cuentas, estado: str) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA", estado=estado)
    r = eliminar(cuentas, ana)
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        409,
        "ULTIMO_ADMINISTRADOR",
        {"empresa_id": str(a)},
    )
    assert (
        r.json()["error"]["mensaje"] == "Antes de eliminar tu cuenta, nombra a otro Administrador en Ferretería Prueba Uno SpA "
        "o pide el borrado de la empresa."
    )
    assert intacta(cuentas, ana) and cuentas.correos() == []


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA2")
def test_con_otro_administrador_la_baja_pasa(cuentas) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA")
    cuentas.miembro(a, cuentas.persona("beto@abasto.test", "Beto Prueba"), "administrador")
    assert eliminar(cuentas, ana).status_code == 202


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA3")
def test_super_admin_no_se_da_de_baja(cuentas) -> None:
    fundador = cuentas.persona("fundador@abasto.test", "Fundador Prueba", super_admin=True)
    r = eliminar(cuentas, fundador)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SIN_PERMISO")
    assert intacta(cuentas, fundador)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA1")
@pytest.mark.parametrize("hace", [timedelta(minutes=11), None])
def test_baja_exige_reautenticacion(cuentas, hace) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    r = eliminar(cuentas, ana, reautenticado_hace=hace)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "REAUTENTICACION_REQUERIDA")
    assert intacta(cuentas, ana) and cuentas.correos() == []
