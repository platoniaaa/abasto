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
from abasto_api.compras import rebotes_oc
from abasto_api.correo.adaptador import AdaptadorCorreo, crear_adaptador_correo
from abasto_api.correo.ciclo import destino_rebotado
from abasto_api.correo.mensaje import (
    Adjunto,
    ErrorCorreo,
    ErrorDestinatario,
    ErrorEnvioPermanente,
    MensajeCorreo,
    ResultadoEnvio,
)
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

TIPOS_SOPORTADOS = ("invitacion", "notificacion", "oc_proveedor", "oc_seguimiento", "oc_anulada")
_ENTIDAD_ENVIO = {
    "invitacion": "invitacion",
    "notificacion": "notificacion",
    "oc_proveedor": "orden_compra",
    "oc_seguimiento": "orden_compra",
    "oc_anulada": "orden_compra",
}
_TIPOS_DE_OC = ("oc_proveedor", "oc_seguimiento", "oc_anulada")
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
    """Un tipo que está en los argumentos pero que este trabajo no sabe mandar (T7-e)."""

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
    tipo: Literal["invitacion", "notificacion", "oc_proveedor", "oc_seguimiento", "oc_anulada"]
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
    OMITIDO_DESTINO_REBOTADO = "omitido_destino_rebotado"
    """La dirección rebotó o se quejó hace menos de 30 días en la empresa: no se llama al proveedor ni se reintenta."""
    OMITIDO_CORREO_OC_PAUSADO = "omitido_correo_oc_pausado"
    """El envío de OC por correo de la empresa está pausado por rebotes o quejas (04 RF-COM-024.CA5)."""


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


_FRENAR_ENVIO = text(
    "UPDATE abasto.envio_correo SET estado = 'fallido', ultimo_error = :codigo WHERE id = :id AND estado = 'en_cola' RETURNING id"
)
_FRENAR_INVITACION = text(
    "UPDATE abasto.invitacion SET correo_error = 'DESTINO_REBOTADO' WHERE id = :id AND estado = 'pendiente'"
)
_FRENAR_OC: dict[str, tuple[str, dict[str, str]]] = {
    # (estado de la OC que espera el correo, correo_estado que le queda según la causa)
    "oc_proveedor": ("aprobada", {"destino_rebotado": "rebotado", "pausa": "fallido"}),
    "oc_anulada": ("anulada", {"destino_rebotado": "fallido", "pausa": "fallido"}),
}
_MARCAR_OC_FRENADA = text(
    "UPDATE abasto.orden_compra SET correo_estado = :nuevo WHERE id = :id AND estado = :estado AND correo_estado = 'pendiente' "
    "RETURNING id"
)


async def _frenar(
    sesion: AsyncSession, argumentos: ArgumentosCorreo, plantilla: str, destinatario: str, causa: rebotes_oc.PorQueNoSale
) -> None:
    """Deja constancia de un correo que la cola no manda: el `envio_correo` queda `fallido` con el código y la fila de dominio,
    marcada. Lo que cambia en la OC queda en la auditoría (`orden_compra.correo_frenado`, actor sistema).

    Quien pidió un correo de OC (quien aprobó la OC, quien la anuló con aviso o quien envió el seguimiento) recibe
    `oc.envio_fallido` en la app en esta misma transacción: nadie debe creer que el proveedor quedó avisado si no lo está
    (RF-COM-011.CA6). Va con la marca, así que no se pierde si algo falla ni se repite en un reintento: solo avisa quien frena
    el correo (el envío pasa `en_cola → fallido` y la OC, si espera el correo, deja `pendiente`)."""
    from abasto_api.auditoria.acciones import Accion as AccionAuditada  # noqa: PLC0415
    from abasto_api.auditoria.registro import registrar_auditoria  # noqa: PLC0415

    envio_id = await _abrir_envio(sesion, argumentos, plantilla, destinatario)
    codigo = "CORREO_OC_PAUSADO" if causa == "pausa" else "DESTINO_REBOTADO"
    if (await sesion.execute(_FRENAR_ENVIO, {"id": envio_id, "codigo": codigo})).first() is None:
        return  # ya estaba frenado: nada nuevo que marcar ni avisar
    if argumentos.tipo == "invitacion":
        await sesion.execute(_FRENAR_INVITACION, {"id": argumentos.referencia_id})
        return
    if argumentos.tipo not in _TIPOS_DE_OC:
        return  # un aviso sigue en la bandeja de la app
    detalle = {"correo": argumentos.tipo, "causa": causa, "envio_correo_id": str(envio_id)}
    antes: dict[str, object] | None = None
    despues: dict[str, object] | None = None
    if argumentos.tipo in _FRENAR_OC:
        estado, nuevos = _FRENAR_OC[argumentos.tipo]
        parametros = {"id": argumentos.referencia_id, "estado": estado, "nuevo": nuevos[causa]}
        if (await sesion.execute(_MARCAR_OC_FRENADA, parametros)).first() is None:
            return
        antes, despues = {"correo_estado": "pendiente"}, {"correo_estado": nuevos[causa]}
    await registrar_auditoria(
        sesion, AccionAuditada.ORDEN_COMPRA_CORREO_FRENADO, "orden_compra", argumentos.referencia_id, antes, despues, detalle
    )
    persona = None if argumentos.tipo == "oc_proveedor" else argumentos.disparado_por
    await rebotes_oc.avisar_envio_fallido(
        sesion, argumentos.referencia_id, argumentos.tipo, causa, persona, avisar_al_causante=True
    )


