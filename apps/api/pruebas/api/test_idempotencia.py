"""Idempotencia de las rutas que crean algo o cambian un estado (07 RF-API-005; decisiones T9-3 y T9-4)."""

from datetime import timedelta
from uuid import uuid4

import pytest
from utiles_planes import ClienteC6, EmpresaC6, EntornoC6, InvitacionPendiente, ahora, contar, filas_de, insertar_clave
from utiles_rutas_c6 import VECES

from abasto_api.idempotencia import hash_de_solicitud

CONTADOR = "/api/v1/pruebas_c6/contador"
FALLA = "/api/v1/pruebas_c6/contador_que_falla"


@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA1")
@pytest.mark.parametrize("clave", [None, "no-es-un-uuid"])
def test_sin_clave_o_clave_no_uuid_428(cliente_c6: ClienteC6, cab: dict[str, str], clave: str | None) -> None:
    r = cliente_c6.post(CONTADOR, json={}, headers=cab | ({"Idempotency-Key": clave} if clave else {}))
    assert (r.status_code, r.json()["error"]["codigo"]) == (428, "IDEMPOTENCIA_REQUERIDA")
    assert VECES == {}


@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA2")
def test_clave_nueva_ejecuta_y_queda_completada(cliente_c6: ClienteC6, cab: dict[str, str], entorno_c6: EntornoC6) -> None:
    clave = str(uuid4())
    r = cliente_c6.post(CONTADOR, json={"a": 1}, headers=cab | {"Idempotency-Key": clave})
    assert (r.status_code, r.json(), "Idempotency-Replayed" in r.headers) == (201, {"veces": 1}, False)
    fila = filas_de(
        entorno_c6.base,
        "SELECT estado, codigo_http, respuesta, metodo, ruta, vence_en - creado_en "
        "FROM abasto.clave_idempotencia WHERE clave = %s",
        clave,
    )[0]
    assert fila == ("completada", 201, {"veces": 1}, "POST", CONTADOR, timedelta(hours=24))


@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA3")
def test_repeticion_devuelve_lo_guardado_sin_repetir_el_efecto(cliente_c6: ClienteC6, cab: dict[str, str]) -> None:
    clave = str(uuid4())
    primera = cliente_c6.post(CONTADOR, json={"b": [2, 1], "a": 1}, headers=cab | {"Idempotency-Key": clave})
    segunda = cliente_c6.post(
        CONTADOR,
        content=b'{"a": 1, "b": [2, 1]}',
        headers=cab | {"Idempotency-Key": clave, "Content-Type": "application/json"},
    )
    assert (segunda.status_code, segunda.json(), segunda.headers["Idempotency-Replayed"]) == (201, primera.json(), "true")
    assert sum(VECES.values()) == 1
    k = str(uuid4())
    r = cliente_c6.post("/api/v1/pruebas_c6/invitaciones", json={"correo": "x@abasto.test"}, headers=cab | {"Idempotency-Key": k})
    repetida = cliente_c6.post(
        "/api/v1/pruebas_c6/invitaciones", json={"correo": "x@abasto.test"}, headers=cab | {"Idempotency-Key": k}
    )
    assert (repetida.status_code, repetida.headers["ETag"]) == (201, r.headers["ETag"])


@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA4")
@pytest.mark.parametrize(("ruta", "cuerpo"), [(FALLA, {"a": 1}), (CONTADOR, {"a": 2})])
def test_misma_clave_con_otra_ruta_u_otro_cuerpo_422(
    cliente_c6: ClienteC6, cab: dict[str, str], ruta: str, cuerpo: dict[str, int]
) -> None:
    clave = str(uuid4())
    assert cliente_c6.post(CONTADOR, json={"a": 1}, headers=cab | {"Idempotency-Key": clave}).status_code == 201
    r = cliente_c6.post(ruta, json=cuerpo, headers=cab | {"Idempotency-Key": clave})
    assert (r.status_code, r.json()["error"]["codigo"], sum(VECES.values())) == (422, "IDEMPOTENCIA_CONFLICTO", 1)


