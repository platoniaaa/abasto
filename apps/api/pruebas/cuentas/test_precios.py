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
    assert publico.json()["prueba_dias"] == 30  # los días que ofrece la bienvenida de /crear-empresa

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