async def _frenar_si_rebotado(
    sesion: AsyncSession, argumentos: ArgumentosCorreo, plantilla: str, destinatario: str
) -> ResultadoTrabajoCorreo | None:
    """No reintentar en bucle (spec 2026-11-27-rebotes, §1): a una dirección que rebotó o se quejó en los últimos 30 días en esta
    empresa no se le escribe. El trabajo termina sin error, así que la cola no lo reintenta. `None` si se puede mandar."""
    if not await destino_rebotado(sesion, destinatario):
        return None
    await _frenar(sesion, argumentos, plantilla, destinatario, "destino_rebotado")
    return ResultadoTrabajoCorreo.OMITIDO_DESTINO_REBOTADO


async def _frenar_si_pausado(
    sesion: AsyncSession, argumentos: ArgumentosCorreo, destinatario: str
) -> ResultadoTrabajoCorreo | None:
    """04 RF-COM-024.CA5: ningún correo de OC sale mientras el de la empresa esté pausado. Se mira después de saber que el
    correo sigue vigente, para no marcar ni avisar por un trabajo viejo. `None` si se puede mandar."""
    if not await rebotes_oc.correo_oc_pausado(sesion):
        return None
    await _frenar(sesion, argumentos, argumentos.tipo, destinatario, "pausa")
    return ResultadoTrabajoCorreo.OMITIDO_CORREO_OC_PAUSADO


def _clave_de_idempotencia(argumentos: ArgumentosCorreo, token_hash: str | None = None, destinatario: str | None = None) -> str:
    """La clave que Resend guarda 24 horas. Una invitación lleva además el comienzo del hash de su token: cada envío o reenvío
    tiene otro enlace, y con la misma clave y otro cuerpo Resend responde 409 y el enlace nuevo nunca llega (revisión
    12-12-2026 #13)."""
    base = f"{argumentos.tipo}:{argumentos.referencia_id}:{argumentos.revision}"
    if destinatario is not None:  # una OC reenviada a otra dirección es otro correo: con la misma clave no saldría
        base = f"{base}:{hashlib.sha256(destinatario.encode()).hexdigest()[:16]}"
    return base if token_hash is None else f"{base}:{token_hash[:16]}"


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
    if (frenado := await _frenar_si_rebotado(sesion, argumentos, "invitacion", str(fila.correo))) is not None:
        return frenado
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
        clave_idempotencia=_clave_de_idempotencia(argumentos, token_hash),
    )
    return _Preparado(envio_id, mensaje, token_hash)


# ------------------------------------------------------------------------------------- correo al proveedor (comprador digital)

_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


