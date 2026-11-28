"""La vigilancia de las tareas automáticas (docs/superpowers/specs/2026-11-27-robustez.md §2).

Los trabajos se siembran directo en la cola de una base desechable (como los dejaría un proceso caído o colgado) y la vigilancia
corre con una cola de Procrastinate de prueba. Nada aquí es un dato comercial.
"""

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import procrastinate
import psycopg
import pytest
from procrastinate.testing import InMemoryConnector
from utiles_bd import UrlsBase, config_hacia

from abasto_api.bd.adaptador import Motores, crear_conector_procrastinate, crear_motores
from abasto_api.claves import ClavesPlataforma
from abasto_api.config import Configuracion
from abasto_api.trabajador import crear_app_procrastinate, servir_trabajador
from abasto_api.trabajos import catalogo, vigilancia
from abasto_api.trabajos.catalogo import TareaVigilada
from abasto_api.trabajos.vigilancia import Problema

AHORA = datetime.now(UTC)


@pytest.fixture(autouse=True)
def _ahora_de_cada_prueba(monkeypatch: pytest.MonkeyPatch) -> None:
    """`AHORA` se toma al empezar cada prueba, no al importar el archivo.

    Los latidos y los inicios se siembran relativos a `AHORA`, pero `get_stalled_jobs` los compara con el `now()` de la base: si
    entre la recolección y la prueba pasan más de `TRABAJO_ATASCADO_MINUTOS` (la suite de la API en CI tarda más), el trabajador
    "vivo" aparecería muerto.
    """
    monkeypatch.setitem(globals(), "AHORA", datetime.now(UTC))


@dataclass
class Mundo:
    app: procrastinate.App
    motores: Motores
    admin: psycopg.Connection[Any]


@pytest.fixture
async def mundo(config_migrada: Configuracion, base_desechable: UrlsBase) -> AsyncIterator[Mundo]:
    config = config_hacia(config_migrada, base_desechable)
    claves = ClavesPlataforma.por_defecto()
    app = procrastinate.App(connector=crear_conector_procrastinate(config, claves))

    @app.task(name="prueba.con_reintento", retry=3)
    async def con_reintento() -> None: ...

    @app.task(name="prueba.sin_reintento")
    async def sin_reintento() -> None: ...

    @app.periodic(cron="*/5 * * * *", periodic_id="prueba.cada_5")
    @app.task(name="prueba.cada_5")
    async def cada_5(timestamp: int) -> None: ...

    @app.periodic(cron="*/10 * * * *", periodic_id="prueba.cada_10")
    @app.task(name="prueba.cada_10")
    async def cada_10(timestamp: int) -> None: ...

    @app.periodic(cron="17 * * * *", periodic_id="prueba.al_dia")
    @app.task(name="prueba.al_dia")
    async def al_dia(timestamp: int) -> None: ...

    motores = crear_motores(config, claves)
    with psycopg.connect(base_desechable.admin, autocommit=True) as admin:
        admin.execute("SET search_path TO procrastinate, public")  # los disparadores de la cola no califican sus tablas
        async with app.open_async():
            try:
                yield Mundo(app, motores, admin)
            finally:
                await motores.api.dispose()
                await motores.trabajador.dispose()


def _trabajador(admin: psycopg.Connection[Any], hace: timedelta) -> int:
    fila = admin.execute(
        "INSERT INTO procrastinate.procrastinate_workers (last_heartbeat) VALUES (%s) RETURNING id", (AHORA - hace,)
    ).fetchone()
    assert fila is not None
    return int(fila[0])


def _trabajo(
    admin: psycopg.Connection[Any], tarea: str, estado: str, *, trabajador: int | None = None, desde: timedelta | None = None
) -> int:
    """Un trabajo en `estado`; `desde` es hace cuánto empezó (`doing`), quedó listo (`todo`) o terminó (los demás)."""
    fila = admin.execute(
        "INSERT INTO procrastinate.procrastinate_jobs (queue_name, task_name, status, worker_id) "
        "VALUES ('prueba', %s, %s, %s) RETURNING id",
        (tarea, estado, trabajador),
    ).fetchone()
    assert fila is not None
    trabajo = int(fila[0])
    if desde is not None:
        instante = AHORA - desde
        if estado == "todo":
            admin.execute("UPDATE procrastinate.procrastinate_events SET at = %s WHERE job_id = %s", (instante, trabajo))
        else:
            tipo = {"doing": "started"}.get(estado, estado)
            admin.execute(
                "INSERT INTO procrastinate.procrastinate_events (job_id, type, at) VALUES (%s, %s, %s)", (trabajo, tipo, instante)
            )
    return trabajo


