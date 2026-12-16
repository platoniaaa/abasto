"""La aplicación FastAPI de Abasto: `crear_aplicacion` es la fábrica de uvicorn (06 RF-ARQ-002.CA3).

Todo cuelga de `/api/v1` (07 RF-API-001.CA1), sin middleware de CORS (06 RF-SEG-018.CA3: la web llama a su propio origen) y con el
contrato y la documentación publicados salvo en producción (RF-API-001.CA6, RF-SEG-018.CA7).
"""

import asyncio
import contextlib
import logging
import os
import signal
import threading
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Final

import httpx
import procrastinate
from fastapi import APIRouter, Depends, FastAPI
from sqlalchemy.exc import DBAPIError
from starlette.types import ASGIApp, Receive, Scope, Send

from abasto_api.arranque import MOTIVO_BASE_INALCANZABLE, EstadoArranque, comprobar_arranque, vigilar_arranque
from abasto_api.autenticacion.actividad import MiddlewareActividad
from abasto_api.autenticacion.tasa import CacheClavesSolicitud, LimitadorTasa
from abasto_api.autenticacion.token import ESPERA_JWKS_SEGUNDOS, VerificadorToken
from abasto_api.bd.adaptador import ErrorBaseInalcanzable, ErrorRolIndebido, Motores, crear_motores, leer_claves_plataforma
from abasto_api.claves import ClavesPlataforma
from abasto_api.compras.hilos import configurar_topes
from abasto_api.config import Configuracion, ErrorConfiguracion, cargar_configuracion
from abasto_api.errores import CodigoError, ErrorAbasto, registrar_manejadores
from abasto_api.errores.manejadores import respuesta_de_error
from abasto_api.esquemas.base import rechazar_parametros_de_contexto
from abasto_api.idempotencia import registrar_idempotencia
from abasto_api.limites import LimiteCuerpo
from abasto_api.monitoreo import capturar_excepcion, iniciar_monitoreo
from abasto_api.registros import configurar_registros
from abasto_api.rutas import (
    abastin,
    agenda,
    aprobacion_canal,
    avisos,
    canales_persona,
    canales_webhook,
    cargas,
    cobro,
    companero,
    comprador,
    compras,
    conectores,
    correos_persona,
    datos_empresa,
    empresa,
    fechas_especiales,
    formato_oc,
    invitaciones,
    membresias,
    motor,
    onboarding,
    ordenes,
    panel_fundador,
    pedidos,
    plan_y_soporte,
    precios,
    productos,
    proveedor_publico,
    proveedores,
    push,
    registro,
    salud,
    sesion,
    sucursales,
    traslados,
    traslados_sugeridos,
    usuarios,
    ver,
)
from abasto_api.rutas.plataforma import enrutador_de_plataforma
from abasto_api.solicitud import RUTA_DOCUMENTACION, MiddlewareSolicitud
from abasto_api.trabajador import concurrencia_en_proceso, crear_app_procrastinate, servir_trabajador
from abasto_api.trabajos.encolado import EncoladorProcrastinate, configurar_encolador, crear_cola_de_encolado

_REGISTRO = logging.getLogger("abasto_api.arranque")

PREFIJO_API = "/api/v1"
MOTIVO_ROL_INDEBIDO = "rol indebido"


PLAZO_APAGADO_SEGUNDOS = 30.0
"""Lo que se espera al apagado ordenado (SIGTERM) tras un rol indebido antes de salir a la fuerza con código 1."""


def terminar_proceso(plazo_segundos: float = PLAZO_APAGADO_SEGUNDOS) -> None:
    """Pide el apagado ordenado del proceso (SIGTERM, que uvicorn atiende) y, si en `plazo_segundos` no terminó, sale con 1."""
    temporizador = threading.Timer(plazo_segundos, os._exit, args=(1,))
    temporizador.daemon = True
    temporizador.start()
    signal.raise_signal(signal.SIGTERM)


def _al_terminar_el_vigilante(estado: EstadoArranque, tarea: asyncio.Task[None]) -> None:
    """Si el vigilante termina por una excepción, la API se queda sin estar lista; si fue un rol indebido que apareció cuando
    volvió la base, además se apaga (06 RF-BD-003.CA4: con ese rol la API no arranca) y, mientras tanto, `GuardaDeRol` cierra
    toda ruta que no sea de salud."""
    if tarea.cancelled():
        return
    error = tarea.exception()
    if error is not None:
        estado.lista = False
        estado.motivo = MOTIVO_ROL_INDEBIDO if isinstance(error, ErrorRolIndebido) else "falla del arranque"
        _REGISTRO.error("El vigilante de arranque terminó con %s: %s", type(error).__name__, error)
        capturar_excepcion(error)
        if isinstance(error, ErrorRolIndebido):
            _REGISTRO.error("La API se apaga: %s", error)
            terminar_proceso()


