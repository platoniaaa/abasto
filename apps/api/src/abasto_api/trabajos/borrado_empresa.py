"""El trabajo `empresa.eliminar`: borra las empresas cuyo plazo de arrepentimiento venció.

Cumple 01 RF-PLAT-083, 06 RF-SEG-028 y 07 RF-API-023.

Corre cada hora. Por cada empresa `por_eliminar` mantiene su alerta en el panel y sus avisos por correo (programado, recordatorio
y, si se canceló, cancelado) y, si su plazo venció, en este orden:

1. manda el correo «Eliminamos <empresa>» a su gente (una vez por clave; una falla temporal espera la pasada siguiente);
2. borra los canales y el push de su gente (`ANTES_DE_LAS_BAJAS`) y da de baja las cuentas que no pertenecen a otra empresa
   (`app.dar_de_baja_miembros_empresa`);
3. borra tabla por tabla, por lotes, cada lote en su transacción (`app.eliminar_datos_empresa_lote`), en `ORDEN_DE_BORRADO`;
4. cierra con `app.finalizar_eliminacion_empresa`, que recorre el catálogo y se niega si queda una sola fila.

Cada paso se puede repetir: si se corta, la pasada siguiente sigue donde quedó y la cuenta de filas no se pierde. Los permisos no
dependen de este código: las funciones de puerta exigen el contexto de esa empresa, el estado `por_eliminar` y el plazo cumplido.

No usa `lock` de Procrastinate: un proceso que muere deja el trabajo `doing` y su candado frenaría todos los borrados. En su
lugar, cada empresa se toma con un candado consultivo de transacción (`candado_de_empresa`): si el proceso muere, la base lo
suelta. Otro trabajo, `mantencion.borrados_atrasados`, avisa si una empresa sigue ahí 24 horas después (también lo hace la API).

TODO(definitiva): borrar `empresas/{empresa_id}/` del almacenamiento y dejar `borrados/{empresa_id}.json` en el bucket de respaldo
(06 RF-SEG-028.CA2 y CA5); la versión 1 no tiene almacenamiento de objetos ni esa credencial.
"""

from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Final
from uuid import UUID

import procrastinate
from procrastinate.job_context import JobContext
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.bd.adaptador import leer_claves_plataforma, sesion_de_empresa, sesion_de_plataforma
from abasto_api.correo.adaptador import AdaptadorCorreo, crear_adaptador_correo
from abasto_api.correo.ciclo import EnvioCiclo, ResultadoCiclo, enviar_del_ciclo
from abasto_api.correo.opciones import OpcionesCorreo
from abasto_api.correo.plantillas import texto_de_instante
from abasto_api.correo.programacion import clave_idempotencia
from abasto_api.empresas.eliminacion import ajustar_como_sistema, alertar_atrasados
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.planes import FILA_PLAN_ASIGNADO
from abasto_api.registros import obtener_registrador
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo, contexto_de_trabajo
from abasto_api.trabajos.correos_ciclo import envios_del_borrado

NOMBRE_TRABAJO: Final = "empresa.eliminar"
NOMBRE_ATRASADOS: Final = "mantencion.borrados_atrasados"
COLA_MANTENCION: Final = "mantencion"
CLAVE_LOTE: Final = "purga_lote_filas"
CUENTA_ELIMINADA: Final = "Tu cuenta de Abasto también se eliminará, porque solo pertenece a esta empresa."
CUENTA_SIGUE: Final = "Tu cuenta sigue activa en tus otras empresas."

