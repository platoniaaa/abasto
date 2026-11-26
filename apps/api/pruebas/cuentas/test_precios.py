"""Precios visibles de los planes (decisión del fundador del 18-11-2026; 01 §6.4): salen de `configuracion_plataforma`, se
muestran sin sesión y en /plan, y solo el fundador los cambia, auditado."""

from typing import Any

import pytest
from cuentas.test_ciclo_orden import _empresa

PRECIOS = {
    "una_sucursal": {"mensual_uf": 2, "puesta_en_marcha_uf": 0},
    "pago": {"mensual_uf": 4, "sucursal_adicional_uf": 1, "puesta_en_marcha_uf": 5, "puesta_en_marcha_gratis_anual": True},
    "corporativo": {"mensual_uf": None, "puesta_en_marcha_uf": 5},
    "transferencia_plazo_confirmacion_dias": 5,
    "motivo": "Ajuste de precios",
}

_CLAVES = "('precios_planes', 'transferencia_datos', 'transferencia_plazo_confirmacion_dias', 'enlace_agenda_externa')"


def _put(cuentas: Any, cuerpo: dict[str, Any], cab: dict[str, str]) -> Any:
    """`PUT /plataforma/precios` con el `If-Match` de la revisión vigente (lo que haría la web tras su GET)."""
    revision = cuentas.valor(f"SELECT count(*) FROM abasto.configuracion_plataforma WHERE clave IN {_CLAVES}")
    return cuentas.cliente.put("/api/v1/plataforma/precios", json=cuerpo, headers={**cab, "If-Match": f'"{revision}"'})


@pytest.mark.bd
def test_precios_desde_configuracion_y_solo_el_fundador_los_cambia(cuentas: Any) -> None:
    publico = cuentas.cliente.get("/api/v1/precios")
    assert publico.status_code == 200, publico.text
    planes = publico.json()["precios"]["planes"]
    assert (planes["una_sucursal"]["mensual_uf"], planes["pago"]["mensual_uf"], planes["pago"]["puesta_en_marcha_uf"]) == (
        2,
        4,
        5,
    )
    assert publico.json()["precios"]["iva_incluido"] is False
    assert "transferencia_datos" not in publico.json()
    assert publico.json()["prueba_dias"] is None  # Gratis para siempre (25-11-2026): ya no hay días de prueba

    _, cab = _empresa(cuentas, "Precios Uno", "precios1@abasto.test")
    assert _put(cuentas, PRECIOS, cab).status_code == 403

    fundador = cuentas.persona("fundador.precios@abasto.test", "Fundador", super_admin=True)
    cab_f = cuentas.cabeceras(fundador)
    nuevo = PRECIOS | {
        "una_sucursal": {"mensual_uf": 2.5, "puesta_en_marcha_uf": 0},
        "transferencia_datos": "Banco Prueba, cuenta corriente 123",
        "enlace_agenda": "https://agenda.abasto.test/fundador",
    }
    r = _put(cuentas, nuevo, cab_f)
    assert r.status_code == 200, r.text
    assert r.json()["precios"]["planes"]["una_sucursal"]["mensual_uf"] == 2.5
    assert r.json()["transferencia_datos"] == "Banco Prueba, cuenta corriente 123"
    # Rige al tiro en la portada y en /plan, sin tocar el código.
    assert cuentas.cliente.get("/api/v1/precios").json()["precios"]["planes"]["una_sucursal"]["mensual_uf"] == 2.5
    plan = cuentas.cliente.get("/api/v1/plan", headers=cab)
    assert plan.json()["precios"]["planes"]["una_sucursal"]["mensual_uf"] == 2.5
    assert plan.json()["enlace_agenda"] == "https://agenda.abasto.test/fundador"
    assert cuentas.valor("SELECT count(*) FROM abasto.auditoria WHERE accion = 'precios_planes.cambiados'") >= 1

    # Validaciones: enlace sin https y plazo fuera de rango.
    assert _put(cuentas, nuevo | {"enlace_agenda": "http://x"}, cab_f).status_code == 422
    malo = nuevo | {"transferencia_plazo_confirmacion_dias": 0}
    assert _put(cuentas, malo, cab_f).status_code == 422


