"""Abasto pregunta: «¿Envío la orden a X por $Y (n productos)?» por cada orden lista (05 RF-ABA-152 y 153).

Decisión del fundador del 05-12-2026 («Abasto como compañero»). En vez de solo informar, Abasto le pregunta al encargado de
compras por cada orden que armó y cada respuesta mueve el trabajo:

- «Dale, envíala»: aprueba y envía con el flujo de siempre (`comprador.aprobar`) si la persona tiene `ordenes_compra.aprobar`;
  si no (Comprador), pide el «dale» a un Administrador (`ordenes.pedir_aprobacion`). Nada sale al proveedor sin ese clic. Desde
  el día siguiente, si ni el encargado ni su reemplazo aprueban, Abasto les pregunta a quienes aprueban (con el mismo
  seguimiento: una re-pregunta y la línea de espera), así la orden no queda parada sin aviso.
- «Quiero ajustarla»: queda anotado y la persona va al borrador.
- «Ahora no», con un motivo corto opcional: Abasto no vuelve a preguntar por esa orden ese día. La orden no cambia; el motivo
  queda guardado y auditado.

Seguimiento sin spam: si nadie responde, al día siguiente pregunta una vez más (también al reemplazo) y, si la orden lleva dos
días hábiles sin respuesta, lo dice en el resumen. Cada pregunta es una fila de `pregunta_compra`, única por orden, persona y
día: revisar dos veces el mismo día no pregunta dos veces.

Los números salen del motor (monto y líneas de la OC que armó); los textos se arman aquí con plantillas, no con la IA.
"""

import secrets
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import comprador, encargado, ordenes, servicio
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.privacidad import enmascarar_texto
from abasto_api.revision_fila import comprobar_revision

Respuesta = Literal["dale", "pidio_aprobacion", "ajustar", "ahora_no"]
Pedida = Literal["dale", "ajustar", "ahora_no"]
Motivo = Literal["sin_plata", "pedido_por_fuera", "espero_precio", "otro"]

MOTIVOS: Final[Mapping[str, str]] = {
    "sin_plata": "No hay plata por ahora",
    "pedido_por_fuera": "Ya lo pedí por fuera",
    "espero_precio": "Estoy esperando precio",
    "otro": "Otro motivo",
}
TEXTO_MAX: Final = 140
VIGENCIA_ENLACE: Final = timedelta(hours=48)
INTENTOS: Final = 2
"""Una pregunta y una sola re-pregunta al día siguiente; después solo la línea de espera."""
DIAS_PARA_ESPERA: Final = 2
CIERRAN: Final = frozenset({"dale"})
"""Respuestas que cierran la pregunta para siempre (la OC sale). «pidio_aprobacion» no: desde el día siguiente Abasto les pregunta
a quienes aprueban."""

PREFIJO_REPREGUNTA: Final = "Te lo pregunto de nuevo: "
TEXTO_APROBADA: Final = "Listo, la orden a {proveedor} va en camino."
TEXTO_PIDIO_APROBACION: Final = "Listo. Le pedí el «dale» a un Administrador."
TEXTO_AHORA_NO: Final = "Entendido. Hoy no te vuelvo a preguntar por esta orden."
TEXTO_AJUSTAR: Final = "Te dejo el borrador para que lo ajustes."
TEXTO_ENLACE_USADO: Final = "Este enlace ya se usó o venció. Revisa la orden en Abasto."
TEXTO_YA_RESPONDIDA: Final = "Ya respondiste esta pregunta hoy."
TEXTO_NO_ESPERA: Final = "Esta orden ya no espera tu respuesta."
TEXTO_NO_ES_TUYA: Final = "Abasto no te preguntó por esta orden: la responde el encargado de compras o su reemplazo."


# ------------------------------------------------------------------------------------------------------------ plantillas


def texto_productos(n: int) -> str:
    return "1 producto" if n == 1 else f"{n} productos"


def texto_pregunta(proveedor: str, monto: Decimal | float, productos: int, *, envia: bool = True) -> str:
    """«¿Envío la orden a Ferretería Sur por $480.000 (3 productos)?». Solo formato: los números vienen de la OC.

    Si «dale» no la manda al proveedor (plan sin envío o proveedor con portal), pregunta «¿Apruebo la orden…?»: no promete un
    envío que no ocurre.
    """
    verbo = "Envío" if envia else "Apruebo"
    return f"¿{verbo} la orden a {proveedor} por {comprador.texto_clp(monto)} ({texto_productos(productos)})?"


