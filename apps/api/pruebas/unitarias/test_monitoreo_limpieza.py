"""Filtro de datos personales: los casos de enmascarado de `apps/web/src/lib/monitoreo.limpieza.test.ts` (06 RF-OPS-003.CA2)."""

import json
from typing import Any

import pytest

from abasto_api.monitoreo import limpiar_evento, limpiar_transaccion
from abasto_api.privacidad import enmascarar_texto
from abasto_api.registros import envolver_trabajo
from abasto_api.solicitud import ruta_de

SOLICITUD = "3f2a9c4e-1b7d-4e55-8a60-0d9c2f1b7a34"
USUARIO = "7c1d9e2a-3b44-4f6d-8e10-2a5b9c7d4e31"

ENMASCARADOS = [
    ("ana@abasto.test", "[correo]"),
    ("ana.perez+pedidos@sub.abasto.cl", "[correo]"),
    ("ana%40abasto.test", "[correo]"),
    ("12.345.678-5", "[rut]"),
    ("12345678-5", "[rut]"),
    ("1.234.567-4", "[rut]"),
    ("12.345.678-K", "[rut]"),
    ("12345678-k", "[rut]"),
    ("+56 9 1234 5678", "[telefono]"),
    ("+56912345678", "[telefono]"),
    ("+1 415 555 2671", "[telefono]"),
    ("+34-612-345-678", "[telefono]"),
    ("912345678", "[telefono]"),
    ("9 1234 5678", "[telefono]"),
    ("22 123 4567", "[telefono]"),
    ("(22) 123 4567", "[telefono]"),
    ("221234567", "[telefono]"),
    ("41 234 5678", "[telefono]"),
]

SIN_CAMBIOS = [
    SOLICITUD,
    "0123456789abcdef0123456789abcdef",
    "0123456789012345",
    "123456789012",
    "12345678-1234-4234-8234-123456789012",
    "2026-11-01T12:34:56.789Z",
    "2026-11-01 12:34:56",
    "1730419200.123",
    "16.4.2",
    "127.0.0.1:4010",
    "192.168.100.200",
    "Versión 9f8e7d6",
    "/_next/static/chunks/4bd1b696-409494caf8c83275.js",
    "Algo falló de nuestro lado. Código de referencia: 3f2a.",
    "usuario0001",
    "pedido de 150 unidades a 2.500 pesos",
]


@pytest.mark.criterio("RF-OPS-003.CA2")
@pytest.mark.parametrize(("valor", "mascara"), ENMASCARADOS)
def test_valor_con_forma_de_dato_personal_sale_enmascarado(valor: str, mascara: str) -> None:
    assert enmascarar_texto(valor) == mascara
    assert enmascarar_texto(f"fallo con {valor}, reintenta") == f"fallo con {mascara}, reintenta"


@pytest.mark.criterio("RF-OPS-003.CA2")
@pytest.mark.parametrize("texto", SIN_CAMBIOS)
def test_texto_sin_dato_personal_pasa_sin_cambios(texto: str) -> None:
    assert enmascarar_texto(texto) == texto


@pytest.mark.criterio("RF-OPS-003.CA2")
def test_consultas_y_fragmentos_de_direcciones_se_cortan() -> None:
    assert enmascarar_texto("https://web.test/clientes?nombre=Ana&x=1#seccion") == "https://web.test/clientes"
    assert enmascarar_texto("fetch https://api.test/v1/a?token=abc falló") == "fetch https://api.test/v1/a falló"
    assert enmascarar_texto("/clientes?nombre=Ana") == "/clientes"
    assert enmascarar_texto("¿listo? sí") == "¿listo? sí"


@pytest.mark.criterio("RF-OPS-003.CA2")
def test_mensaje_migas_contextos_y_etiquetas_sin_datos_personales() -> None:
    sucio: dict[str, Any] = {
        "message": "falló para ana@abasto.test, RUT 12.345.678-5, fono +56 9 1234 5678",
        "breadcrumbs": [{"category": "log", "message": "cliente 12345678-K ana@abasto.test", "timestamp": 1730419200.123}],
        "contexts": {"cliente": {"correo": "ana@abasto.test", "telefono": "912345678"}},
        "tags": {"ruta": "/clientes/12.345.678-5", "solicitud_id": SOLICITUD, "usuario_id": "ana"},
        "event_id": "0123456789abcdef0123456789abcdef",
    }
    limpio = limpiar_evento(sucio, {})
    assert limpio is not None
    assert limpio["message"] == "falló para [correo], RUT [rut], fono [telefono]"
    assert limpio["breadcrumbs"] == [{"category": "log", "message": "cliente [rut] [correo]", "timestamp": 1730419200.123}]
    assert limpio["contexts"] == {"cliente": {"correo": "[correo]", "telefono": "[telefono]"}}
    assert limpio["tags"] == {"ruta": "/clientes/[rut]", "solicitud_id": SOLICITUD}
    assert limpio["event_id"] == sucio["event_id"]
    assert sucio["message"].startswith("falló para ana@")  # no modifica el evento recibido


