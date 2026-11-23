"""Conversaciones de Abastín guardadas y tope de uso de IA por plan (05 RF-ABA-100; 00 §7.2 `ia_tope_mensual_usd`).

Cada llamada al modelo queda en `consumo_ia` (solo inserción) con su costo estimado según `precio_modelo_ia`. El uso del mes es la
suma de ese costo en el mes calendario de Santiago; si alcanza el tope del plan, Abastín no llama al modelo.
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.adaptadores.claude.conversacion import Llamada
from abasto_api.planes import ClaveLimite, Valor, limite, registrar_contador

LARGO_TITULO: Final = 60
AVISO_FRACCION_DEFECTO: Final = 0.8
"""`ia_tope_aviso_fraccion` de la semilla; se lee de la configuración vigente si está."""
MENSAJES_DE_HISTORIA: Final = 40
"""Los últimos turnos que viajan al modelo: acota el costo de una conversación larga."""

TEXTO_TOPE: Final = (
    "Tu empresa usó todo el tope de Abastín de este mes en su plan ({usado} de {tope} USD). Vuelve el próximo mes o pide el plan"
    " Premium. El resto de Abasto funciona igual."
)

_USO_DEL_MES = text(
    """
    SELECT coalesce(sum(costo_usd_estimado), 0) FROM abasto.consumo_ia
     WHERE instante >= date_trunc('month', now() AT TIME ZONE 'America/Santiago') AT TIME ZONE 'America/Santiago'
    """
)


def version_de(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:12]


async def uso_del_mes(sesion: AsyncSession) -> Decimal:
    """USD estimados del mes en curso. `consumo_ia` no tiene política de sucursal: el Encargado ve el uso de toda la empresa."""
    return Decimal((await sesion.execute(_USO_DEL_MES)).scalar_one())


async def _contador(sesion: AsyncSession) -> Valor:
    return await uso_del_mes(sesion)


registrar_contador(ClaveLimite.IA_TOPE_MENSUAL_USD, _contador, reemplazar=True)


@dataclass(frozen=True)
class Uso:
    usado_usd: float
    tope_usd: float
    fraccion: float
    aviso: bool
    alcanzado: bool


async def _clave(sesion: AsyncSession, nombre: str) -> Any:
    valor = (await sesion.execute(text("SELECT app.configuracion_vigente(:n)"), {"n": nombre})).scalar()
    return None if valor is None else (json.loads(valor) if isinstance(valor, str) else valor)


async def uso(sesion: AsyncSession) -> Uso:
    usado = float(await uso_del_mes(sesion))
    tope = float(await limite(sesion, ClaveLimite.IA_TOPE_MENSUAL_USD))
    aviso_fraccion = await _clave(sesion, "ia_tope_aviso_fraccion")
    umbral = float(aviso_fraccion) if isinstance(aviso_fraccion, int | float) else AVISO_FRACCION_DEFECTO
    fraccion = usado / tope if tope > 0 else 1.0
    return Uso(round(usado, 6), tope, round(fraccion, 4), fraccion >= umbral, usado >= tope)


COSTO_RESERVADO_USD: Final = Decimal("0.10")
"""Lo que se aparta del tope por cada pregunta en curso, antes de llamar al modelo: dos preguntas en paralelo no pasan el tope
juntas. TODO(definitiva): estimarlo con los tokens máximos del turno."""
VIGENCIA_RESERVA_SEGUNDOS: Final = 300
"""Una reserva que no se devolvió (la copia de la API se cayó a mitad de la llamada) deja de contar pasado este plazo."""

_EN_CURSO = text("SELECT coalesce(sum(monto_usd), 0) FROM abasto.reserva_ia WHERE vence_en > now()")
_RESERVAR = text(
    "INSERT INTO abasto.reserva_ia (monto_usd, vence_en) VALUES (:monto, now() + make_interval(secs => :segundos)) RETURNING id"
)


async def reservar(sesion: AsyncSession, empresa_id: UUID) -> tuple[Uso, UUID | None]:
    """Con un candado de la empresa (`pg_advisory_xact_lock`, hasta el fin de la transacción) mira el uso del mes más lo que
    reservan las preguntas en curso (`reserva_ia`, compartida por todas las copias de la API) y, si no llega al tope, reserva
    `COSTO_RESERVADO_USD`. Devuelve el uso y el id de la reserva; `alcanzado` = no se reservó (id `None`)."""
    await sesion.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"abastin_tope:{empresa_id}"})
    actual = await uso(sesion)
    en_curso = Decimal(str((await sesion.execute(_EN_CURSO)).scalar_one()))
    if Decimal(str(actual.usado_usd)) + en_curso >= Decimal(str(actual.tope_usd)):
        usado = float(Decimal(str(actual.usado_usd)) + en_curso)
        return Uso(round(usado, 6), actual.tope_usd, actual.fraccion, actual.aviso, True), None
    reserva = (
        await sesion.execute(_RESERVAR, {"monto": COSTO_RESERVADO_USD, "segundos": VIGENCIA_RESERVA_SEGUNDOS})
    ).scalar_one()
    return actual, reserva


async def liberar(sesion: AsyncSession, reserva_id: UUID) -> None:
    """Devuelve la reserva de una pregunta terminada (con respuesta o sin ella) y borra las vencidas de la empresa."""
    await sesion.execute(
        text("DELETE FROM abasto.reserva_ia WHERE id = :id OR vence_en <= now()"),
        {"id": reserva_id},
    )


async def costo_de(sesion: AsyncSession, llamada: Llamada) -> Decimal:
    """Costo con `precio_modelo_ia` (USD por millón de tokens).

    TODO(definitiva): la tabla de precios aún no trae el modelo del prototipo; se usa el precio más alto de la tabla, para que el
    tope nunca se cuente de menos.
    """
    precios: dict[str, dict[str, float]] = await _clave(sesion, "precio_modelo_ia") or {}
    precio = precios.get(llamada.modelo)
    if precio is None and precios:
        precio = max(precios.values(), key=lambda p: p.get("salida", 0))
    if precio is None:
        precio = {"entrada": 0.0, "salida": 0.0, "lectura_cache": 0.0, "escritura_cache_5min": 0.0}
    total = (
        llamada.tokens_entrada * precio.get("entrada", 0)
        + llamada.tokens_salida * precio.get("salida", 0)
        + llamada.tokens_cache_lectura * precio.get("lectura_cache", 0)
        + llamada.tokens_cache_escritura * precio.get("escritura_cache_5min", 0)
    )
    return (Decimal(str(total)) / Decimal(1_000_000)).quantize(Decimal("0.000001"))


async def abrir(
    sesion: AsyncSession, primer_texto: str, contexto: dict[str, Any] | None, instrucciones: str, herramientas: str
) -> UUID:
    titulo = primer_texto.strip().replace("\n", " ")[:LARGO_TITULO]
    conversacion_id: UUID = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.conversacion (titulo, contexto_pagina, instrucciones_version, herramientas_version) "
                "VALUES (:t, CAST(:c AS jsonb), :i, :h) RETURNING id"
            ),
            {"t": titulo, "c": None if contexto is None else json.dumps(contexto), "i": instrucciones, "h": herramientas},
        )
    ).scalar_one()
    return conversacion_id


async def historia(sesion: AsyncSession, conversacion_id: UUID) -> list[dict[str, Any]] | None:
    """Los turnos visibles, en orden; `None` si la conversación no existe o no es de la persona (la RLS Uc la oculta)."""
    existe = (await sesion.execute(text("SELECT 1 FROM abasto.conversacion WHERE id = :c"), {"c": conversacion_id})).first()
    if existe is None:
        return None
    filas = await sesion.execute(
        text(
            "SELECT rol, contenido, creado_en FROM abasto.mensaje WHERE conversacion_id = :c AND rol IN ('usuario', 'abastin') "
            "AND contenido IS NOT NULL ORDER BY creado_en, id"
        ),
        {"c": conversacion_id},
    )
    return [{"rol": f.rol, "texto": f.contenido, "creado_en": f.creado_en} for f in filas]


async def guardar_pregunta(sesion: AsyncSession, conversacion_id: UUID, texto_pregunta: str, cliente_id: UUID | None) -> None:
    await sesion.execute(
        text(
            "INSERT INTO abasto.mensaje (conversacion_id, rol, contenido, mensaje_cliente_id) VALUES (:c, 'usuario', :t, :m) "
            "ON CONFLICT (conversacion_id, mensaje_cliente_id) WHERE mensaje_cliente_id IS NOT NULL DO NOTHING"
        ),
        {"c": conversacion_id, "t": texto_pregunta, "m": cliente_id},
    )


async def guardar_respuesta(
    sesion: AsyncSession,
    conversacion_id: UUID,
    usuario_id: UUID,
    texto_respuesta: str,
    herramientas_usadas: Sequence[str],
    llamadas: Sequence[Llamada],
) -> None:
    """Un `consumo_ia` por llamada al modelo y el mensaje de Abastín ligado a la última."""
    ultimo: UUID | None = None
    for intento, llamada in enumerate(llamadas, start=1):
        ultimo = (
            await sesion.execute(
                text(
                    """
                    INSERT INTO abasto.consumo_ia (usuario_id, conversacion_id, funcion, modelo, tokens_entrada, tokens_salida,
                                                   tokens_cache_lectura, tokens_cache_escritura, intento, stop_reason,
                                                   costo_usd_estimado, id_solicitud_proveedor)
                    VALUES (:u, :c, 'asesor', :modelo, :e, :s, :cl, :ce, :i, :stop, :costo, :id) RETURNING id
                    """
                ),
                {
                    "u": usuario_id,
                    "c": conversacion_id,
                    "modelo": llamada.modelo,
                    "e": llamada.tokens_entrada,
                    "s": llamada.tokens_salida,
                    "cl": llamada.tokens_cache_lectura,
                    "ce": llamada.tokens_cache_escritura,
                    "i": min(intento, 32767),
                    "stop": llamada.stop_reason,
                    "costo": await costo_de(sesion, llamada),
                    "id": llamada.id_solicitud,
                },
            )
        ).scalar_one()
    await sesion.execute(
        text(
            "INSERT INTO abasto.mensaje (conversacion_id, rol, contenido, datos, consumo_ia_id) "
            "VALUES (:c, 'abastin', :t, CAST(:d AS jsonb), :consumo)"
        ),
        {
            "c": conversacion_id,
            "t": texto_respuesta,
            "d": json.dumps({"herramientas": list(herramientas_usadas)}),
            "consumo": ultimo,
        },
    )
    await sesion.execute(text("UPDATE abasto.conversacion SET ultima_actividad_en = now() WHERE id = :c"), {"c": conversacion_id})


async def listar(sesion: AsyncSession) -> Sequence[Any]:
    return (
        await sesion.execute(
            text(
                """
                SELECT c.id, coalesce(c.titulo, 'Conversación') AS titulo, c.ultima_actividad_en, c.contexto_pagina,
                       (SELECT count(*) FROM abasto.mensaje m WHERE m.conversacion_id = c.id AND m.rol IN ('usuario', 'abastin'))
                           AS mensajes
                  FROM abasto.conversacion c
                 WHERE c.tipo = 'asesor'
                 ORDER BY c.ultima_actividad_en DESC LIMIT 50
                """
            )
        )
    ).all()


EVENTO_TOPE_CERCANO: Final = "ia.tope_cercano"
EVENTO_TOPE_ALCANZADO: Final = "ia.tope_alcanzado"


async def avisar_cruce(sesion: AsyncSession, antes: Uso, despues: Uso) -> str | None:
    """Avisa a los Administradores al cruzar el 80 % (umbral de configuración) y el 100 % del tope del mes, una vez por cruce.

    Sin estado guardado: el cruce solo ocurre una vez en el mes, porque el uso del mes no baja. Devuelve el evento emitido.
    """
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415

    mes = (await sesion.execute(text("SELECT to_char(now() AT TIME ZONE 'America/Santiago', 'YYYY-MM')"))).scalar_one()
    porcentaje = round(despues.fraccion * 100)
    if despues.alcanzado and not antes.alcanzado:
        evento, texto = (
            EVENTO_TOPE_ALCANZADO,
            f"Abastín llegó al 100 % del tope de IA de este mes ({despues.usado_usd:.2f} de {despues.tope_usd:.2f} USD). "
            "Hasta el próximo mes no consulta el modelo; el resto de Abasto funciona igual.",
        )
    elif despues.aviso and not antes.aviso:
        evento, texto = (
            EVENTO_TOPE_CERCANO,
            f"Abastín ya usó el {porcentaje} % del tope de IA de este mes "
            f"({despues.usado_usd:.2f} de {despues.tope_usd:.2f} USD).",
        )
    else:
        return None
    await emitir_evento(sesion, evento, ContenidoEvento(proceso_id=f"{evento}:{mes}", texto=texto))
    return evento
