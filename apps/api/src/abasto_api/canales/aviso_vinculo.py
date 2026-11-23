"""El correo `canal_vinculado`: la persona vinculó su WhatsApp o su Teams para los avisos de Abastín (B10 y proto/correos).

Sale con la plantilla base común (`correo.plantillas`), es esencial (sin baja) y lo disparan las vinculaciones reales de
`canales.personas`: el código de WhatsApp confirmado en la app (`POST /abastin/mis_canales/whatsapp/confirmar`) y el código de
Teams que la persona le escribe al bot (`canales.entrante`). Si no fue ella, lo ve y quita el canal en Abastín > Mis canales
(revisión de seguridad A1). El destino va enmascarado; nunca el número completo. Un correo que no sale no deshace el vínculo:
ya quedó auditado (`canal_persona.verificado`) y el error va al registro solo con su tipo (06 RF-API-021.CA6).
"""

from datetime import UTC, datetime
from typing import Final
from uuid import UUID

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.canales.personas import enmascarar, enmascarar_pendiente
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.mensaje import MensajeCorreo
from abasto_api.correo.opciones import WEB_URL_DEFECTO, opciones_de_correo
from abasto_api.correo.plantillas import renderizar, texto_de_instante
from abasto_api.registros import obtener_registrador

PLANTILLA: Final = "canal_vinculado"
NOMBRE_DEL_CANAL: Final = {"whatsapp": "WhatsApp", "teams": "Microsoft Teams"}

_PERSONA = text(
    "SELECT u.correo, coalesce(u.nombre, u.correo) AS nombre, c.destino, c.verificado_en FROM abasto.usuario u "
    "JOIN abasto.canal_persona c ON c.usuario_id = u.id AND c.empresa_id = app.empresa_actual() "
    "WHERE u.id = :u AND c.canal = :c AND u.eliminado_en IS NULL"
)


def web_de(solicitud: Request) -> str:
    """La web de los enlaces del correo; sin opciones de correo, la web por defecto (como `rutas.aprobacion_canal`)."""
    try:
        return opciones_de_correo(solicitud.app.state.config).web_url_base
    except Exception:  # noqa: BLE001 -- sin opciones de correo el enlace usa la web por defecto
        return WEB_URL_DEFECTO


async def leer_aviso(sesion: AsyncSession, usuario_id: UUID, canal: str, web_url_base: str) -> MensajeCorreo | None:
    """Arma el correo en la sesión de la empresa de la persona (RLS), al vincular. `None` si el canal no quedó verificado."""
    fila = (await sesion.execute(_PERSONA, {"u": usuario_id, "c": canal})).first()
    if fila is None or fila.verificado_en is None or fila.destino is None:
        return None
    datos = {
        "nombre": str(fila.nombre),
        "canal": NOMBRE_DEL_CANAL[canal],
        "destino": enmascarar(canal, str(fila.destino)) or NOMBRE_DEL_CANAL[canal],
        "fecha": texto_de_instante(fila.verificado_en or datetime.now(UTC)),
        "enlace_seguridad": f"{web_url_base.rstrip('/')}/abastin",
    }
    asunto, texto_correo, html = renderizar(PLANTILLA, datos)
    empresa_id = (await sesion.execute(text("SELECT app.empresa_actual()"))).scalar_one()
    return MensajeCorreo(
        plantilla=PLANTILLA,
        destinatario=str(fila.correo),
        asunto=asunto,
        texto=texto_correo,
        html=html,
        enlaces=(datos["enlace_seguridad"],),
        entidad="usuario",
        entidad_id=usuario_id,
        empresa_id=empresa_id,
    )


PLANTILLA_RECHAZO: Final = "canal_rechazado"
_PERSONA_SOLA = text(
    "SELECT u.correo, coalesce(u.nombre, u.correo) AS nombre FROM abasto.usuario u WHERE u.id = :u AND u.eliminado_en IS NULL"
)


async def leer_rechazo(sesion: AsyncSession, usuario_id: UUID, destino: str, web_url_base: str) -> MensajeCorreo | None:
    """El correo `canal_rechazado`: la persona respondió «No, no fui yo» al número que mandó su código. Enmascarado."""
    fila = (await sesion.execute(_PERSONA_SOLA, {"u": usuario_id})).first()
    if fila is None:
        return None
    datos = {
        "nombre": str(fila.nombre),
        "destino": enmascarar_pendiente(destino),
        "fecha": texto_de_instante(datetime.now(UTC)),
        "enlace_seguridad": f"{web_url_base.rstrip('/')}/abastin",
    }
    asunto, texto_correo, html = renderizar(PLANTILLA_RECHAZO, datos)
    empresa_id = (await sesion.execute(text("SELECT app.empresa_actual()"))).scalar_one()
    return MensajeCorreo(
        plantilla=PLANTILLA_RECHAZO,
        destinatario=str(fila.correo),
        asunto=asunto,
        texto=texto_correo,
        html=html,
        enlaces=(datos["enlace_seguridad"],),
        entidad="usuario",
        entidad_id=usuario_id,
        empresa_id=empresa_id,
    )


async def enviar_aviso(correo: AdaptadorCorreo | None, mensaje: MensajeCorreo | None) -> None:
    """Manda el correo ya armado, a lo mejor posible: el vínculo ya está confirmado."""
    if correo is None or mensaje is None:
        return
    try:
        await correo.enviar(mensaje)
    except Exception as error:  # noqa: BLE001 -- el vínculo ya quedó auditado; el correo es un aviso
        obtener_registrador("api").error(
            f"no salió el correo de canal vinculado ({type(error).__name__})", extra={"empresa_id": str(mensaje.empresa_id)}
        )
