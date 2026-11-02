"""Detalles del formato único de error que `test_errores.py` no recorre: traducción de Pydantic, plantillas y la cabecera."""

from collections.abc import Iterator
from decimal import Decimal
from typing import Literal
from uuid import UUID

import psycopg
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from psycopg import errors
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import TimeoutError as TiempoDePoolAgotado

from abasto_api.bd.adaptador import fabrica_de_bucle
from abasto_api.claves import ClavesPlataforma
from abasto_api.errores import (
    ESTADO_HTTP,
    CampoInvalido,
    CodigoCampo,
    CodigoError,
    ErrorAbasto,
    campo_de_ubicacion,
    cuerpo_de_error,
    registrar_manejadores,
    traducir_error_bd,
)
from abasto_api.errores.manejadores import campos_de_validacion
from abasto_api.solicitud import CABECERA_SOLICITUD, MiddlewareSolicitud, solicitud_o_nueva

SOLICITUD = "6f1f9c3e-8a52-4d0e-9a3b-0c9d6d1b2f47"


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cantidad: Decimal = Field(gt=0)
    minimo: int = Field(ge=0)
    tope: int = Field(le=10)
    sobre: int = Field(gt=5)
    modo: Literal["a", "b"]
    nombre: str


def _aplicacion() -> FastAPI:
    app = FastAPI()
    app.add_middleware(MiddlewareSolicitud)
    registrar_manejadores(app, ClavesPlataforma.por_defecto())

    @app.post("/prueba/entrada")
    def entrada(cuerpo: Entrada) -> None:
        return None

    @app.get("/prueba/consulta")
    def consulta(limite: int) -> None:
        return None

    @app.get("/prueba/http_413")
    def http_413() -> None:
        raise HTTPException(status_code=413)

    @app.get("/prueba/http_418")
    def http_418() -> None:
        raise HTTPException(status_code=418)

    @app.get("/prueba/conflicto")
    def conflicto() -> None:
        raise ErrorAbasto(
            CodigoError.CONFLICTO_UNICIDAD, mensaje="Ya existe un producto con ese código.", detalle={"restriccion": "x"}
        )

    @app.get("/prueba/reintento")
    def reintento() -> None:
        raise ErrorAbasto(CodigoError.SERVICIO_NO_DISPONIBLE, detalle={"servicio": "correo"}, reintentar_en_segundos=7)

    @app.get("/prueba/revienta")
    def revienta() -> None:
        raise RuntimeError("SELECT * FROM abasto.plan")

    @app.get("/prueba/pool")
    def pool() -> None:
        raise TiempoDePoolAgotado("QueuePool limit of size 10 overflow 0 reached")

    @app.get("/prueba/envuelto")
    def envuelto() -> None:
        raise DBAPIError("SELECT 1", None, errors.UniqueViolation("duplicate key"))

    return app


@pytest.fixture
def cliente() -> Iterator[TestClient]:
    with TestClient(_aplicacion(), backend_options={"loop_factory": fabrica_de_bucle}) as c:
        yield c


@pytest.fixture
def cliente_sin_relanzar() -> Iterator[TestClient]:
    with TestClient(_aplicacion(), raise_server_exceptions=False, backend_options={"loop_factory": fabrica_de_bucle}) as c:
        yield c


@pytest.mark.criterio("RF-API-003.CA3")
def test_campo_de_ubicacion() -> None:
    assert campo_de_ubicacion(("body", "lineas", 2, "cantidad_unidades_compra")) == "lineas[2].cantidad_unidades_compra"
    assert campo_de_ubicacion(("query", "limite")) == "limite"
    assert campo_de_ubicacion(("body", "a", "b", 0, 1)) == "a.b[0][1]"
    assert campo_de_ubicacion(("body",)) == "cuerpo"


@pytest.mark.criterio("RF-API-003.CA3")
def test_cada_tipo_de_pydantic_tiene_su_codigo_de_campo(cliente) -> None:
    r = cliente.post(
        "/prueba/entrada",
        json={"cantidad": 0, "minimo": -1, "tope": 11, "sobre": 3, "modo": "c", "nombre": 5, "otro": 1},
    )
    por_campo = {c["campo"]: c["codigo"] for c in r.json()["error"]["campos"]}
    assert por_campo == {
        "cantidad": "DEBE_SER_POSITIVO",
        "minimo": "DEBE_SER_POSITIVO",  # ge=0: el límite es 0, así que también cuenta (decisión del plan)
        "tope": "FUERA_DE_RANGO",
        "sobre": "FUERA_DE_RANGO",
        "modo": "VALOR_NO_PERMITIDO",
        "nombre": "FORMATO_INVALIDO",
        "otro": "CAMPO_NO_PERMITIDO",
    }


