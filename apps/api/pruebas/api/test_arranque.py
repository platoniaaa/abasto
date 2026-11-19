"""Arranque de la API: la comprobación de rol y de revisión, el vigilante y la regla de revisión adelantada."""

import asyncio
import functools
import logging
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
from alembic.script import ScriptDirectory
from fastapi import FastAPI
from fastapi.testclient import TestClient
from utiles_api import cliente_de, dormir_falso
from utiles_bd import motor_de

from abasto_api.aplicacion import (
    MOTIVO_ROL_INDEBIDO,
    _al_terminar_el_vigilante,
    _vigilar_y_releer_claves,
    crear_aplicacion,
    leer_claves,
)
from abasto_api.arranque import EstadoArranque, comprobar_arranque, vigilar_arranque
from abasto_api.bd.adaptador import (
    ESPERA_CONEXION_SEGUNDOS,
    ErrorBaseInalcanzable,
    ErrorRolIndebido,
    Motores,
    crear_motores,
    fabrica_de_bucle,
    verificar_rol,
)
from abasto_api.bd.revision import cabeza_esperada, estado_de_revision
from abasto_api.claves import ClavesPlataforma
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
@pytest.mark.cabeza_propia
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


@pytest.mark.criterio("RF-BD-027.CA5")
def test_arranque_con_base_inalcanzable_esta_acotado_por_el_connect_timeout(config_puerto_cerrado: Configuracion) -> None:
    """El lifespan hace hasta tres conexiones antes del `yield`; el tope es el `connect_timeout` por tres, no minutos."""
    inicio = time.monotonic()
    with cliente_de(crear_aplicacion(config_puerto_cerrado)) as cliente:
        duracion = time.monotonic() - inicio
        assert cliente.get("/api/v1/salud").status_code == 200
    assert duracion < 3 * ESPERA_CONEXION_SEGUNDOS + 5


async def test_claves_de_semilla_se_registran_cuando_la_base_no_responde(
    config_puerto_cerrado: Configuracion, caplog: pytest.LogCaptureFixture
) -> None:
    claves = ClavesPlataforma.por_defecto()
    motores = crear_motores(config_puerto_cerrado, claves)
    try:
        with caplog.at_level(logging.WARNING, logger="abasto_api.arranque"):
            vigentes = await leer_claves(motores, claves)
    finally:
        await motores.api.dispose()
        await motores.trabajador.dispose()
    assert vigentes == claves
    assert "rigen las de la semilla" in caplog.text


async def test_el_vigilante_vuelve_a_leer_las_claves_cuando_la_base_queda_lista(monkeypatch: pytest.MonkeyPatch) -> None:
    app = FastAPI()
    semilla = ClavesPlataforma.por_defecto()
    app.state.claves = semilla
    vigentes = semilla.con_valores({"api_reintento_despues_segundos": 99})
    estado = EstadoArranque(lista=False, motivo="base inalcanzable")

    async def vigilar_falso(*_args: Any, **_kwargs: Any) -> None:
        estado.lista = True

    async def leer_falso(_motores: Motores, _base: ClavesPlataforma) -> ClavesPlataforma:
        return vigentes

    monkeypatch.setattr("abasto_api.aplicacion.vigilar_arranque", vigilar_falso)
    monkeypatch.setattr("abasto_api.aplicacion.leer_claves", leer_falso)
    await _vigilar_y_releer_claves(app, cast(Motores, None), estado, False, 30)
    assert app.state.claves == vigentes