ORDEN_DE_BORRADO: Final[tuple[str, ...]] = (
    "recepcion_linea",
    "recepcion",
    "aviso_canal",
    "orden_compra_pregunta_recepcion",
    "compra_calzada",
    "solicitud_sucursal",
    "pregunta_compra",
    "orden_compra_linea",
    "orden_compra",
    "ajuste_manual",
    "traslado_recepcion",
    "traslado_linea",
    "traslado",
    "resultado_traslado",
    "resultado_motor",
    "corrida_motor",
    "venta",
    "foto_stock",
    "comprometido",
    "politica_asignada",
    "producto_equivalencia",
    "producto_proveedor",
    "producto",
    "proveedor",
    "configuracion_motor",
    "carga_parte",
    "carga_previa",
    "mapeo_columna",
    "mensaje",
    "consumo_ia",
    "conversacion",
    "reserva_ia",
    "onboarding",
    "conector_ejecucion",
    "conector",
    "suscripcion_push",
    "canal_persona",
    "canal_preferido",
    "matutino_persona",
    "notificacion",
    "reunion",
    "integracion_plan_pago",
    "cobro",
    FILA_PLAN_ASIGNADO,
    "solicitud_plan_pago",
    "auditoria",
    "acceso_soporte",
    "invitacion",
    "membresia_sucursal",
    "membresia",
    "sucursal",
    "clave_idempotencia",
    "resumen_empresa",
    "alerta_plataforma",
    "envio_correo",
)
"""Hijas antes que madres (07 RF-BD-030.CA1). `envio_correo` va al final: guarda qué correos del borrado ya salieron.

Una prueba compara la lista con el catálogo y con las claves foráneas: una tabla nueva con `empresa_id` la hace fallar."""

ANTES_DE_LAS_BAJAS: Final[tuple[str, ...]] = ("suscripcion_push", "canal_persona")
"""Lo que la baja de una cuenta borra sola (`app.borrar_datos_personales_de_usuario`): se borra antes, por lotes, para que
quede en la cuenta de filas. También van en `ORDEN_DE_BORRADO`, por si algo entró entre medio."""

Latido = Callable[[], Awaitable[None]]
ESPERA_SIN_LATIDO: Final = "10min"
"""Cuánto puede callar la conexión del candado: cada lote la despierta; si el proceso se cuelga, la base suelta la empresa."""

RETENIDAS: Final[Mapping[str, str]] = {}
"""Tablas con `empresa_id` que se conservan, con su motivo. Hoy ninguna: solo queda la fila de `empresa` (registro mínimo de 00
§6.7) y la fila de plataforma `empresa.eliminada` de `auditoria`, que no lleva `empresa_id`."""

_EMPRESAS = text(
    "SELECT id, estado = 'por_eliminar' AS por_eliminar, "
    "coalesce(estado = 'por_eliminar' AND eliminacion_programada_en <= now(), false) AS vencida FROM abasto.empresa "
    "WHERE estado = 'por_eliminar' "
    "OR (estado IN ('activa', 'suspendida') AND eliminacion_cancelada_en > now() - interval '7 days') "
    "ORDER BY eliminacion_programada_en, id"
)
_TOMAR = text("SELECT pg_try_advisory_xact_lock(hashtextextended('empresa.eliminar:' || app.empresa_actual()::text, 0))")
_VENCIDA = text(
    "SELECT nombre_fantasia, eliminacion_programada_en, now() AS ahora, "
    "(app.configuracion_vigente('retencion_respaldo_dias_corridos') #>> '{}')::int AS dias_respaldo "
    "FROM abasto.empresa WHERE id = app.empresa_actual() AND estado = 'por_eliminar' AND eliminacion_programada_en <= now()"
)
_MIEMBROS = text(
    "SELECT u.id, coalesce(u.nombre, u.correo) AS nombre, u.correo, m.rol = 'administrador' AS administra "
    "FROM abasto.membresia m JOIN abasto.usuario u ON u.id = m.usuario_id "
    "WHERE m.empresa_id = app.empresa_actual() AND u.eliminado_en IS NULL AND (m.estado = 'activa' OR u.id = ANY (:bajas)) "
    "ORDER BY u.correo"
)
_BAJAS = text("SELECT b FROM app.dar_de_baja_miembros_empresa(app.empresa_actual(), :simular) AS b")
_LOTE = text("SELECT app.eliminar_datos_empresa_lote(app.empresa_actual(), :tabla, :limite)")
_FINALIZAR = text("SELECT app.finalizar_eliminacion_empresa(app.empresa_actual())")
_ALERTA_FALLIDO = text(
    "UPDATE abasto.alerta_plataforma SET ocurrencias = least(ocurrencias + 1, 32767), ultima_ocurrencia_en = now() "
    "WHERE empresa_id = app.empresa_actual() AND tipo = 'borrado_fallido' AND estado = 'abierta'"
)
_ABRIR_ALERTA_FALLIDO = text(
    "INSERT INTO abasto.alerta_plataforma (empresa_id, tipo, detalle) "
    "VALUES (app.empresa_actual(), 'borrado_fallido', '{}'::jsonb) ON CONFLICT DO NOTHING"
)