@pytest.mark.bd
def test_auditoria_de_condiciones_completa_y_solo_si_cambian(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.precios2@abasto.test", "Fundador", super_admin=True)
    cab_f = cuentas.cabeceras(fundador)
    contar = "SELECT count(*) FROM abasto.auditoria WHERE accion = 'precios_planes.cambiados'"
    nuevo = PRECIOS | {"transferencia_datos": "Banco Uno, cuenta 1"}
    assert _put(cuentas, nuevo, cab_f).status_code == 200
    antes = cuentas.valor(contar)
    # Guardar sin cambios no deja entrada.
    assert _put(cuentas, nuevo, cab_f).status_code == 200
    assert cuentas.valor(contar) == antes
    # Cambiar solo la cuenta de transferencia queda en el antes y el después.
    otra = nuevo | {"transferencia_datos": "Banco Dos, cuenta 2"}
    assert _put(cuentas, otra, cab_f).status_code == 200
    assert cuentas.valor(contar) == antes + 1
    fila = cuentas.filas(
        "SELECT antes->>'transferencia_datos', despues->>'transferencia_datos' FROM abasto.auditoria "
        "WHERE accion = 'precios_planes.cambiados' ORDER BY instante DESC LIMIT 1"
    )[0]
    assert tuple(fila) == ("Banco Uno, cuenta 1", "Banco Dos, cuenta 2")


@pytest.mark.bd
def test_precios_exigen_if_match_vigente(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.precios3@abasto.test", "Fundador", super_admin=True)
    cab_f = cuentas.cabeceras(fundador)
    assert cuentas.cliente.put("/api/v1/plataforma/precios", json=PRECIOS, headers=cab_f).status_code == 428
    vista = cuentas.cliente.get("/api/v1/plataforma/precios", headers=cab_f)
    assert vista.headers.get("ETag") is None or vista.headers["ETag"] == f'"{vista.json()["revision"]}"'
    revision = vista.json()["revision"]
    cambio = PRECIOS | {"transferencia_datos": f"Banco If-Match {revision}"}
    r = cuentas.cliente.put("/api/v1/plataforma/precios", json=cambio, headers={**cab_f, "If-Match": f'"{revision}"'})
    assert r.status_code == 200, r.text
    assert r.json()["revision"] > revision
    # Otra persona guardó entre medio: la revisión vista ya no es la vigente.
    viejo = cuentas.cliente.put("/api/v1/plataforma/precios", json=PRECIOS, headers={**cab_f, "If-Match": f'"{revision}"'})
    assert viejo.status_code == 412
    assert viejo.json()["error"]["detalle"]["revision_actual"] == r.json()["revision"]


@pytest.mark.bd
def test_precios_publicos_sin_la_clave_de_dias_de_prueba(cuentas: Any) -> None:
    """Sin `prueba_dias` (o con algo que no es un número de días) la portada no se cae: el dato va en nulo."""
    cuentas.ejecutar("SET session_replication_role = replica")  # la tabla es de solo inserción
    cuentas.ejecutar("DELETE FROM abasto.configuracion_plataforma WHERE clave = 'prueba_dias'")
    cuentas.ejecutar("SET session_replication_role = origin")
    r = cuentas.cliente.get("/api/v1/precios")
    assert r.status_code == 200, r.text
    assert r.json()["prueba_dias"] is None
    assert r.json()["precios"]["planes"]["pago"]["mensual_uf"] == 4
    for malo in ("treinta", 0, True):
        cuentas.fijar_configuracion("prueba_dias", malo)
        r = cuentas.cliente.get("/api/v1/precios")
        assert (r.status_code, r.json()["prueba_dias"]) == (200, None), malo


CUENTA = {
    "banco": "Banco de Prueba",
    "tipo_cuenta": "Corriente",
    "numero": "000-12345-67",
    "titular": "Abasto Prueba SpA",
    "rut": "76.123.451-K",
    "correo": "pagos@abasto.test",
}


@pytest.mark.bd
def test_la_cuenta_de_transferencia_se_guarda_por_campo(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.cuenta@abasto.test", "Fundador", super_admin=True)
    cab_f = cuentas.cabeceras(fundador)
    r = _put(cuentas, PRECIOS | {"transferencia_cuenta": CUENTA}, cab_f)
    assert r.status_code == 200, r.text
    assert r.json()["transferencia_cuenta"] == CUENTA | {"rut": "76123451-K"}
    assert r.json()["transferencia_datos"] == (
        "Banco: Banco de Prueba\nTipo de cuenta: Corriente\nNúmero de cuenta: 000-12345-67\nTitular: Abasto Prueba SpA\n"
        "RUT: 76123451-K\nCorreo: pagos@abasto.test"
    )
    assert cuentas.valor("SELECT jsonb_typeof(app.configuracion_vigente('transferencia_datos'))") == "object"
    auditado = cuentas.valor(
        "SELECT despues->>'transferencia_datos' FROM abasto.auditoria WHERE accion = 'precios_planes.cambiados' "
        "ORDER BY instante DESC LIMIT 1"
    )
    assert "000-12345-67" in auditado and "Correo: [correo]" in auditado  # la auditoría no guarda correos
    publico = cuentas.cliente.get("/api/v1/precios")
    assert "transferencia_cuenta" not in publico.json() and "000-12345-67" not in publico.text
    # Otras indicaciones del fundador se guardan y las ve el cliente, con sus líneas.
    con_otros = {"banco": "Banco Dos", "numero": "123456", "otros": "  Avisa al transferir \r\n\n solo días hábiles  "}
    r = _put(cuentas, PRECIOS | {"transferencia_cuenta": con_otros}, cab_f)
    assert r.status_code == 200, r.text
    assert r.json()["transferencia_datos"].endswith("Número de cuenta: 123456\nAvisa al transferir\nsolo días hábiles")
    assert r.json()["transferencia_cuenta"]["otros"] == "Avisa al transferir\nsolo días hábiles"
    # Solo banco y número son obligatorios; lo demás se revisa si viene.
    minimo = {"banco": "Banco Dos", "numero": "123456"}
    r = _put(cuentas, PRECIOS | {"transferencia_cuenta": minimo}, cab_f)
    assert r.status_code == 200 and r.json()["transferencia_datos"] == "Banco: Banco Dos\nNúmero de cuenta: 123456"
    for malo in (
        {"banco": "Banco Dos"},
        {"numero": "123456"},
        minimo | {"numero": "corriente"},
        minimo | {"rut": "76.123.456-7"},
        minimo | {"correo": "no-es-correo"},
        minimo | {"banco": "   "},
    ):
        assert _put(cuentas, PRECIOS | {"transferencia_cuenta": malo}, cab_f).status_code == 422, malo
    # El texto de antes se sigue leyendo; las dos formas a la vez, no.
    r = _put(cuentas, PRECIOS | {"transferencia_datos": "Banco: Uno; Cuenta: 123"}, cab_f)
    assert r.status_code == 200 and r.json()["transferencia_datos"] == "Banco: Uno; Cuenta: 123"
    assert r.json()["transferencia_cuenta"] == {"banco": "Uno", "numero": "123"}
    r = _put(cuentas, PRECIOS | {"transferencia_datos": "Banco de antes, escribe a pagos@abasto.test"}, cab_f)
    assert r.status_code == 200, r.text
    r = _put(cuentas, PRECIOS | {"transferencia_datos": "Banco de antes, cuenta 1"}, cab_f)
    assert (r.json()["transferencia_datos"], r.json()["transferencia_cuenta"]) == ("Banco de antes, cuenta 1", None)
    assert _put(cuentas, PRECIOS | {"transferencia_datos": "x", "transferencia_cuenta": minimo}, cab_f).status_code == 422


@pytest.mark.bd
def test_no_se_borra_la_cuenta_con_transferencias_por_confirmar(cuentas: Any) -> None:
    fundador = cuentas.persona("fundador.borra@abasto.test", "Fundador", super_admin=True)
    cab_f = cuentas.cabeceras(fundador)
    con_cuenta = PRECIOS | {"transferencia_cuenta": CUENTA}
    assert _put(cuentas, con_cuenta, cab_f).status_code == 200
    _, cab = _empresa(cuentas, "Precios Borra", "precios.borra@abasto.test")
    empresa_id = cuentas.valor("SELECT id FROM abasto.empresa WHERE nombre_fantasia = 'Precios Borra'")
    cuentas.ejecutar(
        "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, plan_codigo, contacto_nombre, contacto_correo, "
        "periodicidad, activada_en, transferencia_confirmar_antes_de) VALUES (%(e)s, 'activo', 'desde_abasto', 'una_sucursal', "
        "'Ana', 'ana@abasto.test', 'mensual', now(), now() + interval '5 days')",
        e=empresa_id,
    )
    for sin_cuenta in (PRECIOS, PRECIOS | {"transferencia_datos": "Te la mando después"}):
        r = _put(cuentas, sin_cuenta, cab_f)
        assert (r.status_code, r.json()["error"]["codigo"]) == (409, "TRANSICION_NO_PERMITIDA"), r.text
        assert "por confirmar" in r.json()["error"]["mensaje"]
    # Un texto guardado, aunque no alcance, también lo ven los clientes: se conserva, pero no impide cambiar los precios.
    cuentas.ejecutar(
        "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
        "VALUES ('transferencia_datos', to_jsonb('Pregunta los datos por correo'::text), now(), 'prueba')"
    )
    assert _put(cuentas, PRECIOS, cab_f).status_code == 409
    igual = PRECIOS | {"transferencia_datos": "Pregunta los datos por correo", "transferencia_plazo_confirmacion_dias": 7}
    assert _put(cuentas, igual, cab_f).status_code == 200
    # El formulario manda los saltos de línea como CRLF: no es un cambio.
    cuentas.ejecutar(
        "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
        "VALUES ('transferencia_datos', to_jsonb(E'Pregunta los datos\\npor correo\\n'::text), now(), 'prueba')"
    )
    filas = "SELECT count(*) FROM abasto.configuracion_plataforma WHERE clave = 'transferencia_datos'"
    antes = cuentas.valor(filas)
    assert _put(cuentas, igual | {"transferencia_datos": "Pregunta los datos\r\npor correo"}, cab_f).status_code == 200
    assert cuentas.valor(filas) == antes
    # Cambiarla por otra cuenta, o cambiar los precios, sí se puede.
    assert _put(cuentas, PRECIOS | {"transferencia_cuenta": CUENTA | {"numero": "999"}}, cab_f).status_code == 200
    cuentas.ejecutar(
        "UPDATE abasto.solicitud_plan_pago SET transferencia_confirmada_en = now() WHERE empresa_id = %(e)s", e=empresa_id
    )
    r = _put(cuentas, PRECIOS, cab_f)
    assert r.status_code == 200 and r.json()["transferencia_datos"] is None
