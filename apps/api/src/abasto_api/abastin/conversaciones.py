"""Conversaciones de Abasto guardadas y tope de uso de IA por plan (05 RF-ABA-100; 00 §7.2 `ia_tope_mensual_usd`).

Cada llamada al modelo queda en `consumo_ia` (solo inserción) con su costo estimado según `precio_modelo_ia`. El uso del mes es la
suma de ese costo en el mes calendario de Santiago; si lo que más puede costar la próxima llamada no cabe en el tope del plan,
Abasto no llama al modelo.
"""

import hashlib
import json
import logging
from collections.abc import Callable, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.abastin import precios
from abasto_api.abastin.ia import Llamada
from abasto_api.planes import ClaveLimite, limite, registrar_contador

_REGISTRO = logging.getLogger("abasto_api.abastin.conversaciones")

LARGO_TITULO: Final = 60
AVISO_FRACCION_DEFECTO: Final = 0.8
"""`ia_tope_aviso_fraccion` de la semilla; se lee de la configuración vigente si está."""
MENSAJES_DE_HISTORIA: Final = 40
"""Los últimos turnos que viajan al modelo: acota el costo de una conversación larga."""

TEXTO_TOPE: Final = (
    "A tu empresa no le queda tope de Abasto este mes para otra consulta ({usado} de {tope} USD usados). Vuelve el próximo mes o"
    " pide el plan Premium. El resto de la app funciona igual."
)
TEXTO_EN_CURSO: Final = (
    "Hay otra pregunta en curso en tu empresa y lo que queda del tope de este mes no alcanza para las dos a la vez."
    " Prueba de nuevo en un momento."
)
TEXTO_RESPONDIENDO: Final = "Todavía estoy revisando tu pregunta. Vuelve a enviarla en un momento para ver la respuesta."
TEXTO_LARGA: Final = (
    "Lo que queda del tope de Abasto este mes no alcanza para seguir esta consulta: es larga o revisó muchos datos."
    " Prueba en una conversación nueva o con una pregunta más corta."
)
TEXTO_LARGA_NUEVA: Final = (
    "Lo que queda del tope de Abasto este mes no alcanza para esta consulta: es larga o revisó muchos datos."
    " Prueba con una pregunta más corta."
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


async def _contador(sesion: AsyncSession) -> Decimal:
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
    tope_plan = await limite(sesion, ClaveLimite.IA_TOPE_MENSUAL_USD)
    if tope_plan is None:
        raise RuntimeError("ia_tope_mensual_usd no puede ser nulo")
    tope = float(tope_plan)
    aviso_fraccion = await _clave(sesion, "ia_tope_aviso_fraccion")
    umbral = float(aviso_fraccion) if isinstance(aviso_fraccion, int | float) else AVISO_FRACCION_DEFECTO
    fraccion = usado / tope if tope > 0 else 1.0
    return Uso(round(usado, 6), tope, round(fraccion, 4), fraccion >= umbral, usado >= tope)


VIGENCIA_RESERVA_SEGUNDOS: Final = 300
"""Una reserva que no se devolvió (la copia de la API se cayó a mitad de la llamada) deja de contar pasado este plazo. Es mayor
que `ia.PLAZO_SEGUNDOS`: una pregunta en curso nunca pierde la suya."""

Cupo = Literal["si", "en_curso", "larga", "tope"]
"""Si la próxima llamada cabe en el tope y, si no, por qué: hay otra pregunta en curso, la conversación pesa más que lo que queda
(una nueva sí cabe), o el tope del mes se alcanzó. Solo el último bloquea y avisa."""

_CANDADO = text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))")
_EN_CURSO = text("SELECT coalesce(sum(monto_usd), 0) FROM abasto.reserva_ia WHERE vence_en > now()")
_RESERVAR = text(
    "INSERT INTO abasto.reserva_ia (id, monto_usd, vence_en) VALUES (:id, :monto, now() + make_interval(secs => :segundos))"
)


async def _candado(sesion: AsyncSession, empresa_id: UUID) -> None:
    """Uno por empresa y hasta el fin de la transacción, en todas las copias de la API: quien lo tiene ve el uso y las reservas
    sin que cambien entre una lectura y la otra."""
    await sesion.execute(_CANDADO, {"k": f"abastin_tope:{empresa_id}"})