def texto_espera(proveedor: str, dias: int) -> str:
    return f"La orden a {proveedor} espera tu respuesta hace {dias} días."


def encabezado(nombre: str | None, preguntas: int) -> str:
    saludo = f"Buenos días, {nombre}." if nombre else "Buenos días."
    if preguntas == 1:
        return f"{saludo} Tengo una orden lista para tu respuesta:"
    return f"{saludo} Tengo {preguntas} órdenes listas para tu respuesta:"


CIERRE: Final = "Nada sale al proveedor sin tu «dale»."


def ayuda_whatsapp(numero: int) -> str:
    return f"Responde «dale {numero}» o «ahora no {numero}»."


def limpiar_texto(texto: str | None) -> str | None:
    """El «¿algo más?» de «Ahora no»: sin correos, RUT ni teléfonos, y a lo más 140 caracteres."""
    if texto is None:
        return None
    limpio = " ".join(enmascarar_texto(texto).split())[:TEXTO_MAX].strip()
    return limpio or None


# ------------------------------------------------------------------------------------------------- qué preguntar (sin BD)


@dataclass(frozen=True)
class Historial:
    """Una pregunta ya hecha por una orden."""

    usuario_id: UUID
    dia: date
    intento: int
    respuesta: str | None = None


@dataclass(frozen=True)
class Decision:
    orden_id: UUID
    preguntar_a: tuple[UUID, ...] = ()
    intento: int = 0
    dias_esperando: int = 0
    motivo: str = ""
    """Por qué no se pregunta (para las pruebas y el registro): `cerrada`, `respondida_hoy`, `ya_preguntada_hoy`, `agotada`."""

    @property
    def con_espera(self) -> bool:
        return self.dias_esperando >= DIAS_PARA_ESPERA


DiasHabiles = Callable[[date, date], int]


def abiertos(historial: Sequence[Historial]) -> list[Historial]:
    """Las preguntas sin respuesta desde la última respuesta (un «Ahora no» de ayer abre un ciclo nuevo hoy)."""
    respondidos = [h.dia for h in historial if h.respuesta is not None]
    ultimo = max(respondidos) if respondidos else None
    return [h for h in historial if h.respuesta is None and (ultimo is None or h.dia > ultimo)]


def dias_esperando(historial: Sequence[Historial], hoy: date, dias_habiles: DiasHabiles) -> int:
    """Días hábiles desde la primera pregunta sin respuesta (el día de la pregunta no cuenta)."""
    dias = sorted({h.dia for h in abiertos(historial)})
    return max(dias_habiles(dias[0], hoy) - 1, 0) if dias else 0


def decidir(
    orden_id: UUID,
    historial: Sequence[Historial],
    principal: UUID,
    reemplazo: UUID | None,
    hoy: date,
    dias_habiles: DiasHabiles,
    grupo: Sequence[UUID] | None = None,
) -> Decision:
    """Qué hacer hoy con una orden: preguntar (intento 1), re-preguntar una vez (intento 2, también al reemplazo) o nada.

    Con `grupo` (la orden espera el «dale» y ni el encargado ni su reemplazo aprueban) se les pregunta a esas personas, las que
    aprueban, en los dos intentos.
    """
    if any(h.respuesta in CIERRAN for h in historial):
        return Decision(orden_id, motivo="cerrada")
    if any(h.respuesta is not None and h.dia == hoy for h in historial):
        return Decision(orden_id, motivo="respondida_hoy")
    espera = dias_esperando(historial, hoy, dias_habiles)
    dias = sorted({h.dia for h in abiertos(historial)})
    if hoy in dias:
        return Decision(orden_id, dias_esperando=espera, motivo="ya_preguntada_hoy")
    if not dias:
        return Decision(orden_id, tuple(grupo) if grupo else (principal,), 1, espera)
    if len(dias) < INTENTOS:
        quienes = (principal,) if reemplazo is None or reemplazo == principal else (principal, reemplazo)
        return Decision(orden_id, tuple(grupo) if grupo else quienes, 2, espera)
    return Decision(orden_id, dias_esperando=espera, motivo="agotada")


def que_preguntar(
    historial_por_orden: Mapping[UUID, Sequence[Historial]],
    ordenes_ids: Sequence[UUID],
    principal: UUID,
    reemplazo: UUID | None,
    hoy: date,
    dias_habiles: DiasHabiles,
) -> list[Decision]:
    return [decidir(o, historial_por_orden.get(o, ()), principal, reemplazo, hoy, dias_habiles) for o in ordenes_ids]