def _estado(admin: psycopg.Connection[Any], trabajo: int) -> str:
    fila = admin.execute("SELECT status FROM procrastinate.procrastinate_jobs WHERE id = %s", (trabajo,)).fetchone()
    assert fila is not None
    return str(fila[0])


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-007.CA7")
async def test_un_trabajo_de_un_trabajador_muerto_se_reintenta_o_queda_fallido(mundo: Mundo) -> None:
    muerto = _trabajador(mundo.admin, timedelta(hours=1))
    vivo = _trabajador(mundo.admin, timedelta(seconds=5))
    reintenta = _trabajo(mundo.admin, "prueba.con_reintento", "doing", trabajador=muerto, desde=timedelta(minutes=20))
    falla = _trabajo(mundo.admin, "prueba.sin_reintento", "doing", trabajador=muerto, desde=timedelta(minutes=20))
    recien = _trabajo(mundo.admin, "prueba.sin_reintento", "doing", trabajador=muerto, desde=timedelta(minutes=2))
    corriendo = _trabajo(mundo.admin, "prueba.sin_reintento", "doing", trabajador=vivo, desde=timedelta(minutes=20))

    problemas = await vigilancia.reponer_trabajos_cortados(mundo.app, AHORA)

    assert _estado(mundo.admin, reintenta) == "todo"  # le quedaban intentos: vuelve a la cola
    assert _estado(mundo.admin, falla) == "failed"
    assert _estado(mundo.admin, recien) == "doing"  # recién empezó: se espera a que pase el plazo
    assert _estado(mundo.admin, corriendo) == "doing"  # su trabajador sigue vivo
    assert [(p.tarea, p.motivo, p.minutos) for p in problemas] == [("prueba.sin_reintento", "interrumpida", 20)]
    assert await vigilancia.reponer_trabajos_cortados(mundo.app, AHORA) == []  # repetir no cambia nada


@pytest.mark.bd
@pytest.mark.criterio("RF-OPS-003.CA5")
async def test_detecta_lo_que_no_corrio_lo_que_falla_lo_colgado_y_lo_que_nadie_toma(mundo: Mundo) -> None:
    vivo = _trabajador(mundo.admin, timedelta(seconds=5))
    _trabajo(mundo.admin, "prueba.cada_5", "succeeded", desde=timedelta(minutes=30))
    _trabajo(mundo.admin, "prueba.cada_10", "succeeded", desde=timedelta(minutes=40))
    _trabajo(mundo.admin, "prueba.cada_10", "failed", desde=timedelta(minutes=5))
    _trabajo(mundo.admin, "prueba.al_dia", "succeeded", desde=timedelta(minutes=50))
    _trabajo(mundo.admin, "prueba.con_reintento", "doing", trabajador=vivo, desde=timedelta(minutes=50))
    _trabajo(mundo.admin, "prueba.sin_reintento", "todo", desde=timedelta(minutes=45))
    _trabajo(mundo.admin, "prueba.sin_reintento", "todo", desde=timedelta(minutes=1))
    tareas = (
        TareaVigilada("prueba.cada_5", "Cada 5", 5),
        TareaVigilada("prueba.olvidada", "No registrada", 10),
        TareaVigilada("prueba.solo_produccion", "Solo en producción", 10, ("produccion",)),
    )

    problemas = await vigilancia.tareas_detenidas(mundo.app, AHORA - timedelta(hours=2), "local", AHORA, tareas)

    assert {(p.tarea, p.motivo, p.minutos) for p in problemas} == {
        ("prueba.con_reintento", "colgada", 50),
        ("prueba.sin_reintento", "en_cola", 45),
        ("prueba.cada_5", "sin_correr", 30),
        ("prueba.cada_10", "fallando", 40),
        ("prueba.olvidada", "no_registrada", 120),
    }

    # Recién arrancado el proceso (Render gratis lo despierta): lo que no corrió mientras dormía no es una tarea detenida.
    recien = await vigilancia.tareas_detenidas(mundo.app, AHORA - timedelta(minutes=3), "local", AHORA, ())
    assert {(p.tarea, p.motivo) for p in recien} == {("prueba.con_reintento", "colgada")}


