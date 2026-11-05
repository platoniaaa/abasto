"""El trabajo `correo.enviar`: manda una invitación o un aviso y lo deja registrado (06 RF-ARQ-010, RF-ARQ-007; 07 RF-API-021).

Corre con el contexto de sistema de la empresa (07 RF-BD-004.CA6) y en tres tiempos, para no mandar un correo que no se pueda
marcar ni dejar un enlace que no sirva (D25, T7-c):

1. Transacción A: lee la fila, decide si hay algo que mandar, abre o reutiliza la fila de `envio_correo` (una por envío, que cada
   intento actualiza: T7-d) y, en una invitación, guarda el hash de un token nuevo.
2. Fuera de la transacción llama al adaptador.
3. Transacción B: deja `envio_correo` y la fila de dominio marcadas juntas. Si el adaptador falla, una transacción de falla guarda
   el código del error y, al agotar los reintentos, deja el envío `fallido`.

Ningún registro, error ni argumento lleva una dirección, un enlace, un token o un cuerpo (06 RF-API-021.CA6).
"""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

import procrastinate
from procrastinate.job_context import JobContext
from procrastinate.jobs import Job
from procrastinate.retry import BaseRetryStrategy, RetryDecision
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.avisos.catalogo import CATALOGO
from abasto_api.bd.adaptador import sesion_de_empresa, sesion_de_plataforma
from abasto_api.claves import ClavesPlataforma
from abasto_api.correo.adaptador import AdaptadorCorreo, crear_adaptador_correo
from abasto_api.correo.mensaje import ErrorCorreo, ErrorDestinatario, ErrorEnvioPermanente, MensajeCorreo, ResultadoEnvio
from abasto_api.correo.opciones import OpcionesCorreo
from abasto_api.correo.plantillas import ETIQUETA_DE_ROL, renderizar, texto_de_instante
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.registros import empresa_actual, envolver_trabajo, obtener_registrador, usuario_actual
from abasto_api.solicitud import solicitud_actual
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo, contexto_de_trabajo

NOMBRE_TRABAJO = "correo.enviar"
COLA_CORREO = "correo"
ESPERAS_CORREO_MINUTOS = (1, 5, 15, 60, 240)
"""Las esperas entre reintentos de 06 RF-ARQ-010.CA4. Una prueba las compara con el texto de 06 y con `correo_reintentos_max`."""

TIPOS_SOPORTADOS = ("invitacion", "notificacion")
_ENTIDAD_ENVIO = {"invitacion": "invitacion", "notificacion": "notificacion"}
_ESTADO_DE_EMPRESA_ACTIVA = "activa"


def espera_en_minutos(intentos_previos: int, max_reintentos: int) -> int | None:
    """Los minutos que se espera antes del siguiente intento, o `None` si ya no hay más (los reintentos son `max_reintentos`)."""
    if intentos_previos < 0 or intentos_previos >= max_reintentos or intentos_previos >= len(ESPERAS_CORREO_MINUTOS):
        return None
    return ESPERAS_CORREO_MINUTOS[intentos_previos]


class ErrorTrabajoNoReintentable(ErrorCorreo):
    """El trabajo no tiene arreglo reintentando: argumentos inválidos, una fila que no existe, un tipo sin soporte."""

    CODIGO = "TRABAJO_NO_REINTENTABLE"


class ErrorEntidadNoEncontrada(ErrorTrabajoNoReintentable):
    """La fila de referencia no existe en la empresa del trabajo (o es de otra empresa)."""

    CODIGO = "ENTIDAD_NO_ENCONTRADA"


class ErrorTipoDeCorreoNoSoportado(ErrorTrabajoNoReintentable):
    """`oc_proveedor` es válido en los argumentos y termina sin reintento hasta B6 (T7-e)."""

    CODIGO = "TIPO_DE_CORREO_NO_SOPORTADO"


class ErrorArgumentosDeCorreo(ErrorTrabajoNoReintentable):
    """Los argumentos del trabajo no calzan con `ArgumentosCorreo`."""

    CODIGO = "ARGUMENTOS_INVALIDOS"