_PREFIJO_SALUD = "/api/v1/salud"  # PREFIJO_API + el prefijo de `rutas.salud`


class GuardaDeRol:
    """Middleware ASGI: con un rol indebido (`estado.motivo == MOTIVO_ROL_INDEBIDO`), toda ruta que no sea de salud responde
    503 `SERVICIO_NO_DISPONIBLE` (base) mientras el proceso se apaga. Va dentro de `MiddlewareSolicitud`, por el id."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        ruta: str = scope.get("path", "")
        if (
            scope["type"] == "http"
            and scope["app"].state.arranque.motivo == MOTIVO_ROL_INDEBIDO
            and ruta != _PREFIJO_SALUD
            and not ruta.startswith(f"{_PREFIJO_SALUD}/")
        ):
            claves: ClavesPlataforma = scope["app"].state.claves
            error = ErrorAbasto(CodigoError.SERVICIO_NO_DISPONIBLE, detalle={"servicio": "base"})
            await respuesta_de_error(error, claves)(scope, receive, send)
            return
        await self.app(scope, receive, send)


async def leer_claves(motores: Motores, base: ClavesPlataforma) -> ClavesPlataforma:
    """Las claves de plataforma vigentes en la base; si no responde (o aún no tiene la tabla), las de la semilla."""
    try:
        valores = await leer_claves_plataforma(motores.api, tuple(ClavesPlataforma.model_fields))
    except (ErrorBaseInalcanzable, DBAPIError) as error:
        _REGISTRO.warning(
            "No se leyeron las claves de plataforma de la base (%s); rigen las de la semilla.", type(error).__name__
        )
        return base
    return base.con_valores(valores)


PAUSA_REINICIO_SEGUNDOS: Final = 10
PAUSA_REINICIO_MAXIMA_SEGUNDOS: Final = 300
CORRIDA_ESTABLE_SEGUNDOS: Final = 600
"""Si el trabajador duró esto antes de caer, la pausa vuelve a la inicial."""


def _al_terminar_el_trabajador(tarea: asyncio.Task[None]) -> None:
    """Si el trabajador termina por una excepción, queda en el registro y en el monitoreo; la API sigue sirviendo."""
    if tarea.cancelled():
        return
    error = tarea.exception()
    if error is not None:
        _REGISTRO.error("El trabajador terminó con %s: %s", type(error).__name__, error)
        capturar_excepcion(error)


async def _servir_trabajador(app: FastAPI, estado: EstadoArranque, vigilante: asyncio.Task[None] | None) -> None:
    """Espera a que la API esté lista (roles y revisión) y corre el trabajador de Procrastinate hasta que lo cancelen.

    Si el trabajador cae (por ejemplo, la base cortó la conexión) o termina solo, se vuelve a levantar después de una pausa que
    crece hasta 5 minutos: sin esto, los correos y las revisiones quedaban detenidos hasta reiniciar la API.
    """
    if vigilante is not None:
        await asyncio.wait({vigilante})
    if not estado.lista:
        return  # el vigilante terminó por un rol indebido: la API ya quedó marcada y el error está registrado
    claves: ClavesPlataforma = app.state.claves
    pausa = PAUSA_REINICIO_SEGUNDOS
    while True:
        inicio = time.monotonic()
        try:
            cola = crear_app_procrastinate(app.state.config, claves, app.state.motores.trabajador)
            await servir_trabajador(cola, concurrencia_en_proceso(claves))
            _REGISTRO.error("El trabajador terminó sin que lo detuvieran")
        except Exception as error:  # cualquier caída se registra y se reintenta; cancelarlo (CancelledError) sí lo detiene
            _REGISTRO.error("El trabajador cayó con %s", type(error).__name__)
            capturar_excepcion(error)
        # Apagar la API con la base caída: la cola puede tapar la cancelación con su propio error y el bucle no terminaría nunca.
        if (tarea := asyncio.current_task()) is not None and tarea.cancelling():
            raise asyncio.CancelledError
        if time.monotonic() - inicio >= CORRIDA_ESTABLE_SEGUNDOS:
            pausa = PAUSA_REINICIO_SEGUNDOS
        await asyncio.sleep(pausa)
        pausa = min(pausa * 2, PAUSA_REINICIO_MAXIMA_SEGUNDOS)


async def _vigilar_y_releer_claves(
    app: FastAPI, motores: Motores, estado: EstadoArranque, con_trabajador: bool, intervalo_segundos: int
) -> None:
    """Vigila el arranque y, cuando la base queda lista, vuelve a leer las claves (arrancó con las de la semilla)."""
    await vigilar_arranque(motores, estado, con_trabajador, intervalo_segundos=intervalo_segundos)
    app.state.claves = await leer_claves(motores, app.state.claves)
    configurar_topes(app.state.claves)


def crear_aplicacion(config: Configuracion | None = None, *, reloj: Callable[[], float] = time.monotonic) -> FastAPI:
    """Arma la aplicación. Sin `config`, la lee del entorno (`cargar_configuracion`).

    `reloj` es el reloj monótono del JWKS en memoria, de los contadores de tasa y de la relectura de claves: las pruebas pasan uno
    falso. Deja en `app.state` el `verificador` del token, el `limitador` de tasa, las `claves_solicitud` y el `cliente_http` del
    JWKS (abierto en el lifespan y cerrado al apagar).
    """
    config = config or cargar_configuracion()
    if config.web_origen is None or config.web_jwks_url is None:  # la API verifica tokens: sin la web no hay a quién creerle
        faltante = "ABASTO_WEB_ORIGEN" if config.web_origen is None else "ABASTO_WEB_JWKS_URL"
        raise ErrorConfiguracion(faltante, f"Falta la variable de entorno {faltante}.")
    claves_iniciales = ClavesPlataforma.por_defecto()
    sin_contrato = config.ambiente != "local"  # contrato y /docs solo en local (revisión de seguridad B1)

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
        # Paso 0: el monitoreo y los registros van antes de cualquier comprobación, para que una falla de arranque quede en ambos.
        iniciar_monitoreo(config)
        configurar_registros(config)
        motores = crear_motores(config, claves_iniciales)
        app.state.motores = motores
        tarea: asyncio.Task[None] | None = None
        tarea_trabajador: asyncio.Task[None] | None = None
        cola_de_encolado: procrastinate.App | None = None
        try:
            claves = await leer_claves(motores, claves_iniciales)
            app.state.claves = claves
            configurar_topes(claves)
            estado: EstadoArranque = app.state.arranque
            try:
                await comprobar_arranque(motores, estado, config.trabajador_en_proceso)
            except ErrorRolIndebido as error:
                _REGISTRO.error("La API no arranca: %s", error)
                capturar_excepcion(error)  # el rechazo por rol indebido queda en el monitoreo (06 RF-BD-003.CA4)
                raise
            if not estado.lista:
                _REGISTRO.warning(
                    "La API arrancó sin estar lista (%s); se reintenta cada %s s.",
                    estado.motivo,
                    claves.api_reintento_despues_segundos,
                )
                tarea = asyncio.create_task(
                    _vigilar_y_releer_claves(
                        app,
                        motores,
                        estado,
                        config.trabajador_en_proceso,
                        intervalo_segundos=claves.api_reintento_despues_segundos,
                    )
                )
                tarea.add_done_callback(lambda terminada: _al_terminar_el_vigilante(estado, terminada))
            # La API encola con su propio rol. Abrir el pool no conecta: una base inalcanzable no cambia el arranque.
            cola_de_encolado = crear_cola_de_encolado(config, claves)
            await cola_de_encolado.open_async()
            app.state.cola = cola_de_encolado
            configurar_encolador(EncoladorProcrastinate(cola_de_encolado))
            if config.trabajador_en_proceso:
                # Después de validar los dos roles. Sin señales propias: las de uvicorn detienen el lifespan (C2, D2).
                tarea_trabajador = asyncio.create_task(_servir_trabajador(app, estado, tarea))
                tarea_trabajador.add_done_callback(_al_terminar_el_trabajador)
                app.state.tarea_trabajador = tarea_trabajador
            yield
        finally:
            for pendiente in (tarea_trabajador, tarea):
                if pendiente is not None:
                    pendiente.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await pendiente
            if cola_de_encolado is not None:
                configurar_encolador(None)
                app.state.cola = None
                with contextlib.suppress(Exception):
                    await cola_de_encolado.close_async()
            await app.state.cliente_http.aclose()
            await motores.api.dispose()
            await motores.trabajador.dispose()

    app = FastAPI(
        title="Abasto",
        version=config.version,
        lifespan=ciclo_de_vida,
        openapi_url=None if sin_contrato else f"{PREFIJO_API}/openapi.json",
        docs_url=None if sin_contrato else RUTA_DOCUMENTACION,
        redoc_url=None,
        swagger_ui_oauth2_redirect_url=None if sin_contrato else f"{RUTA_DOCUMENTACION}/oauth2-redirect",
    )
    app.state.config = config
    app.state.claves = claves_iniciales
    app.state.tarea_trabajador = None
    app.state.cola = None
    app.state.correo = None  # el adaptador de correo se arma la primera vez que una ruta lo pide (correo/dependencias.py)
    app.state.arranque = EstadoArranque(lista=False, motivo=MOTIVO_BASE_INALCANZABLE)
    app.state.cliente_http = httpx.AsyncClient(timeout=ESPERA_JWKS_SEGUNDOS)
    app.state.verificador = VerificadorToken(config.web_jwks_url, config.web_origen, app.state.cliente_http, reloj)
    app.state.limitador = LimitadorTasa(reloj)
    app.state.claves_solicitud = CacheClavesSolicitud(reloj)
    registrar_manejadores(app, claves_iniciales)
    registrar_idempotencia(app)  # antes de GuardaDeRol: el último que se agrega queda por fuera, y este va lo más adentro

    enrutador = APIRouter(prefix=PREFIJO_API, dependencies=[Depends(rechazar_parametros_de_contexto)])
    enrutador.include_router(salud.enrutador)
    enrutador.include_router(sesion.enrutador)
    enrutador.include_router(usuarios.enrutador)
    enrutador.include_router(correos_persona.enrutador)
    enrutador.include_router(registro.enrutador)
    enrutador.include_router(invitaciones.enrutador)
    enrutador.include_router(membresias.enrutador)
    enrutador.include_router(empresa.enrutador)
    enrutador.include_router(datos_empresa.enrutador)
    enrutador.include_router(sucursales.enrutador)
    enrutador.include_router(compras.enrutador)
    enrutador.include_router(ver.enrutador)
    enrutador.include_router(cargas.enrutador)
    enrutador.include_router(abastin.enrutador)
    enrutador.include_router(comprador.enrutador)
    enrutador.include_router(ordenes.enrutador)
    enrutador.include_router(proveedores.enrutador)
    enrutador.include_router(productos.enrutador)
    enrutador.include_router(pedidos.enrutador)
    enrutador.include_router(fechas_especiales.enrutador)
    enrutador.include_router(formato_oc.enrutador)
    enrutador.include_router(aprobacion_canal.enrutador)
    enrutador.include_router(companero.enrutador)
    enrutador.include_router(proveedor_publico.enrutador)
    enrutador.include_router(precios.enrutador)
    enrutador.include_router(onboarding.enrutador)
    enrutador.include_router(enrutador_de_plataforma())
    enrutador.include_router(panel_fundador.enrutador)
    enrutador.include_router(datos_empresa.enrutador_panel)
    enrutador.include_router(cobro.enrutador)
    enrutador.include_router(cobro.enrutador_panel)
    enrutador.include_router(cobro.enrutador_webhook)
    enrutador.include_router(plan_y_soporte.enrutador)
    enrutador.include_router(agenda.enrutador)
    enrutador.include_router(agenda.enrutador_panel)
    enrutador.include_router(traslados_sugeridos.enrutador)
    enrutador.include_router(traslados.enrutador)
    enrutador.include_router(motor.enrutador)
    enrutador.include_router(push.enrutador)
    enrutador.include_router(avisos.enrutador)
    enrutador.include_router(conectores.enrutador)
    enrutador.include_router(conectores.enrutador_plataforma)
    enrutador.include_router(canales_webhook.enrutador)
    enrutador.include_router(canales_persona.enrutador)
    app.include_router(enrutador)

    # El último que se agrega queda por fuera: el id de solicitud envuelve a la actividad, al límite de cuerpo y a la guarda de
    # rol, que responden 413 y 503 con ese id; la actividad actualiza el último acceso después de enviar la respuesta.
    app.add_middleware(GuardaDeRol)
    app.add_middleware(LimiteCuerpo)
    app.add_middleware(MiddlewareActividad)
    app.add_middleware(MiddlewareSolicitud)
    return app
