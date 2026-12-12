"""Agenda propia de la reunión de puesta en marcha (01 RF-PLAT-074; decisión del fundador del 20-11-2026)."""

import asyncio
import inspect
import uuid
from typing import Any

import psycopg
import pytest
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

TODOS_LOS_DIAS = [{"dia_semana": d, "hora_inicio": "08:00", "hora_fin": "20:00"} for d in range(1, 8)]


def _rev(cuentas: Any, tabla: str, fila: Any) -> dict[str, str]:
    return {"If-Match": f'"{cuentas.valor(f"SELECT revision FROM abasto.{tabla} WHERE id = %(i)s", i=fila)}"'}  # noqa: S608


def _configurar(cuentas: Any, fundador: Any, **extra: Any) -> None:
    cab = cuentas.cabeceras(fundador, con_clave=False)
    actual = cuentas.cliente.get("/api/v1/plataforma/agenda", headers=cab).json()
    cuerpo = {
        "anticipacion_minima_horas": 0,
        "anticipacion_maxima_dias_corridos": 14,
        "cambio_hasta_horas": 12,
        "enlace_videollamada": "https://meet.example.test/abasto",
        "franjas": TODOS_LOS_DIAS,
        **extra,
    }
    r = cuentas.cliente.put("/api/v1/plataforma/agenda", json=cuerpo, headers={**cab, "If-Match": f'"{actual["revision"]}"'})
    assert r.status_code == 200, r.text


def _contratar(cuentas: Any, persona: Any, empresa: Any, plan: str = "pago") -> Any:
    cuerpo = {"plan_codigo": plan, "periodicidad": "mensual", "contacto_nombre": "Ana", "contacto_correo": persona.correo}
    r = cuentas.cliente.post("/api/v1/solicitudes_plan_pago/contratar", json=cuerpo, headers=cuentas.cabeceras(persona, empresa))
    assert r.status_code == 201, r.text
    return r.json()


def _libres(cuentas: Any, persona: Any, empresa: Any) -> list[str]:
    r = cuentas.cliente.get(
        "/api/v1/reunion_puesta_en_marcha/horarios", headers=cuentas.cabeceras(persona, empresa, con_clave=False)
    )
    assert r.status_code == 200, r.text
    return [h["inicia_en"] for h in r.json()["horarios"]]


def _agendar(cuentas: Any, persona: Any, empresa: Any, inicia_en: str, nombre: str = "Ana Prueba") -> Any:
    return cuentas.cliente.post(
        "/api/v1/reunion_puesta_en_marcha",
        json={"inicia_en": inicia_en, "persona_nombre": nombre},
        headers=cuentas.cabeceras(persona, empresa),
    )


