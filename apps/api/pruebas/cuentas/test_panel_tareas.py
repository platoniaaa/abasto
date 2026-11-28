"""Las tareas automáticas en el panel del fundador (docs/superpowers/specs/2026-11-27-robustez.md §2.5). Datos sintéticos."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from abasto_api.trabajos import catalogo


def _trabajo(cuentas: Any, tarea: str, estado: str, tipo: str, hace: timedelta) -> None:
    trabajo = cuentas.valor(
        "INSERT INTO procrastinate.procrastinate_jobs (queue_name, task_name, status) "
        "VALUES ('prueba', %(t)s, %(s)s) RETURNING id",
        t=tarea,
        s=estado,
    )
    cuentas.ejecutar(
        "INSERT INTO procrastinate.procrastinate_events (job_id, type, at) VALUES (%(j)s, %(y)s, %(a)s)",
        j=trabajo, y=tipo, a=datetime.now(UTC) - hace,
    )  # fmt: skip


@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-032.CA1", "RF-SEG-006.CA1")
def test_el_fundador_ve_el_latido_cada_tarea_y_la_alerta(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.tareas@abasto.test", "Fundador", super_admin=True)
    cab = cuentas.cabeceras(fundador, con_clave=False)

    r = cuentas.cliente.get("/api/v1/plataforma/tareas", headers=cab)
    assert r.status_code == 200, r.text
    vacio = r.json()
    assert vacio["trabajador"] == {"latido_en": None, "activo": False}  # sin trabajador: el panel lo dice
    assert vacio["alerta"] is None and vacio["anteriores"] == []
    nombres = [t["nombre"] for t in vacio["tareas"]]
    assert nombres == [t.nombre for t in catalogo.CATALOGO if t.corre_en(cuentas.config.ambiente)]

    cuentas.ejecutar("INSERT INTO procrastinate.procrastinate_workers (last_heartbeat) VALUES (now() - interval '8 seconds')")
    _trabajo(cuentas, "conectores.sincronizar", "succeeded", "succeeded", timedelta(minutes=3))
    _trabajo(cuentas, "conectores.sincronizar", "failed", "failed", timedelta(minutes=1))
    _trabajo(cuentas, "correo.diario", "doing", "started", timedelta(minutes=2))
    detalle = {
        "tareas": [
            {"tarea": "abastin.revision_diaria", "motivo": "sin_correr", "desde": "2026-11-27T10:00:00+00:00", "minutos": 40}
        ],
        "revisada_en": "2026-11-27T10:40:00+00:00",
    }
    cuentas.ejecutar(
        "INSERT INTO abasto.alerta_plataforma (empresa_id, tipo, detalle, abierta_en) "
        "VALUES (NULL, 'tarea_detenida', %(d)s, now() - interval '1 day')",
        d=json.dumps(detalle),
    )
    cuentas.ejecutar(
        "UPDATE abasto.alerta_plataforma SET estado = 'atendida', atendida_en = now(), nota = 'Se resolvió sola' "
        "WHERE tipo = 'tarea_detenida'"
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.alerta_plataforma (empresa_id, tipo, detalle) VALUES (NULL, 'tarea_detenida', %(d)s)",
        d=json.dumps(detalle),
    )

    datos = cuentas.cliente.get("/api/v1/plataforma/tareas", headers=cab).json()
    assert datos["trabajador"]["activo"] is True
    por_nombre = {t["nombre"]: t for t in datos["tareas"]}
    conectores = por_nombre["conectores.sincronizar"]
    assert (conectores["texto"], conectores["cada_minutos"]) == ("Sincronización de los conectores", 5)
    assert conectores["ultimo_exito_en"] is not None and conectores["ultima_falla_en"] is not None
    assert por_nombre["correo.diario"]["en_curso_desde"] is not None
    [detenida] = datos["alerta"]["detenidas"]
    assert detenida == {
        "tarea": "abastin.revision_diaria",
        "texto": "Revisión diaria de Abastín",
        "motivo": "sin_correr",
        "motivo_texto": catalogo.MOTIVOS["sin_correr"],
        "desde": "2026-11-27T10:00:00Z",
        "minutos": 40,
    }
    [anterior] = datos["anteriores"]
    assert (anterior["nota"], anterior["tareas"]) == ("Se resolvió sola", ["Revisión diaria de Abastín"])


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-006.CA1")
def test_una_persona_de_empresa_no_ve_las_tareas(cuentas: Any) -> None:
    ana = cuentas.persona("ana.tareas@abasto.test", "Ana")
    empresa = cuentas.empresa(ana, "Ferretería Tareas")
    r = cuentas.cliente.get("/api/v1/plataforma/tareas", headers=cuentas.cabeceras(ana, empresa, con_clave=False))
    assert r.status_code in (403, 404), r.text