async def _preparar_oc(
    sesion: AsyncSession, argumentos: ArgumentosCorreo, empresa_activa: bool, opciones: OpcionesCorreo | None = None
) -> _Preparado | ResultadoTrabajoCorreo:
    """La OC aprobada con su PDF y su Excel (04 RF-COM-011), o el seguimiento de una atrasada (05 RF-ABA-143).

    El destinatario sale del maestro del proveedor, nunca de la persona (RF-COM-024). Las respuestas van a quien aprobó.
    """
    from abasto_api.compras import seguimiento, servicio  # noqa: PLC0415 -- el correo no carga compras si no manda una OC
    from abasto_api.compras.comprador import texto_clp  # noqa: PLC0415
    from abasto_api.compras.documentos import orden_a_excel, orden_a_pdf  # noqa: PLC0415

    if not empresa_activa:
        return ResultadoTrabajoCorreo.OMITIDO_EMPRESA_NO_DISPONIBLE
    adjuntos: tuple[Adjunto, ...] = ()
    plantilla: str = argumentos.tipo
    enlaces: tuple[str, ...] = ()
    if argumentos.tipo == "oc_anulada":
        anulada = await _fila_de_anulacion(sesion, argumentos.referencia_id, argumentos.disparado_por)
        if anulada is None:
            raise ErrorEntidadNoEncontrada
        # Solo sale si la persona aprobó el aviso al anular: la ruta dejó la OC `anulada` con `correo_estado = 'pendiente'`.
        if anulada.estado != "anulada" or anulada.correo_estado != "pendiente":
            return ResultadoTrabajoCorreo.OMITIDO_YA_NO_VIGENTE
        if anulada.correo_para is None:
            return ResultadoTrabajoCorreo.OMITIDO_SIN_CORREO
        datos = {
            "proveedor": str(anulada.proveedor),
            "numero": str(anulada.numero),
            "empresa": str(anulada.empresa),
            "sucursal": str(anulada.sucursal),
            "firmante": str(anulada.firmante or anulada.empresa),
            "correo_firmante": str(anulada.correo_firmante or ""),
        }
        destinatario = str(anulada.correo_para)
        responder = anulada.correo_firmante
    elif argumentos.tipo == "oc_seguimiento":
        vigente = await seguimiento.fila_para_correo(sesion, argumentos.referencia_id)
        if vigente is None or not vigente.es_atrasada:
            return ResultadoTrabajoCorreo.OMITIDO_YA_NO_VIGENTE
        if vigente.correo_pedidos is None:
            return ResultadoTrabajoCorreo.OMITIDO_SIN_CORREO
        pendiente = await seguimiento.pendiente(sesion, argumentos.referencia_id)
        datos = seguimiento.datos_del_correo(vigente, pendiente, vigente.seguimiento_nota)
        destinatario = str(vigente.correo_pedidos)
        responder = vigente.correo_firmante
    else:
        fila = (
            await sesion.execute(
                text(
                    "SELECT o.estado, o.correo_estado, o.correo_para, o.numero, pv.nombre AS proveedor, s.nombre AS sucursal, "
                    "e.nombre_fantasia AS empresa, o.monto_total_clp, ua.nombre AS firmante, ua.correo AS correo_firmante "
                    "FROM abasto.orden_compra o JOIN abasto.proveedor pv ON pv.id = o.proveedor_id "
                    "JOIN abasto.sucursal s ON s.id = o.sucursal_destino_id JOIN abasto.empresa e ON e.id = o.empresa_id "
                    "LEFT JOIN abasto.usuario ua ON ua.id = o.aprobada_por WHERE o.id = :id FOR UPDATE OF o"
                ),
                {"id": argumentos.referencia_id},
            )
        ).first()
        if fila is None:
            raise ErrorEntidadNoEncontrada
        if fila.estado != "aprobada" or fila.correo_estado != "pendiente":
            if fila.estado == "enviada":
                return ResultadoTrabajoCorreo.OMITIDO_YA_ENVIADO
            return ResultadoTrabajoCorreo.OMITIDO_YA_NO_VIGENTE
        if fila.correo_para is None:
            return ResultadoTrabajoCorreo.OMITIDO_SIN_CORREO
        if (frenado := await _frenar_si_pausado(sesion, argumentos, str(fila.correo_para))) is not None:
            return frenado
        if (frenado := await _frenar_si_rebotado(sesion, argumentos, argumentos.tipo, str(fila.correo_para))) is not None:
            return frenado  # antes del enlace firmado y de los adjuntos: nada cambia salvo las marcas
        documento = await servicio.orden_para_documento(sesion, argumentos.referencia_id)
        datos = {
            "proveedor": str(fila.proveedor),
            "numero": str(fila.numero),
            "empresa": str(fila.empresa),
            "sucursal": str(fila.sucursal),
            "total": texto_clp(fila.monto_total_clp),
            "firmante": str(fila.firmante or fila.empresa),
            "correo_firmante": str(fila.correo_firmante or ""),
        }
        destinatario = str(fila.correo_para)
        responder = fila.correo_firmante
        clave_proveedor = None if opciones is None else (opciones.clave_enlaces_proveedor or opciones.clave_enlaces)
        if opciones is not None and clave_proveedor is not None:
            # El enlace firmado para que el proveedor confirme y marque «despachado»: reemplaza al anterior (un reintento
            # del correo emite uno nuevo y el viejo deja de servir).
            from abasto_api.compras import enlace_proveedor, proveedor_confirma  # noqa: PLC0415

            token, enlace = enlace_proveedor.emitir(
                enlace_proveedor.clave_de(clave_proveedor), argumentos.empresa_id, argumentos.referencia_id
            )
            await proveedor_confirma.guardar_enlace(sesion, enlace)
            datos["enlace"] = enlace_proveedor.url_de(opciones.web_url_base, token)
            plantilla = "oc_proveedor_con_enlace"
            enlaces = (datos["enlace"],)
        adjuntos = (
            Adjunto(f"orden_compra_{fila.numero}.pdf", "application/pdf", orden_a_pdf(documento)),
            Adjunto(f"orden_compra_{fila.numero}.xlsx", _XLSX, orden_a_excel(documento)),
        )
    if (frenado := await _frenar_si_pausado(sesion, argumentos, destinatario)) is not None:
        return frenado
    if (frenado := await _frenar_si_rebotado(sesion, argumentos, argumentos.tipo, destinatario)) is not None:
        return frenado
    envio_id = await _abrir_envio(sesion, argumentos, argumentos.tipo, destinatario)
    asunto, texto_correo, html = renderizar(plantilla, datos)
    mensaje = MensajeCorreo(
        plantilla=argumentos.tipo,
        destinatario=destinatario,
        asunto=asunto,
        texto=texto_correo,
        html=html,
        enlaces=enlaces,
        entidad="orden_compra",
        entidad_id=argumentos.referencia_id,
        empresa_id=argumentos.empresa_id,
        clave_idempotencia=_clave_de_idempotencia(argumentos, destinatario=destinatario),
        adjuntos=adjuntos,
        responder_a=str(responder) if responder else None,
        empresa_nombre=datos.get("empresa"),
    )
    return _Preparado(envio_id, mensaje)


