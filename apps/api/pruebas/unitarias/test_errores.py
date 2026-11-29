"""Formato único de error (07 RF-API-003; 06 RF-SEG-018.CA5 y CA6, RF-ARQ-006.CA6)."""

from collections.abc import Iterator

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg import errors
from pydantic import BaseModel, Field

from abasto_api.bd.adaptador import fabrica_de_bucle
from abasto_api.claves import ClavesPlataforma
from abasto_api.errores.base_datos import traducir_error_bd
from abasto_api.errores.catalogo import ESTADO_HTTP, CodigoError
from abasto_api.errores.excepciones import ErrorAbasto
from abasto_api.errores.manejadores import registrar_manejadores
from abasto_api.solicitud import MiddlewareSolicitud

SOLICITUD = "6f1f9c3e-8a52-4d0e-9a3b-0c9d6d1b2f47"


class Linea(BaseModel):
    cantidad_unidades_compra: int = Field(gt=0)


class Lineas(BaseModel):
    lineas: list[Linea]


def _aplicacion() -> FastAPI:
    app = FastAPI()
    app.add_middleware(MiddlewareSolicitud)
    registrar_manejadores(app, ClavesPlataforma.por_defecto())

    @app.get("/prueba/no_encontrado")
    def no_encontrado() -> None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)

    @app.get("/prueba/de_otra_empresa")
    def de_otra_empresa() -> None:
        # Un id de otra empresa se responde igual que uno inexistente (07 RF-API-003.CA5).
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)

    @app.post("/prueba/lineas")
    def lineas(cuerpo: Lineas) -> None:
        return None

    @app.get("/prueba/explota")
    def explota() -> None:
        raise RuntimeError("SELECT * FROM abasto.plan")

    @app.get("/prueba/base_caida")
    def base_caida() -> None:
        raise psycopg.OperationalError("connection failed: abasto.plan")

    return app


@pytest.fixture
def cliente() -> Iterator[TestClient]:
    with TestClient(_aplicacion(), backend_options={"loop_factory": fabrica_de_bucle}) as c:
        yield c


@pytest.fixture
def cliente_sin_relanzar() -> Iterator[TestClient]:
    with TestClient(_aplicacion(), raise_server_exceptions=False, backend_options={"loop_factory": fabrica_de_bucle}) as c:
        yield c


@pytest.mark.criterio("RF-API-003.CA1")
def test_cuerpo_unico(cliente) -> None:
    r = cliente.get("/prueba/no_encontrado", headers={"X-Abasto-Solicitud": SOLICITUD})
    assert r.status_code == 404 and set(r.json()) == {"error"}
    assert set(r.json()["error"]) == {"codigo", "mensaje", "detalle", "campos", "traza_id"}
    assert r.json()["error"] == {
        "codigo": "NO_ENCONTRADO",
        "mensaje": "No encontramos lo que buscas.",
        "detalle": {},
        "campos": [],
        "traza_id": SOLICITUD,
    }


@pytest.mark.criterio("RF-API-003.CA3")
def test_validacion_con_ruta_json(cliente) -> None:
    r = cliente.post(
        "/prueba/lineas",
        json={"lineas": [{"cantidad_unidades_compra": 1}, {"cantidad_unidades_compra": 2}, {"cantidad_unidades_compra": -1}]},
    )
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "VALIDACION"
    assert {"campo": "lineas[2].cantidad_unidades_compra", "codigo": "DEBE_SER_POSITIVO"} == {
        k: r.json()["error"]["campos"][0][k] for k in ("campo", "codigo")
    }


@pytest.mark.criterio("RF-API-003.CA4", "RF-ARQ-006.CA6")
@pytest.mark.parametrize(
    ("clase", "estado", "codigo"),
    [
        (errors.UniqueViolation, 409, "CONFLICTO_UNICIDAD"),
        (errors.ForeignKeyViolation, 422, "REFERENCIA_INVALIDA"),
        (errors.CheckViolation, 422, "VALIDACION"),
        (errors.NumericValueOutOfRange, 422, "VALIDACION"),
        (errors.InsufficientPrivilege, 404, "NO_ENCONTRADO"),
        (errors.QueryCanceled, 503, "SERVICIO_NO_DISPONIBLE"),
        (errors.InternalError_, 500, "ERROR_INTERNO"),
    ],
)
def test_traduccion_por_sqlstate(clase, estado: int, codigo: str) -> None:
    error = traducir_error_bd(clase("texto con abasto.plan"))
    assert (ESTADO_HTTP[error.codigo], error.codigo.value) == (estado, codigo)