def contador_habiles(feriados: set[date]) -> DiasHabiles:
    from abasto_api.compras.indicadores_04 import dias_habiles  # noqa: PLC0415 -- indicadores carga más de compras

    return lambda desde, hasta: dias_habiles(desde, hasta, feriados)


# ------------------------------------------------------------------------------------------------------------- base de datos


@dataclass(frozen=True)
class PreguntaPreparada:
    """Una pregunta recién hecha, para entregar después de confirmar (los tokens viajan solo aquí)."""

    pregunta_id: UUID
    orden_id: UUID
    numero: int
    proveedor: str
    monto_clp: Decimal
    productos: int
    usuario_id: UUID
    nombre: str
    correo: str
    intento: int
    canal: str
    destino: str | None = None
    token_aprobar: str | None = None
    token_ahora_no: str | None = None
    referencia: str | None = None
    """La referencia de un solo uso de `aviso_canal` (botones «Dale» y «No» de WhatsApp o Teams)."""
    canal_proveedor: str = "correo"
    dias_esperando: int = 0
    aprueba: bool = True
    """Si la persona aprueba las propuestas; si no, su «dale» solo pide el visto bueno de un Administrador."""
    envia: bool = True
    """Si «dale» sale al proveedor (plan con envío y proveedor sin portal); si no, solo queda aprobada."""

    @property
    def texto(self) -> str:
        pregunta = texto_pregunta(self.proveedor, self.monto_clp, self.productos, envia=self.envia)
        return PREFIJO_REPREGUNTA + pregunta if self.intento > 1 else pregunta


@dataclass(frozen=True)
class PreguntaAbierta:
    """Una pregunta que espera la respuesta de la persona (tarjeta de Inicio)."""

    pregunta_id: UUID
    orden_id: UUID
    numero: int
    proveedor: str
    monto_clp: Decimal
    productos: int
    intento: int
    dias_esperando: int
    estado: str
    revision: int
    """La de la orden que muestra la tarjeta: vuelve con el «dale»."""
    envia: bool = True

    @property
    def texto(self) -> str:
        return texto_pregunta(self.proveedor, self.monto_clp, self.productos, envia=self.envia)


@dataclass(frozen=True)
class Preparacion:
    preguntas: tuple[PreguntaPreparada, ...] = ()
    esperas: Mapping[UUID, tuple[str, ...]] = field(default_factory=dict)
    """Las líneas «La orden a X espera tu respuesta hace N días», por persona."""


_HISTORIAL = text(
    "SELECT orden_compra_id, usuario_id, dia, intento, respuesta FROM abasto.pregunta_compra "
    "WHERE orden_compra_id = ANY(CAST(:ordenes AS uuid[])) ORDER BY dia, creado_en"
)
_FERIADOS = text("SELECT fecha FROM abasto.feriado WHERE tipo <> 'regional' AND fecha BETWEEN :desde AND :hasta")
_INSERTAR = text(
    """
    INSERT INTO abasto.pregunta_compra (orden_compra_id, usuario_id, dia, intento, monto_clp, productos, canal,
                                        referencia_hash, vence_en)
    VALUES (:o, :u, :d, :i, :m, :p, :c, :rh, CASE WHEN CAST(:rh AS text) IS NULL THEN NULL ELSE now() + :v END)
    ON CONFLICT (empresa_id, orden_compra_id, usuario_id, dia) DO NOTHING
    RETURNING id
    """
)


async def historial(sesion: AsyncSession, ordenes_ids: Sequence[UUID]) -> dict[UUID, list[Historial]]:
    salida: dict[UUID, list[Historial]] = {o: [] for o in ordenes_ids}
    if not ordenes_ids:
        return salida
    for f in await sesion.execute(_HISTORIAL, {"ordenes": [str(o) for o in ordenes_ids]}):
        salida.setdefault(f.orden_compra_id, []).append(Historial(f.usuario_id, f.dia, int(f.intento), f.respuesta))
    return salida


async def habiles(sesion: AsyncSession, hoy: date) -> DiasHabiles:
    feriados = {f.fecha for f in await sesion.execute(_FERIADOS, {"desde": hoy - timedelta(days=60), "hasta": hoy})}
    return contador_habiles(feriados)


def _pendientes(lista: Sequence[comprador.Propuesta]) -> list[comprador.Propuesta]:
    return [p for p in lista if p.estado in comprador.ESTADOS_PROPUESTA]