async def reservar(
    sesion: AsyncSession, empresa_id: UUID, reserva_id: UUID, maxima: Llamada, minima: Llamada
) -> tuple[Uso, Cupo, Decimal]:
    """Aparta del tope lo más que puede costar la próxima llamada, en lugar de lo que esta pregunta tenía apartado. No reserva
    si lo usado en el mes, lo apartado por otras preguntas y esta llamada pasarían el tope: dos preguntas en paralelo, en
    cualquier copia de la API, no lo pasan juntas. `minima` es lo más que cuesta empezar una conversación nueva: si ni eso cabe,
    el tope del mes se alcanzó (y se avisa). Devuelve el uso (con `alcanzado` en ese caso), el cupo y lo apartado."""
    await _candado(sesion, empresa_id)
    await liberar(sesion, reserva_id)
    actual = await uso(sesion)
    monto = await _costo_reserva(sesion, maxima)
    libre = Decimal(str(actual.tope_usd)) - Decimal(str(actual.usado_usd))
    en_curso = Decimal(str((await sesion.execute(_EN_CURSO)).scalar_one()))
    if en_curso + monto <= libre:
        await sesion.execute(_RESERVAR, {"id": reserva_id, "monto": monto, "segundos": VIGENCIA_RESERVA_SEGUNDOS})
        return actual, "si", monto
    if await _costo_reserva(sesion, minima) > libre:
        await _avisar_alcanzado(sesion, actual)
        return replace(actual, alcanzado=True), "tope", Decimal(0)
    return actual, "en_curso" if monto <= libre else "larga", Decimal(0)


async def liberar(sesion: AsyncSession, reserva_id: UUID) -> None:
    """Devuelve la reserva de una pregunta y borra las vencidas de la empresa."""
    await sesion.execute(
        text("DELETE FROM abasto.reserva_ia WHERE id = :id OR vence_en <= now()"),
        {"id": reserva_id},
    )


AbrirTransaccion = Callable[[], AbstractAsyncContextManager[AsyncSession]]


class LibretaIA:
    """El tope de la empresa durante una pregunta (`ia.Libreta`): la reserva de la próxima llamada y el consumo de las hechas.

    Cada llamada se guarda apenas vuelve, en la misma transacción que devuelve lo apartado: el tope nunca la ve dos veces ni deja
    de verla. Si la base falla al guardar, la reserva queda y `cerrar` lo intenta otra vez.
    """

    def __init__(self, abrir_transaccion: AbrirTransaccion, empresa_id: UUID, usuario_id: UUID, minima: Llamada) -> None:
        self._abrir = abrir_transaccion
        self._minima = minima
        self._apartado = Decimal(0)
        self._empresa_id = empresa_id
        self._usuario_id = usuario_id
        self._id = uuid4()
        self._pendientes: list[Llamada] = []
        self._hechas = 0
        self.conversacion_id: UUID | None = None
        self.ultimo_consumo: UUID | None = None
        self.cupo: Cupo = "si"
        self.uso: Uso | None = None
        """El de la última vez que se miró el tope."""
        self._al_empezar: Uso | None = None
        """Contra él se mide si esta pregunta cruzó el umbral del aviso."""

    async def apartar_en(self, sesion: AsyncSession, maxima: Llamada) -> bool:
        self.uso, self.cupo, self._apartado = await reservar(sesion, self._empresa_id, self._id, maxima, self._minima)
        self._al_empezar = self._al_empezar or self.uso
        return self.cupo == "si"

    async def apartar(self, maxima: Llamada) -> bool:
        async with self._abrir() as sesion:
            return await self.apartar_en(sesion, maxima)

    async def _guardar_pendientes(self, sesion: AsyncSession) -> None:
        assert self.conversacion_id is not None
        hechas = self._hechas
        for llamada in self._pendientes:
            hechas += 1
            self.ultimo_consumo = await guardar_consumo(sesion, self.conversacion_id, self._usuario_id, llamada, hechas)

    async def anotar(self, llamada: Llamada) -> None:
        self._pendientes.append(llamada)
        async with self._abrir() as sesion:
            await _candado(sesion, self._empresa_id)
            await self._guardar_pendientes(sesion)
            await liberar(sesion, self._id)
            costo = await costo_de(sesion, llamada)
        self._confirmar()
        if costo > self._apartado:
            # El proveedor informó más tokens que los que se calcularon como máximo: se cuenta lo informado y queda a la vista.
            _REGISTRO.warning("Una llamada a la IA costó más que lo apartado del tope: %s USD de %s", costo, self._apartado)

    def _confirmar(self) -> None:
        self._hechas += len(self._pendientes)
        self._pendientes.clear()

    async def cerrar(self) -> None:
        """Termine como termine la pregunta: guarda lo pagado que falte, devuelve la reserva y avisa si se cruzó el umbral."""
        async with self._abrir() as sesion:
            await _candado(sesion, self._empresa_id)
            await self._guardar_pendientes(sesion)
            await liberar(sesion, self._id)
        self._confirmar()
        if self._hechas and self._al_empezar is not None:
            async with self._abrir() as sesion:
                await avisar_cruce(sesion, self._al_empezar, await uso(sesion))