@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA4")
def test_clave_en_curso_409_con_retry_after(
    cliente_c6: ClienteC6, cab: dict[str, str], entorno_c6: EntornoC6, empresa_de_cab: EmpresaC6
) -> None:
    clave = str(uuid4())
    insertar_clave(
        entorno_c6.base,
        empresa_de_cab,
        empresa_de_cab.administradores[0],
        clave,
        estado="en_curso",
        ruta=CONTADOR,
        hash_cuerpo=hash_de_solicitud(b'{"a":1}', None),
    )
    r = cliente_c6.post(CONTADOR, json={"a": 1}, headers=cab | {"Idempotency-Key": clave})
    assert (r.status_code, r.json()["error"]["codigo"], r.headers["Retry-After"], VECES) == (
        409,
        "IDEMPOTENCIA_EN_CURSO",
        "30",
        {},
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA2")
def test_5xx_borra_la_clave_y_el_reintento_ejecuta(
    cliente_c6_sin_relanzar: ClienteC6, cab: dict[str, str], entorno_c6: EntornoC6
) -> None:
    clave = str(uuid4())
    assert cliente_c6_sin_relanzar.post(FALLA, json={}, headers=cab | {"Idempotency-Key": clave}).status_code == 500
    assert contar(entorno_c6.base, "SELECT count(*) FROM abasto.clave_idempotencia WHERE clave = %s", clave) == 0
    r = cliente_c6_sin_relanzar.post(FALLA, json={}, headers=cab | {"Idempotency-Key": clave})
    assert (r.status_code, "Idempotency-Replayed" in r.headers) == (201, False)


@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA6")
def test_clave_nueva_no_salta_el_control_de_estado(
    cliente_c6: ClienteC6, cab: dict[str, str], invitacion_pendiente: InvitacionPendiente
) -> None:
    ruta = f"/api/v1/pruebas_c6/invitaciones/{invitacion_pendiente.id}/revocar"
    assert cliente_c6.post(ruta, headers=cab | {"Idempotency-Key": str(uuid4()), "If-Match": '"1"'}).status_code == 200
    r = cliente_c6.post(ruta, headers=cab | {"Idempotency-Key": str(uuid4()), "If-Match": '"2"'})
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        409,
        "TRANSICION_NO_PERMITIDA",
        {"estado_actual": "revocada", "accion": "revocar"},
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA3")
def test_la_misma_clave_de_otro_usuario_no_choca(
    cliente_c6: ClienteC6, cab: dict[str, str], cab_otro_usuario: dict[str, str]
) -> None:
    clave = str(uuid4())
    assert cliente_c6.post(CONTADOR, json={}, headers=cab | {"Idempotency-Key": clave}).json() == {"veces": 1}
    r = cliente_c6.post(CONTADOR, json={}, headers=cab_otro_usuario | {"Idempotency-Key": clave})
    assert (r.status_code, r.json(), "Idempotency-Replayed" in r.headers) == (201, {"veces": 2}, False)


@pytest.mark.bd
@pytest.mark.criterio("RF-API-005.CA2")
def test_clave_vencida_se_trata_como_nueva(
    cliente_c6: ClienteC6, cab: dict[str, str], entorno_c6: EntornoC6, empresa_de_cab: EmpresaC6
) -> None:  # decisión T9-4; la purga es de B3
    clave = str(uuid4())
    insertar_clave(
        entorno_c6.base,
        empresa_de_cab,
        empresa_de_cab.administradores[0],
        clave,
        estado="completada",
        ruta=CONTADOR,
        hash_cuerpo=hash_de_solicitud(b"{}", None),
        vence_en=ahora() - timedelta(seconds=1),
    )
    assert cliente_c6.post(CONTADOR, json={}, headers=cab | {"Idempotency-Key": clave}).json() == {"veces": 1}
