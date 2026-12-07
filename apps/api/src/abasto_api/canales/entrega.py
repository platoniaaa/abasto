"""Entrega, después de confirmar, de las preguntas de Abasto por orden (`compras.preguntas`, 05 §3.15.2 y RF-ABA-152).

Un aviso que no sale no cambia nada: la propuesta sigue en la bandeja de la app y se puede aprobar ahí. El error va al registro
con su tipo, nunca con el enlace ni el correo (06 RF-API-021.CA6).
"""

from collections.abc import Sequence
from html import escape
from typing import Any
from uuid import UUID

from abasto_api.abastin.matutino import AvisoMatutino
from abasto_api.canales import plantillas
from abasto_api.canales.mensajeria import CanalMensajeria, nuevo_mensaje
from abasto_api.compras.aprobacion import Aviso
from abasto_api.compras.proveedor_confirma import AvisoDueno
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.mensaje import MensajeCorreo
from abasto_api.registros import obtener_registrador

PLANTILLA_CORREO = "abastin_aprobacion"
PLANTILLA_NOVEDAD = "abastin_novedad_oc"


def enlace_de(web_url_base: str, token: str) -> str:
    return f"{web_url_base.rstrip('/')}/aprobar/{token}"


def enlace_ahora_no(web_url_base: str, token: str) -> str:
    """El enlace «Ahora no» de un solo uso de una pregunta (pide la sesión de la persona; el token no va a la API por la ruta)."""
    return f"{web_url_base.rstrip('/')}/ahora-no/{token}"


def enlace_ajustar(web_url_base: str, token: str) -> str:
    """«Quiero ajustarla» del correo: anota la respuesta con el enlace de un solo uso de la pregunta y abre el borrador."""
    return f"{web_url_base.rstrip('/')}/ajustar/{token}"


_TRAS_APROBAR = {
    "correo": "se la envío al proveedor por correo",
    "whatsapp": "se la envío al proveedor por WhatsApp",
    "portal": "queda lista para cargarla en el portal del proveedor",
}


TRAS_APROBAR_SIN_ENVIO = "queda aprobada y después la envías tú desde la orden"
TRAS_PEDIR_APROBACION = "le pido el «dale» a un Administrador"
BOTON_DALE = "Dale, envíala"
BOTON_DALE_SIN_ENVIO = "Dale, apruébala"
BOTON_DALE_COMPRADOR = "Dale, pídele el visto bueno a un Administrador"


def que_pasa_con_dale(aprueba: bool, envia: bool, canal_proveedor: str) -> str:
    """Lo que pasa de verdad con «dale»: quien no aprueba solo pide el visto bueno; sin envío (plan o portal) solo se aprueba."""
    if not aprueba:
        return TRAS_PEDIR_APROBACION
    if canal_proveedor == "portal":
        return _TRAS_APROBAR["portal"]
    if not envia:
        return TRAS_APROBAR_SIN_ENVIO
    return _TRAS_APROBAR.get(canal_proveedor, _TRAS_APROBAR["correo"])


def boton_dale(aprueba: bool, envia: bool) -> str:
    """El texto del enlace «Dale» del correo: el mismo criterio que el botón de la tarjeta de Inicio."""
    if not aprueba:
        return BOTON_DALE_COMPRADOR
    return BOTON_DALE if envia else BOTON_DALE_SIN_ENVIO


def texto_del_aviso(aviso: Aviso, enlace: str) -> str:
    """La pregunta de Abasto por una orden. Lo que pasa con «dale» depende de quién responde, del plan y del canal del
    proveedor (el portal no se envía)."""
    despues = que_pasa_con_dale(aviso.aprueba, aviso.envia, aviso.canal_proveedor)
    pregunta = aviso.texto_pregunta or f"¿Envío la OC N° {aviso.numero} a {aviso.proveedor} por {aviso.monto_texto}?"
    return (
        f"Hola {aviso.nombre}, soy Abasto. {pregunta} "
        f"Si respondes «dale», {despues}. Si hoy no, responde «ahora no» y no te vuelvo a preguntar hoy (si lo escribes, "
        f"agrega el número: «dale {aviso.numero}» o «ahora no {aviso.numero}»). En la app: {enlace}"
    )


