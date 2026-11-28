"""La vigilancia de las tareas automáticas y de las cargas huérfanas (docs/superpowers/specs/2026-11-27-robustez.md §1.4 y §2).

No es un trabajo de la cola: la cola corre de a un trabajo (06 RF-ARQ-007.CA5) y un trabajo colgado haría esperar también a la
vigilancia. Es un ciclo propio que arranca junto al trabajador (`servir_trabajador`), cada `SEGUNDOS_ENTRE_REVISIONES`. Con varias
instancias, dos revisiones a la vez no se pisan: reponer un trabajo exige que siga `doing`, la alerta se toma con `FOR UPDATE` y
cada carga con `SKIP LOCKED`. Un paso que falla queda en el monitoreo y no impide los demás. En cada revisión:

1. Trabajos `doing` de un trabajador muerto (06 RF-ARQ-007.CA7): aplica la política de reintento de su tarea como ante una falla
   técnica; si no le quedan intentos, lo deja `failed`. Los trabajos son idempotentes (06 RF-OPS-001.CA5).
2. Trabajos que no terminan, trabajos que nadie toma y tareas periódicas que no corrieron en el doble de su período (06
   RF-OPS-003.CA5), más las del catálogo que este proceso no registró.
3. Abre, actualiza o cierra sola la alerta de plataforma `tarea_detenida` (01 RF-ADM-030; 06 RF-OPS-006), con solo nombres de
   tarea, motivos, fechas y conteos.
4. Da por interrumpidas las cargas huérfanas de todas las empresas, cada una con el contexto `sistema` de su empresa, y avisa a
   quien la subió.

El plazo de una tarea cuenta desde que arrancó este proceso: lo que no corrió mientras la API estuvo detenida (Render gratis la
duerme) no es una tarea detenida; eso lo vigila el monitor externo de disponibilidad (06 RF-OPS-005).
TODO(definitiva): `trabajo_atascado_minutos` y `cola_espera_alerta_minutos` leídos de `configuracion_plataforma`.
"""

import asyncio
import json
import weakref
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final

import procrastinate
from procrastinate.jobs import Job, Status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.bd.adaptador import sesion_de_empresa, sesion_de_plataforma
from abasto_api.compras import cargas_previas
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.registros import obtener_registrador
from abasto_api.trabajos.catalogo import CATALOGO, Motivo, TareaVigilada, periodo_de
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo, contexto_de_trabajo

NOMBRE: Final = "mantencion.vigilancia"
SEGUNDOS_ENTRE_REVISIONES: Final = 300
SEGUNDOS_PRIMERA_REVISION: Final = 60
TRABAJO_ATASCADO_MINUTOS: Final = 10
"""`trabajo_atascado_minutos` de 06 RF-ARQ-007.CA7: sin latido del trabajador por más que esto, el trabajo se da por cortado."""
COLA_ESPERA_ALERTA_MINUTOS: Final = 30
"""`cola_espera_alerta_minutos` de 06 RF-ARQ-007.CA8: un trabajo listo que espera más que esto en la cola se avisa."""
COLGADA_MINUTOS_MIN: Final = 30
"""Un trabajo que corre más que esto (o que el triple del período de su tarea, si es más) se avisa como colgado."""
VECES_EL_PERIODO: Final = 2
"""06 RF-OPS-003.CA5: una tarea periódica que no corrió en el doble de su período se avisa."""
NOTA_CIERRE: Final = "Se resolvió sola"
TIPO_ALERTA: Final = "tarea_detenida"


class ProcesoInterrumpido(Exception):  # noqa: N818 -- es la causa que se le muestra a la política de reintento
    """El proceso que corría el trabajo murió: una falla técnica, que se reintenta según la tarea (06 RF-OPS-001.CA1)."""


@dataclass(frozen=True)
class Problema:
    """Una tarea detenida: su nombre en la cola, el motivo, desde cuándo y cuántos minutos van."""

    tarea: str
    motivo: Motivo
    desde: datetime
    minutos: int


def _ahora() -> datetime:
    return datetime.now(UTC)