async def costo_de(sesion: AsyncSession, llamada: Llamada) -> Decimal:
    """Costo con `precio_modelo_ia` de la configuración o, si no trae el modelo, con `precios.PRECIOS` (USD por millón de tokens).

    Un modelo sin precio en ninguna parte se cuenta al precio conservador: el tope nunca se cuenta de menos (05 RF-ABA-090.CA4).
    TODO(definitiva): pasar los precios de `precios.py` a `precio_modelo_ia` y abrir la alerta `precio_ia_faltante`.
    """
    tabla: dict[str, dict[str, float]] = await _clave(sesion, "precio_modelo_ia") or {}
    return precios.costo(llamada, precios.precio_de(llamada.modelo, tabla))


async def _costo_reserva(sesion: AsyncSession, llamada: Llamada) -> Decimal:
    tabla: dict[str, dict[str, float]] = await _clave(sesion, "precio_modelo_ia") or {}
    return max(precios.costo(llamada, precios.precio_reserva(llamada.modelo, tabla)), Decimal("0.000001"))


async def abrir(
    sesion: AsyncSession,
    primer_texto: str,
    contexto: dict[str, Any] | None,
    instrucciones: str,
    herramientas: str,
    tipo: str = "asesor",
) -> UUID:
    """Abre una conversación. `tipo = 'onboarding'` es la ayuda de puesta en marcha (p. ej. completar un proveedor, T3 de
    confianza): no gasta el cupo de mensajes del plan gratis; el tope de IA en US$ sigue acotando su costo."""
    titulo = primer_texto.strip().replace("\n", " ")[:LARGO_TITULO]
    conversacion_id: UUID = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.conversacion (titulo, contexto_pagina, instrucciones_version, herramientas_version, tipo) "
                "VALUES (:t, CAST(:c AS jsonb), :i, :h, :tipo) RETURNING id"
            ),
            {
                "t": titulo,
                "c": None if contexto is None else json.dumps(contexto),
                "i": instrucciones,
                "h": herramientas,
                "tipo": tipo,
            },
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


REVISADO_VIGENCIA_MINUTOS: Final = 30
"""Cuánto sirve lo que ya se revisó para una pregunta que quedó sin responder: pasado eso, los datos pudieron cambiar."""


VIGENCIA_EN_CURSO_SEGUNDOS: Final = VIGENCIA_RESERVA_SEGUNDOS
"""Cuánto vale la marca de una pregunta que se está respondiendo si la copia de la API se cayó y no la borró. Es mayor que
`ia.PLAZO_SEGUNDOS`: mientras la pregunta puede seguir llamando al modelo, nadie la empieza de nuevo."""


@dataclass(frozen=True)
class PreguntaPrevia:
    """Una pregunta que la web manda otra vez con el mismo id."""

    id: UUID
    conversacion_id: UUID
    creado_en: datetime
    respuesta: str | None
    herramientas: tuple[str, ...]
    aprobaciones: tuple[dict[str, Any], ...]
    en_curso: bool
    """Otro envío de la misma pregunta se está respondiendo ahora."""
    revisado: tuple[tuple[str, Any], ...]
    """(herramienta, resultado) de lo que ya se pagó y no alcanzó a responderse, si sigue vigente."""
    propuestas_proveedor: tuple[dict[str, Any], ...] = ()
    """Las tarjetas «Esto voy a guardar» de la respuesta ya dada (confianza T3)."""
    preguntas_recepcion: tuple[dict[str, Any], ...] = ()
    """Las tarjetas «¿Llegó el pedido?» de la respuesta ya dada (04 RF-COM-035)."""


