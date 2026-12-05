"""El trabajo `abastin.revision_diaria`: Abasto revisa cada empresa a su hora y deja sus propuestas de OC (05 RF-ABA-140).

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
from abasto_api.correo.opciones import OpcionesCorreo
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
       AND extract(isodow FROM now() AT TIME ZONE 'America/Santiago')::smallint = ANY(abastin_dias_revision)
       AND abastin_revision_hora <= extract(hour FROM now() AT TIME ZONE 'America/Santiago')
       AND (abastin_revision_ultima_en IS NULL
            OR (abastin_revision_ultima_en AT TIME ZONE 'America/Santiago')::date < (now() AT TIME ZONE 'America/Santiago')::date)
     ORDER BY abastin_revision_hora, id
    """
)


async def empresas_pendientes(motor: AsyncEngine, trabajo_id: str) -> list[UUID]:
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        return [UUID(str(f.id)) for f in await sesion.execute(_PENDIENTES)]


async def revisar_empresas(motor: AsyncEngine, trabajo_id: str, opciones: OpcionesCorreo | None = None) -> dict[str, int]:
    """Una pasada: revisa cada empresa pendiente. Devuelve cuántas se revisaron y cuántas fallaron.

    Con `opciones`, después de confirmar cada empresa entrega los avisos de aprobación de su canal (correo o WhatsApp).
    """
    from abasto_api.abastin import matutino  # noqa: PLC0415
    from abasto_api.compras import comprador  # noqa: PLC0415 -- el trabajador carga el motor solo al usarlo

    revisadas = fallidas = 0
    for empresa_id in await empresas_pendientes(motor, trabajo_id):
        try:
            ahorro = await _linea_de_ahorro(motor, empresa_id, trabajo_id) if opciones is not None else None
            async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
                revision = await comprador.revisar(sesion, "automatica")
                matutinos = tuple(
                    await matutino.avisos(sesion, ahorro=ahorro, preparadas=revision.preguntas, esperas=revision.esperas)
                )
            revisadas += 1
            if opciones is not None and (revision.avisos or revision.novedades or matutinos):
                await _entregar(opciones, empresa_id, revision.avisos, revision.novedades, matutinos)
        except Exception as error:  # noqa: BLE001 -- una empresa no detiene a las demás; el error va al monitoreo
            fallidas += 1
            capturar_excepcion(error, trabajo_id)
    obtener_registrador("trabajador").info(
        f"{NOMBRE_TRABAJO}: {revisadas} revisadas, {fallidas} con error", extra={"trabajo": NOMBRE_TRABAJO}
    )
    return {"revisadas": revisadas, "fallidas": fallidas}


async def _linea_de_ahorro(motor: AsyncEngine, empresa_id: UUID, trabajo_id: str) -> str | None:
    """La línea del lunes de lo que habrías ahorrado, para el mensaje por canal, en su propia transacción de solo lectura.

    Va antes de la revisión para no tener tomadas las OC mientras corre la prueba con el pasado. Si falla, el mensaje sale sin
    la línea: el error va al monitoreo y la revisión sigue. No deja la simulación en la caché del trabajador.
    """
    from abasto_api.abastin import matutino  # noqa: PLC0415
    from abasto_api.compras import simulacion  # noqa: PLC0415

    try:
        async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
            return await matutino.linea_para_canal(sesion)
    except Exception as error:  # noqa: BLE001 -- la línea de ahorro es opcional; el resumen sale igual
        capturar_excepcion(error, trabajo_id)
        return None
    finally:
        simulacion.olvidar_empresa(empresa_id)


async def _entregar(
    opciones: OpcionesCorreo,
    empresa_id: UUID,
    avisos: tuple[Any, ...],
    novedades: tuple[Any, ...] = (),
    matutinos: tuple[Any, ...] = (),
) -> None:
    from abasto_api.canales import entrega  # noqa: PLC0415
    from abasto_api.canales.mensajeria import CanalMensajeria, CanalNoDisponible, crear_canal_whatsapp  # noqa: PLC0415
    from abasto_api.correo.adaptador import AdaptadorCorreo, crear_adaptador_correo  # noqa: PLC0415

    try:
        whatsapp: CanalMensajeria | None = crear_canal_whatsapp(opciones.ambiente)
    except CanalNoDisponible:
        whatsapp = None
    try:
        correo: AdaptadorCorreo | None = crear_adaptador_correo(opciones)
    except Exception:  # noqa: BLE001 -- sin proveedor de correo, el aviso por correo no sale; la bandeja sigue
        correo = None
    # Las preguntas van dentro del mensaje de la mañana, por cualquier canal: a lo más un mensaje de la mañana por persona y día
    # (05 RF-ABA-153). Quien no recibe ese mensaje (por ejemplo, quienes aprueban una orden que espera su «dale») recibe cada
    # pregunta suelta, con sus enlaces o botones.
    con_matutino = {m.usuario_id for m in matutinos}
    avisos = tuple(a for a in avisos if a.usuario_id not in con_matutino)
    await entrega.entregar_matutino(matutinos, empresa_id, opciones.web_url_base, correo, whatsapp)
    await entrega.entregar(avisos, empresa_id, opciones.web_url_base, correo, whatsapp)
    await entrega.entregar_al_dueno(novedades, empresa_id, opciones.web_url_base, correo, whatsapp)


def registrar_revision_diaria(app: procrastinate.App, motor: AsyncEngine, opciones: OpcionesCorreo | None = None) -> None:
    """Declara la tarea periódica en la cola `abastin`."""

    @app.periodic(cron=f"*/{MINUTOS_ENTRE_PASADAS} * * * *", periodic_id=NOMBRE_TRABAJO)
    @app.task(name=NOMBRE_TRABAJO, queue=COLA_ABASTIN, pass_context=True, queueing_lock=NOMBRE_TRABAJO)
    async def revision_diaria(contexto: JobContext, timestamp: int) -> Any:
        del timestamp  # lo pasa Procrastinate a toda tarea periódica
        return await revisar_empresas(motor, str(contexto.job.id), opciones)