@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-030.CA2", "RF-ADM-030.CA4", "RF-ADM-030.CA5", "RF-ADM-030.CA6")
async def test_la_alerta_se_abre_suma_y_se_cierra_sola(mundo: Mundo) -> None:
    motor = mundo.motores.trabajador
    uno = Problema("prueba.cada_5", "sin_correr", AHORA - timedelta(minutes=30), 30)
    otro = Problema("prueba.cada_10", "fallando", AHORA - timedelta(minutes=40), 40)

    def alertas() -> list[tuple[Any, ...]]:
        return mundo.admin.execute(
            "SELECT estado, ocurrencias, detalle, nota, atendida_por, empresa_id FROM abasto.alerta_plataforma "
            "WHERE tipo = 'tarea_detenida' ORDER BY abierta_en, id"
        ).fetchall()

    assert await vigilancia.actualizar_alerta(motor, [], "t0", AHORA) == "sin_cambios"
    assert await vigilancia.actualizar_alerta(motor, [uno], "t1", AHORA) == "abierta"
    [(estado, ocurrencias, detalle, _, _, empresa)] = alertas()
    assert (estado, ocurrencias, empresa) == ("abierta", 1, None)
    assert detalle["tareas"] == [
        {"tarea": "prueba.cada_5", "motivo": "sin_correr", "desde": uno.desde.isoformat(timespec="seconds"), "minutos": 30}
    ]
    assert await vigilancia.actualizar_alerta(motor, [uno], "t2", AHORA) == "actualizada"
    assert alertas()[0][1] == 1  # lo mismo sigue pasando: no es una ocurrencia nueva
    assert await vigilancia.actualizar_alerta(motor, [uno, otro], "t3", AHORA) == "actualizada"
    assert alertas()[0][1] == 2
    assert await vigilancia.actualizar_alerta(motor, [], "t4", AHORA) == "cerrada"
    [(estado, _, _, nota, atendida_por, _)] = alertas()
    assert (estado, nota, atendida_por) == ("atendida", "Se resolvió sola", None)
    assert await vigilancia.actualizar_alerta(motor, [otro], "t5", AHORA) == "abierta"  # vuelve a pasar: alerta nueva
    assert [a[0] for a in alertas()] == ["atendida", "abierta"]


@pytest.mark.bd
async def test_una_revision_completa_deja_la_alerta_abierta(mundo: Mundo) -> None:
    _trabajo(mundo.admin, "prueba.cada_5", "succeeded", desde=timedelta(minutes=30))
    revision = vigilancia.Vigilancia(mundo.app, mundo.motores.trabajador, "local", AHORA - timedelta(hours=1), ())
    problemas = await revision.revisar(AHORA)
    assert {(p.tarea, p.motivo) for p in problemas} == {("prueba.cada_5", "sin_correr"), ("prueba.cada_10", "sin_correr")}
    fila = mundo.admin.execute(
        "SELECT count(*) FROM abasto.alerta_plataforma WHERE tipo = 'tarea_detenida' AND estado = 'abierta'"
    ).fetchone()
    assert fila == (1,)


async def test_el_catalogo_es_lo_que_registra_el_trabajador(config_migrada: Configuracion) -> None:
    motores = crear_motores(config_migrada, ClavesPlataforma.por_defecto())
    try:
        app = crear_app_procrastinate(config_migrada, ClavesPlataforma.por_defecto(), motores.trabajador)
    finally:
        await motores.api.dispose()
        await motores.trabajador.dispose()
    registradas = {p.task.name: catalogo.periodo_de(p) for p in app.periodic_registry.periodic_tasks.values()}
    esperadas = {t.nombre: t.periodo for t in catalogo.CATALOGO if t.corre_en(config_migrada.ambiente)}
    assert registradas == esperadas  # una tarea periódica nueva necesita su fila en el catálogo
    assert {t.nombre for t in catalogo.CATALOGO} == set(catalogo.POR_NOMBRE)
    produccion = {t.nombre for t in catalogo.CATALOGO if t.corre_en("produccion")}
    assert "mantencion.respaldo_ausente" in produccion - set(esperadas)
    assert vigilancia.vigilancia_de(app) is not None  # el trabajador la corre junto a la cola


async def test_servir_trabajador_corre_la_vigilancia_y_la_detiene_al_salir(monkeypatch: pytest.MonkeyPatch) -> None:
    corridas: list[str] = []

    async def correr(self: vigilancia.Vigilancia) -> None:
        corridas.append(self.ambiente)

    async def trabajar(*_: object, **__: object) -> None:
        await asyncio.sleep(0.05)  # el trabajador corre un rato; la vigilancia corre a su lado

    monkeypatch.setattr(vigilancia.Vigilancia, "correr", correr)
    monkeypatch.setattr("abasto_api.trabajador.ejecutar_trabajador", trabajar)
    app = procrastinate.App(connector=InMemoryConnector())
    vigilancia.registrar_vigilancia(app, None, "pruebas")  # type: ignore[arg-type]
    await servir_trabajador(app, 1)
    assert corridas == ["pruebas"]