_FALLO_OC_PROVEEDOR = text(
    "UPDATE abasto.orden_compra SET correo_estado = 'fallido' "
    "WHERE id = :id AND estado = 'aprobada' AND correo_estado = 'pendiente' AND correo_para = :para"
)


async def _fila_de_anulacion(sesion: AsyncSession, orden_id: UUID, actor: UUID | None) -> Any:
    """La OC anulada y quién la anuló (`disparado_por`; si falta, quien la envió), para el aviso al proveedor."""
    return (
        await sesion.execute(
            text(
                """
                SELECT o.estado, o.correo_estado, o.correo_para, o.numero, pv.nombre AS proveedor, s.nombre AS sucursal,
                       e.nombre_fantasia AS empresa, ua.nombre AS firmante, ua.correo AS correo_firmante
                  FROM abasto.orden_compra o
                  JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
                  JOIN abasto.sucursal s ON s.id = o.sucursal_destino_id
                  JOIN abasto.empresa e ON e.id = o.empresa_id
                  LEFT JOIN abasto.usuario ua ON ua.id = coalesce(CAST(:actor AS uuid), o.enviada_por, o.aprobada_por)
                 WHERE o.id = :id FOR UPDATE OF o
                """
            ),
            {"id": orden_id, "actor": actor},
        )
    ).first()


