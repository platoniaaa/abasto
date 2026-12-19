"""Las tareas automáticas que se vigilan y los motivos de una tarea detenida (docs/superpowers/specs/2026-11-27-robustez.md §2.3).

Una prueba compara este catálogo con las tareas periódicas que registra `crear_app_procrastinate`: una tarea periódica nueva sin
su fila aquí deja la prueba roja. El panel del fundador lee de aquí los textos.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal

from procrastinate.periodic import PeriodicTask

from abasto_api.trabajos import abastin, agenda, borrado_empresa, conectores, correos_ciclo, limpieza, recepcion, respaldo

Motivo = Literal["interrumpida", "colgada", "en_cola", "sin_correr", "fallando", "no_registrada"]

MOTIVOS: Final[dict[str, str]] = {
    "interrumpida": "Se cortó porque el proceso se reinició, y no le quedaban reintentos",
    "colgada": "Lleva demasiado tiempo corriendo sin terminar",
    "en_cola": "Espera en la cola y nadie la toma",
    "sin_correr": "No ha corrido en el doble de su frecuencia",
    "fallando": "Corre, pero falla cada vez",
    "no_registrada": "No está activa en este servidor: revisa su configuración",
}
"""El motivo de una tarea detenida, en palabras, para el panel del fundador."""


@dataclass(frozen=True)
class TareaVigilada:
    """Una tarea periódica: su nombre en la cola, cómo se dice, cada cuántos minutos corre y dónde (`None`: en todos)."""

    nombre: str
    texto: str
    minutos: int
    ambientes: tuple[str, ...] | None = None

    @property
    def periodo(self) -> timedelta:
        return timedelta(minutes=self.minutos)

    def corre_en(self, ambiente: str) -> bool:
        return self.ambientes is None or ambiente in self.ambientes


def periodo_de(tarea: PeriodicTask[Any, Any, Any]) -> timedelta:
    """Lo que separa dos corridas seguidas de una tarea periódica registrada, según su cron.

    Usa el iterador que Procrastinate guarda en la tarea, siempre con el instante de partida explícito, como lo usa él.
    """
    serie = tarea.croniter
    primera = float(serie.get_next(ret_type=float, start_time=datetime(2026, 1, 5, tzinfo=UTC).timestamp()))
    segunda = float(serie.get_next(ret_type=float, start_time=primera))
    return timedelta(seconds=segunda - primera)


CATALOGO: Final[tuple[TareaVigilada, ...]] = (
    TareaVigilada(abastin.NOMBRE_TRABAJO, "Revisión diaria de Abasto", abastin.MINUTOS_ENTRE_PASADAS),
    TareaVigilada(agenda.NOMBRE_TRABAJO, "Recordatorios de la reunión de puesta en marcha", agenda.MINUTOS_ENTRE_PASADAS),
    TareaVigilada(conectores.NOMBRE_TRABAJO, "Sincronización de los conectores", conectores.MINUTOS_ENTRE_PASADAS),
    TareaVigilada(correos_ciclo.NOMBRE_DIARIO, "Correos programados del ciclo de la cuenta", correos_ciclo.MINUTOS_ENTRE_PASADAS),
    TareaVigilada(recepcion.NOMBRE_TRABAJO, "Pregunta diaria de recepción de pedidos", recepcion.MINUTOS_ENTRE_PASADAS),
    TareaVigilada(borrado_empresa.NOMBRE_TRABAJO, "Borrado de empresas", 60),
    TareaVigilada(borrado_empresa.NOMBRE_ATRASADOS, "Aviso de borrados atrasados", 60),
    TareaVigilada(limpieza.NOMBRE_TRABAJO, "Limpieza de los trabajos terminados", 24 * 60),
    TareaVigilada(respaldo.NOMBRE_TRABAJO, "Revisión del respaldo", 60, respaldo.AMBIENTES_CON_RESPALDO),
)
"""Una prueba compara los minutos con el cron con que cada tarea se registra."""
POR_NOMBRE: Final[dict[str, TareaVigilada]] = {t.nombre: t for t in CATALOGO}