async def entregar(
    avisos: Sequence[Aviso],
    empresa_id: UUID,
    web_url_base: str,
    correo: AdaptadorCorreo | None,
    whatsapp: CanalMensajeria | None,
) -> int:
    """Manda cada aviso por su canal y devuelve cuántos salieron."""
    salidos = 0
    for aviso in avisos:
        enlace = enlace_de(web_url_base, aviso.token)
        texto = texto_del_aviso(aviso, enlace)
        try:
            if aviso.canal in ("whatsapp", "teams") and whatsapp is not None:
                await whatsapp.enviar(
                    nuevo_mensaje(
                        empresa_id,
                        aviso.usuario_id,
                        aviso.nombre,
                        texto,
                        enlace,
                        aviso.orden_id,
                        aviso.canal,
                        aviso.destino,
                        aviso.referencia,
                        plantilla=plantillas.APROBACION_OC.nombre,
                        variables=(aviso.nombre, str(aviso.numero), aviso.proveedor, aviso.monto_texto),
                    )
                )
                salidos += 1
            elif aviso.canal == "correo" and correo is not None:
                await correo.enviar(
                    MensajeCorreo(
                        plantilla=PLANTILLA_CORREO,
                        destinatario=aviso.correo,
                        asunto=f"Abasto: ¿envío la orden a {aviso.proveedor}?",
                        texto=texto,
                        html=_html_pregunta(
                            aviso.texto_pregunta or texto.rsplit(": ", 1)[0], enlaces_pregunta(web_url_base, aviso)
                        ),
                        enlaces=tuple(e for _, e in enlaces_pregunta(web_url_base, aviso)),
                        entidad="orden_compra",
                        entidad_id=aviso.orden_id,
                        empresa_id=empresa_id,
                    )
                )
                salidos += 1
        except Exception as error:  # noqa: BLE001 -- el aviso es un atajo: la bandeja sigue sirviendo
            obtener_registrador("api").error(
                f"no salió el aviso de aprobación por {aviso.canal} ({type(error).__name__})",
                extra={"empresa_id": str(empresa_id)},
            )
    return salidos


def enlaces_pregunta(web_url_base: str, aviso: Any) -> list[tuple[str, str]]:
    """Las tres respuestas de una pregunta como enlaces: «Dale, envíala», «Quiero ajustarla» y «Ahora no».

    «Quiero ajustarla» y «Ahora no» usan el enlace de un solo uso de la pregunta: así la respuesta queda anotada y Abasto no
    vuelve a preguntar mañana como si nadie hubiera respondido. Sin ese enlace, «Quiero ajustarla» abre la orden.
    """
    lista = []
    if getattr(aviso, "token", None) or getattr(aviso, "token_aprobar", None):
        nombre = boton_dale(getattr(aviso, "aprueba", True), getattr(aviso, "envia", True))
        lista.append((nombre, enlace_de(web_url_base, getattr(aviso, "token", None) or aviso.token_aprobar)))
    if aviso.token_ahora_no:
        lista.append(("Quiero ajustarla", enlace_ajustar(web_url_base, aviso.token_ahora_no)))
        lista.append(("Ahora no", enlace_ahora_no(web_url_base, aviso.token_ahora_no)))
    else:
        lista.append(("Quiero ajustarla", enlace_de_orden(web_url_base, aviso.orden_id)))
    return lista


def _html_pregunta(pregunta: str, enlaces: Sequence[tuple[str, str]]) -> str:
    botones = " · ".join(f'<a href="{escape(url)}">{escape(nombre)}</a>' for nombre, url in enlaces)
    return f"<p>{escape(pregunta)}</p><p>{botones}</p>"


def variables_de_novedad(aviso: AvisoDueno, enlace: str) -> dict[str, Any]:
    """La plantilla de WhatsApp de un aviso al dueño: `abastin_orden_atrasada` si es un atraso; si no, `abastin_novedad_oc`."""
    if aviso.atraso is not None:
        numero, proveedor = aviso.atraso
        return {"plantilla": plantillas.ORDEN_ATRASADA.nombre, "variables": (aviso.nombre, str(numero), proveedor, enlace)}
    return {"plantilla": plantillas.NOVEDAD_OC.nombre, "variables": (aviso.nombre, aviso.texto, enlace)}


def enlace_de_orden(web_url_base: str, orden_id: UUID) -> str:
    return f"{web_url_base.rstrip('/')}/ordenes/{orden_id}"