def _minutos(desde: datetime, ahora: datetime) -> int:
    return max(0, int((ahora - desde).total_seconds() // 60))


# --- 1. trabajos de un trabajador muerto


async def reponer_trabajos_cortados(app: procrastinate.App, ahora: datetime | None = None) -> list[Problema]:
    """Aplica la política de reintento a los trabajos `doing` de un trabajador sin latido; los sin reintento quedan `failed`."""
    ahora = ahora or _ahora()
    cortados = await app.job_manager.get_stalled_jobs(seconds_since_heartbeat=TRABAJO_ATASCADO_MINUTOS * 60)
    problemas: list[Problema] = []
    for trabajo in cortados:
        inicio = await _inicio(app, trabajo)
        if inicio is not None and ahora - inicio < timedelta(minutes=TRABAJO_ATASCADO_MINUTOS):
            continue  # recién empezó: su trabajador pudo perder el latido por un momento
        tarea = app.tasks.get(trabajo.task_name)
        reintento = tarea.get_retry_exception(ProcesoInterrumpido(), trabajo) if tarea is not None else None
        try:
            if reintento is not None:
                await app.job_manager.retry_job(trabajo, retry_at=reintento.retry_decision.retry_at or ahora)
                resultado = "reintentado"
            else:
                await app.job_manager.finish_job(trabajo, Status.FAILED, delete_job=False)
                problemas.append(Problema(trabajo.task_name, "interrumpida", inicio or ahora, _minutos(inicio or ahora, ahora)))
                resultado = "fallido"
        except Exception as error:  # noqa: BLE001 -- otra revisión ya lo repuso (dejó de estar `doing`)
            capturar_excepcion(error)
            continue
        obtener_registrador("trabajador").warning(
            f"{NOMBRE}: trabajo cortado por un proceso caído", extra={"trabajo": trabajo.task_name, "resultado": resultado}
        )
    return problemas


async def _inicio(app: procrastinate.App, trabajo: Job) -> datetime | None:
    filas = await app.connector.execute_query_one_async(
        "SELECT max(at) AS inicio FROM procrastinate.procrastinate_events WHERE job_id = %(id)s AND type = 'started'",
        id=trabajo.id,
    )
    inicio: datetime | None = filas["inicio"] if filas else None
    return inicio


# --- 2. tareas detenidas

_COLGADOS = """
    SELECT j.task_name AS tarea, min(e.inicio) AS desde
      FROM procrastinate.procrastinate_jobs j
      JOIN LATERAL (SELECT max(at) AS inicio FROM procrastinate.procrastinate_events
                     WHERE job_id = j.id AND type = 'started') e ON e.inicio IS NOT NULL
     WHERE j.status = 'doing'
     GROUP BY j.task_name
"""
_EN_COLA = """
    SELECT j.task_name AS tarea,
           min(greatest(coalesce(j.scheduled_at, e.listo), coalesce(e.listo, j.scheduled_at))) AS desde
      FROM procrastinate.procrastinate_jobs j
      LEFT JOIN LATERAL (SELECT max(at) AS listo FROM procrastinate.procrastinate_events
                          WHERE job_id = j.id AND type IN ('deferred', 'deferred_for_retry', 'retried')) e ON true
     WHERE j.status = 'todo' AND (j.scheduled_at IS NOT NULL OR e.listo IS NOT NULL)
     GROUP BY j.task_name
"""
_CORRIDAS = """
    SELECT j.task_name AS tarea,
           max(e.at) FILTER (WHERE e.type = 'succeeded') AS exito,
           max(e.at) FILTER (WHERE e.type = 'failed') AS falla
      FROM procrastinate.procrastinate_jobs j
      JOIN procrastinate.procrastinate_events e ON e.job_id = j.id AND e.type IN ('succeeded', 'failed')
     WHERE j.task_name = ANY(%(tareas)s)
     GROUP BY j.task_name
"""


def _periodos(app: procrastinate.App) -> dict[str, timedelta]:
    return {p.task.name: periodo_de(p) for p in app.periodic_registry.periodic_tasks.values()}


async def tareas_detenidas(
    app: procrastinate.App,
    inicio_proceso: datetime,
    ambiente: str,
    ahora: datetime | None = None,
    catalogo: Sequence[TareaVigilada] = CATALOGO,
) -> list[Problema]:
    """Lo que está colgado, lo que nadie toma, las periódicas que no corrieron a tiempo y las del catálogo sin registrar."""
    ahora = ahora or _ahora()
    periodos = _periodos(app)
    problemas: list[Problema] = []
    for fila in await app.connector.execute_query_all_async(_COLGADOS):
        limite = max(timedelta(minutes=COLGADA_MINUTOS_MIN), 3 * periodos.get(fila["tarea"], timedelta()))
        if ahora - fila["desde"] > limite:
            problemas.append(Problema(fila["tarea"], "colgada", fila["desde"], _minutos(fila["desde"], ahora)))
    for fila in await app.connector.execute_query_all_async(_EN_COLA):
        desde = max(fila["desde"], inicio_proceso)
        if ahora - desde > timedelta(minutes=COLA_ESPERA_ALERTA_MINUTOS):
            problemas.append(Problema(fila["tarea"], "en_cola", desde, _minutos(desde, ahora)))
    ya = {p.tarea for p in problemas}
    corridas = {f["tarea"]: f for f in await app.connector.execute_query_all_async(_CORRIDAS, tareas=list(periodos))}
    for nombre, periodo in sorted(periodos.items()):
        if nombre in ya:
            continue
        corrida = corridas.get(nombre) or {}
        exito: datetime | None = corrida.get("exito")
        falla: datetime | None = corrida.get("falla")
        desde = max(exito, inicio_proceso) if exito is not None else inicio_proceso
        if ahora - desde > VECES_EL_PERIODO * periodo:
            motivo: Motivo = "fallando" if falla is not None and falla > desde else "sin_correr"
            problemas.append(Problema(nombre, motivo, desde, _minutos(desde, ahora)))
    for tarea in catalogo:
        if tarea.corre_en(ambiente) and tarea.nombre not in periodos:
            problemas.append(Problema(tarea.nombre, "no_registrada", inicio_proceso, _minutos(inicio_proceso, ahora)))
    return problemas


# --- 3. la alerta del panel

_ABIERTA = text(
    "SELECT id, detalle FROM abasto.alerta_plataforma WHERE empresa_id IS NULL AND tipo = :t AND estado = 'abierta' FOR UPDATE"
)
_ABRIR = text(
    "INSERT INTO abasto.alerta_plataforma (empresa_id, tipo, detalle) VALUES (NULL, :t, CAST(:d AS jsonb)) "
    "ON CONFLICT (empresa_id, tipo) WHERE estado = 'abierta' DO NOTHING"
)
_ACTUALIZAR = text(
    "UPDATE abasto.alerta_plataforma SET detalle = CAST(:d AS jsonb), ultima_ocurrencia_en = now(), "
    "ocurrencias = least(ocurrencias + :n, 32767) WHERE id = :id"
)
_CERRAR = text(
    "UPDATE abasto.alerta_plataforma SET estado = 'atendida', atendida_en = now(), atendida_por = NULL, nota = :nota "
    "WHERE id = :id"
)


def _detalle(problemas: Iterable[Problema], ahora: datetime) -> dict[str, Any]:
    tareas = [{**asdict(p), "desde": p.desde.isoformat(timespec="seconds")} for p in problemas]
    return {"tareas": tareas, "revisada_en": ahora.isoformat(timespec="seconds")}


async def actualizar_alerta(
    motor: AsyncEngine, problemas: Sequence[Problema], trabajo_id: str, ahora: datetime | None = None
) -> str:
    """Abre, actualiza o cierra sola la alerta `tarea_detenida`; devuelve `abierta`, `actualizada`, `cerrada` o `sin_cambios`.

    Una alerta abierta a la vez (01 RF-ADM-030.CA2). `ocurrencias` sube solo cuando aparece un par (tarea, motivo) nuevo (CA4).
    """
    ahora = ahora or _ahora()
    detalle = json.dumps(_detalle(problemas, ahora), ensure_ascii=False)
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        abierta = (await sesion.execute(_ABIERTA, {"t": TIPO_ALERTA})).first()
        if not problemas:
            if abierta is None:
                return "sin_cambios"
            await sesion.execute(_CERRAR, {"id": abierta.id, "nota": NOTA_CIERRE})
            return "cerrada"
        if abierta is None:
            await sesion.execute(_ABRIR, {"t": TIPO_ALERTA, "d": detalle})
            return "abierta"
        antes = {(t.get("tarea"), t.get("motivo")) for t in (abierta.detalle or {}).get("tareas", [])}
        nuevos = {(p.tarea, p.motivo) for p in problemas} - antes
        await sesion.execute(_ACTUALIZAR, {"id": abierta.id, "d": detalle, "n": 1 if nuevos else 0})
        return "actualizada"


# --- 4. cargas huérfanas


async def recuperar_cargas(motor: AsyncEngine, trabajo_id: str) -> int:
    """Da por interrumpidas las cargas huérfanas de todas las empresas y avisa a quien las subió; devuelve cuántas marcó.

    La función de puerta `app.cargas_interrumpidas` solo dice `empresa_id` e `id`; cada carga se marca en su propia transacción
    con el contexto `sistema` de su empresa (la RLS la aísla) y solo si nadie la tiene tomada.
    """
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        candidatas = (
            await sesion.execute(
                text("SELECT empresa_id, id FROM app.cargas_interrumpidas(:m)"), {"m": cargas_previas.MINUTOS_GRACIA_CARGA}
            )
        ).all()
    marcadas = 0
    for empresa_id, carga_id in candidatas:
        try:
            async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
                marcadas += await cargas_previas.recuperar_si_interrumpida(sesion, carga_id, avisar=True)
        except Exception as error:  # noqa: BLE001 -- una carga no detiene a las demás; el error va al monitoreo
            capturar_excepcion(error, trabajo_id)
    return marcadas


# --- el ciclo


@dataclass
class Vigilancia:
    """Lo que necesita el ciclo: la cola del trabajador, el motor de `abasto_worker` y el ambiente."""

    app: procrastinate.App
    motor: AsyncEngine
    ambiente: str
    inicio_proceso: datetime
    catalogo: Sequence[TareaVigilada] = CATALOGO

    async def revisar(self, ahora: datetime | None = None) -> list[Problema]:
        """Una revisión completa: repone, busca tareas detenidas, deja la alerta como corresponde y marca las cargas huérfanas."""
        trabajo_id = f"{NOMBRE}:{(ahora or _ahora()).isoformat(timespec='seconds')}"
        problemas: list[Problema] = []
        alerta, cargas = "sin_revisar", 0
        try:
            problemas += await reponer_trabajos_cortados(self.app, ahora)
            problemas += await tareas_detenidas(self.app, self.inicio_proceso, self.ambiente, ahora, self.catalogo)
            alerta = await actualizar_alerta(self.motor, problemas, trabajo_id, ahora)
        except Exception as error:  # noqa: BLE001 -- las cargas se revisan igual
            capturar_excepcion(error, trabajo_id)
        try:
            cargas = await recuperar_cargas(self.motor, trabajo_id)
        except Exception as error:  # noqa: BLE001 -- queda en el monitoreo; la próxima revisión lo intenta de nuevo
            capturar_excepcion(error, trabajo_id)
        registro = obtener_registrador("trabajador")
        extra = {"trabajo": NOMBRE, "problemas": len(problemas), "alerta": alerta, "cargas_interrumpidas": cargas}
        if problemas:
            registro.error(f"{NOMBRE}: {len(problemas)} tareas detenidas", extra=extra)
        else:
            registro.info(f"{NOMBRE}: sin tareas detenidas", extra=extra)
        return problemas

    async def correr(self, primera: float = SEGUNDOS_PRIMERA_REVISION, cada: float = SEGUNDOS_ENTRE_REVISIONES) -> None:
        """Revisa cada `cada` segundos hasta que la cancelen. Una revisión que falla queda en el monitoreo y no corta el ciclo."""
        await asyncio.sleep(primera)
        while True:
            try:
                await self.revisar()
            except Exception as error:  # noqa: BLE001 -- la vigilancia no se detiene por una revisión fallida
                capturar_excepcion(error)
            await asyncio.sleep(cada)


_REGISTRADAS: weakref.WeakKeyDictionary[procrastinate.App, Vigilancia] = weakref.WeakKeyDictionary()


def registrar_vigilancia(app: procrastinate.App, motor: AsyncEngine, ambiente: str) -> Vigilancia:
    """Deja la vigilancia lista para que `servir_trabajador` la corra junto a esta cola."""
    vigilancia = Vigilancia(app, motor, ambiente, _ahora())
    _REGISTRADAS[app] = vigilancia
    return vigilancia


def vigilancia_de(app: procrastinate.App) -> Vigilancia | None:
    return _REGISTRADAS.get(app)
