"""El envío de un correo del ciclo de vida con idempotencia guardada en la base (proto/correos, parte 2).

Lo usan el trabajo diario y los disparadores por evento (`abasto_api.trabajos.correos_ciclo`). Cada envío lleva su clave
`tipo:empresa:sujeto:etapa` en `envio_correo.clave_idempotencia` (índice único): la fila se crea antes de llamar al adaptador, así
que dos pasadas del trabajador, o un trabajo que se repite, no mandan dos veces la misma etapa. Tomar la fila es un plazo
(`PLAZO_TOMA_MINUTOS`): mientras una pasada la tiene tomada (está enviando), otra que corre a la vez la ve `EN_CURSO` y no la
reenvía. Una fila que quedó `en_cola` (el proveedor falló, o el proceso cayó a medio envío) se retoma cuando vence el plazo, hasta
`MAX_INTENTOS`, y luego queda `fallida`. Los diarios los retoma la pasada siguiente; los de evento, el reintento del trabajo
`correo.evento` (`ResultadoCiclo.PENDIENTE`).

Las plantillas opcionales (`CATEGORIA_OPCIONAL`) respetan la preferencia de la persona (`correo.{categoria}` en
`preferencia_aviso`, leída con `app.preferencias_correo`, que la empresa del contexto limita a sus miembros) y llevan el enlace
firmado de baja y `List-Unsubscribe`. Sin clave HMAC no se puede firmar la baja, así que un opcional no sale.

Los números del correo vienen siempre del motor o de la base («Abasto calcula, Abastín conversa»): este módulo no los inventa.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.bd.adaptador import sesion_de_empresa, sesion_de_plataforma
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.baja import clave_de_baja, enlace_de_baja, enlace_de_baja_un_clic, evento_de_preferencia, firmar_baja
from abasto_api.correo.mensaje import ErrorCorreo, ErrorDestinatario, ErrorEnvioPermanente, MensajeCorreo
from abasto_api.correo.opciones import OpcionesCorreo
from abasto_api.correo.plantillas import CATEGORIA_OPCIONAL, renderizar
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo, contexto_de_trabajo

MAX_INTENTOS = 5
"""Las pasadas que se intenta un correo del ciclo antes de dejarlo `fallido` (como `correo_reintentos_max`)."""
PLAZO_TOMA_MINUTOS = 15
"""Cuánto dura tomada una fila `en_cola` desde su último cambio: antes de eso, otra pasada no la retoma (puede estar enviándose).

