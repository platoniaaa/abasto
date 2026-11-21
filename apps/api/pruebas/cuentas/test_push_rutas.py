"""Rutas de las notificaciones push (proto/pwa): sesión, aislamiento entre empresas y validación. Datos sintéticos."""

from typing import Any

import pytest

SUSCRIPCION = {"endpoint": "https://push.invalid/local/navegador-1", "claves": {"p256dh": "B" + "x" * 86, "auth": "a" * 22}}


@pytest.mark.bd
def test_suscribir_consultar_y_quitar_solo_en_la_empresa_activa(cuentas) -> None:
    ana = cuentas.persona("ana.push@abasto.test")
    uno = cuentas.empresa(ana, "Ferretería Push Uno SpA")
    otra = cuentas.persona("otra.push@abasto.test")
    dos = cuentas.empresa(otra, "Ferretería Push Dos SpA")
    cuentas.miembro(dos, ana, "administrador")
    en_uno, en_dos = cuentas.cabeceras(ana, empresa_id=uno), cuentas.cabeceras(ana, empresa_id=dos)
    c: Any = cuentas.cliente
    clave = c.get("/api/v1/push/clave", headers=en_uno).json()
    assert clave["disponible"] is True and clave["simulada"] is True
    r = c.post("/api/v1/usuarios/yo/push", json=SUSCRIPCION, headers=en_uno)
    assert r.status_code == 200 and r.json() == {"activas": 1, "esta": True}
    assert c.post("/api/v1/usuarios/yo/push", json=SUSCRIPCION, headers=en_uno).json()["activas"] == 1  # renueva, no duplica
    assert c.get("/api/v1/usuarios/yo/push", headers=en_dos).json()["activas"] == 0
    consulta = c.post("/api/v1/usuarios/yo/push/consultar", json={"endpoint": SUSCRIPCION["endpoint"]}, headers=en_dos)
    assert consulta.json()["esta"] is False
    assert c.post("/api/v1/usuarios/yo/push/quitar", json={"endpoint": SUSCRIPCION["endpoint"]}, headers=en_uno).json() == {
        "activas": 0,
        "esta": False,
    }
    # el endpoint nunca vuelve en una respuesta
    assert "navegador-1" not in c.get("/api/v1/usuarios/yo/push", headers=en_uno).text


@pytest.mark.bd
def test_otra_persona_no_ve_ni_quita_la_suscripcion(cuentas) -> None:
    ana, beto = cuentas.persona("ana.push2@abasto.test"), cuentas.persona("beto.push2@abasto.test")
    empresa = cuentas.empresa(ana, "Ferretería Push Tres SpA")
    cuentas.miembro(empresa, beto, "administrador")
    c: Any = cuentas.cliente
    c.post("/api/v1/usuarios/yo/push", json=SUSCRIPCION, headers=cuentas.cabeceras(ana, empresa_id=empresa))
    de_beto = cuentas.cabeceras(beto, empresa_id=empresa)
    assert c.get("/api/v1/usuarios/yo/push", headers=de_beto).json()["activas"] == 0
    c.post("/api/v1/usuarios/yo/push/quitar", json={"endpoint": SUSCRIPCION["endpoint"]}, headers=de_beto)
    assert cuentas.valor("SELECT count(*) FROM abasto.suscripcion_push WHERE empresa_id = %(e)s", e=empresa) == 1


@pytest.mark.bd
def test_sin_sesion_y_datos_invalidos_se_rechazan(cuentas) -> None:
    ana = cuentas.persona("ana.push3@abasto.test")
    empresa = cuentas.empresa(ana, "Ferretería Push Cuatro SpA")
    c: Any = cuentas.cliente
    assert c.get("/api/v1/usuarios/yo/push").status_code == 401
    assert c.post("/api/v1/usuarios/yo/push", json=SUSCRIPCION).status_code == 401
    cab = cuentas.cabeceras(ana, empresa_id=empresa)
    inseguro = {**SUSCRIPCION, "endpoint": "http://push.test/x"}
    assert c.post("/api/v1/usuarios/yo/push", json=inseguro, headers=cab).status_code in (400, 422)
    ajeno = {**SUSCRIPCION, "usuario_id": str(ana.usuario_id)}
    assert c.post("/api/v1/usuarios/yo/push", json=ajeno, headers=cab).status_code in (400, 422)