@dataclass(frozen=True)
class _Persona:
    nombre: str
    correo: str


async def _aprobadores(sesion: AsyncSession) -> dict[UUID, _Persona]:
    """Quienes aprueban las propuestas de Abasto: `ordenes_compra.aprobar` y no quedaron fuera de los aprobadores del dueño."""
    from abasto_api.compras import aprobacion  # noqa: PLC0415 -- aprobacion importa este módulo

    config = await aprobacion.leer(sesion)
    return {
        UUID(str(p.id)): _Persona(str(p.nombre), str(p.correo))
        for p in await aprobacion.personas_que_aprueban(sesion)
        if config.aprobadores is None or p.id in config.aprobadores
    }


async def envia_al_proveedor(sesion: AsyncSession) -> bool:
    """Si el plan envía la OC al proveedor al aprobarla (`envio_pedidos_proveedor`); si no, «dale» solo la aprueba."""
    from abasto_api.planes import ClaveFuncion, funcion_habilitada  # noqa: PLC0415 -- planes importa avisos

    return await funcion_habilitada(sesion, ClaveFuncion.ENVIO_PEDIDOS_PROVEEDOR)


def envia(plan_envia: bool, canal_proveedor: str) -> bool:
    """«Dale» sale al proveedor solo si el plan lo envía y el proveedor no recibe por su portal (ahí la persona lo carga)."""
    return plan_envia and canal_proveedor != "portal"


async def canal_proveedor_de(sesion: AsyncSession, orden_id: UUID) -> str:
    """Por dónde recibe pedidos el proveedor de la orden (`proveedor.canal_pedido`); la RLS deja solo las de la empresa."""
    valor = (
        await sesion.execute(
            text(
                "SELECT pv.canal_pedido FROM abasto.orden_compra o JOIN abasto.proveedor pv ON pv.id = o.proveedor_id "
                "WHERE o.id = :id"
            ),
            {"id": orden_id},
        )
    ).scalar_one_or_none()
    return str(valor or "correo")


def _grupo_que_aprueba(estado: str, destinatarios: Any, aprobadores: Mapping[UUID, Any]) -> tuple[UUID, ...] | None:
    """A quién se le pregunta por una orden que espera el «dale» de un Administrador; `None` si rige lo de siempre.

    Si el encargado aprueba, rige lo de siempre (él y, en la re-pregunta, su reemplazo). Si no, solo sirve preguntarles
    a quienes sí aprueban: el reemplazo, si aprueba, y si no, todos los aprobadores. Antes, con un encargado que no aprueba y
    un reemplazo que sí, no se le preguntaba a nadie."""
    if estado != "por_aprobar" or destinatarios.principal.id in aprobadores:
        return None
    entre_los_suyos = tuple(u for u in destinatarios.ids if u in aprobadores)
    return entre_los_suyos or tuple(aprobadores) or None