def test_solo_la_consulta_cancelada_dice_que_fue_por_tiempo() -> None:
    """Las pantallas de Stock, Ventas y Compras distinguen una consulta que se pasó del tiempo de una base que no responde."""
    assert traducir_error_bd(errors.QueryCanceled("x")).detalle == {"servicio": "base", "motivo": "tiempo"}
    assert traducir_error_bd(errors.AdminShutdown("x")).detalle == {"servicio": "base"}


@pytest.mark.parametrize("clase", [errors.DeadlockDetected, errors.SerializationFailure])
def test_dos_acciones_cruzadas_piden_intentar_de_nuevo_sin_alerta(clase) -> None:
    """Un deadlock o una falla de serialización no es un error interno: repetir la acción lo resuelve."""
    error = traducir_error_bd(clase("x"))
    assert (ESTADO_HTTP[error.codigo], error.codigo.value) == (503, "SERVICIO_NO_DISPONIBLE")
    assert error.detalle == {"servicio": "base", "motivo": "concurrencia"}
    assert "Inténtalo de nuevo" in str(error.mensaje)
    assert not error.alertar


def test_transicion_no_permitida() -> None:
    error = traducir_error_bd(errors.RaiseException("TRANSICION_NO_PERMITIDA: borrador → cerrada"))
    assert error.codigo is CodigoError.TRANSICION_NO_PERMITIDA


@pytest.mark.criterio("RF-BD-010.CA2")
def test_ultimo_administrador() -> None:
    error = traducir_error_bd(errors.RaiseException("ULTIMO_ADMINISTRADOR"))
    assert (error.codigo, ESTADO_HTTP[error.codigo]) == (CodigoError.ULTIMO_ADMINISTRADOR, 409)


@pytest.mark.criterio("RF-API-003.CA4")
def test_rls_alerta_al_monitoreo() -> None:
    assert traducir_error_bd(errors.InsufficientPrivilege("policy")).alertar is True


@pytest.mark.criterio("RF-API-003.CA2", "RF-SEG-018.CA5")
def test_error_interno_sin_detalles(cliente_sin_relanzar) -> None:
    r = cliente_sin_relanzar.get("/prueba/explota")  # lanza RuntimeError("SELECT * FROM abasto.plan")
    assert r.status_code == 500 and r.json()["error"]["codigo"] == "ERROR_INTERNO"
    assert not any(t in r.text for t in ("SELECT", "abasto.", "Traceback", "RuntimeError"))


@pytest.mark.criterio("RF-API-003.CA7")
def test_503_con_retry_after(cliente) -> None:
    r = cliente.get("/prueba/base_caida")
    assert (r.status_code, r.headers["Retry-After"], r.json()["error"]["detalle"]) == (503, "30", {"servicio": "base"})


@pytest.mark.criterio("RF-API-003.CA5", "RF-SEG-018.CA6")
def test_no_encontrado_nunca_403(cliente) -> None:
    assert cliente.get("/prueba/de_otra_empresa").status_code == 404


@pytest.mark.criterio("RF-API-003.CA1")
def test_respuestas_por_defecto_usan_el_formato_unico(cliente) -> None:
    assert cliente.get("/api/v1/no_existe").json()["error"]["codigo"] == "NO_ENCONTRADO"
    r = cliente.delete("/prueba/no_encontrado")
    assert (r.status_code, r.json()["error"]["codigo"]) == (404, "NO_ENCONTRADO")
    r = cliente.post("/prueba/lineas", content=b'{"lineas":', headers={"Content-Type": "application/json"})
    assert (r.status_code, r.json()["error"]["campos"][0]["codigo"]) == (422, "FORMATO_INVALIDO")
    assert "detail" not in r.json()
