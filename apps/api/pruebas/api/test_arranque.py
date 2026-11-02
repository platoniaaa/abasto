"""Arranque de la API: la comprobación de rol y de revisión, el vigilante y la regla de revisión adelantada."""

from typing import Any

import pytest
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from utiles_api import cliente_de, dormir_falso

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.arranque import EstadoArranque, comprobar_arranque, vigilar_arranque
from abasto_api.bd.adaptador import ErrorBaseInalcanzable, ErrorRolIndebido, Motores
from abasto_api.bd.revision import cabeza_esperada, estado_de_revision
from abasto_api.config import Configuracion
from abasto_api.ubicaciones import RUTA_MIGRACIONES


@pytest.mark.criterio("RF-BD-027.CA5")
def test_base_inalcanzable_no_bota_la_api(config_puerto_cerrado: Configuracion, monkeypatch: pytest.MonkeyPatch) -> None:
    intervalos: list[int] = []

    async def vigilar_registrando(*args: Any, intervalo_segundos: int, **kwargs: Any) -> None:
        intervalos.append(intervalo_segundos)

    monkeypatch.setattr("abasto_api.aplicacion.vigilar_arranque", vigilar_registrando)
    with cliente_de(crear_aplicacion(config_puerto_cerrado)) as cliente:
        assert cliente.get("/api/v1/salud").status_code == 200
        r = cliente.get("/api/v1/salud/lista")
        assert (r.status_code, r.headers["Retry-After"], r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
            503,
            "30",
            "SERVICIO_NO_DISPONIBLE",
            {"servicio": "base"},
        )
    assert intervalos == [30]


@pytest.mark.cabeza_propia
async def test_vigilar_arranque_queda_lista_cuando_vuelve_la_base(motores_migrados: Motores) -> None:
    estado = EstadoArranque(lista=False, motivo="base inalcanzable")
    await vigilar_arranque(motores_migrados, estado, con_trabajador=False, intervalo_segundos=30, dormir=dormir_falso)
    assert estado.lista and estado.revision_bd == cabeza_esperada()


async def test_vigilar_arranque_reintenta_cada_intervalo_hasta_quedar_lista(
    motores_migrados: Motores, monkeypatch: pytest.MonkeyPatch
) -> None:
    llamadas: list[bool] = []
    esperas: list[float] = []

    async def comprobar_falso(_motores: Motores, estado: EstadoArranque, con_trabajador: bool) -> None:
        llamadas.append(con_trabajador)
        estado.lista = len(llamadas) == 3

    async def dormir_registrando(segundos: float) -> None:
        esperas.append(segundos)

    monkeypatch.setattr("abasto_api.arranque.comprobar_arranque", comprobar_falso)
    estado = EstadoArranque()
    await vigilar_arranque(motores_migrados, estado, con_trabajador=True, intervalo_segundos=30, dormir=dormir_registrando)
    assert (estado.lista, llamadas, esperas) == (True, [True, True, True], [30, 30, 30])


async def test_vigilar_arranque_no_hace_nada_si_ya_esta_lista(motores_migrados: Motores) -> None:
    estado = EstadoArranque(lista=True, revision_bd="x")

    async def no_debe_dormir(_segundos: float) -> None:
        raise AssertionError("no debía esperar")

    await vigilar_arranque(motores_migrados, estado, con_trabajador=False, intervalo_segundos=30, dormir=no_debe_dormir)
    assert estado == EstadoArranque(lista=True, revision_bd="x")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
def test_rol_equivocado_no_arranca(config_api_con_rol_worker: Configuracion) -> None:
    with pytest.raises(ErrorRolIndebido), cliente_de(crear_aplicacion(config_api_con_rol_worker)):
        pass


async def test_comprobar_arranque_con_base_inalcanzable_deja_el_motivo(
    motores_migrados: Motores, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def inalcanzable(*_args: Any, **_kwargs: Any) -> None:
        raise ErrorBaseInalcanzable("sin respuesta")

    monkeypatch.setattr("abasto_api.arranque.verificar_rol", inalcanzable)
    estado = EstadoArranque(lista=True)
    await comprobar_arranque(motores_migrados, estado, con_trabajador=False)
    assert (estado.lista, estado.motivo) == (False, "base inalcanzable")


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA5")
def test_base_atrasada_deja_el_motivo(cliente_atrasado: TestClient) -> None:
    estado = cliente_atrasado.app.state.arranque  # type: ignore[attr-defined]
    assert (estado.lista, estado.motivo) == (False, "base atrasada")


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-012.CA7")
def test_base_adelantada_deja_la_api_lista(cliente_adelantado: TestClient) -> None:
    estado = cliente_adelantado.app.state.arranque  # type: ignore[attr-defined]
    assert (estado.lista, estado.motivo, estado.revision_bd) == (True, None, "ffffffffffff")


@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-027.CA5")
def test_estado_de_revision_igual_a_la_cabeza_es_al_dia() -> None:
    assert estado_de_revision(cabeza_esperada()) == "al_dia"


@pytest.mark.criterio("RF-BD-027.CA5")
def test_estado_de_revision_sin_revision_o_conocida_anterior_es_atrasada() -> None:
    cabeza = ScriptDirectory(str(RUTA_MIGRACIONES)).get_revision(cabeza_esperada())
    assert cabeza is not None and isinstance(cabeza.down_revision, str)
    assert estado_de_revision(None) == "atrasada"
    assert estado_de_revision(cabeza.down_revision) == "atrasada"


@pytest.mark.criterio("RF-BD-027.CA5", "RF-ARQ-012.CA7")
def test_estado_de_revision_desconocida_es_adelantada() -> None:
    assert estado_de_revision("ffffffffffff") == "adelantada"
