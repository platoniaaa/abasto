"""El trabajador de Procrastinate: su esquema, su rol, su punto de entrada y su vida dentro del servicio de la API (C2, D2)."""

import asyncio
import os
import signal
import subprocess
import sys
from importlib.metadata import entry_points
from types import SimpleNamespace

import pytest
from sqlalchemy.ext.asyncio import create_async_engine
from utiles_api import cliente_de
from utiles_bd import config_hacia, ultima_revision_de_procrastinate, usuario_de_conexion, version_en_uv_lock

from abasto_api import aplicacion
from abasto_api.aplicacion import crear_aplicacion
from abasto_api.bd.adaptador import ErrorRolIndebido
from abasto_api.claves import ClavesPlataforma
from abasto_api.config import Configuracion
from abasto_api.principal import iniciar_trabajador
from abasto_api.registros import envolver_trabajo
from abasto_api.trabajador import concurrencia_en_proceso, crear_app_procrastinate, ejecutar_trabajador
from abasto_api.trabajos.limpieza import limpiar
from abasto_api.ubicaciones import RUTA_DATOS_MIGRACIONES, RUTA_MIGRACIONES
from infra.rutas import RAIZ_REPO


async def detener_aqui(*_args: object, **_kwargs: object) -> None:
    raise RuntimeError("alto")


@pytest.mark.criterio("RF-ARQ-002.CA3")
def test_puntos_de_entrada_distintos() -> None:
    scripts = {e.name: e.value for e in entry_points(group="console_scripts") if e.name.startswith("abasto-")}
    assert scripts == {
        "abasto-api": "abasto_api.principal:iniciar_api",
        "abasto-trabajador": "abasto_api.principal:iniciar_trabajador",
        "abasto-admin": "abasto_api.admin.comando:iniciar",  # B1, Tarea 5: el comando del fundador
    }


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-027.CA8")
def test_esquema_de_procrastinate_fuera_de_public(conexion_migrada) -> None:
    fila = conexion_migrada.execute(
        "SELECT to_regclass('procrastinate.procrastinate_jobs'), to_regclass('public.procrastinate_jobs')"
    ).fetchone()
    assert fila == ("procrastinate.procrastinate_jobs", None)


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-006.CA1", "RF-ARQ-003.CA5")
async def test_trabajador_procesa_un_trabajo_con_su_rol(config_migrada) -> None:
    app = crear_app_procrastinate(config_migrada, ClavesPlataforma.por_defecto())
    vistos: list[str] = []

    @app.task(name="prueba.eco")
    @envolver_trabajo("prueba.eco")
    async def eco(texto: str) -> None:
        vistos.append(texto)

    async with app.open_async():
        await eco.defer_async(texto="hola")
        await ejecutar_trabajador(app, concurrencia=1, esperar=False)
        assert vistos == ["hola"]
        assert await usuario_de_conexion(app) == "abasto_worker"


def test_concurrencia_en_proceso() -> None:
    assert concurrencia_en_proceso(ClavesPlataforma.por_defecto()) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-ARQ-002.CA3")
def test_trabajador_dentro_de_la_api(config_migrada) -> None:
    app = crear_aplicacion(config_migrada.model_copy(update={"trabajador_en_proceso": True}))
    with cliente_de(app):
        tarea = app.state.tarea_trabajador
        assert tarea is not None and not tarea.done()
    assert tarea.cancelled() or tarea.exception() is None


@pytest.mark.bd
def test_trabajador_en_proceso_no_toca_senales(config_migrada) -> None:
    antes = signal.getsignal(signal.SIGTERM)
    with cliente_de(crear_aplicacion(config_migrada.model_copy(update={"trabajador_en_proceso": True}))):
        assert signal.getsignal(signal.SIGTERM) == antes


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-003.CA4")
def test_trabajador_con_rol_equivocado_no_arranca(config_trabajador_con_rol_api) -> None:
    with pytest.raises(ErrorRolIndebido):
        with cliente_de(crear_aplicacion(config_trabajador_con_rol_api)):
            pass