async def entregar_al_dueno(
    avisos: Sequence[AvisoDueno],
    empresa_id: UUID,
    web_url_base: str,
    correo: AdaptadorCorreo | None,
    whatsapp: CanalMensajeria | None,
) -> int:
    """Los avisos de Abasto al dueño sobre sus OC (proveedor confirmó, despachó, se atrasó o hay que cargar en el portal)."""
    salidos = 0
    for aviso in avisos:
        enlace = enlace_de_orden(web_url_base, aviso.orden_id)
        texto = f"Hola {aviso.nombre}, soy Abasto. {aviso.texto} Ver la orden: {enlace}"
        try:
            if aviso.canal in ("whatsapp", "teams") and whatsapp is not None:
                await whatsapp.enviar(
                    nuevo_mensaje(
                        empresa_id,
                        aviso.usuario_id,
                        aviso.nombre,
                        texto,
                        enlace,
                        aviso.orden_id,
                        aviso.canal,
                        aviso.destino,
                        **variables_de_novedad(aviso, enlace),
                    )
                )
                salidos += 1
            elif aviso.canal == "correo" and correo is not None:
                await correo.enviar(
                    MensajeCorreo(
                        plantilla=PLANTILLA_NOVEDAD,
                        destinatario=aviso.correo,
                        asunto=aviso.asunto,
                        texto=texto,
                        html=f'<p>{escape(aviso.texto)}</p><p><a href="{escape(enlace)}">Ver la orden</a></p>',
                        enlaces=(enlace,),
                        entidad="orden_compra",
                        entidad_id=aviso.orden_id,
                        empresa_id=empresa_id,
                    )
                )
                salidos += 1
        except Exception as error:  # noqa: BLE001 -- el aviso es un atajo: la OC muestra el estado igual
            obtener_registrador("api").error(
                f"no salió el aviso de Abasto por {aviso.canal} ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
            )
    return salidos


PLANTILLA_MATUTINO = "abastin_matutino"


def enlace_de_revision(web_url_base: str) -> str:
    return f"{web_url_base.rstrip('/')}/abastin"


async def entregar_matutino(
    avisos: Sequence[AvisoMatutino],
    empresa_id: UUID,
    web_url_base: str,
    correo: AdaptadorCorreo | None,
    whatsapp: CanalMensajeria | None,
) -> int:
    """El mensaje de la mañana de Abasto por el canal de cada persona (05 RF-ABA-149 y 153).

    Por correo es un solo correo con todas las preguntas y, en cada una, sus enlaces «Dale, envíala», «Quiero ajustarla» y
    «Ahora no». Por WhatsApp o Teams es un solo mensaje (plantilla `abastin_resumen_matutino`) con todas las preguntas y cómo
    responder cada una por escrito («dale 12» o «ahora no 12», con el mismo aviso de un solo uso que los botones): a quien recibe
    este mensaje no le salen además las preguntas sueltas (05 RF-ABA-153, un mensaje de la mañana por persona y día).
    """
    salidos = 0
    enlace = enlace_de_revision(web_url_base)
    for aviso in avisos:
        texto = f"{aviso.texto} Revisa y responde: {enlace}"
        try:
            if aviso.canal in ("whatsapp", "teams") and whatsapp is not None:
                await whatsapp.enviar(
                    nuevo_mensaje(
                        empresa_id,
                        aviso.usuario_id,
                        aviso.nombre,
                        texto,
                        enlace,
                        None,
                        aviso.canal,
                        aviso.destino,
                        plantilla=plantillas.RESUMEN_MATUTINO.nombre,
                        variables=(aviso.nombre, aviso.cuerpo or aviso.texto, enlace),
                    )
                )
                salidos += 1
            elif aviso.canal == "correo" and correo is not None:
                bloques = [(p.texto, enlaces_pregunta(web_url_base, p)) for p in aviso.preguntas]
                todos = [url for _, lista in bloques for _, url in lista]
                html = (
                    "".join(_html_pregunta(pregunta, lista) for pregunta, lista in bloques)
                    if bloques
                    else f"<p>{escape(aviso.texto)}</p>"
                )
                await correo.enviar(
                    MensajeCorreo(
                        plantilla=PLANTILLA_MATUTINO,
                        destinatario=aviso.correo,
                        asunto="Abasto: tus órdenes de hoy" if bloques else "Abasto: lo que conviene pedir hoy",
                        texto=texto,
                        html=(f"<p>{escape(aviso.texto)}</p>" if bloques else "")
                        + html
                        + f'<p><a href="{escape(enlace)}">Abrir Abasto</a></p>',
                        enlaces=(*todos, enlace),
                        entidad="empresa",
                        entidad_id=empresa_id,
                        empresa_id=empresa_id,
                    )
                )
                salidos += 1
        except Exception as error:  # noqa: BLE001 -- el mensaje es un atajo: la tarjeta de Inicio sigue
            obtener_registrador("api").error(
                f"no salió el mensaje matutino por {aviso.canal} ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
            )
    return salidos