_PREVIA = text(
    "SELECT m.id, m.conversacion_id, m.creado_en, "
    "coalesce((m.datos ->> 'en_curso_hasta')::timestamptz > clock_timestamp(), false) AS en_curso "
    "FROM abasto.mensaje m JOIN abasto.conversacion c ON c.id = m.conversacion_id "
    "WHERE m.mensaje_cliente_id = :m AND m.rol = 'usuario' AND m.contenido = :t AND m.creado_por = :u "
    "AND (CAST(:c AS uuid) IS NULL OR m.conversacion_id = :c) ORDER BY m.creado_en LIMIT 1"
)
_SU_RESPUESTA = text(
    "SELECT contenido, datos FROM abasto.mensaje WHERE conversacion_id = :c AND rol = 'abastin' "
    "AND datos ->> 'pregunta' = :p ORDER BY creado_en LIMIT 1"
)
_REVISADO = text(
    "SELECT herramienta, datos -> 'resultado' AS resultado FROM abasto.mensaje WHERE conversacion_id = :c "
    "AND rol = 'herramienta' AND datos ->> 'pregunta' = :p AND creado_en > now() - make_interval(mins => :minutos) "
    "ORDER BY creado_en, (datos ->> 'orden')::int"
)


async def pregunta_previa(
    sesion: AsyncSession, usuario_id: UUID, cliente_id: UUID, texto_pregunta: str, conversacion_id: UUID | None
) -> PreguntaPrevia | None:
    """La misma pregunta de la misma persona, si ya se guardó. Sirve aunque el navegador no sepa en qué conversación quedó.

    Hasta el fin de la transacción, los envíos de esa pregunta pasan de a uno: dos a la vez no abren dos conversaciones ni la
    empiezan dos veces. Quien la empieza deja su marca (`marcar_en_curso`) antes de confirmar."""
    await sesion.execute(_CANDADO, {"k": f"abastin_pregunta:{usuario_id}:{cliente_id}"})
    parametros = {"m": cliente_id, "t": texto_pregunta, "u": usuario_id, "c": conversacion_id}
    fila = (await sesion.execute(_PREVIA, parametros)).first()
    if fila is None:
        return None
    respuesta = (await sesion.execute(_SU_RESPUESTA, {"c": fila.conversacion_id, "p": str(fila.id)})).first()
    datos = {} if respuesta is None else respuesta.datos or {}
    revisado = await sesion.execute(
        _REVISADO, {"c": fila.conversacion_id, "p": str(fila.id), "minutos": REVISADO_VIGENCIA_MINUTOS}
    )
    return PreguntaPrevia(
        id=fila.id,
        conversacion_id=fila.conversacion_id,
        creado_en=fila.creado_en,
        respuesta=None if respuesta is None else str(respuesta.contenido),
        herramientas=tuple(datos.get("herramientas", ())),
        aprobaciones=tuple(datos.get("aprobaciones", ())),
        en_curso=bool(fila.en_curso),
        propuestas_proveedor=tuple(datos.get("propuestas_proveedor", ())),
        preguntas_recepcion=tuple(datos.get("preguntas_recepcion", ())),
        revisado=tuple((str(f.herramienta), f.resultado) for f in revisado),
    )


async def marcar_en_curso(sesion: AsyncSession, pregunta_id: UUID, intento: UUID) -> None:
    await sesion.execute(
        text(
            "UPDATE abasto.mensaje SET datos = jsonb_build_object('intento', CAST(:i AS text), "
            "'en_curso_hasta', clock_timestamp() + make_interval(secs => :s)) WHERE id = :id"
        ),
        {"id": pregunta_id, "i": str(intento), "s": VIGENCIA_EN_CURSO_SEGUNDOS},
    )