@pytest.mark.criterio("RF-OPS-003.CA1")
def test_trabajador_inicia_monitoreo(monkeypatch, config_pruebas: Configuracion) -> None:
    llamadas: list[str] = []
    argumentos: list[dict[str, object]] = []

    def cargar(*_a: object, **k: object) -> Configuracion:
        argumentos.append(k)
        return config_pruebas

    monkeypatch.setattr("abasto_api.principal.cargar_configuracion", cargar)

    def monitoreo(_config: Configuracion) -> bool:
        llamadas.append("monitoreo")
        return True

    monkeypatch.setattr("abasto_api.principal.iniciar_monitoreo", monitoreo)
    monkeypatch.setattr("abasto_api.principal.configurar_registros", lambda c: llamadas.append("registros"))
    monkeypatch.setattr("abasto_api.principal.comprobar_arranque", detener_aqui)
    with pytest.raises(RuntimeError, match="alto"):
        iniciar_trabajador()
    assert llamadas == ["monitoreo", "registros"]
    assert argumentos == [{"verifica_tokens": False}]  # el trabajador aparte no exige las variables de la web


@pytest.mark.criterio("RF-BD-027.CA8")
def test_esquema_procrastinate_de_la_version_fijada() -> None:
    version = version_en_uv_lock(RAIZ_REPO / "uv.lock", "procrastinate")
    assert f"procrastinate_{version}_esquema.sql" in ultima_revision_de_procrastinate(RUTA_MIGRACIONES).read_text(
        encoding="utf-8"
    )
    leido = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "procrastinate", "schema", "--read"],
        capture_output=True,
        check=True,
        env={**os.environ, "PYTHONUTF8": "1"},
    ).stdout.decode("utf-8")
    esperado = (RUTA_DATOS_MIGRACIONES / f"procrastinate_{version}_esquema.sql").read_bytes().decode("utf-8")
    assert leido.replace("\r\n", "\n") == esperado.replace("\r\n", "\n")


@pytest.mark.criterio("RF-DAT-202.CA1")
def test_sin_clave_de_conectores_el_trabajador_arranca_sin_sincronizar(monkeypatch, config_pruebas: Configuracion) -> None:
    """Falta CONECTORES_CLAVE_CIFRADO donde no se deriva: el trabajador registra el correo y la revisión diaria igual."""
    from abasto_api.conectores.cifrado import VARIABLE_CLAVE  # noqa: PLC0415
    from abasto_api.trabajos.conectores import NOMBRE_TRABAJO  # noqa: PLC0415

    monkeypatch.delenv(VARIABLE_CLAVE, raising=False)
    monkeypatch.setenv("CORREO_CLAVE_TRABAJADOR", "clave-sintetica-de-prueba")
    assert config_pruebas.ambiente not in ("local", "ci")
    app = crear_app_procrastinate(config_pruebas, ClavesPlataforma.por_defecto(), motor_trabajador=object())  # type: ignore[arg-type]
    assert NOMBRE_TRABAJO not in app.tasks
    assert "correo.enviar" in app.tasks


def test_trabajador_en_proceso_registra_lo_programado(monkeypatch, config_pruebas: Configuracion) -> None:
    """Con TRABAJADOR_EN_PROCESO=si (Render gratis) la API corre el mismo trabajador: también las tareas periódicas."""
    config = config_pruebas.model_copy(update={"ambiente": "ci"})
    # El aviso de respaldo ausente solo existe en pruebas y producción; aquí se mira que el trabajador lo declare.
    monkeypatch.setattr("abasto_api.trabajos.respaldo.AMBIENTES_CON_RESPALDO", (str(config.ambiente),))
    motor = create_async_engine("postgresql+psycopg://abasto_worker@127.0.0.1:1/abasto")  # no conecta al registrar
    app = crear_app_procrastinate(config, ClavesPlataforma.por_defecto(), motor)
    periodicas = {periodic_id for _tarea, periodic_id in app.periodic_registry.periodic_tasks}
    assert {
        "abastin.revision_diaria",
        "agenda.recordatorios",
        "compras.recepcion_insistente",
        "correo.diario",
        "mantencion.respaldo_ausente",
    } <= periodicas


