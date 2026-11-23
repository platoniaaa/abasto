"""Remitente y «responder a» por tipo de correo (dominio `abastoapp.cl`)."""

import json
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from abasto_api.correo.mensaje import MensajeCorreo
from abasto_api.correo.opciones import opciones_de_correo
from abasto_api.correo.plantillas import PLANTILLAS
from abasto_api.correo.remitentes import CATEGORIA_DE_PLANTILLA, categoria_de, sanear_nombre
from abasto_api.correo.resend import CorreoResend, cuerpo_resend

CUENTA = "Abasto <avisos@abastoapp.cl>"
ESPERADO = {
    "cuenta": CUENTA,
    "abastin": "Abastín de Abasto <abastin@abastoapp.cl>",
    "facturacion": "Abasto <facturacion@abastoapp.cl>",
}


def _mensaje(plantilla: str, **cambios: Any) -> MensajeCorreo:
    base: dict[str, Any] = {"plantilla": plantilla, "destinatario": "ana@abasto.test", "asunto": "a", "texto": "t", "html": "h"}
    return MensajeCorreo(**(base | cambios))


def _remitentes(config_pruebas: Any):  # noqa: ANN202
    produccion = config_pruebas.model_copy(update={"ambiente": "local"})
    return opciones_de_correo(produccion, {"ABASTO_CORREO_REMITENTE": CUENTA}).remitentes


def test_catalogo_solo_nombra_plantillas_conocidas() -> None:
    otras = {"abastin_aprobacion", "abastin_novedad_oc", "abastin_matutino"}
    assert set(CATEGORIA_DE_PLANTILLA) - otras <= set(PLANTILLAS)


@pytest.mark.parametrize("plantilla", sorted(set(PLANTILLAS) | set(CATEGORIA_DE_PLANTILLA)))
def test_cada_plantilla_sale_con_su_remitente(config_pruebas: Any, plantilla: str) -> None:
    de, responder = _remitentes(config_pruebas).encabezados(_mensaje(plantilla, empresa_nombre="Fonda Ejemplo"))
    categoria = categoria_de(plantilla)
    if categoria == "pedidos":
        assert (de, responder) == ("Fonda Ejemplo vía Abasto <pedidos@abastoapp.cl>", None)
    else:
        assert (de, responder) == (ESPERADO[categoria], "soporte@abastoapp.cl")


def test_asignaciones_clave() -> None:
    assert [categoria_de(p) for p in ("verificacion", "recuperacion", "nuevo_dispositivo", "invitacion")] == ["cuenta"] * 4
    assert [categoria_de(p) for p in ("resumen_matutino", "aviso", "abastin_aprobacion")] == ["abastin"] * 3
    assert [categoria_de(p) for p in ("oc_proveedor", "oc_proveedor_con_enlace")] == ["pedidos"] * 2
    assert [categoria_de(p) for p in ("prueba_por_vencer", "pago_recibido", "recordatorio_pago")] == ["facturacion"] * 3


def test_pedidos_lleva_empresa_y_responde_al_comprador(config_pruebas: Any) -> None:
    mensaje = _mensaje("oc_proveedor", empresa_nombre="Fonda Ejemplo", responder_a="Compras@Restaurante-Ejemplo.cl")
    cuerpo = cuerpo_resend(mensaje, _remitentes(config_pruebas), "ana@abasto.test")
    assert cuerpo["from"] == "Fonda Ejemplo vía Abasto <pedidos@abastoapp.cl>"
    assert cuerpo["reply_to"] == "compras@restaurante-ejemplo.cl"


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [
        ('Ejemplo "SpA" <x@y.cl>', "Ejemplo SpA x y.cl"),
        ("Linea\r\nBcc: otro@x.cl", "Linea Bcc otro x.cl"),
        ("  ", ""),
    ],
)
def test_nombre_de_empresa_saneado(nombre: str, esperado: str) -> None:
    limpio = sanear_nombre(nombre)
    assert limpio == esperado
    assert not set(limpio) & set('"<>\r\n')


def test_sin_nombre_de_empresa_sale_como_abasto(config_pruebas: Any) -> None:
    de, _ = _remitentes(config_pruebas).encabezados(_mensaje("oc_proveedor", empresa_nombre='"<>"'))
    assert de == "Abasto <pedidos@abastoapp.cl>"


def test_variables_cambian_los_remitentes(config_pruebas: Any) -> None:
    local = config_pruebas.model_copy(update={"ambiente": "local"})
    r = opciones_de_correo(
        local,
        {
            "ABASTO_CORREO_REMITENTE_ABASTIN": "A <a@x.cl>",
            "ABASTO_CORREO_REMITENTE_FACTURACION": "F <f@x.cl>",
            "ABASTO_CORREO_PEDIDOS": "p@x.cl",
            "ABASTO_CORREO_RESPONDER_A": "s@x.cl",
        },
    ).remitentes
    assert (r.abastin, r.facturacion, r.pedidos, r.responder_a) == ("A <a@x.cl>", "F <f@x.cl>", "p@x.cl", "s@x.cl")


async def test_resend_usa_el_remitente_de_la_plantilla(config_pruebas: Any) -> None:
    vistas: list[httpx.Request] = []

    def responder(peticion: httpx.Request) -> httpx.Response:
        vistas.append(peticion)
        return httpx.Response(200, json={"id": "x"})

    adaptador = CorreoResend(
        SecretStr("re_x"), _remitentes(config_pruebas), "produccion", transporte=httpx.MockTransport(responder)
    )
    await adaptador.enviar(_mensaje("resumen_matutino"))
    assert json.loads(vistas[0].content)["from"] == ESPERADO["abastin"]