async def preparar(sesion: AsyncSession, hoy: date | None = None) -> Preparacion:
    """Hace las preguntas de hoy por las órdenes que esperan (05 RF-ABA-152 y 153) y devuelve las recién hechas.

    Inserta con `ON CONFLICT DO NOTHING`: si ya se preguntó hoy a esa persona por esa orden (otra revisión, manual o automática),
    no hace nada. A quien le llega por correo, WhatsApp o Teams le deja su enlace de un solo uso (el mismo para «Dale»,
    «Ahora no» y «Quiero ajustarla», atado al monto y los productos que se le preguntaron) y, en WhatsApp o Teams, la
    referencia de los botones.

    Una orden que espera el «dale» de un Administrador (`por_aprobar`) se le pregunta solo a quien puede aprobarla: al encargado
    o al reemplazo si aprueban y, si ninguno de los dos aprueba, a quienes aprueban.
    """
    hoy = hoy or servicio.hoy()
    destinatarios = await encargado.destinatarios_de_compras(sesion)
    if destinatarios is None:
        return Preparacion()
    pendientes = _pendientes(await comprador.propuestas(sesion))
    if not pendientes:
        return Preparacion()
    contar = await habiles(sesion, hoy)
    previas = await historial(sesion, [p.id for p in pendientes])
    reemplazo = destinatarios.reemplazo.id if destinatarios.reemplazo else None
    aprobadores = await _aprobadores(sesion)
    personas: dict[UUID, _Persona] = dict(aprobadores)
    personas.update(
        {m.id: _Persona(m.nombre, m.correo) for m in (destinatarios.principal, destinatarios.reemplazo) if m is not None}
    )
    from abasto_api.canales import preferencia  # noqa: PLC0415 -- canales importa compras

    canales = await preferencia.canales_de_personas(sesion, personas)
    plan_envia = await envia_al_proveedor(sesion)
    hechas: list[PreguntaPreparada] = []
    esperas: dict[UUID, list[str]] = {}
    for propuesta in pendientes:
        grupo = _grupo_que_aprueba(propuesta.estado, destinatarios, aprobadores)
        decision = decidir(propuesta.id, previas.get(propuesta.id, ()), destinatarios.principal.id, reemplazo, hoy, contar, grupo)
        productos = len(propuesta.lineas)
        if decision.con_espera:
            for uid in grupo or destinatarios.ids:
                esperas.setdefault(uid, []).append(texto_espera(propuesta.proveedor, decision.dias_esperando))
        nuevas: list[PreguntaPreparada] = []
        for uid in decision.preguntar_a:
            if propuesta.estado == "por_aprobar" and uid not in aprobadores:
                continue  # ya espera el «dale» de un Administrador: quien no aprueba no tiene qué responder
            persona = personas[uid]
            canal = canales[uid]
            # El enlace de la persona: uno por pregunta, y es el mismo para «Dale», «Ahora no» y «Quiero ajustarla» de su correo.
            # Lo que responde otra persona no lo quema.
            token_ahora_no = secrets.token_urlsafe(32) if canal.canal != "app" else None
            from abasto_api.compras.aprobacion import hash_de  # noqa: PLC0415 -- aprobacion importa este módulo

            fila = (
                await sesion.execute(
                    _INSERTAR,
                    {
                        "o": propuesta.id,
                        "u": uid,
                        "d": hoy,
                        "i": decision.intento,
                        "m": propuesta.monto_total_clp,
                        "p": productos,
                        "c": canal.canal,
                        "rh": None if token_ahora_no is None else hash_de(token_ahora_no),
                        "v": VIGENCIA_ENLACE,
                    },
                )
            ).first()
            if fila is None:
                continue
            nuevas.append(
                PreguntaPreparada(
                    fila.id,
                    propuesta.id,
                    propuesta.numero,
                    propuesta.proveedor,
                    propuesta.monto_total_clp,
                    productos,
                    uid,
                    persona.nombre,
                    persona.correo,
                    decision.intento,
                    canal.canal,
                    canal.destino,
                    token_ahora_no=token_ahora_no,
                    token_aprobar=token_ahora_no,
                    canal_proveedor=propuesta.canal_pedido,
                    dias_esperando=decision.dias_esperando,
                    aprueba=uid in aprobadores,
                    envia=envia(plan_envia, propuesta.canal_pedido),
                )
            )
        hechas.extend(await _con_referencias(sesion, nuevas))
    return Preparacion(tuple(hechas), {u: tuple(v) for u, v in esperas.items()})


async def _con_referencias(sesion: AsyncSession, nuevas: list[PreguntaPreparada]) -> list[PreguntaPreparada]:
    """La referencia de los botones «Dale» y «No» de cada persona que recibe por WhatsApp o Teams (`aviso_canal`).

    El enlace de aprobación ya no es uno por orden: cada pregunta trae el suyo (`referencia_hash`), atado al monto y los
    productos que se preguntaron. Lo que responde otra persona no lo quema y, si la orden cambia, no aprueba lo nuevo."""
    from dataclasses import replace  # noqa: PLC0415

    from abasto_api.compras import aprobacion  # noqa: PLC0415 -- aprobacion importa este módulo

    salida = []
    for p in nuevas:
        if p.canal in ("whatsapp", "teams") and p.destino:
            referencia = await aprobacion.nuevo_aviso_canal(sesion, p.canal, p.usuario_id, p.orden_id, p.destino)
            p = replace(p, referencia=referencia)
        salida.append(p)
    return salida


_ABIERTAS = text(
    """
    SELECT q.id, q.orden_compra_id, q.usuario_id, q.dia, q.intento, q.respuesta, q.monto_clp, q.productos, q.creado_en
      FROM abasto.pregunta_compra q
     WHERE q.orden_compra_id = ANY(CAST(:ordenes AS uuid[]))
     ORDER BY q.dia, q.creado_en
    """
)