def test_la_pregunta_de_recepcion_avisa_desde_las_nueve(config_pruebas: Configuracion) -> None:
    """04 RF-COM-035: la tarea queda registrada, su cron calza con el catálogo y antes de las 9:00 de Santiago no avisa."""
    import asyncio  # noqa: PLC0415
    from datetime import datetime  # noqa: PLC0415

    from abasto_api.esquemas.tipos import ZONA_SANTIAGO  # noqa: PLC0415
    from abasto_api.trabajos import catalogo, recepcion  # noqa: PLC0415

    config = config_pruebas.model_copy(update={"ambiente": "ci"})
    motor = create_async_engine("postgresql+psycopg://abasto_worker@127.0.0.1:1/abasto")  # no conecta al registrar
    app = crear_app_procrastinate(config, ClavesPlataforma.por_defecto(), motor)
    (tarea,) = [p for p in app.periodic_registry.periodic_tasks.values() if p.task.name == recepcion.NOMBRE_TRABAJO]
    assert catalogo.periodo_de(tarea) == catalogo.POR_NOMBRE[recepcion.NOMBRE_TRABAJO].periodo
    assert tarea.task.queue == recepcion.COLA_COMPRAS
    temprano = datetime(2026, 12, 7, 8, 59, tzinfo=ZONA_SANTIAGO)
    assert not recepcion.es_hora_de_avisar(temprano)
    assert recepcion.es_hora_de_avisar(datetime(2026, 12, 7, 9, 0, tzinfo=ZONA_SANTIAGO))
    # Antes de la hora ni siquiera abre la base (el motor apunta a un puerto cerrado).
    assert asyncio.run(recepcion.avisar_empresas(motor, "t", temprano)) == {"avisos": 0, "fallidas": 0}


async def test_el_trabajador_que_cae_se_vuelve_a_levantar(monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisión del 16-12-2026: antes una caída lo dejaba detenido hasta reiniciar la API."""
    vueltas: list[str] = []
    pausas: list[float] = []

    async def servir(*_args: object) -> None:
        vueltas.append("vuelta")
        if len(vueltas) == 1:
            raise ConnectionError("la base cortó")
        if len(vueltas) == 4:
            raise asyncio.CancelledError

    async def dormir(segundos: float) -> None:
        pausas.append(segundos)

    monkeypatch.setattr(aplicacion, "crear_app_procrastinate", lambda *_a: None)
    monkeypatch.setattr(aplicacion, "servir_trabajador", servir)
    monkeypatch.setattr(asyncio, "sleep", dormir)
    estado = SimpleNamespace(claves=ClavesPlataforma.por_defecto(), config=None, motores=SimpleNamespace(trabajador=None))
    with pytest.raises(asyncio.CancelledError):
        await aplicacion._servir_trabajador(SimpleNamespace(state=estado), SimpleNamespace(lista=True), None)  # type: ignore[arg-type]
    assert len(vueltas) == 4
    assert pausas == [10, 20, 40]


async def test_apagar_con_la_base_caida_detiene_el_trabajador(monkeypatch: pytest.MonkeyPatch) -> None:
    """La cola tapa la cancelación con su error de conexión: igual hay que terminar, no volver a levantarlo."""
    vueltas: list[str] = []

    async def servir(*_args: object) -> None:
        vueltas.append("vuelta")
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            raise ConnectionError("la base no responde") from None

    monkeypatch.setattr(aplicacion, "crear_app_procrastinate", lambda *_a: None)
    monkeypatch.setattr(aplicacion, "servir_trabajador", servir)
    estado = SimpleNamespace(claves=ClavesPlataforma.por_defecto(), config=None, motores=SimpleNamespace(trabajador=None))
    tarea = asyncio.create_task(
        aplicacion._servir_trabajador(SimpleNamespace(state=estado), SimpleNamespace(lista=True), None)  # type: ignore[arg-type]
    )
    await asyncio.sleep(0.05)
    tarea.cancel()
    await asyncio.wait({tarea}, timeout=2)
    assert tarea.cancelled() and vueltas == ["vuelta"]


@pytest.mark.bd
async def test_la_limpieza_borra_solo_los_trabajos_terminados_viejos(
    config_migrada, base_desechable, conexion_desechable
) -> None:
    app = crear_app_procrastinate(config_hacia(config_migrada, base_desechable), ClavesPlataforma.por_defecto())

    @app.task(name="prueba.limpieza")
    async def nada() -> None:
        return None

    async with app.open_async():
        viejo = await nada.defer_async()
        await ejecutar_trabajador(app, concurrencia=1, esperar=False)
        nuevo = await nada.defer_async()
        await ejecutar_trabajador(app, concurrencia=1, esperar=False)
        pendiente = await nada.defer_async()
        conexion_desechable.execute(
            "UPDATE procrastinate.procrastinate_events SET at = now() - interval '31 days' WHERE job_id = ANY(%s)",
            ([viejo, pendiente],),
        )
        await limpiar(app)
        quedan = conexion_desechable.execute(
            "SELECT id FROM procrastinate.procrastinate_jobs WHERE id = ANY(%s) ORDER BY id", ([viejo, nuevo, pendiente],)
        ).fetchall()
        await app.job_manager.cancel_job_by_id_async(pendiente, delete_job=True)
    assert [f[0] for f in quedan] == [nuevo, pendiente]
