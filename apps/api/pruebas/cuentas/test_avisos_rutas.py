"""La bandeja de avisos y las preferencias por evento: aislamiento por persona y empresa, marcar leído y 422. Datos sintéticos."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest


def _aviso(cuentas: Any, empresa: UUID, persona: Any, texto: str) -> str:
    return str(
        cuentas.valor(
            "INSERT INTO abasto.notificacion (empresa_id, usuario_id, evento, texto, requiere_correo) "
            "VALUES (%(e)s, %(u)s, 'oc.atrasada', %(t)s, false) RETURNING id",
            e=empresa,
            u=persona.usuario_id,
            t=texto,
        )
    )


def _leida(cuentas: Any, aviso: str) -> Any:
    return cuentas.valor("SELECT leida_en FROM abasto.notificacion WHERE id = %(i)s", i=aviso)


@pytest.mark.bd
def test_lista_los_propios_de_la_empresa_activa_y_marca_leido(cuentas) -> None:
    ana = cuentas.persona("ana.avisos@abasto.test")
    empresa = cuentas.empresa(ana, "Ferretería Avisos Uno SpA")
    cab = cuentas.cabeceras(ana, empresa_id=empresa)
    c: Any = cuentas.cliente
    primero, segundo = _aviso(cuentas, empresa, ana, "Primero"), _aviso(cuentas, empresa, ana, "Segundo")

    datos = c.get("/api/v1/notificaciones", headers=cab).json()
    assert [d["texto"] for d in datos["datos"]] == ["Segundo", "Primero"]
    assert datos["pagina"]["total"] is None
    assert set(datos["datos"][0]) == {"id", "evento", "texto", "entidad", "entidad_id", "leida_en", "creado_en"}

    r = c.post(f"/api/v1/notificaciones/{primero}/marcar_leida", headers=cab)
    assert r.status_code == 200 and r.json()["leida_en"] is not None
    otra_vez = c.post(f"/api/v1/notificaciones/{primero}/marcar_leida", headers=cab)
    assert otra_vez.json()["leida_en"] == r.json()["leida_en"]
    pendientes = c.get("/api/v1/notificaciones?no_leidas=true", headers=cab).json()["datos"]
    assert [d["id"] for d in pendientes] == [segundo]
    assert len(c.get("/api/v1/notificaciones?no_leidas=false", headers=cab).json()["datos"]) == 2
    assert c.post("/api/v1/notificaciones/marcar_todas_leidas", headers=cab).json() == {"marcadas": 1}
    assert c.post("/api/v1/notificaciones/marcar_todas_leidas", headers=cab).json() == {"marcadas": 0}


@pytest.mark.bd
def test_pagina_con_cursor(cuentas) -> None:
    ana = cuentas.persona("ana.avisos2@abasto.test")
    empresa = cuentas.empresa(ana, "Ferretería Avisos Dos SpA")
    cab = cuentas.cabeceras(ana, empresa_id=empresa)
    for n in range(3):
        _aviso(cuentas, empresa, ana, f"Aviso {n}")
    c: Any = cuentas.cliente
    pagina = c.get("/api/v1/notificaciones?limite=2", headers=cab).json()
    cursor = pagina["pagina"]["siguiente_cursor"]
    resto = c.get("/api/v1/notificaciones", params={"limite": 2, "cursor": cursor}, headers=cab).json()
    assert [d["texto"] for d in pagina["datos"] + resto["datos"]] == ["Aviso 2", "Aviso 1", "Aviso 0"]
    assert resto["pagina"]["siguiente_cursor"] is None


@pytest.mark.bd
def test_nadie_ve_ni_marca_avisos_de_otra_persona_ni_de_otra_empresa(cuentas) -> None:
    ana, beto = cuentas.persona("ana.avisos3@abasto.test"), cuentas.persona("beto.avisos3@abasto.test")
    uno, dos = cuentas.empresa(ana, "Ferretería Avisos Tres SpA"), cuentas.empresa(beto, "Ferretería Avisos Cuatro SpA")
    cuentas.miembro(uno, beto, "administrador")
    cuentas.miembro(dos, ana, "administrador")
    de_ana = _aviso(cuentas, uno, ana, "Solo de Ana en la empresa uno")
    c: Any = cuentas.cliente
    # Beto (misma empresa) y Ana desde su otra empresa: ni leer, ni marcar, ni marcar todo.
    for cab in (cuentas.cabeceras(beto, empresa_id=uno), cuentas.cabeceras(ana, empresa_id=dos)):
        assert c.get("/api/v1/notificaciones", headers=cab).json()["datos"] == []
        assert c.post(f"/api/v1/notificaciones/{de_ana}/marcar_leida", headers=cab).status_code == 404
        assert c.post("/api/v1/notificaciones/marcar_todas_leidas", headers=cab).json() == {"marcadas": 0}
    assert _leida(cuentas, de_ana) is None
    cab = cuentas.cabeceras(ana, empresa_id=uno)
    assert c.post(f"/api/v1/notificaciones/{uuid4()}/marcar_leida", headers=cab).status_code == 404
    assert c.get("/api/v1/notificaciones", params={"usuario_id": str(beto.usuario_id)}, headers=cab).status_code == 422
    assert c.get("/api/v1/notificaciones").status_code == 401


@pytest.mark.bd
def test_marcar_leido_funciona_con_la_prueba_vencida(cuentas) -> None:
    ana = cuentas.persona("ana.avisos4@abasto.test")
    empresa = cuentas.empresa(ana, "Ferretería Avisos Cinco SpA", plan=None)
    cuentas.cambiar_plan(empresa, "prueba", vence_en=(datetime.now(UTC) - timedelta(days=1)).isoformat())
    aviso = _aviso(cuentas, empresa, ana, "Aviso")
    r = cuentas.cliente.post(f"/api/v1/notificaciones/{aviso}/marcar_leida", headers=cuentas.cabeceras(ana, empresa_id=empresa))
    assert r.status_code == 200, r.text


@pytest.mark.bd
def test_preferencias_segun_el_rol_y_solo_de_la_persona(cuentas) -> None:
    ana, beto = cuentas.persona("ana.avisos5@abasto.test"), cuentas.persona("beto.avisos5@abasto.test")
    empresa = cuentas.empresa(ana, "Ferretería Avisos Seis SpA")
    cuentas.miembro(empresa, beto, "comprador")
    c: Any = cuentas.cliente
    cab_ana, cab_beto = cuentas.cabeceras(ana, empresa_id=empresa), cuentas.cabeceras(beto, empresa_id=empresa)

    def leer(cab: dict[str, str]) -> dict[str, Any]:
        return {p["evento"]: p for p in c.get("/api/v1/preferencias_aviso", headers=cab).json()}

    de_ana, de_beto = leer(cab_ana), leer(cab_beto)
    assert "oc.por_aprobar" in de_ana and "oc.por_aprobar" not in de_beto and "oc.atrasada" in de_beto
    assert "empresa.creada" not in de_ana  # solo del super-admin
    assert de_ana["empresa.suspendida"]["es_obligatorio"] is True and de_ana["empresa.suspendida"]["por_correo"] is True

    r = c.put("/api/v1/preferencias_aviso", json=[{"evento": "oc.atrasada", "por_correo": False}], headers=cab_ana)
    assert r.status_code == 200, r.text
    assert leer(cab_ana)["oc.atrasada"]["por_correo"] is False
    assert leer(cab_beto)["oc.atrasada"]["por_correo"] is True


@pytest.mark.bd
@pytest.mark.parametrize("evento", ["empresa.suspendida", "oc.por_aprobar", "no.existe"])
def test_preferencia_obligatoria_ajena_o_desconocida_es_422_y_no_cambia_nada(cuentas, evento: str) -> None:
    ana, beto = cuentas.persona("ana.avisos6@abasto.test"), cuentas.persona("beto.avisos6@abasto.test")
    empresa = cuentas.empresa(ana, "Ferretería Avisos Siete SpA")
    cuentas.miembro(empresa, beto, "comprador")
    r = cuentas.cliente.put(
        "/api/v1/preferencias_aviso",
        json=[{"evento": "oc.atrasada", "por_correo": False}, {"evento": evento, "por_correo": False}],
        headers=cuentas.cabeceras(beto, empresa_id=empresa),
    )
    assert r.status_code == 422 and r.json()["error"]["campos"][0]["campo"] == "1.evento"
    assert cuentas.valor("SELECT count(*) FROM abasto.preferencia_aviso") == 0