@pytest.mark.criterio("RF-ARQ-002.CA3")
def test_abasto_api_sirve_la_salud_en_el_puerto_indicado(config_puerto_cerrado: Configuracion, tmp_path: Path) -> None:
    """Arranca el punto de entrada `abasto-api` en un subproceso con `PORT` libre y consulta `/api/v1/salud`.

    Con otras líneas de `verificar_local` activas el arranque (importaciones, tres intentos de conexión) y las respuestas se
    demoran: el plazo de arranque y el de cada consulta son holgados, y la salida del subproceso queda en un archivo que el
    mensaje del `assert` muestra si algo falla.
    """
    with socket.socket() as sonda:
        sonda.bind(("127.0.0.1", 0))
        puerto = sonda.getsockname()[1]
    entorno = {
        **os.environ,
        "PORT": str(puerto),
        "ABASTO_AMBIENTE": "local",
        "ABASTO_VERSION": "prueba",
        "BD_API_URL": config_puerto_cerrado.bd_api_url.get_secret_value(),
        "BD_TRABAJADOR_URL": config_puerto_cerrado.bd_trabajador_url.get_secret_value(),
        "CURSOR_CLAVE_HMAC": config_puerto_cerrado.cursor_clave_hmac.get_secret_value(),
        "ABASTO_WEB_ORIGEN": config_puerto_cerrado.web_origen or "",
        "ABASTO_WEB_JWKS_URL": config_puerto_cerrado.web_jwks_url or "",
    }
    ejecutable = shutil.which("abasto-api", path=str(Path(sys.executable).parent))
    # Con el intérprete base de uv (infra/local/py.ps1) no hay script `abasto-api` junto a sys.executable: se llama la misma
    # función de entrada con ese intérprete, que hereda el PYTHONPATH del entorno.
    orden = [ejecutable] if ejecutable else [sys.executable, "-c", "from abasto_api.principal import iniciar_api; iniciar_api()"]
    salida = tmp_path / "abasto-api.log"
    with salida.open("wb") as archivo:
        proceso = subprocess.Popen(orden, env=entorno, stdout=archivo, stderr=subprocess.STDOUT)  # noqa: S603

    def log() -> str:
        return salida.read_text(encoding="utf-8", errors="replace")[-2000:]

    try:
        limite = time.monotonic() + 90
        respuesta = None
        while respuesta is None and time.monotonic() < limite:
            assert proceso.poll() is None, f"abasto-api terminó antes de servir: {log()}"
            try:
                respuesta = httpx.get(f"http://127.0.0.1:{puerto}/api/v1/salud", timeout=5)
            except httpx.TransportError:
                time.sleep(0.5)
        assert respuesta is not None and respuesta.status_code == 200, log()
        assert respuesta.json()["estado"] == "ok"
        assert httpx.get(f"http://127.0.0.1:{puerto}/api/v1/salud/lista", timeout=20).status_code == 503
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proceso.kill()


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
def test_rol_indebido_al_volver_la_base_apaga_la_api_y_cierra_las_rutas(
    config_puerto_cerrado: Configuracion, rol_con_sesion: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """La base no responde al arrancar; cuando vuelve, la conexión tiene un rol con BYPASSRLS: la API se apaga y, mientras
    tanto, toda ruta que no sea de salud contesta 503."""
    rol = rol_con_sesion("LOGIN BYPASSRLS")
    terminaciones: list[bool] = []

    async def comprobar_con_rol_que_salta_la_rls(*_args: Any, **_kwargs: Any) -> None:
        motor = motor_de(rol)
        try:
            await verificar_rol(motor, rol.nombre)
        finally:
            await motor.dispose()

    monkeypatch.setattr("abasto_api.arranque.comprobar_arranque", comprobar_con_rol_que_salta_la_rls)
    monkeypatch.setattr("abasto_api.aplicacion.vigilar_arranque", functools.partial(vigilar_arranque, dormir=dormir_falso))
    monkeypatch.setattr("abasto_api.aplicacion.terminar_proceso", lambda: terminaciones.append(True))
    app = crear_aplicacion(config_puerto_cerrado)

    @app.get("/api/v1/prueba/eco")
    async def eco() -> dict[str, str]:
        return {"eco": "si"}

    with cliente_de(app) as cliente:
        estado: EstadoArranque = app.state.arranque
        limite = time.monotonic() + 20
        while not (estado.motivo == MOTIVO_ROL_INDEBIDO and terminaciones) and time.monotonic() < limite:
            time.sleep(0.1)
        assert (estado.lista, estado.motivo, terminaciones) == (False, MOTIVO_ROL_INDEBIDO, [True])
        for ruta in ("/api/v1/prueba/eco", "/api/v1/no-existe"):
            r = cliente.get(ruta)
            assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
                503,
                "SERVICIO_NO_DISPONIBLE",
                {"servicio": "base"},
            ), ruta
            assert r.headers["Retry-After"] == "30" and r.headers["X-Abasto-Solicitud"], ruta
        assert cliente.get("/api/v1/salud").status_code == 200
        assert cliente.get("/api/v1/salud/lista").status_code == 503


def test_otra_falla_del_vigilante_no_apaga_la_api(monkeypatch: pytest.MonkeyPatch) -> None:
    terminaciones: list[bool] = []
    monkeypatch.setattr("abasto_api.aplicacion.terminar_proceso", lambda: terminaciones.append(True))
    monkeypatch.setattr("abasto_api.aplicacion.capturar_excepcion", lambda _error: None)

    async def falla() -> None:
        raise RuntimeError("otra cosa")

    async def correr() -> EstadoArranque:
        estado = EstadoArranque()
        tarea = asyncio.create_task(falla())
        await asyncio.wait({tarea})
        _al_terminar_el_vigilante(estado, tarea)
        return estado

    estado = asyncio.run(correr(), loop_factory=fabrica_de_bucle)
    assert (estado.lista, estado.motivo, terminaciones) == (False, "falla del arranque", [])


@pytest.mark.criterio("RF-BD-003.CA4")
def test_terminar_proceso_pide_apagado_ordenado_y_si_no_basta_sale_con_1() -> None:
    """Un proceso que atiende SIGTERM sin salir (un apagado que no termina) igual muere con código 1 al vencer el plazo."""
    guion = (
        "import signal, sys, time\n"
        "from abasto_api.aplicacion import terminar_proceso\n"
        "signal.signal(signal.SIGTERM, lambda *_: print('SIGTERM', flush=True))\n"
        "terminar_proceso(plazo_segundos=1)\n"
        "time.sleep(30)\n"
        "print('siguio vivo', flush=True)\n"
    )
    inicio = time.monotonic()
    resultado = subprocess.run(  # noqa: S603
        [sys.executable, "-c", guion], capture_output=True, text=True, timeout=60, check=False
    )
    assert (resultado.returncode, resultado.stdout.strip()) == (1, "SIGTERM")
    assert time.monotonic() - inicio < 25