async def abiertas(sesion: AsyncSession, usuario_id: UUID, hoy: date | None = None) -> tuple[list[PreguntaAbierta], list[str]]:
    """Las preguntas de esta persona que siguen sin respuesta (y las líneas de espera), para la tarjeta de Inicio.

    Una pregunta sigue abierta hasta que alguien la responde: si la persona no respondió ayer, hoy la sigue viendo aunque Abasto
    ya no la vuelva a mandar.
    """
    hoy = hoy or servicio.hoy()
    pendientes = {p.id: p for p in _pendientes(await comprador.propuestas(sesion))}
    if not pendientes:
        return [], []
    filas = (await sesion.execute(_ABIERTAS, {"ordenes": [str(o) for o in pendientes]})).all()
    por_orden: dict[UUID, list[Any]] = {}
    for f in filas:
        por_orden.setdefault(f.orden_compra_id, []).append(f)
    contar = await habiles(sesion, hoy)
    plan_envia = await envia_al_proveedor(sesion)
    salida: list[PreguntaAbierta] = []
    esperas: list[str] = []
    for orden_id, lista in por_orden.items():
        hist = [Historial(f.usuario_id, f.dia, int(f.intento), f.respuesta) for f in lista]
        if any(h.respuesta in CIERRAN for h in hist) or any(h.respuesta is not None and h.dia == hoy for h in hist):
            continue
        abiertas_de_la_orden = abiertos(hist)
        propias = [
            f
            for f in lista
            if f.usuario_id == usuario_id
            and f.respuesta is None
            and any(h.dia == f.dia and h.usuario_id == f.usuario_id for h in abiertas_de_la_orden)
        ]
        if not propias:
            continue
        ultima = propias[-1]
        propuesta = pendientes[orden_id]
        espera = dias_esperando(hist, hoy, contar)
        salida.append(
            PreguntaAbierta(
                ultima.id,
                orden_id,
                propuesta.numero,
                propuesta.proveedor,
                propuesta.monto_total_clp,
                len(propuesta.lineas),
                int(ultima.intento),
                espera,
                propuesta.estado,
                propuesta.revision,
                envia(plan_envia, propuesta.canal_pedido),
            )
        )
        if espera >= DIAS_PARA_ESPERA:
            esperas.append(texto_espera(propuesta.proveedor, espera))
    salida.sort(key=lambda p: (-p.monto_clp, p.numero))
    return salida, esperas


@dataclass(frozen=True)
class Resultado:
    respuesta: Respuesta
    orden_id: UUID
    numero: int
    proveedor: str
    envio: comprador.Envio | None = None

    @property
    def mensaje(self) -> str:
        if self.respuesta == "dale":
            return TEXTO_APROBADA.format(proveedor=self.proveedor)
        if self.respuesta == "pidio_aprobacion":
            return TEXTO_PIDIO_APROBACION
        if self.respuesta == "ahora_no":
            return TEXTO_AHORA_NO
        return TEXTO_AJUSTAR


TEXTO_CAMBIO_DESDE_LA_PREGUNTA: Final = (
    "La orden cambió desde que te pregunté y su total ya no es el mismo. Revísala en la app antes de aprobarla."
)
_MONTO_PREGUNTADO = text(
    "SELECT monto_clp FROM abasto.pregunta_compra WHERE orden_compra_id = :o AND usuario_id = :u "
    "AND (CAST(:h AS timestamptz) IS NULL OR creado_en <= :h) ORDER BY dia DESC LIMIT 1"
)
_ORDEN = text(
    """
    SELECT o.id, o.revision, o.numero, o.estado, o.origen, o.monto_total_clp, pv.nombre AS proveedor,
           (SELECT count(*) FROM abasto.orden_compra_linea l WHERE l.orden_compra_id = o.id) AS productos
      FROM abasto.orden_compra o JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
     WHERE o.id = :id FOR UPDATE OF o
    """
)
_RESPONDER = text(
    """
    UPDATE abasto.pregunta_compra
       SET respuesta = :r, motivo = :mo, motivo_texto = :t, respondida_en = now(), referencia_hash = NULL
     WHERE orden_compra_id = :o AND usuario_id = :u AND dia = :d
       AND (respondida_en IS NULL
            OR (CAST(:r AS text) IN ('dale', 'pidio_aprobacion') AND respuesta IS DISTINCT FROM CAST(:r AS text)))
    RETURNING id
    """
)


_PREGUNTA_ABIERTA = text(
    "SELECT 1 FROM abasto.pregunta_compra WHERE orden_compra_id = :o AND usuario_id = :u AND respuesta IS NULL LIMIT 1"
)


