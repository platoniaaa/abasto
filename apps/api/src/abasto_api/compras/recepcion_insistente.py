"""La pregunta diaria de recepción, «recepción insistente» (04 RF-COM-035, decisión del fundador del 05-12-2026).

Cada OC en camino (`enviada` o `recepcion_parcial`, con saldo y que no viene del sistema del cliente) cuya fecha esperada ya llegó
genera una pregunta: «¿Llegó el pedido N.º X de <proveedor> a <sucursal>?». La fecha esperada es la de RF-COM-020:

    fecha confirmada por el proveedor → la menor fecha esperada de las líneas con saldo (RF-COM-020.CA1)
    → envío + plazo vigente, calculado al vuelo

y `preguntar_desde` (la fecha nueva que dio la persona, o el día hábil siguiente a una respuesta o a una recepción) solo la puede
correr hacia adelante: se pregunta desde la mayor de las dos. Cuando el proveedor confirma una fecha por su enlace, esa fecha
manda aunque sea anterior: `reiniciar_tras_confirmacion_proveedor` borra el `preguntar_desde` viejo y parte la serie de nuevo.

La persona responde «Llegó completo» (se recibe el saldo de cada línea, leído aquí y no de la tarjeta), «Llegó parcial» (las
cantidades que anota) o «No ha llegado» (con fecha nueva opcional). Las recepciones van por `ordenes.registrar_recepcion`, que
cierra la OC con sus reglas y reinicia la serie de la pregunta (también si la recepción se anotó con el formulario de siempre).
Con fecha nueva, «la fecha esperada pasa a esa»: las líneas con saldo quedan con esa fecha esperada, la OC deja de figurar
atrasada y `seguimiento` mide el atraso desde ella mientras el proveedor no confirme otra después (`fecha_nueva`).

El aviso (`avisar`) sale una vez por OC y día hábil de la sucursal de destino, solo a la bandeja (nunca correo, push ni WhatsApp),
al Encargado de esa sucursal; desde el día hábil `ESCALAR_DESDE_DIA_HABIL` de la serie sin respuesta, también al encargado de
compras y su reemplazo (`encargado.destinatarios_de_compras`: sin elección, quien creó la empresa o el Administrador más antiguo),
y desde el primero si la sucursal no tiene Encargado. Quien cumple los dos papeles recibe un solo aviso. Después de `MAX_AVISOS`
avisos deja de avisar y queda la alerta fija «Pedido sin confirmar hace N días» hasta que alguien responda. La IA no decide nada:
solo lista las preguntas.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import encargado, ordenes
from abasto_api.compras.servicio import TEXTO_ESTADO_ORDEN, hoy
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.revision_fila import comprobar_revision
from abasto_motor.calendario import Calendario

ESCALAR_DESDE_DIA_HABIL: Final = 3
"""Desde este día hábil de la serie sin respuesta, el aviso también llega al encargado de compras y su reemplazo (00 §8)."""
MAX_AVISOS: Final = 5
"""Avisos diarios de una serie sin respuesta; después queda la alerta fija en el panel (00 §8)."""
EVENTO: Final = "oc.recepcion_por_confirmar"

Tipo = Literal["pregunta", "confirmar_inferida"]
Canal = Literal["panel", "chat"]

TEXTO_PARCIAL_VACIO: Final = 'Indica al menos una cantidad recibida o elige "No ha llegado".'
TEXTO_FECHA_NUEVA: Final = "La fecha nueva debe ser posterior a hoy."
TEXTO_LINEA_SIN_SALDO: Final = "Uno de los productos ya llegó completo o no es de este pedido. Revisa las cantidades."
TEXTO_YA_NO_EN_CAMINO: Final = "Este pedido ya no está en camino: no hay nada que confirmar."
TEXTO_OFERTA_SEGUIMIENTO: Final = (
    "Este pedido ya está atrasado. Te dejamos listo un correo de seguimiento para el proveedor: revísalo y envíalo tú."
)
TEXTO_SIN_ATRASO: Final = "Si sigue sin llegar en unos días, te dejaremos listo un correo de seguimiento para el proveedor."
TEXTO_ENCARGADO: Final = "Si necesitas reclamar al proveedor, avísale al Comprador o al Administrador."


# --------------------------------------------------------------------------------------------------------------- reglas puras


def fecha_efectiva(
    preguntar_desde: date | None, proveedor_fecha_entrega: date | None, min_fecha_lineas: date | None, respaldo: date | None
) -> date | None:
    """La fecha desde la que se pregunta: la esperada (la que confirmó el proveedor, la de las líneas o el respaldo), corrida
    hacia adelante por `preguntar_desde` si es posterior. Una fecha que el proveedor confirma después borra `preguntar_desde`
    (`reiniciar_tras_confirmacion_proveedor`), así que un `preguntar_desde` viejo nunca la tapa."""
    esperada = next((x for x in (proveedor_fecha_entrega, min_fecha_lineas, respaldo) if x is not None), None)
    if preguntar_desde is None or (esperada is not None and esperada > preguntar_desde):
        return esperada
    return preguntar_desde


def serie_vigente(primera: date | None, avisos_enviados: int, fecha: date) -> tuple[date | None, int, bool]:
    """La serie de avisos sin respuesta que vale para la fecha esperada de hoy: `(primera, avisos, reiniciar)`.

    Una serie que empezó antes de la fecha esperada vigente es de una fecha anterior (el proveedor confirmó otra, o cambió el
    plazo): no cuenta, y la pregunta parte como el día 1, sin escalar ni alerta fija."""
    if primera is not None and fecha > primera:
        return None, 0, True
    return primera, avisos_enviados, False


def toca_preguntar(fecha: date | None, dia: date) -> bool:
    return fecha is not None and fecha <= dia


def dia_insistencia(cal: Calendario, primera: date, dia: date) -> int:
    """El día hábil de la serie sin respuesta: 1 el día de la primera pregunta, en el calendario de la sucursal de destino."""
    return cal.dh(primera, dia) + 1


def debe_avisar(cal: Calendario, dia: date, ultimo_aviso_dia: date | None, avisos_enviados: int) -> bool:
    """Un aviso por OC y día hábil, sin duplicados, y como mucho `MAX_AVISOS` por serie."""
    return cal.es_habil(dia) and ultimo_aviso_dia != dia and avisos_enviados < MAX_AVISOS


def escalar(dia: int, hay_encargado: bool) -> bool:
    """También al encargado de compras y su reemplazo: desde el día hábil 3, o desde el 1 si la sucursal no tiene Encargado."""
    return dia >= ESCALAR_DESDE_DIA_HABIL or not hay_encargado


def alerta_fija(avisos_enviados: int) -> bool:
    return avisos_enviados >= MAX_AVISOS


def dias_sin_confirmar(primera: date | None, dia: date) -> int:
    """Días corridos desde la primera pregunta sin respuesta (lo que entiende el dueño); 0 si todavía no se avisó."""
    return 0 if primera is None else max(0, (dia - primera).days)


def siguiente_dia_habil(cal: Calendario, dia: date) -> date:
    """El primer día hábil después de `dia` (no `dia` mismo, aunque sea hábil)."""
    return cal.siguiente_habil(dia + timedelta(days=1))


def texto_pregunta(numero: int, proveedor: str, sucursal: str, tipo: Tipo = "pregunta") -> str:
    if tipo == "confirmar_inferida":
        return f"¿Confirmas que llegó el pedido N.º {numero} de {proveedor} a {sucursal}?"
    return f"¿Llegó el pedido N.º {numero} de {proveedor} a {sucursal}?"


def texto_aviso(pregunta: str, dia: int, dias_corridos: int) -> str:
    """El texto del aviso: la pregunta y, desde el día hábil 3 de la serie, cuántos días lleva sin respuesta."""
    if dia < ESCALAR_DESDE_DIA_HABIL:
        return pregunta
    return f"{pregunta} Lleva {dias_corridos} {'día' if dias_corridos == 1 else 'días'} sin respuesta."


def texto_fecha(dia: date) -> str:
    return dia.strftime("%d-%m-%Y")


@dataclass(frozen=True)
class LineaSaldo:
    linea_id: UUID
    codigo: str
    descripcion: str
    unidad: str
    saldo: Decimal
    tipo_linea: str = "reposicion"
    """De la línea de la OC (04 RF-COM-036 y RF-COM-037): un producto puede venir dos veces, para reposición y para un cliente
    o una sucursal."""

    @property
    def nombre(self) -> str:
        """El código, con a quién va cuando no es reposición: así dos líneas del mismo producto no se confunden."""
        return f"{self.codigo} ({PARA_QUIEN[self.tipo_linea]})" if self.tipo_linea in PARA_QUIEN else self.codigo


PARA_QUIEN: Final = {"calzada": "para clientes", "pedido_sucursal": "para sucursal"}


def lineas_completo(lineas: Iterable[LineaSaldo]) -> list[ordenes.LineaRecibida]:
    """«Llegó completo»: el saldo de cada línea que todavía espera algo."""
    return [ordenes.LineaRecibida(x.linea_id, x.saldo) for x in lineas if x.saldo > 0]


def _numero(valor: Decimal) -> str:
    return f"{valor.normalize():f}".replace(".", ",")


def validar_parcial(lineas: Sequence[LineaSaldo], recibidas: Sequence[ordenes.LineaRecibida]) -> list[ordenes.LineaRecibida]:
    """Las cantidades de «Llegó parcial»: al menos una mayor que 0 y ninguna mayor que lo que faltaba de esa línea."""
    con_cantidad = [x for x in recibidas if x.cantidad > 0]
    if not con_cantidad:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_PARCIAL_VACIO)
    por_id = {x.linea_id: x for x in lineas}
    for x in con_cantidad:
        linea = por_id.get(x.linea_id)
        if linea is None:  # ya llegó entera (sin saldo) o no es de esta OC: no se puede recibir más
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_LINEA_SIN_SALDO)
        if x.cantidad > linea.saldo:
            raise ErrorAbasto(
                CodigoError.VALIDACION,
                mensaje=(
                    f"En {linea.nombre} llegaron más unidades de las que faltaban ({_numero(linea.saldo)}). Revisa la cantidad."
                ),
            )
    return con_cantidad


# ------------------------------------------------------------------------------------------------------------------- tipos


@dataclass(frozen=True)
class Pregunta:
    orden_id: UUID
    numero: int
    revision: int
    proveedor: str
    sucursal_id: UUID
    sucursal: str
    tipo: Tipo
    texto: str
    fecha_esperada: date
    dias_sin_confirmar: int
    alerta_fija: bool
    atrasada: bool
    lineas: tuple[LineaSaldo, ...]
    primera_pregunta_dia: date | None = None
    ultimo_aviso_dia: date | None = None
    avisos_enviados: int = 0
    reiniciar_serie: bool = False
    """La serie guardada es de una fecha esperada anterior: el próximo aviso parte una serie nueva (`serie_vigente`)."""
    leida_en: datetime | None = None
    """`actualizado_en` de la fila de la pregunta al leerla (None si no había): el aviso no pisa una respuesta posterior."""


@dataclass(frozen=True)
class Completo:
    fecha: date
    numero_documento: str | None = None


@dataclass(frozen=True)
class Parcial:
    fecha: date
    lineas: tuple[ordenes.LineaRecibida, ...]
    numero_documento: str | None = None


@dataclass(frozen=True)
class NoLlego:
    fecha_nueva: date | None = None


Respuesta = Completo | Parcial | NoLlego


@dataclass(frozen=True)
class Resultado:
    estado_texto: str
    mensaje: str
    seguimiento_disponible: bool = False


@dataclass(frozen=True)
class InferidaPendiente:
    """Una recepción inferida que espera confirmación (RF-COM-017). TODO(RF-COM-017): todavía no se construye."""

    propuesta_id: UUID
    lineas: tuple[ordenes.LineaRecibida, ...] = field(default_factory=tuple)


async def inferidas_pendientes(sesion: AsyncSession, orden_ids: Sequence[UUID]) -> dict[UUID, InferidaPendiente]:
    """Las recepciones inferidas pendientes de cada OC (gancho, hoy vacío).

    TODO(RF-COM-017): las propuestas `recepcion_inferida` no existen todavía; cuando existan, la pregunta pasa a «¿Confirmas que
    llegó?» y la respuesta delega en su flujo (`POST /propuestas/{id}/aplicar`).
    """
    del sesion, orden_ids
    return {}


# ------------------------------------------------------------------------------------------------------------------ lectura

_CANDIDATAS = text(
    """
    SELECT o.id, o.numero, o.revision, o.proveedor_id, o.sucursal_destino_id, o.fecha_envio, o.proveedor_fecha_entrega,
           o.es_atrasada, pv.nombre AS proveedor, s.nombre AS sucursal,
           p.preguntar_desde, p.primera_pregunta_dia, p.ultimo_aviso_dia, coalesce(p.avisos_enviados, 0) AS avisos_enviados,
           p.actualizado_en AS pregunta_actualizada_en,
           (SELECT min(l.fecha_esperada) FROM abasto.orden_compra_linea l WHERE l.orden_compra_id = o.id AND l.saldo > 0)
               AS fecha_lineas
      FROM abasto.orden_compra o
      JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
      JOIN abasto.sucursal s ON s.id = o.sucursal_destino_id
      LEFT JOIN abasto.orden_compra_pregunta_recepcion p ON p.orden_compra_id = o.id
     WHERE o.estado = ANY(CAST(:abiertas AS text[])) AND o.origen <> 'externa'
       AND EXISTS (SELECT 1 FROM abasto.orden_compra_linea l WHERE l.orden_compra_id = o.id AND l.saldo > 0)
       AND (CAST(:id AS uuid) IS NULL OR o.id = CAST(:id AS uuid))
    """
)
_LINEAS = text(
    """
    SELECT l.orden_compra_id, l.id, p.codigo, coalesce(p.descripcion, '') AS descripcion, p.unidad_base AS unidad, l.saldo,
           l.tipo_linea
      FROM abasto.orden_compra_linea l JOIN abasto.producto p ON p.id = l.producto_id
     WHERE l.orden_compra_id = ANY(CAST(:ids AS uuid[])) AND l.saldo > 0
     ORDER BY p.codigo, l.tipo_linea <> 'reposicion', l.tipo_linea, l.id
    """
)


async def _lineas_con_saldo(sesion: AsyncSession, orden_ids: Sequence[UUID]) -> dict[UUID, tuple[LineaSaldo, ...]]:
    por_orden: dict[UUID, list[LineaSaldo]] = {}
    if orden_ids:
        for f in await sesion.execute(_LINEAS, {"ids": [str(x) for x in orden_ids]}):
            por_orden.setdefault(f.orden_compra_id, []).append(
                LineaSaldo(f.id, str(f.codigo), str(f.descripcion), str(f.unidad), Decimal(f.saldo), str(f.tipo_linea))
            )
    return {k: tuple(v) for k, v in por_orden.items()}


async def pendientes(sesion: AsyncSession, *, dia: date | None = None, orden_id: UUID | None = None) -> list[Pregunta]:
    """Las preguntas de hoy, de mayor a menor tiempo sin confirmar. Solo lee; la RLS recorta las sucursales del Encargado."""
    hoy_ = dia or hoy()
    filas = (await sesion.execute(_CANDIDATAS, {"abiertas": list(ordenes.ESTADOS_ABIERTOS_A_RECEPCION), "id": orden_id})).all()
    plazos = None
    if any(f.proveedor_fecha_entrega is None and f.fecha_lineas is None for f in filas):
        from abasto_api.compras.plazo_oc import leer_plazos  # noqa: PLC0415 -- lee el motor solo si hay OC sin fecha guardada

        plazos = await leer_plazos(sesion, hoy_)
    vigentes: list[tuple[Any, date]] = []
    for f in filas:
        respaldo = (
            plazos.fecha_esperada(f.proveedor_id, f.sucursal_destino_id, f.fecha_envio)
            if plazos is not None and f.fecha_envio is not None
            else None
        )
        fecha = fecha_efectiva(f.preguntar_desde, f.proveedor_fecha_entrega, f.fecha_lineas, respaldo)
        if fecha is not None and toca_preguntar(fecha, hoy_):
            vigentes.append((f, fecha))
    ids = [f.id for f, _ in vigentes]
    lineas = await _lineas_con_saldo(sesion, ids)
    inferidas = await inferidas_pendientes(sesion, ids)
    preguntas = []
    for f, fecha in vigentes:
        tipo: Tipo = "confirmar_inferida" if f.id in inferidas else "pregunta"
        primera, avisos, reiniciar = serie_vigente(f.primera_pregunta_dia, int(f.avisos_enviados), fecha)
        preguntas.append(
            Pregunta(
                orden_id=f.id,
                numero=int(f.numero),
                revision=int(f.revision),
                proveedor=str(f.proveedor),
                sucursal_id=f.sucursal_destino_id,
                sucursal=str(f.sucursal),
                tipo=tipo,
                texto=texto_pregunta(int(f.numero), str(f.proveedor), str(f.sucursal), tipo),
                fecha_esperada=fecha,
                dias_sin_confirmar=dias_sin_confirmar(primera, hoy_),
                alerta_fija=alerta_fija(avisos),
                atrasada=bool(f.es_atrasada),
                lineas=lineas.get(f.id, ()),
                primera_pregunta_dia=primera,
                ultimo_aviso_dia=f.ultimo_aviso_dia,
                avisos_enviados=avisos,
                reiniciar_serie=reiniciar,
                leida_en=f.pregunta_actualizada_en,
            )
        )
    preguntas.sort(key=lambda p: (-p.dias_sin_confirmar, p.numero))
    return preguntas


# -------------------------------------------------------------------------------------------------------------- escritura

_GUARDAR_RESPUESTA = text(
    """
    INSERT INTO abasto.orden_compra_pregunta_recepcion
        (orden_compra_id, sucursal_id, preguntar_desde, fecha_nueva, ultima_respuesta, respondida_por, respondida_en,
         primera_pregunta_dia, avisos_enviados)
    VALUES (:o, :s, :desde, :fecha_nueva, :respuesta, :u, now(), NULL, 0)
    ON CONFLICT (empresa_id, orden_compra_id) DO UPDATE SET
        preguntar_desde = EXCLUDED.preguntar_desde,
        fecha_nueva = coalesce(EXCLUDED.fecha_nueva, orden_compra_pregunta_recepcion.fecha_nueva),
        ultima_respuesta = EXCLUDED.ultima_respuesta,
        respondida_por = EXCLUDED.respondida_por,
        respondida_en = EXCLUDED.respondida_en,
        primera_pregunta_dia = NULL,
        avisos_enviados = 0
    """
)
_REINICIAR_SERIE = text(
    """
    INSERT INTO abasto.orden_compra_pregunta_recepcion (orden_compra_id, sucursal_id, preguntar_desde, avisos_enviados)
    SELECT id, sucursal_destino_id, CAST(:desde AS date), 0 FROM abasto.orden_compra WHERE id = :o
    ON CONFLICT (empresa_id, orden_compra_id) DO UPDATE SET
        preguntar_desde = EXCLUDED.preguntar_desde,
        primera_pregunta_dia = NULL,
        avisos_enviados = 0
    """
)
_TRAS_CONFIRMACION_PROVEEDOR = text(
    "UPDATE abasto.orden_compra_pregunta_recepcion SET preguntar_desde = NULL, primera_pregunta_dia = NULL, avisos_enviados = 0 "
    "WHERE orden_compra_id = :o"
)
_FECHA_NUEVA_EN_LINEAS = text(
    "UPDATE abasto.orden_compra_linea SET fecha_esperada = :f, es_atrasada = false WHERE orden_compra_id = :o AND saldo > 0"
)
_ATRASO_DE_LA_ORDEN = text(
    """
    UPDATE abasto.orden_compra o SET es_atrasada = false
     WHERE o.id = :o AND o.es_atrasada
       AND NOT EXISTS (SELECT 1 FROM abasto.orden_compra_linea l WHERE l.orden_compra_id = o.id AND l.es_atrasada)
    """
)
_ORDEN = text(
    "SELECT o.sucursal_destino_id, o.es_atrasada, p.primera_pregunta_dia FROM abasto.orden_compra o "
    "LEFT JOIN abasto.orden_compra_pregunta_recepcion p ON p.orden_compra_id = o.id WHERE o.id = :o"
)


async def _calendario(sesion: AsyncSession, sucursal_id: UUID) -> Calendario:
    from abasto_api.compras.motor_entrada import calendarios  # noqa: PLC0415 -- carga los feriados solo al usarlos

    return (await calendarios(sesion)).get(str(sucursal_id), Calendario())


async def reiniciar_tras_recepcion(sesion: AsyncSession, orden_id: UUID, estado: str, dia: date | None = None) -> None:
    """Una recepción registrada (por la pregunta o por el formulario de siempre) es una respuesta: la serie de avisos parte de
    nuevo y, si queda saldo, se vuelve a preguntar el próximo día hábil. La llama `ordenes.registrar_recepcion`."""
    hoy_ = dia or hoy()
    desde: date | None = None
    if estado in ordenes.ESTADOS_ABIERTOS_A_RECEPCION:
        sucursal = (
            await sesion.execute(text("SELECT sucursal_destino_id FROM abasto.orden_compra WHERE id = :o"), {"o": orden_id})
        ).scalar_one()
        desde = siguiente_dia_habil(await _calendario(sesion, sucursal), hoy_)
    await sesion.execute(_REINICIAR_SERIE, {"o": orden_id, "desde": desde})


async def reiniciar_tras_confirmacion_proveedor(sesion: AsyncSession, orden_id: UUID) -> None:
    """El proveedor confirmó la fecha de entrega por su enlace: esa fecha manda sobre lo anotado antes (la fecha nueva o el día
    hábil siguiente de una respuesta anterior), aunque sea anterior, y la serie de avisos parte de cero. `ultimo_aviso_dia`
    queda: si ya se avisó hoy, no se avisa dos veces. La llama `proveedor_confirma.confirmar`."""
    await sesion.execute(_TRAS_CONFIRMACION_PROVEEDOR, {"o": orden_id})


def _cola_no_llego(atrasada: bool, puede_enviar: bool) -> tuple[str, bool]:
    """Lo que se agrega a «No ha llegado»: el borrador de seguimiento existente solo si ya está atrasada y la persona puede
    enviar; si no, un texto. Nunca se envía nada solo."""
    if not puede_enviar:
        return TEXTO_ENCARGADO, False
    if atrasada:
        return TEXTO_OFERTA_SEGUIMIENTO, True
    return TEXTO_SIN_ATRASO, False


async def responder(
    sesion: AsyncSession,
    orden_id: UUID,
    revision: int,
    respuesta: Respuesta,
    usuario_id: UUID,
    canal: Canal,
    *,
    puede_enviar: bool,
    dia: date | None = None,
) -> Resultado:
    """La respuesta de una persona a la pregunta de una OC, en la transacción de la ruta (una sola)."""
    hoy_ = dia or hoy()
    orden = await ordenes._bloquear(sesion, orden_id)  # FOR UPDATE; NO_ENCONTRADO si es de otra empresa o sucursal (RLS)
    comprobar_revision(orden.revision, revision)
    if orden.origen == "externa":
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=ordenes.TEXTO_OC_EXTERNA)
    if orden.estado not in ordenes.ESTADOS_ABIERTOS_A_RECEPCION:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=TEXTO_YA_NO_EN_CAMINO)
    datos = (await sesion.execute(_ORDEN, {"o": orden_id})).one()
    cal = await _calendario(sesion, datos.sucursal_destino_id)
    lineas = (await _lineas_con_saldo(sesion, [orden_id])).get(orden_id, ())
    numero = int(orden.numero)
    seguimiento_disponible = False
    fecha_nueva: date | None = None
    match respuesta:
        case Completo():
            # TODO(RF-COM-017): con una recepción inferida pendiente, confirmar delega en su flujo (`origen` inferida_confirmada).
            estado = await ordenes.registrar_recepcion(
                sesion, orden_id, revision, respuesta.fecha, respuesta.numero_documento, lineas_completo(lineas), usuario_id
            )
            clave = "completo"
            mensaje = f"Listo, registramos el pedido N.º {numero} como recibido completo."
        case Parcial():
            recibidas = validar_parcial(lineas, respuesta.lineas)
            estado = await ordenes.registrar_recepcion(
                sesion, orden_id, revision, respuesta.fecha, respuesta.numero_documento, recibidas, usuario_id
            )
            clave = "parcial"
            mensaje = (
                "Listo, registramos lo que llegó. Te volveremos a preguntar por el resto el próximo día hábil."
                if estado == "recepcion_parcial"
                else f"Listo, registramos el pedido N.º {numero} como recibido completo."
            )
        case NoLlego():
            fecha_nueva = respuesta.fecha_nueva
            if fecha_nueva is not None and fecha_nueva <= hoy_:
                raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_FECHA_NUEVA)
            estado = str(orden.estado)
            clave = "no_llego"
            base = (
                f"Anotado. No te volveremos a preguntar hasta el {texto_fecha(fecha_nueva)}."
                if fecha_nueva is not None
                else "Anotado. Te volveremos a preguntar el próximo día hábil."
            )
            # Con fecha nueva la OC deja de estar atrasada en esta misma transacción (decisión 2c): no se promete un seguimiento
            # que `seguimiento.preparar_seguimiento` rechazaría con 409.
            cola, seguimiento_disponible = _cola_no_llego(bool(datos.es_atrasada) and fecha_nueva is None, puede_enviar)
            mensaje = f"{base} {cola}"
            if fecha_nueva is not None:
                # «La fecha esperada pasa a esa» (decisión, punto 2c): las líneas con saldo y el atraso de la OC.
                await sesion.execute(_FECHA_NUEVA_EN_LINEAS, {"o": orden_id, "f": fecha_nueva})
                await sesion.execute(_ATRASO_DE_LA_ORDEN, {"o": orden_id})
    desde = fecha_nueva or (siguiente_dia_habil(cal, hoy_) if estado in ordenes.ESTADOS_ABIERTOS_A_RECEPCION else None)
    await sesion.execute(
        _GUARDAR_RESPUESTA,
        {
            "o": orden_id,
            "s": datos.sucursal_destino_id,
            "desde": desde,
            "fecha_nueva": fecha_nueva,
            "respuesta": clave,
            "u": usuario_id,
        },
    )
    primera = datos.primera_pregunta_dia
    await registrar_auditoria(
        sesion,
        AccionAuditada.ORDEN_COMPRA_RECEPCION_RESPONDIDA,
        "orden_compra",
        orden_id,
        detalle={
            "respuesta": clave,
            "fecha_nueva": None if fecha_nueva is None else fecha_nueva.isoformat(),
            "canal": canal,
            "dia_insistencia": 0 if primera is None else dia_insistencia(cal, primera, hoy_),
        },
    )
    return Resultado(TEXTO_ESTADO_ORDEN[estado], mensaje, seguimiento_disponible)


# ------------------------------------------------------------------------------------------------------------------ avisos

_ENCARGADOS_POR_SUCURSAL = text(
    """
    SELECT DISTINCT ms.sucursal_id
      FROM abasto.membresia m
      JOIN abasto.usuario u ON u.id = m.usuario_id AND u.eliminado_en IS NULL
      JOIN abasto.membresia_sucursal ms ON ms.empresa_id = m.empresa_id AND ms.membresia_id = m.id
     WHERE m.estado = 'activa' AND m.rol = 'encargado_sucursal'
    """
)
_MARCAR_AVISO = text(
    """
    INSERT INTO abasto.orden_compra_pregunta_recepcion
        (orden_compra_id, sucursal_id, primera_pregunta_dia, ultimo_aviso_dia, avisos_enviados)
    VALUES (:o, :s, :hoy, :hoy, 1)
    ON CONFLICT (empresa_id, orden_compra_id) DO UPDATE SET
        primera_pregunta_dia = CASE WHEN CAST(:reiniciar AS boolean) THEN EXCLUDED.primera_pregunta_dia
            ELSE coalesce(orden_compra_pregunta_recepcion.primera_pregunta_dia, EXCLUDED.primera_pregunta_dia) END,
        ultimo_aviso_dia = EXCLUDED.ultimo_aviso_dia,
        avisos_enviados = CASE WHEN CAST(:reiniciar AS boolean) THEN 1
            ELSE orden_compra_pregunta_recepcion.avisos_enviados + 1 END
    WHERE orden_compra_pregunta_recepcion.ultimo_aviso_dia IS DISTINCT FROM EXCLUDED.ultimo_aviso_dia
      -- Nadie respondió ni registró una recepción desde que se leyó la pregunta (si no, este aviso ya no corresponde).
      AND orden_compra_pregunta_recepcion.actualizado_en IS NOT DISTINCT FROM CAST(:leida AS timestamptz)
    RETURNING primera_pregunta_dia
    """
)


async def avisar(sesion: AsyncSession, dia: date, calendarios: Mapping[str, Calendario] | None = None) -> int:
    """Deja en la bandeja el aviso de cada pregunta que toca hoy. Corre en el contexto de sistema de la empresa (el trabajo).

    Devuelve cuántos avisos nuevos dejó. El `ON CONFLICT ... WHERE` protege contra el doble aviso si dos pasadas se cruzan, y
    contra avisar de una OC que alguien respondió (o recibió) entre la lectura y el aviso: en READ COMMITTED el upsert ve la fila
    vigente, y si su `actualizado_en` ya no es el que se leyó, no avisa ni toca la serie.
    """
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- evita el ciclo avisos ↔ compras
    from abasto_api.compras.seguimiento import NADIE  # noqa: PLC0415

    preguntas = await pendientes(sesion, dia=dia)
    if not preguntas:
        return 0
    if calendarios is None:
        from abasto_api.compras.motor_entrada import calendarios as leer_calendarios  # noqa: PLC0415

        calendarios = await leer_calendarios(sesion)
    con_encargado = {UUID(str(f.sucursal_id)) for f in await sesion.execute(_ENCARGADOS_POR_SUCURSAL)}
    escalados: tuple[UUID, ...] | None = None
    avisados = 0
    for p in preguntas:
        cal = calendarios.get(str(p.sucursal_id), Calendario())
        if not debe_avisar(cal, dia, p.ultimo_aviso_dia, p.avisos_enviados):
            continue
        fila = (
            await sesion.execute(
                _MARCAR_AVISO,
                {"o": p.orden_id, "s": p.sucursal_id, "hoy": dia, "reiniciar": p.reiniciar_serie, "leida": p.leida_en},
            )
        ).first()
        if fila is None:
            continue  # otra pasada ya avisó hoy, o alguien respondió recién
        primera = fila.primera_pregunta_dia or dia
        numero_dia = dia_insistencia(cal, primera, dia)
        personas: tuple[UUID, ...] = ()
        if escalar(numero_dia, p.sucursal_id in con_encargado):
            if escalados is None:
                # El encargado de compras y su reemplazo (o quien creó la empresa / el Administrador más antiguo). El Encargado
                # de la sucursal ya llega por `sucursal_ids`: los destinatarios se juntan en un conjunto, sin avisos repetidos.
                compras = await encargado.destinatarios_de_compras(sesion)
                escalados = () if compras is None else compras.ids
            personas = escalados
        await emitir_evento(
            sesion,
            EVENTO,
            ContenidoEvento(
                proceso_id=f"recepcion:{p.orden_id}:{dia.isoformat()}",
                texto=texto_aviso(p.texto, numero_dia, dias_sin_confirmar(primera, dia)),
                entidad="orden_compra",
                entidad_id=p.orden_id,
                sucursal_ids=(p.sucursal_id,),
                personas=personas,
                causante_id=NADIE,
            ),
        )
        avisados += 1
    return avisados