async def desmarcar_en_curso(sesion: AsyncSession, pregunta_id: UUID, intento: UUID) -> None:
    """Solo la marca propia: si venció y otro envío la tomó, la suya queda."""
    await sesion.execute(
        text("UPDATE abasto.mensaje SET datos = NULL WHERE id = :id AND datos ->> 'intento' = :i"),
        {"id": pregunta_id, "i": str(intento)},
    )


async def guardar_revisado(
    sesion: AsyncSession, conversacion_id: UUID, pregunta_id: UUID, revisado: Sequence[tuple[str, Any]]
) -> None:
    """Lo que devolvieron las herramientas de una pregunta que no alcanzó a responderse: al reintentarla no se paga otra vez."""
    for orden, (herramienta, resultado) in enumerate(revisado):
        await sesion.execute(
            text(
                "INSERT INTO abasto.mensaje (conversacion_id, rol, herramienta, datos) "
                "VALUES (:c, 'herramienta', :h, CAST(:d AS jsonb))"
            ),
            {
                "c": conversacion_id,
                "h": herramienta,
                "d": json.dumps(
                    {"pregunta": str(pregunta_id), "orden": orden, "resultado": resultado}, ensure_ascii=False, default=str
                ),
            },
        )


def con_lo_revisado(pregunta: str, revisado: Sequence[tuple[str, Any]]) -> str:
    """La pregunta con los datos de Abasto que ya se revisaron para ella. Sin lo que escribió el modelo al pedirlos: eso nunca
    respalda una cifra."""
    if not revisado:
        return pregunta
    datos = "\n".join(f"{h}: {json.dumps(r, ensure_ascii=False, default=str)}" for h, r in revisado)
    return f"{pregunta}\n\nDatos de Abasto ya revisados para esta pregunta (úsalos, no los pidas de nuevo):\n{datos}"


async def guardar_pregunta(
    sesion: AsyncSession, conversacion_id: UUID, texto_pregunta: str, cliente_id: UUID | None
) -> UUID | None:
    """El id del mensaje, o `None` si la conversación ya tenía uno con ese id de la web."""
    pregunta_id: UUID | None = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.mensaje (conversacion_id, rol, contenido, mensaje_cliente_id) VALUES (:c, 'usuario', :t, :m) "
                "ON CONFLICT (conversacion_id, mensaje_cliente_id) WHERE mensaje_cliente_id IS NOT NULL DO NOTHING RETURNING id"
            ),
            {"c": conversacion_id, "t": texto_pregunta, "m": cliente_id},
        )
    ).scalar()
    return pregunta_id