Si el proceso cae justo después de que el proveedor aceptó el correo, al vencer el plazo se manda otra vez (al menos una vez): el
adaptador lleva `clave_idempotencia` para que el proveedor lo descarte. TODO(definitiva): confirmar la idempotencia del proveedor.
"""


class ResultadoCiclo(StrEnum):
    ENVIADO = "enviado"
    SUPRIMIDO_EN_PRUEBAS = "suprimido_en_pruebas"
    OMITIDO_YA_ENVIADO = "omitido_ya_enviado"
    OMITIDO_POR_PREFERENCIA = "omitido_por_preferencia"
    OMITIDO_SIN_CLAVE_DE_BAJA = "omitido_sin_clave_de_baja"
    EN_CURSO = "en_curso"
    """Otra pasada tiene la fila tomada (dentro del plazo): esta no la manda."""
    PENDIENTE = "pendiente"
    """El proveedor falló de forma temporal: la fila sigue `en_cola` y se reintenta cuando vence el plazo."""
    FALLIDO = "fallido"
    """Falla permanente o sin más intentos: la fila queda `fallida`."""


@dataclass(frozen=True)
class EnvioCiclo:
    """Un correo por mandar. `empresa_id` nulo es un correo de plataforma (el resumen del fundador)."""

    empresa_id: UUID | None
    usuario_id: UUID
    destinatario: str
    plantilla: str
    datos: Mapping[str, str]
    clave: str
    entidad: str
    entidad_id: UUID | None


def _sesion(motor: AsyncEngine, empresa_id: UUID | None, trabajo_id: str) -> object:
    if empresa_id is None:
        return sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id))
    return sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None))


async def quiere_el_opcional(sesion: AsyncSession, usuario_id: UUID, plantilla: str) -> bool:
    """`False` solo si la persona apagó la categoría de esta plantilla. Una esencial siempre es `True`."""
    categoria = CATEGORIA_OPCIONAL.get(plantilla)
    if categoria is None:
        return True
    fila = (
        await sesion.execute(
            text("SELECT por_correo FROM app.preferencias_correo(:evento, CAST(:usuarios AS uuid[]))"),
            {"evento": evento_de_preferencia(categoria), "usuarios": [str(usuario_id)]},
        )
    ).first()
    return True if fila is None else bool(fila.por_correo)


_TOMAR = text(
    """
    INSERT INTO abasto.envio_correo
        (empresa_id, plantilla, entidad, entidad_id, destinatario, estado, intentos, clave_idempotencia)
    VALUES (:empresa, :plantilla, :entidad, :entidad_id, :destinatario, 'en_cola', 1, :clave)
    ON CONFLICT (clave_idempotencia) WHERE clave_idempotencia IS NOT NULL DO NOTHING
    RETURNING id
    """
)
_RETOMAR = text(
    """
    UPDATE abasto.envio_correo SET intentos = intentos + 1
     WHERE clave_idempotencia = :clave AND estado = 'en_cola'
       AND intentos < :maximo AND actualizado_en < now() - make_interval(mins => :plazo)
    RETURNING id, intentos
    """
)
_ESTADO = text("SELECT estado FROM abasto.envio_correo WHERE clave_idempotencia = :clave")
DIAS_SIN_ESCRIBIR_TRAS_REBOTE: Final = 30
_REBOTADO = text(
    "SELECT 1 FROM abasto.envio_correo WHERE estado = 'rebotado' AND lower(destinatario) = lower(:destino) "
    "AND rebotado_en > now() - make_interval(days => :dias) LIMIT 1"
)
_POR_REBOTE = text(
    "UPDATE abasto.envio_correo SET estado = 'fallido', ultimo_error = 'DESTINO_REBOTADO' WHERE id = :id AND estado = 'en_cola'"
)


async def destino_rebotado(sesion: AsyncSession, destinatario: str) -> bool:
    """`True` si esta dirección rebotó o se quejó hace menos de 30 días. La RLS deja ver solo los envíos de la misma empresa
    (o los de plataforma): un rebote de otra empresa no se cruza."""
    parametros = {"destino": destinatario, "dias": DIAS_SIN_ESCRIBIR_TRAS_REBOTE}
    return (await sesion.execute(_REBOTADO, parametros)).first() is not None


async def _tomar(sesion: AsyncSession, envio: EnvioCiclo) -> tuple[UUID, int] | ResultadoCiclo:
    """(fila, intentos) de este envío, nueva o retomada; o por qué no se manda ahora.

    Retomar es un solo `UPDATE` con la condición del plazo: si dos pasadas llegan a la vez, la segunda espera el candado de la
    fila, vuelve a evaluar la condición (el `UPDATE` de la primera ya movió `actualizado_en`) y no la toma.
    """
    nueva = (
        await sesion.execute(
            _TOMAR,
            {
                "empresa": envio.empresa_id,
                "plantilla": envio.plantilla,
                "entidad": envio.entidad,
                "entidad_id": envio.entidad_id,
                "destinatario": envio.destinatario,
                "clave": envio.clave,
            },
        )
    ).first()
    if nueva is not None:
        return UUID(str(nueva.id)), 1
    parametros = {"clave": envio.clave, "plazo": PLAZO_TOMA_MINUTOS, "maximo": MAX_INTENTOS}
    retomada = (await sesion.execute(_RETOMAR, parametros)).first()
    if retomada is not None:
        return UUID(str(retomada.id)), int(retomada.intentos)
    estado = (await sesion.execute(_ESTADO, {"clave": envio.clave})).scalar()
    return ResultadoCiclo.EN_CURSO if estado == "en_cola" else ResultadoCiclo.OMITIDO_YA_ENVIADO


async def enviar_del_ciclo(
    motor: AsyncEngine,
    adaptador: AdaptadorCorreo,
    opciones: OpcionesCorreo,
    envio: EnvioCiclo,
    trabajo_id: str,
    ahora: datetime | None = None,
) -> ResultadoCiclo:
    """Manda `envio` una sola vez por clave. No lanza por fallas del proveedor: quedan en la fila (`PENDIENTE` o `FALLIDO`)."""
    datos = dict(envio.datos)
    baja: str | None = None
    opcional = envio.plantilla in CATEGORIA_OPCIONAL
    if opcional:
        if opciones.clave_enlaces is None:
            return ResultadoCiclo.OMITIDO_SIN_CLAVE_DE_BAJA
        token = firmar_baja(clave_de_baja(opciones.clave_enlaces), envio.usuario_id, envio.plantilla, ahora or datetime.now(UTC))
        datos["enlace_baja"] = enlace_de_baja(opciones.web_url_base, token)
        baja = enlace_de_baja_un_clic(opciones.web_url_base, token)
    asunto, texto_correo, html = renderizar(envio.plantilla, datos)
    async with _sesion(motor, envio.empresa_id, trabajo_id) as sesion:  # type: ignore[attr-defined]
        if opcional and not await quiere_el_opcional(sesion, envio.usuario_id, envio.plantilla):
            return ResultadoCiclo.OMITIDO_POR_PREFERENCIA
        tomada = await _tomar(sesion, envio)
        if not isinstance(tomada, ResultadoCiclo) and await destino_rebotado(sesion, envio.destinatario):
            # No reintentar en bucle (spec 2026-11-27-cobro, §4): a una dirección que rebotó no se le vuelve a escribir.
            await sesion.execute(_POR_REBOTE, {"id": tomada[0]})
            return ResultadoCiclo.FALLIDO
    if isinstance(tomada, ResultadoCiclo):
        return tomada
    envio_id, intentos = tomada
    mensaje = MensajeCorreo(
        plantilla=envio.plantilla,
        destinatario=envio.destinatario,
        asunto=asunto,
        texto=texto_correo,
        html=html,
        enlaces=tuple(v for k, v in datos.items() if k.startswith("enlace")),
        entidad=envio.entidad,
        entidad_id=envio.entidad_id,
        empresa_id=envio.empresa_id,
        clave_idempotencia=envio.clave,
        baja=baja,
    )
    try:
        resultado = await adaptador.enviar(mensaje)
    except ErrorCorreo as error:
        agotado = isinstance(error, ErrorEnvioPermanente | ErrorDestinatario) or intentos >= MAX_INTENTOS
        async with _sesion(motor, envio.empresa_id, trabajo_id) as sesion:  # type: ignore[attr-defined]
            await sesion.execute(
                text(
                    "UPDATE abasto.envio_correo SET ultimo_error = :codigo, "
                    "estado = CASE WHEN :agotado THEN 'fallido' ELSE estado END WHERE id = :id AND estado = 'en_cola'"
                ),
                {"id": envio_id, "codigo": error.codigo, "agotado": agotado},
            )
        return ResultadoCiclo.FALLIDO if agotado else ResultadoCiclo.PENDIENTE
    async with _sesion(motor, envio.empresa_id, trabajo_id) as sesion:  # type: ignore[attr-defined]
        await sesion.execute(
            text(
                "UPDATE abasto.envio_correo SET estado = :estado, proveedor_mensaje_id = :proveedor, ultimo_error = NULL "
                "WHERE id = :id AND estado = 'en_cola'"
            ),
            {"id": envio_id, "estado": resultado.estado, "proveedor": resultado.proveedor_mensaje_id},
        )
    return ResultadoCiclo(resultado.estado)
