"""El trabajo `compras.recepcion_insistente`: deja el aviso «¿Llegó el pedido?» de cada OC que toca (04 RF-COM-035).

Corre cada `MINUTOS_ENTRE_PASADAS` minutos, pero solo avisa desde las `RECEPCION_AVISO_HORA` de Santiago, para que el aviso llegue
en horario de trabajo. Lee en contexto de plataforma (solo lectura) las empresas activas y a cada una la revisa en su propia
transacción con el contexto de sistema de la empresa, así la RLS la aísla. Que una empresa falle no detiene a las demás: el error
va al monitoreo y esa empresa se vuelve a intentar en la pasada siguiente. `ultimo_aviso_dia` deja un solo aviso por OC y día.

No va dentro de la revisión diaria de Abasto: no depende de su hora configurable ni la frena un error del motor. No envía nada a
nadie fuera de Abasto (solo la bandeja), así que corre en todos los planes.
"""

from datetime import datetime
from typing import Any, Final
from uuid import UUID

import procrastinate
from procrastinate.job_context import JobContext
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.bd.adaptador import sesion_de_empresa, sesion_de_plataforma
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.registros import obtener_registrador
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo, contexto_de_trabajo

NOMBRE_TRABAJO: Final = "compras.recepcion_insistente"
COLA_COMPRAS: Final = "compras"
MINUTOS_ENTRE_PASADAS: Final = 30
RECEPCION_AVISO_HORA: Final = 9
"""Desde esta hora de Santiago salen los avisos del día (00 §8)."""

_EMPRESAS = text("SELECT id FROM abasto.empresa WHERE estado = 'activa' ORDER BY id")


def es_hora_de_avisar(ahora: datetime) -> bool:
    return ahora.astimezone(ZONA_SANTIAGO).hour >= RECEPCION_AVISO_HORA


async def empresas_activas(motor: AsyncEngine, trabajo_id: str) -> list[UUID]:
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        return [UUID(str(f.id)) for f in await sesion.execute(_EMPRESAS)]


async def avisar_empresas(motor: AsyncEngine, trabajo_id: str, ahora: datetime | None = None) -> dict[str, int]:
    """Una pasada: deja los avisos de cada empresa activa. Devuelve cuántos avisos salieron y cuántas empresas fallaron."""
    from abasto_api.compras import recepcion_insistente  # noqa: PLC0415 -- el trabajador carga compras solo al usarlo

    momento = ahora or datetime.now(ZONA_SANTIAGO)
    if not es_hora_de_avisar(momento):
        return {"avisos": 0, "fallidas": 0}
    dia = momento.astimezone(ZONA_SANTIAGO).date()
    avisos = fallidas = 0
    for empresa_id in await empresas_activas(motor, trabajo_id):
        try:
            async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
                avisos += await recepcion_insistente.avisar(sesion, dia)
        except Exception as error:  # noqa: BLE001 -- una empresa no detiene a las demás; el error va al monitoreo
            fallidas += 1
            capturar_excepcion(error, trabajo_id)
    obtener_registrador("trabajador").info(
        f"{NOMBRE_TRABAJO}: {avisos} avisos, {fallidas} empresas con error", extra={"trabajo": NOMBRE_TRABAJO}
    )
    return {"avisos": avisos, "fallidas": fallidas}


def registrar_recepcion_insistente(app: procrastinate.App, motor: AsyncEngine) -> None:
    """Declara la tarea periódica en la cola `compras`."""

    @app.periodic(cron=f"*/{MINUTOS_ENTRE_PASADAS} * * * *", periodic_id=NOMBRE_TRABAJO)
    @app.task(name=NOMBRE_TRABAJO, queue=COLA_COMPRAS, pass_context=True, queueing_lock=NOMBRE_TRABAJO)
    async def recepcion_insistente(contexto: JobContext, timestamp: int) -> Any:
        del timestamp  # lo pasa Procrastinate a toda tarea periódica
        return await avisar_empresas(motor, str(contexto.job.id))
