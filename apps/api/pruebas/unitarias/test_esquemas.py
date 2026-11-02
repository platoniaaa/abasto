"""Convenciones de entrada y salida (07 RF-API-001.CA2 a CA5; 06 RF-SEG-003.CA2)."""

import json
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from abasto_api.claves import ClavesPlataforma
from abasto_api.errores import registrar_manejadores
from abasto_api.esquemas.base import ModeloEntrada, ModeloSalida, rechazar_parametros_de_contexto
from abasto_api.esquemas.tipos import Cantidad, Fraccion, Instante, MontoClp
from abasto_api.respuestas import respuesta_aceptada, respuesta_creada
from abasto_api.solicitud import MiddlewareSolicitud

UUID_X = "0b6f6c64-2f0d-4c43-8b3f-2f7d6b8c1a55"


class Linea(ModeloEntrada):
    rol: str | None = None


class Entrada(ModeloEntrada):
    en: Instante | None = None
    monto_clp: MontoClp | None = None
    cantidad: Cantidad | None = None
    lineas: list[Linea] = []


class Salida(ModeloSalida):
    en: Instante | None = None
    monto_clp: MontoClp | None = None
    cantidad: Cantidad | None = None


@pytest.fixture
def cliente() -> Iterator[TestClient]:
    app = FastAPI()
    app.add_middleware(MiddlewareSolicitud)
    registrar_manejadores(app, ClavesPlataforma.por_defecto())

    @app.post("/api/v1/pruebas_entrada", dependencies=[Depends(rechazar_parametros_de_contexto)])
    def recibir(cuerpo: Entrada) -> Salida:
        return Salida(en=cuerpo.en, monto_clp=cuerpo.monto_clp, cantidad=cuerpo.cantidad)

    @app.get("/api/v1/pruebas_entrada", dependencies=[Depends(rechazar_parametros_de_contexto)])
    def leer() -> Salida:
        return Salida()

    @app.get("/api/v1/plataforma/pruebas", dependencies=[Depends(rechazar_parametros_de_contexto)])
    def de_plataforma() -> Salida:
        return Salida()

    with TestClient(app) as cliente:
        yield cliente


@pytest.mark.criterio("RF-API-001.CA2", "RF-SEG-003.CA2")
@pytest.mark.parametrize(
    ("cuerpo", "campo"),
    [
        ({"empresa_id": UUID_X}, "empresa_id"),
        ({"lineas": [{"rol": "administrador"}]}, "lineas[0].rol"),
        ({"desconocido": 1}, "desconocido"),
    ],
)
def test_campos_no_permitidos(cliente, cuerpo: dict[str, Any], campo: str) -> None:
    r = cliente.post("/api/v1/pruebas_entrada", json=cuerpo)
    assert r.status_code == 422
    assert {"campo": campo, "codigo": "CAMPO_NO_PERMITIDO"}.items() <= r.json()["error"]["campos"][0].items()


@pytest.mark.criterio("RF-API-001.CA2")
def test_empresa_id_en_parametros(cliente) -> None:
    r = cliente.get(f"/api/v1/pruebas_entrada?empresa_id={UUID_X}")
    assert (r.status_code, r.json()["error"]["campos"][0]["codigo"]) == (422, "CAMPO_NO_PERMITIDO")


@pytest.mark.criterio("RF-API-001.CA2")
def test_las_rutas_de_plataforma_se_saltan_el_rechazo_de_parametros(cliente) -> None:
    assert cliente.get(f"/api/v1/plataforma/pruebas?empresa_id={UUID_X}").status_code == 200


@pytest.mark.criterio("RF-API-001.CA3")
def test_instantes_con_desfase_de_santiago(cliente) -> None:
    assert Salida(en=datetime(2026, 7, 1, 12, 0, tzinfo=UTC)).model_dump(mode="json")["en"] == "2026-07-01T08:00:00-04:00"
    assert Salida(en=datetime(2026, 10, 31, 17, 5, tzinfo=UTC)).model_dump(mode="json")["en"] == "2026-10-31T14:05:00-03:00"
    assert Entrada.model_validate({"en": "2026-10-31T17:05:00Z"}).en == datetime(2026, 10, 31, 17, 5, tzinfo=UTC)
    assert Entrada.model_validate({"en": "2026-10-31T19:05:00+02:00"}).en == datetime(2026, 10, 31, 17, 5, tzinfo=UTC)
    r = cliente.post("/api/v1/pruebas_entrada", json={"en": "2026-10-31T14:05:00"})
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["campos"][0]["codigo"]) == (
        422,
        "VALIDACION",
        "FORMATO_INVALIDO",
    )


@pytest.mark.criterio("RF-API-001.CA4")
def test_montos_como_numero() -> None:
    datos = json.loads(Salida(monto_clp=Decimal("1234.5600"), cantidad=Decimal("9999999999.9999")).model_dump_json())
    assert (datos["monto_clp"], datos["cantidad"]) == (1234.56, 9999999999.9999) and isinstance(datos["monto_clp"], float)
    assert '"monto_clp":1234.56' in Salida(monto_clp=Decimal("1234.5600")).model_dump_json()


@pytest.mark.criterio("RF-API-001.CA4")
@pytest.mark.parametrize(
    ("cuerpo", "campo"),
    [
        ({"cantidad": 1.23456}, "cantidad"),
        ({"monto_clp": "no es numero"}, "monto_clp"),
        ({"cantidad": 100000000000.0}, "cantidad"),
    ],
)
def test_cantidades_con_mas_de_4_decimales_o_demasiado_grandes_se_rechazan(cliente, cuerpo: dict[str, Any], campo: str) -> None:
    r = cliente.post("/api/v1/pruebas_entrada", json=cuerpo)
    assert (r.status_code, r.json()["error"]["campos"][0]["campo"]) == (422, campo)


@pytest.mark.criterio("RF-API-001.CA4")
def test_fraccion_y_dias_habiles_tienen_su_rango() -> None:
    from pydantic import TypeAdapter, ValidationError

    from abasto_api.esquemas.tipos import DiasHabiles

    assert TypeAdapter(Fraccion).validate_python("0.5") == Decimal("0.5")
    assert TypeAdapter(DiasHabiles).validate_python("0") == 0
    for valor in ("1.000001", "-0.1", "0.1234567"):
        with pytest.raises(ValidationError):
            TypeAdapter(Fraccion).validate_python(valor)
    with pytest.raises(ValidationError):
        TypeAdapter(DiasHabiles).validate_python("-1")


@pytest.mark.criterio("RF-API-001.CA5")
def test_creada_y_aceptada() -> None:
    assert (
        respuesta_creada(Salida(), "/api/v1/x/1").status_code,
        respuesta_creada(Salida(), "/api/v1/x/1").headers["Location"],
    ) == (
        201,
        "/api/v1/x/1",
    )
    assert respuesta_aceptada(Salida(), "/api/v1/x/1").status_code == 202
    assert respuesta_aceptada(Salida(), "/api/v1/x/1").headers["Location"] == "/api/v1/x/1"