@pytest.mark.bd
def test_agendar_choque_aislamiento_y_cancelacion(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.agenda@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana.agenda@abasto.test", "Ana")
    beto = cuentas.persona("beto.agenda@abasto.test", "Beto")
    a = cuentas.empresa(ana, "Ferretería Agenda A", plan="prueba")
    b = cuentas.empresa(beto, "Ferretería Agenda B", plan="prueba")
    _configurar(cuentas, fundador)

    # La fecha suelta de antes ya no sirve: dejaba la solicitud agendada sin reunión.
    r = cuentas.cliente.post(
        "/api/v1/solicitudes_plan_pago/contratar",
        json={
            "plan_codigo": "pago",
            "periodicidad": "mensual",
            "contacto_nombre": "Ana",
            "contacto_correo": ana.correo,
            "fecha_puesta_en_marcha": "2099-01-01",
        },
        headers=cuentas.cabeceras(ana, a),
    )
    assert r.status_code == 422
    hecha = _contratar(cuentas, ana, a)
    assert (hecha["estado"], hecha["reunion_pendiente"]) == ("solicitada", True)
    _contratar(cuentas, beto, b, "corporativo")
    estado = cuentas.cliente.get("/api/v1/reunion_puesta_en_marcha", headers=cuentas.cabeceras(ana, a, con_clave=False)).json()
    assert (estado["habilitada"], estado["pendiente_agendar"]) == (True, True)

    libres = _libres(cuentas, ana, a)
    elegido = libres[len(libres) // 2]
    assert elegido in _libres(cuentas, beto, b)
    r = _agendar(cuentas, ana, a, elegido)
    assert r.status_code == 201, r.text
    reunion = r.json()
    assert cuentas.valor("SELECT estado FROM abasto.solicitud_plan_pago WHERE id = %(i)s", i=hecha["id"]) == "llamada_agendada"
    # Otro cliente ya no lo ve libre, y si lo pide igual: 409.
    assert elegido not in _libres(cuentas, beto, b)
    r = _agendar(cuentas, beto, b, elegido)
    assert r.status_code == 409 and r.json()["error"]["codigo"] == "HORARIO_NO_DISPONIBLE"
    # Dos reservas a la vez: lo para la base aunque las dos pasen la lista de libres.
    with pytest.raises(psycopg.errors.ExclusionViolation):
        cuentas.ejecutar(
            "INSERT INTO abasto.reunion (empresa_id, solicitud_plan_pago_id, inicia_en, termina_en, bloqueo, persona_nombre, "
            "persona_correo) SELECT empresa_id, id, %(i)s::timestamptz, %(i)s::timestamptz + interval '45 minutes', "
            "tstzrange(%(i)s::timestamptz, %(i)s::timestamptz + interval '1 hour'), 'Beto', 'b@abasto.test' "
            "FROM abasto.solicitud_plan_pago WHERE empresa_id = %(e)s",
            i=elegido,
            e=b,
        )
    # B no ve ni toca la reunión de A.
    estado_b = cuentas.cliente.get("/api/v1/reunion_puesta_en_marcha", headers=cuentas.cabeceras(beto, b, con_clave=False)).json()
    assert estado_b["reunion"] is None
    r = cuentas.cliente.post(
        f"/api/v1/reunion_puesta_en_marcha/{reunion['id']}/cancelar",
        json={},
        headers={**cuentas.cabeceras(beto, b), "If-Match": f'"{reunion["revision"]}"'},
    )
    assert r.status_code == 404
    # Correo con .ics al cliente y al fundador.
    asuntos = [c for c in cuentas.correos() if "reunión de puesta en marcha" in c["asunto"]]
    assert {c["destinatario"] for c in asuntos} >= {ana.correo, fundador.correo}

    # Cancelar devuelve la solicitud a `solicitada`.
    r = cuentas.cliente.post(
        f"/api/v1/reunion_puesta_en_marcha/{reunion['id']}/cancelar",
        json={"motivo": "No puedo"},
        headers={**cuentas.cabeceras(ana, a), **_rev(cuentas, "reunion", reunion["id"])},
    )
    assert r.status_code == 204, r.text
    assert cuentas.valor("SELECT estado FROM abasto.solicitud_plan_pago WHERE id = %(i)s", i=hecha["id"]) == "solicitada"
    acciones = {f[0] for f in cuentas.filas("SELECT accion FROM abasto.auditoria WHERE entidad = 'reunion'")}
    assert {"reunion.agendada", "reunion.cancelada"} <= acciones


@pytest.mark.bd
def test_permisos_plazo_tope_y_recordatorio(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    fundador = cuentas.persona("fundador.agenda2@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana.agenda2@abasto.test", "Ana")
    compradora = cuentas.persona("compra.agenda2@abasto.test", "Compradora")
    encargado = cuentas.persona("encargado.agenda2@abasto.test", "Encargado")
    gratis = cuentas.persona("gratis.agenda2@abasto.test", "Gratis")
    a = cuentas.empresa(ana, "Ferretería Agenda C", plan="prueba")
    g = cuentas.empresa(gratis, "Ferretería Gratis", plan="gratis")
    cuentas.miembro(a, compradora, "comprador")
    cuentas.miembro(a, encargado, "encargado_sucursal", [cuentas.sucursal_principal(a)])
    _configurar(cuentas, fundador)
    _contratar(cuentas, ana, a)

    for persona in (compradora, encargado):
        r = cuentas.cliente.get(
            "/api/v1/reunion_puesta_en_marcha/horarios", headers=cuentas.cabeceras(persona, a, con_clave=False)
        )
        assert r.status_code == 403 and r.json()["error"]["codigo"] == "SIN_PERMISO"
    r = cuentas.cliente.get("/api/v1/reunion_puesta_en_marcha/horarios", headers=cuentas.cabeceras(gratis, g, con_clave=False))
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "FUNCION_NO_HABILITADA"
    assert (
        cuentas.cliente.get("/api/v1/reunion_puesta_en_marcha", headers=cuentas.cabeceras(gratis, g, con_clave=False)).json()[
            "habilitada"
        ]
        is False
    )

    libres = _libres(cuentas, ana, a)
    r = _agendar(cuentas, ana, a, libres[-1], nombre="Ana\rATTENDEE:mailto:x@y.test")
    assert r.status_code == 422  # sin caracteres de control en el nombre
    r = _agendar(cuentas, ana, a, libres[-1])
    assert r.status_code == 201, r.text
    reunion = r.json()

    def reprogramar(inicia_en: str) -> Any:
        return cuentas.cliente.post(
            f"/api/v1/reunion_puesta_en_marcha/{reunion['id']}/reprogramar",
            json={"inicia_en": inicia_en},
            headers={**cuentas.cabeceras(ana, a), **_rev(cuentas, "reunion", reunion["id"])},
        )

    # Tope de reprogramaciones.
    for i in range(3):
        r = reprogramar(libres[-2 - i])
        assert r.status_code == 200, r.text
    r = reprogramar(libres[-6])
    assert r.status_code == 409 and r.json()["error"]["codigo"] == "LIMITE_DE_CAMBIOS"

    # Dentro de las 12 horas: fuera de plazo. Ya van 6 cambios hoy (también los rechazados), el cupo diario de la reunión
    # (tercera vuelta, #17): esta parte mide el plazo, con un contador nuevo.
    from abasto_api.autenticacion.tasa import LimitadorTasa  # noqa: PLC0415

    monkeypatch.setattr(cuentas.cliente.app.state, "limitador", LimitadorTasa())
    cuentas.ejecutar(
        "UPDATE abasto.reunion SET secuencia = 0, inicia_en = now() + interval '5 hours', "
        "termina_en = now() + interval '6 hours', "
        "bloqueo = tstzrange(now() + interval '5 hours', now() + interval '7 hours') WHERE id = %(i)s",
        i=reunion["id"],
    )
    r = reprogramar(libres[-6])
    assert r.status_code == 409 and r.json()["error"]["codigo"] == "CAMBIO_FUERA_DE_PLAZO"

    # Recordatorio de 24 horas: una sola vez.
    from abasto_api.trabajos.agenda import mandar_recordatorios  # noqa: PLC0415

    url = cuentas.cliente.app.state.motores.trabajador.url.render_as_string(hide_password=False)

    async def pasada() -> int:
        motor = create_async_engine(url, poolclass=NullPool)  # el rol del trabajador, en el bucle de esta prueba
        try:
            return await mandar_recordatorios(motor, "prueba-agenda", None)
        finally:
            await motor.dispose()

    asyncio.run(pasada(), loop_factory=asyncio.SelectorEventLoop)
    assert cuentas.valor("SELECT recordatorio_enviado_en IS NOT NULL FROM abasto.reunion WHERE id = %(i)s", i=reunion["id"])
    marca = cuentas.valor("SELECT recordatorio_enviado_en FROM abasto.reunion WHERE id = %(i)s", i=reunion["id"])
    asyncio.run(pasada(), loop_factory=asyncio.SelectorEventLoop)
    assert cuentas.valor("SELECT recordatorio_enviado_en FROM abasto.reunion WHERE id = %(i)s", i=reunion["id"]) == marca

    # El fundador mueve sin plazo y lo ve en «Próximas reuniones».
    cab_f = cuentas.cabeceras(fundador, con_clave=False)
    lista = cuentas.cliente.get("/api/v1/plataforma/reuniones", headers=cab_f).json()
    assert any(f["id"] == reunion["id"] for f in lista)
    nuevos = cuentas.cliente.get(f"/api/v1/plataforma/reuniones/{reunion['id']}/horarios", headers=cab_f).json()["horarios"]
    r = cuentas.cliente.post(
        f"/api/v1/plataforma/reuniones/{reunion['id']}/reprogramar",
        json={"inicia_en": nuevos[-1]["inicia_en"], "motivo": "Lo pidió por teléfono"},
        headers={**cuentas.cabeceras(fundador), **_rev(cuentas, "reunion", reunion["id"])},
    )
    assert r.status_code == 204, r.text
    assert cuentas.valor("SELECT recordatorio_enviado_en FROM abasto.reunion WHERE id = %(i)s", i=reunion["id"]) is None


@pytest.mark.bd
def test_la_invitacion_va_solo_a_un_administrador_de_la_empresa(cuentas: Any) -> None:
    """Revisión #17: el correo de la invitación lo escribía el cliente; se mandaban invitaciones con la marca a cualquiera."""
    fundador = cuentas.persona("fundador.invita@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana.invita@abasto.test", "Ana")
    a = cuentas.empresa(ana, "Ferretería Invita", plan="prueba")
    _configurar(cuentas, fundador)
    _contratar(cuentas, ana, a)
    inicio = _libres(cuentas, ana, a)[0]
    r = cuentas.cliente.post(
        "/api/v1/reunion_puesta_en_marcha",
        json={"inicia_en": inicio, "persona_nombre": "Ana", "persona_correo": "victima@otra.test"},
        headers=cuentas.cabeceras(ana, a),
    )
    assert (r.status_code, r.json()["error"]["codigo"]) == (422, "VALIDACION"), r.text
    r = cuentas.cliente.post(
        "/api/v1/reunion_puesta_en_marcha",
        json={"inicia_en": inicio, "persona_nombre": "Ana", "persona_correo": ana.correo.upper()},
        headers=cuentas.cabeceras(ana, a),
    )
    assert r.status_code == 201, r.text
    assert cuentas.valor("SELECT persona_correo FROM abasto.reunion WHERE id = %(i)s", i=r.json()["id"]) == ana.correo


@pytest.mark.bd
def test_cambiar_la_reunion_tiene_limite_de_tasa(cuentas: Any) -> None:
    """Revisión #17: ninguna ruta de la reunión tenía límite, y cada una manda correos."""
    from abasto_api.rutas import agenda as rutas_agenda  # noqa: PLC0415

    dependencias = {
        ruta.path: [d.call for d in ruta.dependant.dependencies]  # type: ignore[attr-defined]
        for ruta in rutas_agenda.enrutador.routes
        if "POST" in getattr(ruta, "methods", set())
    }
    assert len(dependencias) == 3
    for llamadas in dependencias.values():
        claves = [
            inspect.getclosurevars(c).nonlocals.get("clave")
            for c in llamadas
            if getattr(c, "__qualname__", "").startswith("exigir_tasa")
        ]
        # Tercera vuelta (#17): su propia clave, no la de invitaciones del equipo.
        assert claves == ["tasa_reuniones_por_dia"]


@pytest.mark.bd
def test_la_reunion_tiene_su_propio_cupo_diario(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tercera vuelta (#17): el séptimo cambio del día responde 429, y el cupo de invitaciones del equipo no se toca."""
    from abasto_api.autenticacion.tasa import LimitadorTasa  # noqa: PLC0415

    limitador = LimitadorTasa()
    monkeypatch.setattr(cuentas.cliente.app.state, "limitador", limitador)
    ana = cuentas.persona("ana.cupo@abasto.test", "Ana")
    a = cuentas.empresa(ana, "Ferretería Cupo", plan="prueba")
    estados = [
        cuentas.cliente.post(
            f"/api/v1/reunion_puesta_en_marcha/{uuid.uuid4()}/cancelar", headers={**cuentas.cabeceras(ana, a), "If-Match": '"1"'}
        ).status_code
        for _ in range(7)
    ]
    assert 429 not in estados[:6] and estados[6] == 429, estados
    contadas = {clave for clave, _ in limitador._instantes}  # noqa: SLF001
    assert "tasa_reuniones_por_dia" in contadas and "tasa_invitaciones_por_dia" not in contadas


@pytest.mark.bd
def test_el_cambio_va_a_un_administrador_vigente(cuentas: Any) -> None:
    """Tercera vuelta (N13): si el invitado ya no es Administrador, reprogramar o cancelar no le manda el cambio a su correo."""
    fundador = cuentas.persona("fundador.vigente@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana.vigente@abasto.test", "Ana")
    beto = cuentas.persona("beto.vigente@abasto.test", "Beto")
    a = cuentas.empresa(ana, "Ferretería Vigente", plan="prueba")
    membresia_beto = cuentas.miembro(a, beto, "administrador")
    _configurar(cuentas, fundador)
    _contratar(cuentas, ana, a)
    libres = _libres(cuentas, ana, a)
    r = cuentas.cliente.post(
        "/api/v1/reunion_puesta_en_marcha",
        json={"inicia_en": libres[-1], "persona_nombre": "Beto", "persona_correo": beto.correo},
        headers=cuentas.cabeceras(ana, a),
    )
    assert r.status_code == 201, r.text
    reunion = r.json()["id"]
    correo = "SELECT persona_correo FROM abasto.reunion WHERE id = %(i)s"
    assert cuentas.valor(correo, i=reunion) == beto.correo

    # Beto deja de ser Administrador: Ana reprograma y el cambio le llega a ella.
    cuentas.ejecutar("UPDATE abasto.membresia SET rol = 'comprador' WHERE id = %(m)s", m=membresia_beto)
    r = cuentas.cliente.post(
        f"/api/v1/reunion_puesta_en_marcha/{reunion}/reprogramar",
        json={"inicia_en": libres[-2]},
        headers={**cuentas.cabeceras(ana, a), **_rev(cuentas, "reunion", reunion)},
    )
    assert r.status_code == 200, r.text
    assert cuentas.valor(correo, i=reunion) == ana.correo

    # Beto vuelve a ser Administrador y queda invitado; deja la empresa y el fundador cancela: va al Administrador que queda.
    cuentas.ejecutar("UPDATE abasto.membresia SET rol = 'administrador' WHERE id = %(m)s", m=membresia_beto)
    cuentas.ejecutar("UPDATE abasto.reunion SET persona_correo = %(c)s WHERE id = %(i)s", c=beto.correo, i=reunion)
    cuentas.ejecutar("UPDATE abasto.membresia SET estado = 'desactivada' WHERE id = %(m)s", m=membresia_beto)
    r = cuentas.cliente.post(
        f"/api/v1/plataforma/reuniones/{reunion}/cancelar",
        json={"motivo": "Lo pidió por teléfono"},
        headers={**cuentas.cabeceras(fundador), **_rev(cuentas, "reunion", reunion)},
    )
    assert r.status_code == 204, r.text
    assert cuentas.valor(correo, i=reunion) == ana.correo
    assert cuentas.valor("SELECT persona_nombre FROM abasto.reunion WHERE id = %(i)s", i=reunion) == "Ana"  # T46


@pytest.mark.bd
def test_el_recordatorio_de_24_horas_va_a_un_administrador_vigente(cuentas: Any) -> None:
    """Cuarta vuelta (N13 parcial): si nadie tocaba la reunión, el recordatorio salía al correo guardado al agendar."""
    from abasto_api.trabajos.agenda import mandar_recordatorios  # noqa: PLC0415

    fundador = cuentas.persona("fundador.recuerda@abasto.test", "Fundador", super_admin=True)
    ana = cuentas.persona("ana.recuerda@abasto.test", "Ana")
    beto = cuentas.persona("beto.recuerda@abasto.test", "Beto")
    a = cuentas.empresa(ana, "Ferretería Recuerda", plan="prueba")
    membresia_beto = cuentas.miembro(a, beto, "administrador")
    _configurar(cuentas, fundador)
    _contratar(cuentas, ana, a)
    libres = _libres(cuentas, ana, a)
    r = cuentas.cliente.post(
        "/api/v1/reunion_puesta_en_marcha",
        json={"inicia_en": libres[-1], "persona_nombre": "Beto", "persona_correo": beto.correo},
        headers=cuentas.cabeceras(ana, a),
    )
    assert r.status_code == 201, r.text
    reunion = r.json()["id"]
    cuentas.ejecutar("UPDATE abasto.membresia SET estado = 'desactivada' WHERE id = %(m)s", m=membresia_beto)
    cuentas.ejecutar(
        "UPDATE abasto.reunion SET inicia_en = now() + interval '5 hours', termina_en = now() + interval '6 hours', "
        "bloqueo = tstzrange(now() + interval '5 hours', now() + interval '7 hours') WHERE id = %(i)s",
        i=reunion,
    )
    url = cuentas.cliente.app.state.motores.trabajador.url.render_as_string(hide_password=False)

    async def pasada() -> int:
        motor = create_async_engine(url, poolclass=NullPool)
        try:
            return await mandar_recordatorios(motor, "prueba-recuerda", None)
        finally:
            await motor.dispose()

    asyncio.run(pasada(), loop_factory=asyncio.SelectorEventLoop)
    datos = "SELECT persona_correo, persona_nombre, recordatorio_enviado_en IS NOT NULL FROM abasto.reunion WHERE id = %(i)s"
    assert cuentas.fila(datos, i=reunion) == (ana.correo, "Ana", True)