async def guardar_consumo(sesion: AsyncSession, conversacion_id: UUID, usuario_id: UUID, llamada: Llamada, intento: int) -> UUID:
    """El `consumo_ia` de una llamada al modelo."""
    consumo_id: UUID = (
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
    return consumo_id


TIPO_ASESOR: Final = "asesor"
TIPO_ONBOARDING: Final = "onboarding"
"""Las únicas conversaciones que gastan el cupo de mensajes de Gratis; `onboarding` y `carga` no (T2 de confianza)."""


async def tipo_de(sesion: AsyncSession, conversacion_id: UUID) -> str | None:
    """El tipo de la conversación (`asesor`, `onboarding` o `carga`); `None` si no existe o no es de la persona."""
    fila = (await sesion.execute(text("SELECT tipo FROM abasto.conversacion WHERE id = :c"), {"c": conversacion_id})).first()
    return None if fila is None else str(fila[0])


async def guardar_aviso_de_sistema(
    sesion: AsyncSession, conversacion_id: UUID, texto_aviso: str, pregunta_id: UUID | None
) -> None:
    """Un texto fijo de Abasto (rol `sistema`), sin llamar a la IA: p. ej. el cupo de mensajes del mes alcanzado."""
    datos = {} if pregunta_id is None else {"pregunta": str(pregunta_id)}
    await sesion.execute(
        text("INSERT INTO abasto.mensaje (conversacion_id, rol, contenido, datos) VALUES (:c, 'sistema', :t, CAST(:d AS jsonb))"),
        {"c": conversacion_id, "t": texto_aviso, "d": json.dumps(datos, ensure_ascii=False)},
    )
    await sesion.execute(text("UPDATE abasto.conversacion SET ultima_actividad_en = now() WHERE id = :c"), {"c": conversacion_id})


async def guardar_respuesta(
    sesion: AsyncSession,
    conversacion_id: UUID,
    texto_respuesta: str,
    herramientas_usadas: Sequence[str],
    consumo_id: UUID | None,
    pregunta_id: UUID | None = None,
    aprobaciones: Sequence[dict[str, Any]] = (),
    propuestas_proveedor: Sequence[dict[str, Any]] = (),
    preguntas_recepcion: Sequence[dict[str, Any]] = (),
) -> None:
    """El mensaje de Abasto, ligado a su pregunta y al consumo de su última llamada."""
    datos: dict[str, Any] = {"herramientas": list(herramientas_usadas), "aprobaciones": list(aprobaciones)}
    if propuestas_proveedor:
        datos["propuestas_proveedor"] = list(propuestas_proveedor)
    if preguntas_recepcion:
        datos["preguntas_recepcion"] = list(preguntas_recepcion)
    if pregunta_id is not None:
        datos["pregunta"] = str(pregunta_id)
    await sesion.execute(
        text(
            "INSERT INTO abasto.mensaje (conversacion_id, rol, contenido, datos, consumo_ia_id) "
            "VALUES (:c, 'abastin', :t, CAST(:d AS jsonb), :consumo)"
        ),
        {
            "c": conversacion_id,
            "t": texto_respuesta,
            "d": json.dumps(datos, ensure_ascii=False),
            "consumo": consumo_id,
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


async def _mes(sesion: AsyncSession) -> str:
    return str((await sesion.execute(text("SELECT to_char(now() AT TIME ZONE 'America/Santiago', 'YYYY-MM')"))).scalar_one())


async def _avisar_alcanzado(sesion: AsyncSession, actual: Uso) -> None:
    """Avisa a los Administradores que el tope del mes ya no alcanza, una sola vez en el mes: a diferencia del cruce de un umbral,
    una pregunta sin tope se puede repetir."""
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415
    from abasto_api.bd.adaptador import contexto_de_sistema_temporal  # noqa: PLC0415

    proceso = f"{EVENTO_TOPE_ALCANZADO}:{await _mes(sesion)}"
    ya_avisado = text("SELECT 1 FROM abasto.notificacion WHERE evento = :e AND agrupacion_clave = :p LIMIT 1")
    async with contexto_de_sistema_temporal(sesion):
        if (await sesion.execute(ya_avisado, {"e": EVENTO_TOPE_ALCANZADO, "p": proceso})).first() is not None:
            return
    texto = (
        f"Abasto llegó al tope de IA de este mes ({actual.usado_usd:.2f} de {actual.tope_usd:.2f} USD): lo que queda no alcanza"
        " para otra consulta. El resto de la app funciona igual."
    )
    await emitir_evento(sesion, EVENTO_TOPE_ALCANZADO, ContenidoEvento(proceso_id=proceso, texto=texto))


async def avisar_cruce(sesion: AsyncSession, antes: Uso, despues: Uso) -> str | None:
    """Avisa a los Administradores al cruzar el 80 % (umbral de configuración) y el 100 % del tope del mes, una vez por cruce.

    Sin estado guardado: el cruce solo ocurre una vez en el mes, porque el uso del mes no baja. Lo normal es que el tope se
    alcance antes del 100 %, cuando ya no cabe una consulta (`_avisar_alcanzado`). Devuelve el evento emitido.
    """
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415

    mes = await _mes(sesion)
    porcentaje = round(despues.fraccion * 100)
    if despues.alcanzado and not antes.alcanzado:
        evento, texto = (
            EVENTO_TOPE_ALCANZADO,
            f"Abasto llegó al 100 % del tope de IA de este mes ({despues.usado_usd:.2f} de {despues.tope_usd:.2f} USD). "
            "Hasta el próximo mes no consulta el modelo; el resto de Abasto funciona igual.",
        )
    elif despues.aviso and not antes.aviso:
        evento, texto = (
            EVENTO_TOPE_CERCANO,
            f"Abasto ya usó el {porcentaje} % del tope de IA de este mes "
            f"({despues.usado_usd:.2f} de {despues.tope_usd:.2f} USD).",
        )
    else:
        return None
    await emitir_evento(sesion, evento, ContenidoEvento(proceso_id=f"{evento}:{mes}", texto=texto))
    return evento
