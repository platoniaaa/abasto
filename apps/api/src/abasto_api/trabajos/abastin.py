"""El trabajo `abastin.revision_diaria`: Abastin revisa cada empresa a su hora y deja sus propuestas de OC (05 RF-ABA-140).

Corre cada `MINUTOS_ENTRE_PASADAS` minutos. En cada pasada lee, en contexto de plataforma (solo lectura), las empresas activas
cuya hora de revisión (`empresa.abastin_revision_hora`, hora de Santiago) ya llegó y que hoy no se revisaron; a cada una la revisa
en su propia transacción con el contexto de sistema de la empresa, así la RLS la aísla. Que una empresa falle no detiene a las
demás: el error va al monitoreo y esa empresa se vuelve a intentar en la pasada siguiente.

La revisión no aprueba ni envía nada: deja borradores con `origen = 'abastin'` que una persona aprueba (05 RF-ABA-141).
"""

from typing import Any, Final
from uuid import UUID

import procrastinate
from procrastinate.job_context import JobContext
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.bd.adaptador import sesion_de_empresa, sesion_de_plataforma
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.registros import obtener_registrador
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo, contexto_de_trabajo

NOMBRE_TRABAJO: Final = "abastin.revision_diaria"
COLA_ABASTIN: Final = "abastin"
MINUTOS_ENTRE_PASADAS: Final = 10

_PENDIENTES = text(
    """
    SELECT id FROM abasto.empresa
     WHERE estado = 'activa' AND abastin_revision_hora IS NOT NULL
       AND abastin_revision_hora <= extract(hour FROM now() AT TIME ZONE 'America/Santiago')
       AND (abastin_revision_ultima_en IS NULL
            OR (abastin_revision_ultima_en AT TIME ZONE 'America/Santiago')::date < (now() AT TIME ZONE 'America/Santiago')::date)
     ORDER BY abastin_revision_hora, id
    """
)


async def empresas_pendientes(motor: AsyncEngine, trabajo_id: str) -> list[UUID]:
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        return [UUID(str(f.id)) for f in await sesion.execute(_PENDIENTES)]


async def revisar_empresas(motor: AsyncEngine, trabajo_id: str) -> dict[str, int]:
    """Una pasada: revisa cada empresa pendiente. Devuelve cuántas se revisaron y cuántas fallaron."""
    from abasto_api.compras import comprador  # noqa: PLC0415 -- el trabajador carga el motor solo al usarlo

    revisadas = fallidas = 0
    for empresa_id in await empresas_pendientes(motor, trabajo_id):
        try:
            async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
                await comprador.revisar(sesion, "automatica")
            revisadas += 1
        except Exception as error:  # noqa: BLE001 -- una empresa no detiene a las demás; el error va al monitoreo
            fallidas += 1
            capturar_excepcion(error, trabajo_id)
    obtener_registrador("trabajador").info(
        f"{NOMBRE_TRABAJO}: {revisadas} revisadas, {fallidas} con error", extra={"trabajo": NOMBRE_TRABAJO}
    )
    return {"revisadas": revisadas, "fallidas": fallidas}


def registrar_revision_diaria(app: procrastinate.App, motor: AsyncEngine) -> None:
    """Declara la tarea periódica en la cola `abastin`."""

    @app.periodic(cron=f"*/{MINUTOS_ENTRE_PASADAS} * * * *", periodic_id=NOMBRE_TRABAJO)
    @app.task(name=NOMBRE_TRABAJO, queue=COLA_ABASTIN, pass_context=True, queueing_lock=NOMBRE_TRABAJO)
    async def revision_diaria(contexto: JobContext, timestamp: int) -> Any:
        del timestamp  # lo pasa Procrastinate a toda tarea periódica
        return await revisar_empresas(motor, str(contexto.job.id))
