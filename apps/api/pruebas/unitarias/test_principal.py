"""Arranque de uvicorn: sin registro de accesos de texto y sin la consulta de la petición en ninguna línea (06 RF-OPS-004.CA3)."""

import threading
import time
import urllib.request

import pytest
import uvicorn
from fastapi import FastAPI

from abasto_api.config import Configuracion
from abasto_api.principal import configuracion_de_servidor
from abasto_api.registros import configurar_registros


@pytest.mark.criterio("RF-OPS-004.CA3")
def test_uvicorn_sin_registro_de_accesos_ni_formato_propio() -> None:
    config = configuracion_de_servidor("abasto_api.aplicacion:crear_aplicacion", 8000)
    assert (config.access_log, config.log_config, config.proxy_headers, config.factory) == (False, None, True, True)


@pytest.mark.criterio("RF-OPS-004.CA3")
def test_la_consulta_no_queda_en_ninguna_linea_de_registro(
    config_pruebas: Configuracion, capsys: pytest.CaptureFixture[str]
) -> None:
    configurar_registros(config_pruebas)
    app = FastAPI()

    @app.get("/ping")
    def ping() -> dict[str, bool]:
        return {"ok": True}

    servidor = uvicorn.Server(configuracion_de_servidor(app, 0, host="127.0.0.1"))
    hilo = threading.Thread(target=servidor.run)
    hilo.start()
    try:
        limite = time.monotonic() + 15
        while not servidor.started and time.monotonic() < limite:
            time.sleep(0.05)
        assert servidor.started
        puerto = servidor.servers[0].sockets[0].getsockname()[1]
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/ping?correo=ana@abasto.test", timeout=10) as r:  # noqa: S310
            assert r.status == 200
    finally:
        servidor.should_exit = True
        hilo.join(timeout=15)
    salida = capsys.readouterr()
    assert salida.out.strip(), "uvicorn debería haber escrito sus líneas de arranque en JSON"
    for texto in (salida.out, salida.err):
        assert "ana@abasto.test" not in texto
        assert "correo" not in texto
        assert "GET /ping" not in texto