@pytest.mark.criterio("RF-OPS-003.CA2")
def test_texto_de_la_excepcion_sale_como_tipo_y_codigo_y_la_traza_se_conserva() -> None:
    marcos = [{"filename": "abasto_api/x.py", "function": "cargar", "lineno": 12, "in_app": True}]
    limpio = limpiar_evento(
        {
            "exception": {
                "values": [
                    {"type": "TypeError", "value": "x es None para ana@abasto.test", "stacktrace": {"frames": marcos}},
                    {"type": "ErrorAbasto", "value": "ACCESO_DENEGADO"},
                    {"type": "ValueError", "value": "no es un código ana@abasto.test"},
                    {"value": "sin tipo"},
                ]
            }
        },
        {},
    )
    assert limpio is not None
    valores = limpio["exception"]["values"]
    assert [v["value"] for v in valores] == ["TypeError", "ErrorAbasto [ACCESO_DENEGADO]", "ValueError", "Error"]
    assert valores[0]["stacktrace"]["frames"] == marcos
    assert "ana@abasto.test" not in json.dumps(limpio)


@pytest.mark.criterio("RF-OPS-003.CA2")
def test_user_y_etiquetas_solo_con_lo_permitido() -> None:
    etiquetas = {"usuario_id": USUARIO, "empresa_id": "e", "trabajo": "cargas.procesar", "ruta": "/api/v1/salud"}
    limpio = limpiar_evento(
        {"user": {"id": USUARIO, "email": "ana@abasto.test", "ip_address": "1.2.3.4"}, "tags": {**etiquetas, "otra": "x"}}, {}
    )
    assert limpio == {"user": {"id": USUARIO}, "tags": etiquetas}
    assert limpiar_evento({"user": {"id": "ana@abasto.test"}}, {}) == {}


@pytest.mark.criterio("RF-OPS-003.CA2")
def test_transaccion_sin_parametros_sql_ni_consulta() -> None:
    tramo = {
        "op": "db",
        "description": "SELECT 1",
        "data": {"db.params": ["ana@abasto.test"], "db.query.parameters": [1], "db.system": "postgresql"},
    }
    limpia = limpiar_transaccion(
        {
            "type": "transaction",
            "transaction": "/api/v1/clientes/12.345.678-5",
            "request": {"url": "https://x/a?b=ana@abasto.test", "method": "GET", "query_string": "b=1"},
            "spans": [tramo],
        },
        {},
    )
    assert limpia is not None
    assert limpia["transaction"] == "/api/v1/clientes/[rut]"
    assert limpia["request"] == {"url": "https://x/a", "method": "GET", "query_string": None}
    assert limpia["spans"][0]["data"] == {"db.system": "postgresql"}


@pytest.mark.criterio("RF-OPS-004.CA1")
def test_ruta_es_la_plantilla_con_el_prefijo_de_la_direccion() -> None:
    class Ruta:
        path = "/clientes/{cliente_id}"

    scope: Any = {"path": "/api/v1/clientes/12.345.678-5", "route": Ruta()}
    assert ruta_de(scope) == "/api/v1/clientes/{cliente_id}"
    assert ruta_de({"path": "/api/v1/12.345.678-5"}) == "(sin ruta)"


@pytest.mark.criterio("RF-OPS-004.CA3")
async def test_trabajo_que_falla_deja_su_linea_de_error(capturar_lineas: Any) -> None:
    @envolver_trabajo("prueba.falla")
    async def falla() -> None:
        raise RuntimeError("x")

    with pytest.raises(RuntimeError):
        await falla()
    assert [(item["nivel"], item["resultado"]) for item in capturar_lineas()] == [("info", None), ("error", "error")]
