"""El trabajo `agenda.recordatorios`: el correo 24 horas antes de la reunión de puesta en marcha (01 RF-PLAT-074.CA7).

Cada 10 minutos, en contexto de plataforma, toma las reuniones agendadas que empiezan dentro de 24 horas y que no tienen
`recordatorio_enviado_en`, las marca en la misma transacción (`FOR UPDATE SKIP LOCKED`, así dos trabajadores no mandan dos) y
manda el correo con el `.ics` al día. Reprogramar borra la marca y lo vuelve a pedir.
"""

from typing import Any, Final
from uuid import UUID

import procrastinate
from procrastinate.job_context import JobContext
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.bd.adaptador import sesion_de_empresa, sesion_de_plataforma
from abasto_api.correo.opciones import OpcionesCorreo
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.registros import obtener_registrador
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo, contexto_de_trabajo

NOMBRE_TRABAJO: Final = "agenda.recordatorios"
COLA_AGENDA: Final = "agenda"
MINUTOS_ENTRE_PASADAS: Final = 10

_PENDIENTES = text(
    """
    UPDATE abasto.reunion SET recordatorio_enviado_en = now()
     WHERE id IN (SELECT id FROM abasto.reunion
                   WHERE estado = 'agendada' AND recordatorio_enviado_en IS NULL
                     AND inicia_en > now() AND inicia_en <= now() + interval '24 hours'
                     AND EXISTS (SELECT 1 FROM abasto.empresa e WHERE e.id = reunion.empresa_id AND e.estado = 'activa')
                   ORDER BY inicia_en FOR UPDATE SKIP LOCKED)
    RETURNING id, empresa_id
    """
)


async def mandar_recordatorios(motor: AsyncEngine, trabajo_id: str, opciones: OpcionesCorreo | None) -> int:
    """Una pasada. Devuelve cuántos recordatorios salieron."""
    from abasto_api.correo.adaptador import crear_adaptador_correo  # noqa: PLC0415
    from abasto_api.plataforma import agenda, correos_reunion  # noqa: PLC0415

    enviados = 0
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        pendientes = [(f.id, f.empresa_id) for f in await sesion.execute(_PENDIENTES)]
    # Cuarta vuelta: a quien hoy es Administrador, no al correo guardado al agendar (N13). Las membresías se leen en el contexto
    # de cada empresa (el trabajador no las lee como plataforma); el cambio, como plataforma.
    administradores: dict[UUID, list[UUID]] = {}
    for _, empresa_id in pendientes:
        if empresa_id not in administradores:
            async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
                administradores[empresa_id] = await agenda.ids_de_administradores(sesion, empresa_id)
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        for reunion_id, empresa_id in pendientes:
            await agenda.invitado_al_dia(sesion, reunion_id, administradores[empresa_id])
        datos = [await correos_reunion.leer(sesion, i) for i, _ in pendientes]
    if opciones is None:
        return 0
    try:
        adaptador = crear_adaptador_correo(opciones)
    except Exception as error:  # noqa: BLE001 -- sin proveedor no sale el correo; la marca queda
        capturar_excepcion(error, trabajo_id)
        return 0
    for fila, fundadores in datos:
        if fila is None:
            continue
        try:
            await correos_reunion.entregar(adaptador, fila, fundadores, "recordatorio")
            enviados += 1
        except Exception as error:  # noqa: BLE001 -- una reunión no detiene a las demás
            capturar_excepcion(error, trabajo_id)
    obtener_registrador("trabajador").info(f"{NOMBRE_TRABAJO}: {enviados} enviados", extra={"trabajo": NOMBRE_TRABAJO})
    return enviados


def registrar_recordatorios(app: procrastinate.App, motor: AsyncEngine, opciones: OpcionesCorreo | None = None) -> None:
    @app.periodic(cron=f"*/{MINUTOS_ENTRE_PASADAS} * * * *", periodic_id=NOMBRE_TRABAJO)
    @app.task(name=NOMBRE_TRABAJO, queue=COLA_AGENDA, pass_context=True, queueing_lock=NOMBRE_TRABAJO)
    async def recordatorios(contexto: JobContext, timestamp: int) -> Any:
        del timestamp
        return await mandar_recordatorios(motor, str(contexto.job.id), opciones)
