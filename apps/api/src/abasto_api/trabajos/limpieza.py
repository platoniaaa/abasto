"""El trabajo `mantencion.limpiar_cola`: borra cada día los trabajos terminados hace más de 30 días (revisión del 16-12-2026).

Procrastinate guarda para siempre cada trabajo terminado; con el plan gratis de la base (500 MB) eso la llena. Los pendientes y
los que están corriendo no se tocan.
"""

from typing import Any, Final

import procrastinate

NOMBRE_TRABAJO: Final = "mantencion.limpiar_cola"
HORAS_DE_HISTORIA: Final = 30 * 24


async def limpiar(app: procrastinate.App) -> None:
    """Borra los trabajos terminados, fallidos, cancelados o abortados de más de `HORAS_DE_HISTORIA`."""
    await app.job_manager.delete_old_jobs(
        nb_hours=HORAS_DE_HISTORIA, include_failed=True, include_cancelled=True, include_aborted=True
    )


def registrar_limpieza_de_cola(app: procrastinate.App) -> None:
    """Declara la tarea periódica (cada día a las 07:40 UTC, de madrugada en Chile)."""

    @app.periodic(cron="40 7 * * *", periodic_id=NOMBRE_TRABAJO)
    @app.task(name=NOMBRE_TRABAJO, queue="mantencion", queueing_lock=NOMBRE_TRABAJO)
    async def limpiar_cola(timestamp: int) -> Any:
        del timestamp
        await limpiar(app)