@dataclass(frozen=True)
class ResultadoPasada:
    eliminadas: int = 0
    en_espera: int = 0
    fallidas: int = 0


async def _envios_de_despedida(sesion: AsyncSession, empresa_id: UUID) -> list[EnvioCiclo]:
    """01 RF-PLAT-083.CA3 y CA4: a los Administradores, y a quien además pierde su cuenta."""
    empresa = (await sesion.execute(_VENCIDA)).first()
    if empresa is None:
        return []
    bajas = [UUID(str(f.b)) for f in await sesion.execute(_BAJAS, {"simular": True})]
    envios: list[EnvioCiclo] = []
    for m in await sesion.execute(_MIEMBROS, {"bajas": bajas}):
        usuario_id = UUID(str(m.id))
        if not m.administra and usuario_id not in bajas:
            continue
        etapa = empresa.eliminacion_programada_en.isoformat()
        envios.append(
            EnvioCiclo(
                empresa_id=empresa_id,
                usuario_id=usuario_id,
                destinatario=str(m.correo),
                plantilla="empresa_eliminada",
                datos={
                    "nombre": str(m.nombre),
                    "empresa": str(empresa.nombre_fantasia),
                    "fecha": texto_de_instante(empresa.ahora),
                    "cuenta": CUENTA_ELIMINADA if usuario_id in bajas else CUENTA_SIGUE,
                    "dias_respaldo": str(empresa.dias_respaldo),
                },
                clave=clave_idempotencia("empresa_eliminada", empresa_id, usuario_id, etapa),
                entidad="empresa",
                entidad_id=empresa_id,
            )
        )
    return envios


@asynccontextmanager
async def candado_de_empresa(motor: AsyncEngine, empresa_id: UUID, trabajo_id: str) -> AsyncIterator[Latido | None]:
    """El latido si esta pasada tomó la empresa; `None` si otra la tiene. Un proceso muerto la suelta con su conexión.

    Es de transacción (no de sesión) para que sirva detrás de un pooler, en una conexión aparte que no hace nada más.
    """
    async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
        await sesion.execute(text(f"SET LOCAL idle_in_transaction_session_timeout = '{ESPERA_SIN_LATIDO}'"))

        async def latido() -> None:
            await sesion.execute(text("SELECT 1"))

        yield latido if (await sesion.execute(_TOMAR)).scalar_one() else None


async def _enviar(
    motor: AsyncEngine, adaptador: AdaptadorCorreo, opciones: OpcionesCorreo, envios: Sequence[EnvioCiclo], trabajo_id: str
) -> bool:
    """`True` si no queda un correo por mandar."""
    listos = True
    for envio in envios:
        resultado = await enviar_del_ciclo(motor, adaptador, opciones, envio, trabajo_id)
        listos = listos and resultado not in (ResultadoCiclo.PENDIENTE, ResultadoCiclo.EN_CURSO)
    return listos


async def _avisar(
    motor: AsyncEngine, adaptador: AdaptadorCorreo, opciones: OpcionesCorreo, empresa_id: UUID, trabajo_id: str
) -> None:
    """Los avisos del borrado que falten (01 RF-PLAT-081.CA4 y 082.CA2). Un correo pendiente se retoma en la pasada siguiente."""
    async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
        envios = await envios_del_borrado(sesion, empresa_id, opciones.web_url_base)
    await _enviar(motor, adaptador, opciones, envios, trabajo_id)


async def _despedir(
    motor: AsyncEngine, adaptador: AdaptadorCorreo, opciones: OpcionesCorreo, empresa_id: UUID, trabajo_id: str
) -> bool:
    """`True` si ya no queda un correo por mandar. Una falla temporal espera la pasada siguiente; `MAX_INTENTOS` lo acota."""
    async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
        envios = await _envios_de_despedida(sesion, empresa_id)
    return await _enviar(motor, adaptador, opciones, envios, trabajo_id)


