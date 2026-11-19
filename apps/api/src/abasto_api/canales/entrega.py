"""Entrega, después de confirmar, de los avisos de aprobación que armó `compras.aprobacion.preparar_avisos` (05 §3.15.2).

Un aviso que no sale no cambia nada: la propuesta sigue en la bandeja de la app y se puede aprobar ahí. El error va al registro
con su tipo, nunca con el enlace ni el correo (06 RF-API-021.CA6).
"""

from collections.abc import Sequence
from html import escape
from uuid import UUID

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


def texto_del_aviso(aviso: Aviso, enlace: str) -> str:
    return (
        f"Hola {aviso.nombre}, soy Abastin. Tengo lista la OC N° {aviso.numero} a {aviso.proveedor} por {aviso.monto_texto}. "
        f"Responde «dale» para aprobarla y la envío al proveedor, o «no» para descartarla: {enlace}"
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
            if aviso.canal == "whatsapp" and whatsapp is not None:
                await whatsapp.enviar(nuevo_mensaje(empresa_id, aviso.usuario_id, aviso.nombre, texto, enlace, aviso.orden_id))
                salidos += 1
            elif aviso.canal == "correo" and correo is not None:
                await correo.enviar(
                    MensajeCorreo(
                        plantilla=PLANTILLA_CORREO,
                        destinatario=aviso.correo,
                        asunto=f"Abastin: ¿apruebas la OC N° {aviso.numero} a {aviso.proveedor}?",
                        texto=texto,
                        html=(
                            f"<p>{escape(texto.rsplit(':', 1)[0])}.</p>"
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


def enlace_de_orden(web_url_base: str, orden_id: UUID) -> str:
    return f"{web_url_base.rstrip('/')}/ordenes/{orden_id}"


async def entregar_al_dueno(
    avisos: Sequence[AvisoDueno],
    empresa_id: UUID,
    web_url_base: str,
    correo: AdaptadorCorreo | None,
    whatsapp: CanalMensajeria | None,
) -> int:
    """Los avisos de Abastin al dueño sobre sus OC (proveedor confirmó, despachó, se atrasó o hay que cargar en el portal)."""
    salidos = 0
    for aviso in avisos:
        enlace = enlace_de_orden(web_url_base, aviso.orden_id)
        texto = f"Hola {aviso.nombre}, soy Abastin. {aviso.texto} Ver la orden: {enlace}"
        try:
            if aviso.canal == "whatsapp" and whatsapp is not None:
                await whatsapp.enviar(nuevo_mensaje(empresa_id, aviso.usuario_id, aviso.nombre, texto, enlace, aviso.orden_id))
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
                f"no salió el aviso de Abastin por {aviso.canal} ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
            )
    return salidos
