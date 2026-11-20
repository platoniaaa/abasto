"""El adaptador de Resend contra un Resend simulado (B10): nada sale a internet."""

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from abasto_api.correo.adaptador import crear_adaptador_correo
from abasto_api.correo.buzon import BuzonArchivos
from abasto_api.correo.mensaje import (
    Adjunto,
    ErrorEnvioPermanente,
    ErrorEnvioTemporal,
    ErrorProveedorNoDisponible,
    MensajeCorreo,
)
from abasto_api.correo.opciones import OpcionesCorreo
from abasto_api.correo.resend import CorreoResend

CLAVE = SecretStr("re_simulada_no_real")
REMITENTE = "Abasto <no-responder@abasto.test>"


def _mensaje(destinatario: str = "ana@abasto.test", **cambios: Any) -> MensajeCorreo:
    base: dict[str, Any] = {
        "plantilla": "invitacion",
        "destinatario": destinatario,
        "asunto": "Hola",
        "texto": "Hola",
        "html": "<p>Hola</p>",
    }
    return MensajeCorreo(**(base | cambios))


def _simulado(estado: int, cuerpo: dict[str, Any], vistas: list[httpx.Request]) -> httpx.MockTransport:
    def responder(peticion: httpx.Request) -> httpx.Response:
        vistas.append(peticion)
        return httpx.Response(estado, json=cuerpo)

    return httpx.MockTransport(responder)


def _opciones(ambiente: str, proveedor: str, clave: SecretStr | None = CLAVE) -> OpcionesCorreo:
    return OpcionesCorreo(ambiente, Path("."), "https://app.abasto.test", REMITENTE, clave, None, proveedor)


@pytest.mark.criterio("RF-ARQ-010.CA2")
async def test_envia_a_resend_con_clave_e_idempotencia() -> None:
    vistas: list[httpx.Request] = []
    adaptador = CorreoResend(CLAVE, REMITENTE, "produccion", transporte=_simulado(200, {"id": "abc-123"}, vistas))
    resultado = await adaptador.enviar(
        _mensaje(
            "Cliente@Gmail.com",
            clave_idempotencia="envio-1",
            responder_a="compras@empresa.cl",
            adjuntos=(Adjunto("oc.pdf", "application/pdf", b"%PDF"),),
        )
    )
    assert resultado.estado == "enviado"
    assert resultado.proveedor_mensaje_id == "abc-123"
    (peticion,) = vistas
    assert peticion.headers["Authorization"] == "Bearer re_simulada_no_real"
    assert peticion.headers["Idempotency-Key"] == "envio-1"
    cuerpo = json.loads(peticion.content)
    assert cuerpo["to"] == ["cliente@gmail.com"]
    assert cuerpo["reply_to"] == "compras@empresa.cl"
    assert cuerpo["attachments"][0]["filename"] == "oc.pdf"


@pytest.mark.criterio("RF-ARQ-010.CA6")
async def test_en_pruebas_rige_la_lista_permitida() -> None:
    vistas: list[httpx.Request] = []
    adaptador = CorreoResend(CLAVE, REMITENTE, "pruebas", transporte=_simulado(200, {"id": "x"}, vistas))
    resultado = await adaptador.enviar(_mensaje("ana@gmail.com"))
    assert resultado.estado == "suprimido_en_pruebas"
    assert vistas == []


@pytest.mark.criterio("RF-ARQ-010.CA4")
async def test_errores_de_resend_sin_datos() -> None:
    casos: list[tuple[int, type[Exception]]] = [(429, ErrorEnvioTemporal), (503, ErrorEnvioTemporal), (422, ErrorEnvioPermanente)]
    for estado, error in casos:
        adaptador = CorreoResend(CLAVE, REMITENTE, "produccion", transporte=_simulado(estado, {"message": "ana@x.cl"}, []))
        with pytest.raises(error) as capturado:
            await adaptador.enviar(_mensaje())
        assert "ana@" not in str(capturado.value)
        assert str(capturado.value) == f"RESEND_{estado}"


@pytest.mark.criterio("RF-ARQ-010.CA2")
def test_fabrica_elige_por_ambiente_y_variable() -> None:
    assert isinstance(crear_adaptador_correo(_opciones("local", "resend")), BuzonArchivos)
    assert isinstance(crear_adaptador_correo(_opciones("produccion", "resend")), CorreoResend)
    with pytest.raises(ErrorProveedorNoDisponible):
        crear_adaptador_correo(_opciones("produccion", ""))
    with pytest.raises(ErrorProveedorNoDisponible):
        crear_adaptador_correo(_opciones("produccion", "resend", None))