async def borrar_datos(motor: AsyncEngine, empresa_id: UUID, trabajo_id: str, limite: int, latido: Latido | None = None) -> None:
    """Bajas, borrado por lotes y cierre. Idempotente: repetirlo tras un corte termina lo que faltaba."""
    contexto = contexto_de_trabajo(empresa_id, trabajo_id, None)

    async def vaciar(tablas: Sequence[str]) -> None:
        for tabla in tablas:
            while True:
                async with sesion_de_empresa(motor, contexto) as sesion:
                    borradas = int((await sesion.execute(_LOTE, {"tabla": tabla, "limite": limite})).scalar_one())
                if latido is not None:
                    await latido()
                if borradas < limite:
                    break

    await vaciar(ANTES_DE_LAS_BAJAS)
    async with sesion_de_empresa(motor, contexto) as sesion:
        await sesion.execute(_BAJAS, {"simular": False})
    await vaciar(ORDEN_DE_BORRADO)
    async with sesion_de_empresa(motor, contexto) as sesion:
        await sesion.execute(_FINALIZAR)


async def _anotar_falla(motor: AsyncEngine, empresa_id: UUID, trabajo_id: str) -> None:
    async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
        if (await sesion.execute(_ALERTA_FALLIDO)).rowcount == 0:  # type: ignore[attr-defined]
            await sesion.execute(_ABRIR_ALERTA_FALLIDO)


async def pasada(motor: AsyncEngine, adaptador: AdaptadorCorreo, opciones: OpcionesCorreo, trabajo_id: str) -> ResultadoPasada:
    """Una pasada por todas las empresas `por_eliminar`. Una que falla no detiene a las demás."""
    eliminadas = en_espera = fallidas = 0
    claves = await leer_claves_plataforma(motor, [CLAVE_LOTE])
    limite = max(1, min(int(str(claves.get(CLAVE_LOTE, 10_000))), 100_000))
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        empresas = [(UUID(str(f.id)), bool(f.por_eliminar), bool(f.vencida)) for f in await sesion.execute(_EMPRESAS)]
    for empresa_id, por_eliminar, vencida in empresas:
        try:
            if not vencida:
                await ajustar_como_sistema(motor, empresa_id, trabajo_id)
                await _avisar(motor, adaptador, opciones, empresa_id, trabajo_id)
                en_espera += por_eliminar
                continue
            async with candado_de_empresa(motor, empresa_id, trabajo_id) as latido:
                if latido is not None and await _despedir(motor, adaptador, opciones, empresa_id, trabajo_id):
                    await borrar_datos(motor, empresa_id, trabajo_id, limite, latido)
                    eliminadas += 1
                else:
                    en_espera += 1
        except Exception as error:  # noqa: BLE001 -- 01 RF-PLAT-083.CA6: sigue `por_eliminar`, alerta y se reintenta
            fallidas += 1
            capturar_excepcion(error, trabajo_id)
            try:
                await _anotar_falla(motor, empresa_id, trabajo_id)
            except Exception as otro:  # noqa: BLE001
                capturar_excepcion(otro, trabajo_id)
    resultado = ResultadoPasada(eliminadas, en_espera, fallidas)
    if empresas:
        obtener_registrador("trabajador").info(f"{NOMBRE_TRABAJO}: {resultado}", extra={"trabajo": NOMBRE_TRABAJO})
    return resultado


def registrar_borrado_de_empresas(
    app: procrastinate.App, motor: AsyncEngine, opciones: OpcionesCorreo, adaptador: AdaptadorCorreo | None = None
) -> None:
    """Declara la tarea periódica (cada hora, minuto 23) en la cola `mantencion`."""
    adaptadores: list[AdaptadorCorreo] = [] if adaptador is None else [adaptador]

    def _adaptador() -> AdaptadorCorreo:
        if not adaptadores:
            adaptadores.append(crear_adaptador_correo(opciones))
        return adaptadores[0]

    @app.periodic(cron="23 * * * *", periodic_id=NOMBRE_TRABAJO)
    @app.task(name=NOMBRE_TRABAJO, queue=COLA_MANTENCION, pass_context=True, queueing_lock=NOMBRE_TRABAJO)
    async def empresa_eliminar(contexto: JobContext, timestamp: int) -> Any:
        del timestamp
        await pasada(motor, _adaptador(), opciones, str(contexto.job.id))

    @app.periodic(cron="47 * * * *", periodic_id=NOMBRE_ATRASADOS)
    @app.task(name=NOMBRE_ATRASADOS, queue=COLA_MANTENCION, pass_context=True, queueing_lock=NOMBRE_ATRASADOS)
    async def borrados_atrasados(contexto: JobContext, timestamp: int) -> Any:
        del timestamp
        return await alertar_atrasados(motor, str(contexto.job.id))
