"""Un «dale» por WhatsApp no se pierde si la base falla al procesarlo: el reintento de Meta lo vuelve a procesar (revisión
12-12-2026 #47), sin base de datos."""

import asyncio
from typing import Any

import pytest

from abasto_api.canales import entrante, whatsapp_cloud
from abasto_api.rutas import canales_webhook


def test_el_reintento_de_meta_se_procesa_si_el_primer_intento_fallo(monkeypatch: pytest.MonkeyPatch) -> None:
    llamadas: list[str] = []

    async def procesar(_solicitud: Any, respuesta: entrante.Respuesta, _correo: Any) -> str:
        llamadas.append(respuesta.texto)
        if len(llamadas) == 1:
            raise ConnectionError("la base no respondió")
        return "aplicada"

    async def dentro_del_tope(*_: Any) -> bool:
        return True

    monkeypatch.setattr(entrante, "procesar", procesar)
    monkeypatch.setattr(canales_webhook, "_remitente_dentro_del_tope", dentro_del_tope)
    monkeypatch.setattr(canales_webhook, "_wamid_vistos", {})
    mensaje = whatsapp_cloud.MensajeEntrante(id="wamid.X1", numero="+56911111111", texto="dale 12", payload=None)

    async def correr() -> None:
        with pytest.raises(ConnectionError):
            await canales_webhook.procesar_whatsapp(None, [mensaje], None)  # type: ignore[arg-type]
        assert await canales_webhook.procesar_whatsapp(None, [mensaje], None) == {"recibidos": 1, "aplicados": 1}  # type: ignore[arg-type]
        # Ya procesado: un tercer envío del mismo wamid se salta.
        assert await canales_webhook.procesar_whatsapp(None, [mensaje], None) == {"recibidos": 1, "aplicados": 0}  # type: ignore[arg-type]

    asyncio.run(correr(), loop_factory=asyncio.SelectorEventLoop)
    assert llamadas == ["dale 12", "dale 12"]