@pytest.mark.criterio("RF-API-003.CA3")
def test_faltantes_y_consulta(cliente) -> None:
    r = cliente.post("/prueba/entrada", json={})
    assert {c["codigo"] for c in r.json()["error"]["campos"]} == {"REQUERIDO"}
    r = cliente.get("/prueba/consulta", params={"limite": "x"})
    assert [(c["campo"], c["codigo"]) for c in r.json()["error"]["campos"]] == [("limite", "FORMATO_INVALIDO")]


@pytest.mark.criterio("RF-API-003.CA2", "RF-API-003.CA3")
def test_los_mensajes_de_campo_no_traen_datos_ni_ingles(cliente) -> None:
    r = cliente.post(
        "/prueba/entrada", json={"cantidad": "secreto-123", "minimo": 1, "tope": 1, "sobre": 9, "modo": "a", "nombre": "n"}
    )
    assert "secreto-123" not in r.text and "Input" not in r.text and "should" not in r.text
    assert all(c["mensaje"].endswith(".") for c in r.json()["error"]["campos"])


def test_los_codigos_de_campo_se_traducen_sin_pydantic() -> None:
    campos = campos_de_validacion(
        [
            {"type": "greater_than", "loc": ("body", "x"), "ctx": {"gt": 0}},
            {"type": "greater_than_equal", "loc": ("body", "x"), "ctx": {"ge": 0}},
            {"type": "greater_than_equal", "loc": ("body", "x"), "ctx": {"ge": 1}},
            {"type": "less_than", "loc": ("body", "x"), "ctx": {"lt": 0}},
            {"type": "enum", "loc": ("body", "x")},
            {"type": "campo_no_permitido", "loc": ("body", "x")},
            {"type": "timezone_aware", "loc": ("body", "x")},
            {"type": "json_invalid", "loc": ("body", 10)},
        ]
    )
    assert [(c.campo, c.codigo) for c in campos] == [
        ("x", CodigoCampo.DEBE_SER_POSITIVO),
        ("x", CodigoCampo.DEBE_SER_POSITIVO),
        ("x", CodigoCampo.FUERA_DE_RANGO),
        ("x", CodigoCampo.FUERA_DE_RANGO),
        ("x", CodigoCampo.VALOR_NO_PERMITIDO),
        ("x", CodigoCampo.CAMPO_NO_PERMITIDO),
        ("x", CodigoCampo.FORMATO_INVALIDO),
        ("cuerpo", CodigoCampo.FORMATO_INVALIDO),
    ]


@pytest.mark.criterio("RF-API-003.CA1")
def test_error_sin_mensaje_por_defecto_exige_mensaje() -> None:
    with pytest.raises(ValueError, match="CONFLICTO_UNICIDAD"):
        ErrorAbasto(CodigoError.CONFLICTO_UNICIDAD)
    assert ErrorAbasto(CodigoError.CONFLICTO_UNICIDAD, mensaje="Ya existe.").texto(SOLICITUD) == "Ya existe."


@pytest.mark.criterio("RF-API-003.CA1")
def test_plantillas_con_traza_y_detalle() -> None:
    assert (
        ErrorAbasto(CodigoError.ERROR_INTERNO).texto(SOLICITUD)
        == f"Algo falló de nuestro lado. Código de referencia: {SOLICITUD}."
    )
    assert (
        ErrorAbasto(CodigoError.ARCHIVO_DEMASIADO_GRANDE, detalle={"maximo_mb": 1}).texto("x")
        == "La solicitud supera el máximo de 1 MB."
    )
    with pytest.raises(ValueError, match="maximo_mb"):
        ErrorAbasto(CodigoError.ARCHIVO_DEMASIADO_GRANDE)


@pytest.mark.criterio("RF-API-003.CA7")
def test_un_503_exige_el_servicio() -> None:
    with pytest.raises(ValueError, match="servicio"):
        ErrorAbasto(CodigoError.SERVICIO_NO_DISPONIBLE)
    with pytest.raises(ValueError, match="servicio"):
        ErrorAbasto(CodigoError.SERVICIO_NO_DISPONIBLE, detalle={"servicio": "luz"})


@pytest.mark.criterio("RF-API-003.CA7")
def test_retry_after_propio_manda_sobre_el_de_plataforma(cliente) -> None:
    r = cliente.get("/prueba/reintento")
    assert (r.status_code, r.headers["Retry-After"], r.json()["error"]["detalle"]) == (503, "7", {"servicio": "correo"})


@pytest.mark.criterio("RF-API-003.CA1")
def test_un_error_con_mensaje_propio_y_detalle(cliente) -> None:
    r = cliente.get("/prueba/conflicto")
    assert (r.status_code, r.json()["error"]["mensaje"], r.json()["error"]["detalle"]) == (
        409,
        "Ya existe un producto con ese código.",
        {"restriccion": "x"},
    )


