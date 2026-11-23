"""Entrega, después de confirmar, de los avisos de aprobación que armó `compras.aprobacion.preparar_avisos` (05 §3.15.2).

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


_TRAS_APROBAR = {
    "correo": "se la envío al proveedor por correo",
    "whatsapp": "se la envío al proveedor por WhatsApp",
    "portal": "queda lista para cargarla en el portal del proveedor",
}


def texto_del_aviso(aviso: Aviso, enlace: str) -> str:
    """Abasto calculó la OC; Abastín la trae. Lo que pasa al aprobar depende del canal del proveedor (el portal no se envía)."""
    despues = _TRAS_APROBAR.get(aviso.canal_proveedor, _TRAS_APROBAR["correo"])
    return (
        f"Hola {aviso.nombre}, soy Abastín. Abasto calculó la OC N° {aviso.numero} a {aviso.proveedor} por "
        f"{aviso.monto_texto} y te la traigo. "
        f"Responde «dale» para aprobarla y {despues}, o «no» para descartarla (si lo escribes, agrega el número: "
        f"«dale {aviso.numero}» o «no {aviso.numero}»). En la app: {enlace}"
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
                        asunto=f"Abastín: ¿apruebas la OC N° {aviso.numero} a {aviso.proveedor}?",
                        texto=texto,
                        html=(
                            f"<p>{escape(texto.rsplit(': ', 1)[0])}.</p>"
                            f'<p><a href="{escape(enlace)}">Revisar y responder «dale»</a></p>'
                        ),
                        enlaces=(enlace,),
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
    """Los avisos de Abastín al dueño sobre sus OC (proveedor confirmó, despachó, se atrasó o hay que cargar en el portal)."""
    salidos = 0
    for aviso in avisos:
        enlace = enlace_de_orden(web_url_base, aviso.orden_id)
        texto = f"Hola {aviso.nombre}, soy Abastín. {aviso.texto} Ver la orden: {enlace}"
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
                f"no salió el aviso de Abastín por {aviso.canal} ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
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
    """El mensaje matutino de Abastín por su canal, con el enlace para revisar y aprobar en «Abastín te trae»."""
    salidos = 0
    enlace = enlace_de_revision(web_url_base)
    for aviso in avisos:
        texto = f"{aviso.texto} Revisa y aprueba: {enlace}"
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
                await correo.enviar(
                    MensajeCorreo(
                        plantilla=PLANTILLA_MATUTINO,
                        destinatario=aviso.correo,
                        asunto="Abastín: lo que conviene pedir hoy",
                        texto=texto,
                        html=f'<p>{escape(aviso.texto)}</p><p><a href="{escape(enlace)}">Revisar y aprobar</a></p>',
                        enlaces=(enlace,),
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