async def _marcar_oc(sesion: AsyncSession, tipo: str, orden_id: UUID, resultado: ResultadoEnvio, destinatario: str) -> None:
    """El correo de la OC salió: la OC pasa a `enviada` por correo (04 RF-COM-011.CA3). Suprimido en pruebas, no salió nada.

    Si mientras salía alguien corrigió el correo del proveedor y reenvió la OC (`correo_para` es otro), no se marca: sigue
    pendiente y el trabajo del reenvío la manda a la dirección nueva. Si el proveedor quedó sin correo, vale el que salió."""
    from abasto_api.auditoria.acciones import Accion as AccionAuditada  # noqa: PLC0415
    from abasto_api.auditoria.registro import registrar_auditoria  # noqa: PLC0415
    from abasto_api.compras.ordenes import fijar_fechas_esperadas  # noqa: PLC0415
    from abasto_api.compras.servicio import hoy  # noqa: PLC0415

    if tipo == "oc_anulada":
        estado = "enviado" if resultado.estado == "enviado" else "fallido"
        await sesion.execute(
            text(
                "UPDATE abasto.orden_compra SET correo_estado = :e WHERE id = :id AND estado = 'anulada' "
                "AND correo_estado = 'pendiente'"
            ),
            {"id": orden_id, "e": estado},
        )
        return
    if tipo == "oc_seguimiento":
        if resultado.estado == "enviado":
            await sesion.execute(
                text("UPDATE abasto.orden_compra SET seguimiento_enviado_en = now() WHERE id = :id"), {"id": orden_id}
            )
        return
    if resultado.estado != "enviado":
        await sesion.execute(
            _FALLO_OC_PROVEEDOR,
            {"id": orden_id, "para": destinatario},
        )
        return
    dia = hoy()
    cambiada = (
        await sesion.execute(
            text(
                "UPDATE abasto.orden_compra SET estado = 'enviada', correo_estado = 'enviado', medio_envio = 'correo', "
                "fecha_envio = :hoy, enviada_en = now(), enviada_por = aprobada_por, correo_para = :para "
                "WHERE id = :id AND estado = 'aprobada' AND (correo_para IS NULL OR correo_para = :para) RETURNING id"
            ),
            {"id": orden_id, "hoy": dia, "para": destinatario},
        )
    ).first()
    if cambiada is None:
        return
    await fijar_fechas_esperadas(sesion, orden_id, dia)
    await registrar_auditoria(
        sesion,
        AccionAuditada.ORDEN_COMPRA_ENVIADA,
        "orden_compra",
        orden_id,
        {"estado": "aprobada"},
        {"estado": "enviada"},
        detalle={"medio_envio": "correo"},
    )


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
    if (frenado := await _frenar_si_rebotado(sesion, argumentos, plantilla, destinatario)) is not None:
        return frenado  # el aviso sigue en la bandeja de la app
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
        if argumentos.tipo in _TIPOS_DE_OC:
            return await _preparar_oc(sesion, argumentos, activa, opciones)
        return await _preparar_aviso(sesion, motor, opciones, argumentos, str(empresa.nombre_fantasia), activa, trabajo_id)


async def marcar_fila_de_dominio(
    sesion: AsyncSession,
    tipo: str,
    referencia_id: UUID,
    resultado: ResultadoEnvio,
    destinatario: str,
    token_hash: str | None = None,
) -> None:
    """Marca la fila de dominio en la misma transacción que `envio_correo` (07 RF-BD-031.CA2).

    Una invitación `pendiente` queda con `correo_enviado_en` y sin `correo_error`; si el resultado fue `suprimido_en_pruebas`,
    queda con `correo_error = 'SUPRIMIDO_EN_PRUEBAS'` y sin `correo_enviado_en`. Un aviso queda con `enviada_por_correo_en`
    (también si se suprimió: el trabajo ya terminó y el registro del envío dice qué pasó).

    Con `token_hash`, una invitación se marca solo si todavía tiene ese hash: si un reenvío lo cambió mientras el correo salía, el
    enlace que recibió la persona ya no sirve, la invitación sigue sin enviar y el trabajo del reenvío manda el correo vigente.
    """
    parametros: dict[str, object] = {"id": referencia_id}
    if tipo in _TIPOS_DE_OC:
        await _marcar_oc(sesion, tipo, referencia_id, resultado, destinatario)
        return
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
    await marcar_fila_de_dominio(
        sesion, argumentos.tipo, argumentos.referencia_id, resultado, preparado.mensaje.destinatario, preparado.token_hash
    )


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
        elif argumentos.tipo in _TIPOS_DE_OC:
            if agotado and argumentos.tipo == "oc_anulada":
                await sesion.execute(
                    text(
                        "UPDATE abasto.orden_compra SET correo_estado = 'fallido' WHERE id = :id AND estado = 'anulada' "
                        "AND correo_estado = 'pendiente'"
                    ),
                    {"id": argumentos.referencia_id},
                )
            if agotado and argumentos.tipo == "oc_proveedor":  # 04 RF-COM-011.CA5: la OC sigue aprobada
                await sesion.execute(
                    _FALLO_OC_PROVEEDOR,
                    {"id": argumentos.referencia_id, "para": preparado.mensaje.destinatario},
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