def _es_permanente(error: BaseException) -> bool:
    """Un error que reintentar no arregla: lo no reintentable, un fallo permanente del proveedor o un destinatario inválido."""
    return isinstance(error, ErrorTrabajoNoReintentable | ErrorEnvioPermanente | ErrorDestinatario)


class EstrategiaReintentoCorreo(BaseRetryStrategy):
    """Reintenta con `ESPERAS_CORREO_MINUTOS` hasta `max_reintentos` veces, salvo un error permanente."""

    def __init__(self, max_reintentos: int) -> None:
        self._max_reintentos = max_reintentos

    def get_retry_decision(self, *, exception: BaseException, job: Job) -> RetryDecision | None:
        if _es_permanente(exception):
            return None
        espera = espera_en_minutos(job.attempts, self._max_reintentos)
        return None if espera is None else RetryDecision(retry_in={"minutes": espera})


class ArgumentosCorreo(BaseModel):
    """Los argumentos de `correo.enviar` (07 RF-API-018.CA2): solo ids y la traza, nunca un secreto."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    v: Literal[1]
    empresa_id: UUID
    tipo: Literal["invitacion", "notificacion", "oc_proveedor"]
    referencia_id: UUID
    revision: int | None = None
    disparado_por: UUID | None = None
    traza_id: str


class ResultadoTrabajoCorreo(StrEnum):
    """Cómo terminó una ejecución que no falló."""

    ENVIADO = "enviado"
    SUPRIMIDO_EN_PRUEBAS = "suprimido_en_pruebas"
    OMITIDO_YA_ENVIADO = "omitido_ya_enviado"
    OMITIDO_YA_NO_VIGENTE = "omitido_ya_no_vigente"
    OMITIDO_SIN_CORREO = "omitido_sin_correo"
    OMITIDO_EMPRESA_NO_DISPONIBLE = "omitido_empresa_no_disponible"


# ------------------------------------------------------------------------------------------------- transacciones del envío


@dataclass(frozen=True)
class _Preparado:
    """Lo que la transacción A deja listo para llamar al adaptador."""

    envio_id: UUID
    mensaje: MensajeCorreo
    token_hash: str | None = None
    """El hash del token que va en este correo (solo una invitación). Marcar la invitación exige que siga siendo el de la fila: si
    un reenvío lo cambió mientras este trabajo enviaba, el correo ya no es el vigente y no se marca (T12-7)."""


async def _destinatario_de_aviso(sesion: AsyncSession, motor: AsyncEngine, usuario_id: UUID, trabajo_id: str) -> str | None:
    """El correo de la persona del aviso. Un super-admin no es miembro: su fila solo se ve en contexto de plataforma (T7-j)."""
    consulta = text("SELECT correo, eliminado_en IS NOT NULL AS eliminado FROM abasto.usuario WHERE id = :id")
    fila = (await sesion.execute(consulta, {"id": usuario_id})).first()
    if fila is None:
        async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as plataforma:
            fila = (await plataforma.execute(consulta, {"id": usuario_id})).first()
        if fila is None:
            raise ErrorEntidadNoEncontrada
    return None if fila.eliminado else str(fila.correo)


async def _abrir_envio(sesion: AsyncSession, argumentos: ArgumentosCorreo, plantilla: str, destinatario: str) -> UUID:
    """Toma la fila abierta de `envio_correo` de esta entidad y le suma un intento, o crea la primera (T7-d)."""
    entidad = _ENTIDAD_ENVIO[argumentos.tipo]
    abierto = (
        await sesion.execute(
            text(
                "SELECT id FROM abasto.envio_correo WHERE entidad = :entidad AND entidad_id = :entidad_id AND estado = 'en_cola' "
                "ORDER BY creado_en DESC LIMIT 1 FOR UPDATE"
            ),
            {"entidad": entidad, "entidad_id": argumentos.referencia_id},
        )
    ).first()
    if abierto is not None:
        await sesion.execute(
            text(
                "UPDATE abasto.envio_correo SET intentos = intentos + 1, plantilla = :plantilla, destinatario = :destinatario "
                "WHERE id = :id"
            ),
            {"id": abierto.id, "plantilla": plantilla, "destinatario": destinatario},
        )
        return UUID(str(abierto.id))
    creado = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.envio_correo (plantilla, entidad, entidad_id, destinatario, estado, intentos) "
                "VALUES (:plantilla, :entidad, :entidad_id, :destinatario, 'en_cola', 1) RETURNING id"
            ),
            {"plantilla": plantilla, "entidad": entidad, "entidad_id": argumentos.referencia_id, "destinatario": destinatario},
        )
    ).one()
    return UUID(str(creado.id))


def _clave_de_idempotencia(argumentos: ArgumentosCorreo) -> str:
    return f"{argumentos.tipo}:{argumentos.referencia_id}:{argumentos.revision}"


async def _preparar_invitacion(
    sesion: AsyncSession, opciones: OpcionesCorreo, argumentos: ArgumentosCorreo, empresa_nombre: str, empresa_activa: bool
) -> _Preparado | ResultadoTrabajoCorreo:
    fila = (
        await sesion.execute(
            text(
                "SELECT i.correo, i.rol, i.estado, i.vence_en, i.vence_en <= now() AS vencida, "
                "i.correo_enviado_en IS NOT NULL AS enviada, u.nombre AS invitador "
                "FROM abasto.invitacion i LEFT JOIN abasto.usuario u ON u.id = i.invitada_por WHERE i.id = :id FOR UPDATE OF i"
            ),
            {"id": argumentos.referencia_id},
        )
    ).first()
    if fila is None:
        raise ErrorEntidadNoEncontrada
    if not empresa_activa:
        return ResultadoTrabajoCorreo.OMITIDO_EMPRESA_NO_DISPONIBLE
    if fila.enviada:
        return ResultadoTrabajoCorreo.OMITIDO_YA_ENVIADO
    if fila.estado != "pendiente" or fila.vencida:
        return ResultadoTrabajoCorreo.OMITIDO_YA_NO_VIGENTE
    envio_id = await _abrir_envio(sesion, argumentos, "invitacion", str(fila.correo))
    token = secrets.token_urlsafe(32)  # solo viaja en el correo; la base guarda su hash (D25, T7-c)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    await sesion.execute(
        text("UPDATE abasto.invitacion SET token_hash = :hash WHERE id = :id"),
        {"id": argumentos.referencia_id, "hash": token_hash},
    )
    enlace = f"{opciones.web_url_base}/invitacion/{token}"
    datos = {
        "invitador": str(fila.invitador or "Un Administrador"),
        "empresa": empresa_nombre,
        "rol": ETIQUETA_DE_ROL.get(str(fila.rol), str(fila.rol)),
        "enlace": enlace,
        "vence": texto_de_instante(_instante(fila.vence_en)),
    }
    asunto, texto, html = renderizar("invitacion", datos)
    mensaje = MensajeCorreo(
        plantilla="invitacion",
        destinatario=str(fila.correo),
        asunto=asunto,
        texto=texto,
        html=html,
        enlaces=(enlace,),
        entidad="invitacion",
        entidad_id=argumentos.referencia_id,
        empresa_id=argumentos.empresa_id,
        clave_idempotencia=_clave_de_idempotencia(argumentos),
    )
    return _Preparado(envio_id, mensaje, token_hash)


def _instante(valor: object) -> datetime:
    if not isinstance(valor, datetime):
        raise TypeError("se esperaba un instante")
    return valor


def enlace_de_aviso(web_url_base: str, notificacion_id: UUID) -> str:
    """El enlace que abre el aviso en la bandeja (`{base}/avisos?aviso={id}`; lo abre la Tarea 17)."""
    return f"{web_url_base}/avisos?aviso={notificacion_id}"


def enlace_de_preferencias(web_url_base: str) -> str:
    """El enlace a las preferencias de avisos de la persona."""
    return f"{web_url_base}/perfil/avisos"


async def _preparar_aviso(
    sesion: AsyncSession,
    motor: AsyncEngine,
    opciones: OpcionesCorreo,
    argumentos: ArgumentosCorreo,
    empresa_nombre: str,
    empresa_activa: bool,
    trabajo_id: str,
) -> _Preparado | ResultadoTrabajoCorreo:
    fila = (
        await sesion.execute(
            text(
                "SELECT usuario_id, evento, texto, requiere_correo, enviada_por_correo_en IS NOT NULL AS enviada "
                "FROM abasto.notificacion WHERE id = :id FOR UPDATE"
            ),
            {"id": argumentos.referencia_id},
        )
    ).first()
    if fila is None:
        raise ErrorEntidadNoEncontrada
    definicion = CATALOGO.get(str(fila.evento))
    obligatorio = definicion is not None and definicion.obligatorio
    if not empresa_activa and not obligatorio:  # los obligatorios siguen saliendo con la empresa no activa (T7-h)
        return ResultadoTrabajoCorreo.OMITIDO_EMPRESA_NO_DISPONIBLE
    if fila.enviada:
        return ResultadoTrabajoCorreo.OMITIDO_YA_ENVIADO
    if not fila.requiere_correo:
        return ResultadoTrabajoCorreo.OMITIDO_SIN_CORREO
    destinatario = await _destinatario_de_aviso(sesion, motor, UUID(str(fila.usuario_id)), trabajo_id)
    if destinatario is None:
        return ResultadoTrabajoCorreo.OMITIDO_SIN_CORREO
    plantilla = "aviso_obligatorio" if obligatorio else "aviso"
    envio_id = await _abrir_envio(sesion, argumentos, plantilla, destinatario)
    enlace = enlace_de_aviso(opciones.web_url_base, argumentos.referencia_id)
    datos = {"texto": str(fila.texto), "empresa": empresa_nombre, "enlace": enlace}
    if not obligatorio:
        datos["enlace_preferencias"] = enlace_de_preferencias(opciones.web_url_base)
    asunto, texto, html = renderizar(plantilla, datos)
    mensaje = MensajeCorreo(
        plantilla=plantilla,
        destinatario=destinatario,
        asunto=asunto,
        texto=texto,
        html=html,
        enlaces=(enlace,),
        entidad="notificacion",
        entidad_id=argumentos.referencia_id,
        empresa_id=argumentos.empresa_id,
        clave_idempotencia=_clave_de_idempotencia(argumentos),
    )
    return _Preparado(envio_id, mensaje)


async def _preparar(
    motor: AsyncEngine, opciones: OpcionesCorreo, argumentos: ArgumentosCorreo, trabajo_id: str
) -> _Preparado | ResultadoTrabajoCorreo:
    """Transacción A."""
    async with sesion_de_empresa(
        motor, contexto_de_trabajo(argumentos.empresa_id, trabajo_id, argumentos.disparado_por)
    ) as sesion:
        empresa = (
            await sesion.execute(
                text("SELECT nombre_fantasia, estado FROM abasto.empresa WHERE id = :id"), {"id": argumentos.empresa_id}
            )
        ).first()
        if empresa is None:
            raise ErrorEntidadNoEncontrada
        activa = empresa.estado == _ESTADO_DE_EMPRESA_ACTIVA
        if argumentos.tipo == "invitacion":
            return await _preparar_invitacion(sesion, opciones, argumentos, str(empresa.nombre_fantasia), activa)
        return await _preparar_aviso(sesion, motor, opciones, argumentos, str(empresa.nombre_fantasia), activa, trabajo_id)


async def marcar_fila_de_dominio(
    sesion: AsyncSession, tipo: str, referencia_id: UUID, resultado: ResultadoEnvio, token_hash: str | None = None
) -> None:
    """Marca la fila de dominio en la misma transacción que `envio_correo` (07 RF-BD-031.CA2).

    Una invitación `pendiente` queda con `correo_enviado_en` y sin `correo_error`; si el resultado fue `suprimido_en_pruebas`,
    queda con `correo_error = 'SUPRIMIDO_EN_PRUEBAS'` y sin `correo_enviado_en`. Un aviso queda con `enviada_por_correo_en`
    (también si se suprimió: el trabajo ya terminó y el registro del envío dice qué pasó).

    Con `token_hash`, una invitación se marca solo si todavía tiene ese hash: si un reenvío lo cambió mientras el correo salía, el
    enlace que recibió la persona ya no sirve, la invitación sigue sin enviar y el trabajo del reenvío manda el correo vigente.
    """
    parametros: dict[str, object] = {"id": referencia_id}
    if tipo == "invitacion":
        vigente = "estado = 'pendiente'"
        if token_hash is not None:
            vigente += " AND token_hash = :hash"
            parametros["hash"] = token_hash
        if resultado.estado == "enviado":
            consulta = f"UPDATE abasto.invitacion SET correo_enviado_en = now(), correo_error = NULL WHERE id = :id AND {vigente}"
        else:
            consulta = f"UPDATE abasto.invitacion SET correo_error = 'SUPRIMIDO_EN_PRUEBAS' WHERE id = :id AND {vigente}"
    else:
        consulta = "UPDATE abasto.notificacion SET enviada_por_correo_en = now() WHERE id = :id"
    await sesion.execute(text(consulta), parametros)


async def _cerrar_envio(
    sesion: AsyncSession, argumentos: ArgumentosCorreo, preparado: _Preparado, resultado: ResultadoEnvio
) -> None:
    """Transacción B: `envio_correo` y la fila de dominio quedan marcadas juntas."""
    await sesion.execute(text("SELECT id FROM abasto.envio_correo WHERE id = :id FOR UPDATE"), {"id": preparado.envio_id})
    await sesion.execute(
        text(
            "UPDATE abasto.envio_correo SET estado = :estado, proveedor_mensaje_id = :proveedor, ultimo_error = NULL "
            "WHERE id = :id AND estado = 'en_cola'"
        ),
        {"id": preparado.envio_id, "estado": resultado.estado, "proveedor": resultado.proveedor_mensaje_id},
    )
    await marcar_fila_de_dominio(sesion, argumentos.tipo, argumentos.referencia_id, resultado, preparado.token_hash)


async def _registrar_falla(
    motor: AsyncEngine,
    argumentos: ArgumentosCorreo,
    preparado: _Preparado,
    error: ErrorCorreo,
    trabajo_id: str,
    es_ultimo_intento: bool,
) -> None:
    """Transacción de falla (T7-i): guarda el código; al agotar los reintentos deja el envío `fallido`.

    Una invitación queda con `correo_error` (la lista muestra «No pudimos enviar el correo»); un aviso suma `correo_intentos` y
    sigue en la bandeja.
    """
    agotado = _es_permanente(error) or es_ultimo_intento
    envio_id = preparado.envio_id
    async with sesion_de_empresa(
        motor, contexto_de_trabajo(argumentos.empresa_id, trabajo_id, argumentos.disparado_por)
    ) as sesion:
        await sesion.execute(
            text("UPDATE abasto.envio_correo SET ultimo_error = :codigo WHERE id = :id AND estado = 'en_cola'"),
            {"id": envio_id, "codigo": error.codigo},
        )
        if agotado:
            await sesion.execute(
                text("UPDATE abasto.envio_correo SET estado = 'fallido' WHERE id = :id AND estado = 'en_cola'"), {"id": envio_id}
            )
        if argumentos.tipo == "notificacion":
            await sesion.execute(
                text("UPDATE abasto.notificacion SET correo_intentos = correo_intentos + 1 WHERE id = :id"),
                {"id": argumentos.referencia_id},
            )
        elif agotado:
            await sesion.execute(
                text(
                    "UPDATE abasto.invitacion SET correo_error = :codigo "
                    "WHERE id = :id AND estado = 'pendiente' AND token_hash = :hash"
                ),
                {"id": argumentos.referencia_id, "codigo": error.codigo, "hash": preparado.token_hash},
            )
    if agotado:
        capturar_excepcion(error, trabajo_id)


@envolver_trabajo(NOMBRE_TRABAJO)
async def _ejecutar(
    motor: AsyncEngine,
    adaptador: AdaptadorCorreo,
    opciones: OpcionesCorreo,
    argumentos: ArgumentosCorreo,
    trabajo_id: str,
    es_ultimo_intento: bool,
) -> ResultadoTrabajoCorreo:
    preparado = await _preparar(motor, opciones, argumentos, trabajo_id)
    if isinstance(preparado, ResultadoTrabajoCorreo):
        resultado_final = preparado
    else:
        try:
            enviado = await adaptador.enviar(preparado.mensaje)
        except ErrorCorreo as error:
            await _registrar_falla(motor, argumentos, preparado, error, trabajo_id, es_ultimo_intento)
            raise
        async with sesion_de_empresa(
            motor, contexto_de_trabajo(argumentos.empresa_id, trabajo_id, argumentos.disparado_por)
        ) as sesion:
            await _cerrar_envio(sesion, argumentos, preparado, enviado)
        resultado_final = ResultadoTrabajoCorreo(enviado.estado)
    obtener_registrador("trabajador").info(
        f"correo.enviar {resultado_final.value} (traza {argumentos.traza_id})", extra={"trabajo": NOMBRE_TRABAJO}
    )
    return resultado_final


async def enviar_correo(
    motor: AsyncEngine,
    adaptador: AdaptadorCorreo,
    opciones: OpcionesCorreo,
    argumentos: ArgumentosCorreo,
    *,
    trabajo_id: str,
    es_ultimo_intento: bool,
) -> ResultadoTrabajoCorreo:
    """Manda el correo de `argumentos` y lo deja registrado. Vuelve a lanzar el `ErrorCorreo` del adaptador (reintenta la cola).

    Fija `empresa_actual`, `usuario_actual` y `solicitud_actual` mientras corre, para que cada línea de registro lleve los mismos
    valores que la sesión de la base (06 RF-SEG-003.CA7), y los restablece al salir.
    """
    if argumentos.tipo not in TIPOS_SOPORTADOS:
        raise ErrorTipoDeCorreoNoSoportado
    marca_empresa = empresa_actual.set(str(argumentos.empresa_id))
    marca_usuario = usuario_actual.set(None if argumentos.disparado_por is None else str(argumentos.disparado_por))
    marca_solicitud = solicitud_actual.set(trabajo_id)
    try:
        return await _ejecutar(motor, adaptador, opciones, argumentos, trabajo_id, es_ultimo_intento)
    finally:
        solicitud_actual.reset(marca_solicitud)
        usuario_actual.reset(marca_usuario)
        empresa_actual.reset(marca_empresa)


def registrar_correo_enviar(
    app: procrastinate.App,
    motor: AsyncEngine,
    claves: ClavesPlataforma,
    *,
    opciones: OpcionesCorreo,
    adaptador: AdaptadorCorreo | None = None,
) -> None:
    """Declara la tarea `correo.enviar` en la cola `correo`, con su estrategia de reintento. El adaptador se crea al usarla."""
    adaptadores: list[AdaptadorCorreo] = [] if adaptador is None else [adaptador]

    @app.task(
        name=NOMBRE_TRABAJO,
        queue=COLA_CORREO,
        retry=EstrategiaReintentoCorreo(claves.correo_reintentos_max),
        pass_context=True,
    )
    async def correo_enviar(contexto: JobContext, /, **kwargs: Any) -> None:
        try:
            argumentos = ArgumentosCorreo.model_validate(kwargs)
        except ValidationError:
            raise ErrorArgumentosDeCorreo from None  # el error de validación podría citar un valor
        if not adaptadores:
            adaptadores.append(crear_adaptador_correo(opciones))
        trabajo = contexto.job
        await enviar_correo(
            motor,
            adaptadores[0],
            opciones,
            argumentos,
            trabajo_id=str(trabajo.id),
            es_ultimo_intento=trabajo.attempts >= claves.correo_reintentos_max,
        )
