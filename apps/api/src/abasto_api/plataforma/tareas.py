"""Las tareas automáticas en el panel del fundador (docs/superpowers/specs/2026-11-27-robustez.md §2.5).

Se lee en vivo de la cola (`abasto_api` lee trabajos, eventos y el latido del trabajador), así que no depende de que la
vigilancia esté corriendo: si el trabajador está detenido, el latido lo dice. La alerta `tarea_detenida` la deja la vigilancia.
Solo nombres de tareas, motivos, fechas y conteos: ningún dato comercial (06 RF-SEG-006; 01 RF-ADM-030.CA6).
"""

from datetime import datetime, timedelta
from typing import Any, Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.esquemas.base import ModeloSalida
from abasto_api.trabajos.catalogo import CATALOGO, MOTIVOS, POR_NOMBRE
from abasto_api.trabajos.vigilancia import TIPO_ALERTA, TRABAJO_ATASCADO_MINUTOS

ALERTAS_ANTERIORES: Final = 10


class Trabajador(ModeloSalida):
    latido_en: datetime | None
    activo: bool
    """Latido de hace a lo más `trabajo_atascado_minutos` (10)."""


class TareaEnPanel(ModeloSalida):
    nombre: str
    texto: str
    cada_minutos: int
    ultimo_exito_en: datetime | None
    ultima_falla_en: datetime | None
    en_curso_desde: datetime | None
    en_cola_desde: datetime | None


class TareaDetenida(ModeloSalida):
    tarea: str
    texto: str
    motivo: str
    motivo_texto: str
    desde: datetime | None
    minutos: int


class AlertaDeTareas(ModeloSalida):
    abierta_en: datetime
    ultima_ocurrencia_en: datetime
    ocurrencias: int
    revisada_en: datetime | None
    detenidas: list[TareaDetenida]


class AlertaAnterior(ModeloSalida):
    abierta_en: datetime
    atendida_en: datetime | None
    ocurrencias: int
    nota: str | None
    tareas: list[str]


class EstadoTareas(ModeloSalida):
    trabajador: Trabajador
    tareas: list[TareaEnPanel]
    alerta: AlertaDeTareas | None
    anteriores: list[AlertaAnterior]


_LATIDO = text("SELECT max(last_heartbeat) FROM procrastinate.procrastinate_workers")
_POR_TAREA = text(
    """
    SELECT j.task_name AS tarea,
           max(e.at) FILTER (WHERE e.type = 'succeeded') AS exito,
           max(e.at) FILTER (WHERE e.type = 'failed') AS falla,
           min(e.at) FILTER (WHERE e.type = 'started' AND j.status = 'doing') AS en_curso,
           min(e.at) FILTER (WHERE e.type IN ('deferred', 'deferred_for_retry', 'retried') AND j.status = 'todo') AS en_cola
      FROM procrastinate.procrastinate_jobs j
      JOIN procrastinate.procrastinate_events e ON e.job_id = j.id
     WHERE j.task_name = ANY(:tareas)
     GROUP BY j.task_name
    """
)
_ALERTAS = text(
    "SELECT estado, abierta_en, ultima_ocurrencia_en, ocurrencias, atendida_en, nota, detalle FROM abasto.alerta_plataforma "
    "WHERE empresa_id IS NULL AND tipo = :t ORDER BY (estado = 'abierta') DESC, abierta_en DESC LIMIT :n"
)


def _texto(tarea: str) -> str:
    vigilada = POR_NOMBRE.get(tarea)
    return vigilada.texto if vigilada is not None else tarea


def _detenida(fila: dict[str, Any]) -> TareaDetenida:
    motivo = str(fila.get("motivo", ""))
    return TareaDetenida(
        tarea=str(fila.get("tarea", "")),
        texto=_texto(str(fila.get("tarea", ""))),
        motivo=motivo,
        motivo_texto=MOTIVOS.get(motivo, motivo),
        desde=fila.get("desde"),
        minutos=int(fila.get("minutos") or 0),
    )


async def estado(sesion: AsyncSession, ambiente: str) -> EstadoTareas:
    """El latido del trabajador, cada tarea del catálogo de este ambiente, la alerta abierta y las últimas cerradas."""
    ahora: datetime = (await sesion.execute(text("SELECT now()"))).scalar_one()
    latido: datetime | None = (await sesion.execute(_LATIDO)).scalar()
    vigiladas = [t for t in CATALOGO if t.corre_en(ambiente)]
    resultado = await sesion.execute(_POR_TAREA, {"tareas": [t.nombre for t in vigiladas]})
    filas: dict[str, dict[str, Any]] = {str(f["tarea"]): dict(f) for f in resultado.mappings()}
    tareas: list[TareaEnPanel] = []
    for t in vigiladas:
        f = filas.get(t.nombre, {})
        tareas.append(
            TareaEnPanel(
                nombre=t.nombre,
                texto=t.texto,
                cada_minutos=t.minutos,
                ultimo_exito_en=f.get("exito"),
                ultima_falla_en=f.get("falla"),
                en_curso_desde=f.get("en_curso"),
                en_cola_desde=f.get("en_cola"),
            )
        )
    alerta: AlertaDeTareas | None = None
    anteriores: list[AlertaAnterior] = []
    for fila in (await sesion.execute(_ALERTAS, {"t": TIPO_ALERTA, "n": ALERTAS_ANTERIORES + 1})).mappings():
        detalle = fila["detalle"] or {}
        detenidas = [_detenida(t) for t in detalle.get("tareas", []) if isinstance(t, dict)]
        if fila["estado"] == "abierta" and alerta is None:
            alerta = AlertaDeTareas(
                abierta_en=fila["abierta_en"],
                ultima_ocurrencia_en=fila["ultima_ocurrencia_en"],
                ocurrencias=fila["ocurrencias"],
                revisada_en=detalle.get("revisada_en"),
                detenidas=detenidas,
            )
        elif len(anteriores) < ALERTAS_ANTERIORES:
            anteriores.append(
                AlertaAnterior(
                    abierta_en=fila["abierta_en"],
                    atendida_en=fila["atendida_en"],
                    ocurrencias=fila["ocurrencias"],
                    nota=fila["nota"],
                    tareas=sorted({d.texto for d in detenidas}),
                )
            )
    activo = latido is not None and ahora - latido <= timedelta(minutes=TRABAJO_ATASCADO_MINUTOS)
    return EstadoTareas(
        trabajador=Trabajador(latido_en=latido, activo=activo), tareas=tareas, alerta=alerta, anteriores=anteriores
    )
