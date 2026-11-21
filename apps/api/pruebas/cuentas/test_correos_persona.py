"""Rutas de los correos de la persona: dispositivo al entrar y correos opcionales del perfil (proto/correos, parte 2).

Datos sintéticos (`@abasto.test`); las IP son de los rangos de documentación (RFC 5737).
"""

import json
from typing import Any

import pytest

EDGE = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36 Edg/130.0"


def _entrar(cuentas, persona, ip: str, agente: str = EDGE) -> int:  # noqa: ANN001
    r: Any = cuentas.cliente.post(
        "/api/v1/sesion/dispositivo", json={"agente": agente, "ip": ip}, headers=cuentas.cabeceras(persona)
    )
    return int(r.status_code)


def _avisos(cuentas) -> list[dict[str, Any]]:  # noqa: ANN001
    return [
        a if isinstance(a, dict) else json.loads(a)
        for (a,) in cuentas.filas(
            "SELECT args FROM procrastinate.procrastinate_jobs WHERE task_name = 'correo.evento' ORDER BY id"
        )
    ]


@pytest.mark.bd
def test_dispositivo_primera_entrada_no_avisa_y_uno_nuevo_si(cuentas) -> None:
    ana = cuentas.persona("ana.disp@abasto.test")
    assert _entrar(cuentas, ana, "192.0.2.10") == 204  # primera entrada: no hay con qué comparar
    assert _entrar(cuentas, ana, "192.0.77.20") == 204  # misma red /16 y mismo navegador: conocido
    assert _avisos(cuentas) == []
    assert _entrar(cuentas, ana, "198.51.100.7") == 204  # otra red: nuevo
    avisos = _avisos(cuentas)
    assert len(avisos) == 1
    aviso = avisos[0]
    assert (aviso["evento"], aviso["empresa_id"], aviso["usuario_id"]) == ("nuevo_dispositivo", None, str(ana.usuario_id))
    assert aviso["navegador"] == "Edge en Windows"
    assert "198.51" not in json.dumps(aviso) and "Mozilla" not in json.dumps(aviso)  # ni IP ni user agent en la cola
    huellas = cuentas.filas("SELECT huella FROM abasto.dispositivo_conocido WHERE usuario_id = %(u)s", u=ana.usuario_id)
    assert len(huellas) == 2 and all(len(h) == 64 for (h,) in huellas)


@pytest.mark.bd
def test_dispositivo_sin_empresa_y_super_admin_tambien_avisan(cuentas) -> None:
    fundador = cuentas.persona("fundador.disp@abasto.test", super_admin=True)
    for ip in ("192.0.2.10", "198.51.100.7"):
        assert _entrar(cuentas, fundador, ip) == 204
    assert [(a["evento"], a["usuario_id"]) for a in _avisos(cuentas)] == [("nuevo_dispositivo", str(fundador.usuario_id))]


@pytest.mark.bd
def test_cuenta_dormida_avisa_y_purga_lo_vencido(cuentas) -> None:
    ana = cuentas.persona("ana.dormida@abasto.test")
    assert _entrar(cuentas, ana, "192.0.2.10") == 204
    assert _entrar(cuentas, ana, "198.51.100.7") == 204
    antes = len(_avisos(cuentas))
    # Nadie entra en más de 180 días: todas sus huellas vencen.
    cuentas.ejecutar("SET session_replication_role = replica")  # sin el disparador de `actualizado_en`
    try:
        cuentas.ejecutar(
            "UPDATE abasto.dispositivo_conocido SET visto_en = now() - interval '200 days' WHERE usuario_id = %(u)s",
            u=ana.usuario_id,
        )
    finally:
        cuentas.ejecutar("SET session_replication_role = DEFAULT")
    assert _entrar(cuentas, ana, "192.0.2.10") == 204  # aunque sea un navegador de antes: ya se olvidó
    assert [a["evento"] for a in _avisos(cuentas)[antes:]] == ["nuevo_dispositivo"]
    vigentes = cuentas.filas(
        "SELECT visto_en > now() - interval '1 day' FROM abasto.dispositivo_conocido WHERE usuario_id = %(u)s", u=ana.usuario_id
    )
    assert vigentes == [(True,)]  # lo vencido se purgó; queda la de ahora


@pytest.mark.bd
def test_correos_opcionales_por_persona(cuentas) -> None:
    ana = cuentas.persona("ana.opc@abasto.test")
    carla = cuentas.persona("carla.opc@abasto.test")
    inicial = cuentas.cliente.get("/api/v1/usuarios/yo/correos_opcionales", headers=cuentas.cabeceras(ana))
    assert inicial.status_code == 200
    assert {c["codigo"]: c["activo"] for c in inicial.json()["categorias"]} == {
        "resumen_matutino": True,
        "datos_sin_actualizar": True,
        "renovacion": True,
    }
    malo = cuentas.cliente.post(
        "/api/v1/usuarios/yo/correos_opcionales", json={"categorias": {"pago_recibido": False}}, headers=cuentas.cabeceras(ana)
    )
    assert (malo.status_code, malo.json()["error"]["codigo"]) == (422, "VALIDACION")  # un esencial no se apaga
    r = cuentas.cliente.post(
        "/api/v1/usuarios/yo/correos_opcionales", json={"categorias": {"resumen_matutino": False}}, headers=cuentas.cabeceras(ana)
    )
    assert r.status_code == 200
    assert {c["codigo"]: c["activo"] for c in r.json()["categorias"]}["resumen_matutino"] is False
    # Lo de Ana no toca a Carla: cada persona ve y cambia solo sus filas (RLS de `preferencia_aviso`).
    de_carla = cuentas.cliente.get("/api/v1/usuarios/yo/correos_opcionales", headers=cuentas.cabeceras(carla))
    assert all(c["activo"] for c in de_carla.json()["categorias"])
    assert cuentas.filas("SELECT usuario_id, evento, por_correo FROM abasto.preferencia_aviso") == [
        (ana.usuario_id, "correo.resumen_matutino", False)
    ]
