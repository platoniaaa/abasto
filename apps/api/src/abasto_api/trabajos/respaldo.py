"""El trabajo `mantencion.respaldo_ausente`: alerta `respaldo_fallido` si no hubo respaldo exitoso en 26 h (06 RF-OPS-007.CA7).

El cron de respaldo registra cada corrida en `respaldo_ejecucion` con `app.registrar_respaldo` y abre la alerta si falla; este
trabajo cubre el otro caso, que el cron no corra. Llama cada hora a `app.revisar_respaldo_ausente` (función de puerta: el
trabajador no lee la tabla). En `local` y `ci` no corre: ahí no hay cron de respaldo.
"""

from typing import Any, Final

import procrastinate
from procrastinate.job_context import JobContext
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.bd.adaptador import sesion_de_plataforma
from abasto_api.registros import obtener_registrador
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo

NOMBRE_TRABAJO: Final = "mantencion.respaldo_ausente"
HORAS_SIN_RESPALDO: Final = 26
"""RF-OPS-007.CA7. TODO(definitiva): clave de `configuracion_plataforma` si el fundador quiere cambiarla."""
AMBIENTES_CON_RESPALDO: Final = ("pruebas", "produccion")


async def revisar(motor: AsyncEngine, trabajo_id: str) -> bool:
    """`True` si abrió (o mantuvo abierta) la alerta porque falta un respaldo exitoso reciente."""
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        abierta = bool(
            (await sesion.execute(text("SELECT app.revisar_respaldo_ausente(:h)"), {"h": HORAS_SIN_RESPALDO})).scalar()
        )
    if abierta:
        obtener_registrador("trabajador").error(
            f"{NOMBRE_TRABAJO}: sin respaldo exitoso en {HORAS_SIN_RESPALDO} h", extra={"trabajo": NOMBRE_TRABAJO}
        )
    return abierta


def registrar_respaldo_ausente(app: procrastinate.App, motor: AsyncEngine, ambiente: str) -> None:
    """Declara la tarea periódica (cada hora, minuto 17) solo donde corre el cron de respaldo."""
    if ambiente not in AMBIENTES_CON_RESPALDO:
        return

    @app.periodic(cron="17 * * * *", periodic_id=NOMBRE_TRABAJO)
    @app.task(name=NOMBRE_TRABAJO, queue="mantencion", pass_context=True, queueing_lock=NOMBRE_TRABAJO)
    async def respaldo_ausente(contexto: JobContext, timestamp: int) -> Any:
        del timestamp
        return await revisar(motor, str(contexto.job.id))