async def le_pregunto(sesion: AsyncSession, orden_id: UUID, usuario_id: UUID) -> bool:
    """Si la orden es asunto de esta persona: es el encargado o su reemplazo, o Abasto le preguntó y no ha respondido."""
    destinatarios = await encargado.destinatarios_de_compras(sesion)
    if destinatarios is not None and usuario_id in destinatarios.ids:
        return True
    return (await sesion.execute(_PREGUNTA_ABIERTA, {"o": orden_id, "u": usuario_id})).first() is not None


async def responder(
    sesion: AsyncSession,
    orden_id: UUID,
    usuario_id: UUID,
    respuesta: Pedida,
    *,
    puede_aprobar: bool,
    motivo: str | None = None,
    texto_libre: str | None = None,
    canal: str = "app",
    hoy: date | None = None,
    revision: int | None = None,
    preguntado_en: datetime | None = None,
) -> Resultado:
    """La respuesta de una persona a la pregunta de hoy por una orden (en la app, por enlace o por el botón del canal).

    «dale» aprueba con `comprador.aprobar` (monto máximo, quema el enlace) si `puede_aprobar`; si no, pide la aprobación. «Ahora
    no» no cambia la orden. Si la persona responde sin que Abasto le haya preguntado hoy (por ejemplo, desde la bandeja), la
    pregunta se anota igual; pero «Quiero ajustarla» y «Ahora no» solo los responde el encargado, su reemplazo o a quien Abasto
    le preguntó (`le_pregunto`): así nadie más calla la pregunta ni reinicia la cuenta de la espera.

    Cambiar una respuesta ya dada solo se puede hacia «dale» o «pidio_aprobacion», y no a la misma (repetir «dale» de quien no
    aprueba no vuelve a pedir la aprobación).

    «dale» vale solo para lo que la persona vio: en la app, la `revision` que mostraba la tarjeta; por el canal, el monto
    que decía la pregunta. Con `preguntado_en` (cuándo salió el mensaje que se contestó), el de esa pregunta: un botón de ayer
    no aprueba el total que se preguntó hoy.
    """
    if respuesta not in ("dale", "ajustar", "ahora_no"):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Responde «Dale, envíala», «Quiero ajustarla» o «Ahora no».")
    if respuesta != "ahora_no" and (motivo is not None or texto_libre):
        motivo, texto_libre = None, None
    if motivo is not None and motivo not in MOTIVOS:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Elige uno de los motivos.")
    hoy = hoy or servicio.hoy()
    orden = (await sesion.execute(_ORDEN, {"id": orden_id})).first()
    if orden is None or orden.origen != comprador.ORIGEN_ABASTIN:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if orden.estado not in comprador.ESTADOS_PROPUESTA:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=TEXTO_NO_ESPERA)
    if respuesta != "dale" and not await le_pregunto(sesion, orden_id, usuario_id):
        # «Quiero ajustarla» y «Ahora no» callan la pregunta del día: solo los responde a quien Abasto le pregunta.
        raise ErrorAbasto(CodigoError.SIN_PERMISO, mensaje=TEXTO_NO_ES_TUYA)
    if respuesta == "dale":
        if revision is not None:
            comprobar_revision(orden.revision, revision)
        elif canal != "app":
            visto = (await sesion.execute(_MONTO_PREGUNTADO, {"o": orden_id, "u": usuario_id, "h": preguntado_en})).scalar()
            if visto is not None and visto != orden.monto_total_clp:
                raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=TEXTO_CAMBIO_DESDE_LA_PREGUNTA)
    await sesion.execute(
        _INSERTAR,
        {
            "o": orden_id,
            "u": usuario_id,
            "d": hoy,
            "i": 1,
            "m": orden.monto_total_clp,
            "p": int(orden.productos),
            "c": canal if canal in ("app", "correo", "whatsapp", "teams") else "app",
            "rh": None,
            "v": VIGENCIA_ENLACE,
        },
    )
    final: Respuesta = respuesta
    if respuesta == "dale":
        from abasto_api.compras import aprobacion  # noqa: PLC0415 -- aprobacion importa este módulo

        # Aprueba solo quien tiene el permiso y el dueño no dejó fuera de los aprobadores; los demás piden el «dale».
        if not (puede_aprobar and await aprobacion.aprueba_propuestas(sesion, usuario_id)):
            final = "pidio_aprobacion"
    limpio = limpiar_texto(texto_libre) if final == "ahora_no" else None
    marcada = (
        await sesion.execute(
            _RESPONDER,
            {"r": final, "mo": motivo if final == "ahora_no" else None, "t": limpio, "o": orden_id, "u": usuario_id, "d": hoy},
        )
    ).first()
    if marcada is None:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=TEXTO_YA_RESPONDIDA)
    # Responder gasta los enlaces de esta persona para esta orden (también el de una pregunta de ayer), y solo los suyos.
    await sesion.execute(
        text(
            "UPDATE abasto.pregunta_compra SET referencia_hash = NULL "
            "WHERE orden_compra_id = :o AND usuario_id = :u AND referencia_hash IS NOT NULL"
        ),
        {"o": orden_id, "u": usuario_id},
    )
    await registrar_auditoria(
        sesion,
        AccionAuditada.ABASTIN_PREGUNTA_RESPONDIDA,
        "orden_compra",
        orden_id,
        None,
        {"respuesta": final, "canal": canal},
    )
    envio: comprador.Envio | None = None
    if final == "dale":
        from abasto_api.compras import aprobacion  # noqa: PLC0415 -- aprobacion importa este módulo

        await aprobacion.exigir_bajo_maximo(sesion, orden_id)
        envio = await comprador.aprobar(sesion, orden_id, usuario_id, revision)
    elif final == "pidio_aprobacion" and orden.estado == "borrador":
        await ordenes.pedir_aprobacion(sesion, orden_id)
    elif final == "ahora_no":
        await registrar_auditoria(
            sesion,
            AccionAuditada.ORDEN_COMPRA_POSPUESTA,
            "orden_compra",
            orden_id,
            None,
            None,
            # Sin el texto libre: solo el código del motivo y el monto (del motor).
            {"motivo": motivo, "monto_clp": str(orden.monto_total_clp)},
        )
    return Resultado(final, orden_id, int(orden.numero), str(orden.proveedor), envio)


