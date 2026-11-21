"""Correos de la reunión de puesta en marcha con la invitación .ics (01 RF-PLAT-074.CA5 y CA7).

Al agendar, reprogramar o cancelar, y el recordatorio de 24 horas, van al cliente (la persona de la reunión) y a cada super-admin
con la plantilla `reunion_puesta_en_marcha` (la base común con marca de los correos). Salen después de confirmar y a lo mejor
posible: si fallan, el cambio queda.

TODO(definitiva): por la cola `correo.enviar` con su `envio_correo` y reintentos.
"""

from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.bd.adaptador import sesion_de_plataforma
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.dependencias import adaptador_de_correo
from abasto_api.correo.mensaje import Adjunto, MensajeCorreo
from abasto_api.correo.plantillas import renderizar
from abasto_api.plataforma.ics import InvitacionReunion, armar_ics
from abasto_api.registros import obtener_registrador
from abasto_api.solicitud import solicitud_o_nueva
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo

Tipo = Literal["agendada", "reprogramada", "cancelada", "recordatorio"]
PLANTILLA = "reunion_puesta_en_marcha"
ZONA = ZoneInfo("America/Santiago")
ORGANIZADOR_POR_DEFECTO = "agenda@abasto.test"
_REGISTRO = obtener_registrador("api")
_TITULOS: dict[str, tuple[str, str]] = {
    "agendada": ("Nueva reunión de puesta en marcha", "Tu reunión de puesta en marcha quedó agendada"),
    "reprogramada": ("Se movió una reunión de puesta en marcha", "Cambiamos la hora de tu reunión de puesta en marcha"),
    "cancelada": ("Se canceló una reunión de puesta en marcha", "Se canceló tu reunión de puesta en marcha"),
    "recordatorio": ("Mañana tienes una reunión de puesta en marcha", "Mañana es tu reunión de puesta en marcha"),
}
_DATOS = text(
    "SELECT r.*, e.nombre_fantasia AS empresa FROM abasto.reunion r JOIN abasto.empresa e ON e.id = r.empresa_id WHERE r.id = :id"
)
_FUNDADORES = text("SELECT correo FROM abasto.usuario WHERE es_super_admin AND eliminado_en IS NULL ORDER BY correo")


async def leer(sesion: AsyncSession, reunion_id: UUID) -> tuple[dict[str, Any] | None, list[str]]:
    fila = (await sesion.execute(_DATOS, {"id": reunion_id})).mappings().first()
    fundadores = [str(c) for c in (await sesion.execute(_FUNDADORES)).scalars()]
    return (dict(fila) if fila else None), fundadores


def mensajes(fila: dict[str, Any], fundadores: list[str], tipo: Tipo) -> list[MensajeCorreo]:
    """Un correo con su .ics a cada destinatario. `CANCEL` al cancelar; `REQUEST` con el `SEQUENCE` vigente en lo demás."""
    local = fila["inicia_en"].astimezone(ZONA)
    cuando = local.strftime("%d-%m-%Y a las %H:%M") + " (hora de Chile)"
    enlace = fila["enlace_videollamada"]
    detalle = "Integramos tu sistema de ventas y stock con Abasto."
    if enlace and tipo != "cancelada":
        detalle = f"Videollamada: {enlace}"
    if tipo == "cancelada":
        motivo = fila.get("motivo_cancelacion")
        detalle = f"Motivo: {motivo}" if motivo else "La reunión quedó cancelada."
    organizador = fundadores[0] if fundadores else ORGANIZADOR_POR_DEFECTO
    invitacion = InvitacionReunion(
        reunion_id=UUID(str(fila["id"])),
        secuencia=int(fila["secuencia"]),
        inicia_en=fila["inicia_en"],
        termina_en=fila["termina_en"],
        resumen=f"Puesta en marcha de Abasto · {fila['empresa']}",
        descripcion="Integramos tu sistema de ventas y stock con Abasto.",
        organizador=organizador,
        asistentes=(str(fila["persona_correo"]),),
        enlace_videollamada=enlace,
    )
    ics = armar_ics(invitacion, "CANCEL" if tipo == "cancelada" else "REQUEST")
    adjunto = Adjunto(nombre="reunion-abasto.ics", tipo="text/calendar", contenido=ics)
    al_fundador, al_cliente = _TITULOS[tipo]
    envios = [(c, al_fundador) for c in fundadores] + [(str(fila["persona_correo"]), al_cliente)]
    salida = []
    for destinatario, titulo in envios:
        asunto, cuerpo, html = renderizar(
            PLANTILLA,
            {
                "titulo": titulo,
                "empresa": str(fila["empresa"]),
                "cuando": cuando,
                "persona": str(fila["persona_nombre"]),
                "detalle": detalle,
            },
        )
        salida.append(
            MensajeCorreo(
                plantilla=PLANTILLA,
                destinatario=destinatario,
                asunto=asunto,
                texto=cuerpo,
                html=html,
                entidad="reunion",
                entidad_id=invitacion.reunion_id,
                empresa_id=UUID(str(fila["empresa_id"])),
                adjuntos=(adjunto,),
            )
        )
    return salida


async def entregar(adaptador: AdaptadorCorreo, fila: dict[str, Any], fundadores: list[str], tipo: Tipo) -> None:
    for mensaje in mensajes(fila, fundadores, tipo):
        await adaptador.enviar(mensaje)


async def avisar(solicitud: Request, reunion_id: UUID | None, tipo: Tipo) -> None:
    """Manda los correos de `reunion_id`. Sin reunión (`None`, p. ej. al retirar una solicitud que no tenía) no hace nada."""
    if reunion_id is None:
        return
    try:
        motor = solicitud.app.state.motores.api
        async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(solicitud_o_nueva())) as sesion:
            fila, fundadores = await leer(sesion, reunion_id)
        if fila is not None:
            await entregar(adaptador_de_correo(solicitud), fila, fundadores, tipo)
    except Exception as error:  # noqa: BLE001 -- el cambio ya está confirmado; el correo es un aviso
        _REGISTRO.error(f"no se pudo mandar el correo de la reunión ({type(error).__name__})")
