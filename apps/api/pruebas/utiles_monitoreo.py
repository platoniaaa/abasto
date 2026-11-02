"""Ayudantes de las pruebas de registros y monitoreo: cambian el transporte o `init` de Sentry para ver qué saldría."""

from typing import Any

import pytest
import sentry_sdk
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sentry_sdk.client import NonRecordingClient
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport

from abasto_api.bd.adaptador import fabrica_de_bucle
from abasto_api.config import Configuracion
from abasto_api.monitoreo import iniciar_monitoreo

DSN_DE_PRUEBA = "https://k@o1.ingest.us.sentry.io/1"
DSN_INALCANZABLE = "https://k@127.0.0.1:1/1"


class TransporteEnMemoria(Transport):
    """Transporte de Sentry que no envía nada: guarda en `eventos` los eventos de error que le entregan."""

    def __init__(self, eventos: list[dict[str, Any]]) -> None:
        super().__init__()
        self.eventos = eventos

    def capture_envelope(self, envelope: Envelope) -> None:
        for item in envelope.items:
            if item.type == "event" and item.payload.json is not None:
                self.eventos.append(item.payload.json)


class ClienteCapturado(TestClient):
    """`TestClient` cuyo Sentry entrega los eventos a la lista `eventos`."""

    eventos: list[dict[str, Any]]


def capturar_init(monkeypatch: pytest.MonkeyPatch, config: Configuracion) -> dict[str, Any]:
    """Cambia `sentry_sdk.init` por una función que guarda sus argumentos, llama a `iniciar_monitoreo` y los devuelve."""
    opciones: dict[str, Any] = {}
    monkeypatch.setattr(sentry_sdk, "init", lambda *args, **kwargs: opciones.update(kwargs))
    iniciar_monitoreo(config)
    return opciones


def iniciar_con_transporte_en_memoria(monkeypatch: pytest.MonkeyPatch, config: Configuracion) -> list[dict[str, Any]]:
    """Inicia el monitoreo de `config` con el SDK real, pero con un transporte que guarda los eventos en la lista devuelta."""
    eventos: list[dict[str, Any]] = []
    real = sentry_sdk.init

    def init_con_transporte(*args: Any, **kwargs: Any) -> None:
        real(*args, **kwargs, transport=TransporteEnMemoria(eventos))

    monkeypatch.setattr(sentry_sdk, "init", init_con_transporte)
    assert iniciar_monitoreo(config)
    return eventos


def apagar_sentry() -> None:
    """Deja el SDK sin cliente, para que una prueba no deje el monitoreo encendido a las siguientes."""
    sentry_sdk.get_client().close(timeout=0)
    sentry_sdk.get_global_scope().set_client(NonRecordingClient())


def cliente_sin_relanzar(app: FastAPI) -> ClienteCapturado:
    """Cliente con lifespan que responde el 500 en vez de relanzar la excepción en la prueba."""
    return ClienteCapturado(app, backend_options={"loop_factory": fabrica_de_bucle}, raise_server_exceptions=False)
