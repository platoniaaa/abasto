"""El trabajador de Procrastinate (06 RF-ARQ-001, RF-ARQ-002.CA3; C2 y D2).

Corre dentro del proceso de la API, en su lifespan, porque Render gratis no tiene servicios de fondo; conserva su propio rol
(`abasto_worker`), su pool y su cadena de conexión, y su propio punto de entrada (`abasto-trabajador`) para local.
"""

import asyncio
import contextlib

from procrastinate import App
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.bd.adaptador import crear_conector_procrastinate
from abasto_api.claves import ClavesPlataforma
from abasto_api.conectores.cifrado import ClaveCifrado
from abasto_api.conectores.http import cliente_para_ambiente
from abasto_api.config import Configuracion, ErrorConfiguracion
from abasto_api.correo.opciones import opciones_de_correo
from abasto_api.registros import obtener_registrador
from abasto_api.trabajos.abastin import registrar_revision_diaria
from abasto_api.trabajos.agenda import registrar_recordatorios
from abasto_api.trabajos.borrado_empresa import registrar_borrado_de_empresas
from abasto_api.trabajos.conectores import registrar_sincronizacion
from abasto_api.trabajos.correo import registrar_correo_enviar
from abasto_api.trabajos.correos_ciclo import registrar_correos_del_ciclo
from abasto_api.trabajos.limpieza import registrar_limpieza_de_cola
from abasto_api.trabajos.push import registrar_push_enviar
from abasto_api.trabajos.recepcion import registrar_recepcion_insistente
from abasto_api.trabajos.respaldo import registrar_respaldo_ausente
from abasto_api.trabajos.vigilancia import registrar_vigilancia, vigilancia_de


def crear_app_procrastinate(config: Configuracion, claves: ClavesPlataforma, motor_trabajador: AsyncEngine | None = None) -> App:
    """La aplicación de Procrastinate con el conector de `abasto_worker`.

    Con el motor del trabajador registra las tareas del producto (`correo.enviar` y `abastin.revision_diaria`); sin él, queda
    vacía y las tareas se registran con `@app.task`. También `conectores.sincronizar` (02 RF-DAT-202).
    """
    app = App(connector=crear_conector_procrastinate(config, claves))
    if motor_trabajador is not None:
        opciones = opciones_de_correo(config)
        registrar_correo_enviar(app, motor_trabajador, claves, opciones=opciones)
        registrar_revision_diaria(app, motor_trabajador, opciones)
        try:
            clave = ClaveCifrado.desde_config(config)
        except ErrorConfiguracion as error:
            # Sin la clave de los conectores el trabajador sigue con el correo y la revisión diaria; solo no sincroniza.
            obtener_registrador("trabajador").error(
                "conectores.sincronizar no se registra: falta o es inválida la clave de cifrado",
                extra={"variable": error.variable, "motivo": error.motivo},
            )
        else:
            registrar_sincronizacion(app, motor_trabajador, clave, cliente_para_ambiente(config.ambiente))
        registrar_respaldo_ausente(app, motor_trabajador, str(config.ambiente))
        registrar_borrado_de_empresas(app, motor_trabajador, opciones)
        registrar_correos_del_ciclo(app, motor_trabajador, opciones)
        registrar_recordatorios(app, motor_trabajador, opciones)
        registrar_recepcion_insistente(app, motor_trabajador)
        registrar_push_enviar(app, motor_trabajador, str(config.ambiente))
        registrar_vigilancia(app, motor_trabajador, str(config.ambiente))
        registrar_limpieza_de_cola(app)
    return app


def concurrencia_en_proceso(claves: ClavesPlataforma) -> int:
    """Trabajos simultáneos del trabajador dentro de la API: el menor entre el motor y las cargas (06 RF-ARQ-007.CA5)."""
    return min(claves.motor_concurrencia_por_instancia, claves.cargas_concurrencia_por_instancia)


async def ejecutar_trabajador(app: App, concurrencia: int, esperar: bool = True) -> None:
    """Corre el trabajador hasta que lo cancelen (o hasta vaciar la cola si `esperar` es falso). `app` debe estar abierta.

    No instala manejadores de señales: dentro de la API son los de uvicorn, que detiene el lifespan; el lifespan cancela esta
    corrutina y espera su cierre.
    """
    await app.run_worker_async(concurrency=concurrencia, wait=esperar, install_signal_handlers=False)


async def servir_trabajador(app: App, concurrencia: int) -> None:
    """Abre `app`, corre el trabajador y cierra el conector al terminar, también si lo cancelan mientras abre el pool.

    Con `async with app.open_async()`, una cancelación en medio de la apertura dejaría el pool a medias y su bucle colgado. Si la
    cola tiene vigilancia (`crear_app_procrastinate` con el motor del trabajador), la corre al lado, fuera de la cola: un trabajo
    colgado no la hace esperar (docs/superpowers/specs/2026-11-27-robustez.md §2.1).
    """
    vigia: asyncio.Task[None] | None = None
    try:
        await app.open_async()
        if (vigilancia := vigilancia_de(app)) is not None:
            vigia = asyncio.create_task(vigilancia.correr(), name="vigilancia")
        await ejecutar_trabajador(app, concurrencia)
    finally:
        if vigia is not None:
            vigia.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await vigia
        await app.close_async()