@pytest.mark.criterio("RF-API-003.CA1", "RF-SEG-018.CA4")
def test_413_de_starlette_usa_el_catalogo(cliente) -> None:
    r = cliente.get("/prueba/http_413")
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        413,
        "ARCHIVO_DEMASIADO_GRANDE",
        {"maximo_mb": 1},
    )
    assert r.json()["error"]["mensaje"] == "La solicitud supera el máximo de 1 MB."


@pytest.mark.criterio("RF-API-003.CA1", "RF-API-003.CA2")
def test_un_estado_http_sin_equivalente_es_error_interno(cliente) -> None:
    r = cliente.get("/prueba/http_418")
    assert (r.status_code, r.json()["error"]["codigo"]) == (500, "ERROR_INTERNO")


@pytest.mark.criterio("RF-API-003.CA4", "RF-API-003.CA7")
def test_error_de_pool_agotado_y_envoltorio_de_sqlalchemy(cliente) -> None:
    r = cliente.get("/prueba/pool")
    assert (r.status_code, r.headers["Retry-After"], r.json()["error"]["detalle"]) == (503, "30", {"servicio": "base"})
    r = cliente.get("/prueba/envuelto")
    assert (r.status_code, r.json()["error"]["codigo"]) == (409, "CONFLICTO_UNICIDAD")


@pytest.mark.criterio("RF-API-003.CA4")
def test_el_texto_de_la_base_no_decide_la_traduccion() -> None:
    # Un mensaje que dice TRANSICION_NO_PERMITIDA en un SQLSTATE que no es P0001 no cambia el código.
    assert traducir_error_bd(errors.CheckViolation("TRANSICION_NO_PERMITIDA")).codigo is CodigoError.VALIDACION
    assert traducir_error_bd(errors.RaiseException("otra cosa")).codigo is CodigoError.ERROR_INTERNO
    assert traducir_error_bd(ValueError("x")).codigo is CodigoError.ERROR_INTERNO
    assert traducir_error_bd(ValueError("x")).alertar is True


@pytest.mark.criterio("RF-API-003.CA4")
def test_conexion_perdida_es_503_de_la_base() -> None:
    for exc in (psycopg.OperationalError("connection refused"), errors.AdminShutdown("x"), errors.ConnectionFailure("x")):
        error = traducir_error_bd(exc)
        assert (ESTADO_HTTP[error.codigo], error.detalle) == (503, {"servicio": "base"})


@pytest.mark.criterio("RF-API-003.CA1")
def test_cuerpo_de_error_directo() -> None:
    campo = CampoInvalido(campo="a", codigo=CodigoCampo.REQUERIDO, mensaje="Este dato es obligatorio.")
    cuerpo = cuerpo_de_error(ErrorAbasto(CodigoError.VALIDACION, campos=[campo]), SOLICITUD)
    assert cuerpo == {
        "error": {
            "codigo": "VALIDACION",
            "mensaje": "Revisa los datos marcados.",
            "detalle": {},
            "campos": [{"campo": "a", "codigo": "REQUERIDO", "mensaje": "Este dato es obligatorio."}],
            "traza_id": SOLICITUD,
        }
    }


@pytest.mark.criterio("RF-API-003.CA1", "RF-SEG-018.CA5")
def test_cabecera_de_solicitud_en_toda_respuesta(cliente) -> None:
    assert (
        cliente.get("/prueba/conflicto", headers={CABECERA_SOLICITUD: SOLICITUD.upper()}).headers[CABECERA_SOLICITUD] == SOLICITUD
    )
    r = cliente.get("/prueba/conflicto", headers={CABECERA_SOLICITUD: "no-es-uuid"})
    assert UUID(r.headers[CABECERA_SOLICITUD]).version == 4 and r.json()["error"]["traza_id"] == r.headers[CABECERA_SOLICITUD]


@pytest.mark.criterio("RF-API-003.CA1", "RF-SEG-018.CA5")
def test_el_error_interno_lleva_el_id_de_la_solicitud(cliente_sin_relanzar) -> None:
    r = cliente_sin_relanzar.get("/prueba/revienta", headers={CABECERA_SOLICITUD: SOLICITUD})
    assert r.status_code == 500
    assert r.headers[CABECERA_SOLICITUD] == r.json()["error"]["traza_id"] == SOLICITUD
    assert SOLICITUD in r.json()["error"]["mensaje"]


def test_sin_middleware_la_traza_es_un_uuid_nuevo() -> None:
    assert UUID(solicitud_o_nueva()).version == 4