@dataclass(frozen=True)
class EnlaceAhoraNo:
    pregunta_id: UUID
    orden_id: UUID
    numero: int
    proveedor: str
    texto: str


_POR_TOKEN = text(
    """
    SELECT q.id, q.orden_compra_id, q.monto_clp, q.productos, o.numero, pv.nombre AS proveedor, pv.canal_pedido
      FROM abasto.pregunta_compra q
      JOIN abasto.orden_compra o ON o.id = q.orden_compra_id
      JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
     WHERE q.referencia_hash = :h AND q.vence_en > now() AND q.respondida_en IS NULL AND q.usuario_id = :u
       AND o.estado = ANY(CAST(:estados AS text[]))
    """
)


async def por_token(sesion: AsyncSession, token: str, usuario_id: UUID) -> EnlaceAhoraNo:
    """La pregunta del enlace «Ahora no», si sigue vigente, sin usar y es de esta persona (la RLS deja fuera otras empresas)."""
    from abasto_api.compras.aprobacion import hash_de  # noqa: PLC0415

    fila = (
        await sesion.execute(_POR_TOKEN, {"h": hash_de(token), "u": usuario_id, "estados": list(comprador.ESTADOS_PROPUESTA)})
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje=TEXTO_ENLACE_USADO)
    return EnlaceAhoraNo(
        fila.id,
        fila.orden_compra_id,
        int(fila.numero),
        str(fila.proveedor),
        texto_pregunta(
            fila.proveedor, fila.monto_clp, fila.productos, envia=envia(await envia_al_proveedor(sesion), str(fila.canal_pedido))
        ),
    )


async def responder_por_token(
    sesion: AsyncSession,
    token: str,
    usuario_id: UUID,
    motivo: str | None,
    texto_libre: str | None,
    puede_aprobar: bool,
    respuesta: Literal["ahora_no", "ajustar"] = "ahora_no",
) -> Resultado:
    """«Ahora no» o «Quiero ajustarla» desde el enlace del correo: de un solo uso (responder borra la huella) y vence a las 48
    horas. Los dos usan el mismo enlace de la pregunta: responder una cosa deja sin efecto la otra."""
    enlace = await por_token(sesion, token, usuario_id)
    # Un solo uso: la huella se borra aunque la pregunta del enlace sea de otro día.
    await sesion.execute(
        text("UPDATE abasto.pregunta_compra SET referencia_hash = NULL WHERE id = :id"), {"id": enlace.pregunta_id}
    )
    return await responder(
        sesion,
        enlace.orden_id,
        usuario_id,
        respuesta,
        puede_aprobar=puede_aprobar,
        motivo=motivo,
        texto_libre=texto_libre,
        canal="correo",
    )
