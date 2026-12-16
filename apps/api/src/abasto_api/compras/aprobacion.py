"""Aprobación de las propuestas de Abasto por canal: app, correo o WhatsApp (05 §3.15.2, decisión del fundador del 18-11-2026).

El dueño configura en `/abastin` por dónde le llega el aviso, quiénes aprueban, el monto máximo de una OC que Abasto puede
proponer y los días y la hora de la revisión. Con `correo` o `whatsapp`, cada propuesta nueva lleva un enlace firmado de un solo
uso con vencimiento. Responder «dale» por ese enlace aprueba con el mismo control que el botón: la ruta exige la sesión de la
persona, `ordenes_compra.aprobar`, que sea una de las aprobadoras y la misma marca `confirmacion = "dale"`. La RLS de
`orden_compra` hace que un enlace de otra empresa no se encuentre. Nada sale al proveedor sin esa aprobación.

El enlace es de cada persona y de lo que se le preguntó (`pregunta_compra.referencia_hash`, solo su SHA-256): cualquier respuesta
de esa persona lo borra, lo que responde otra no lo toca, y si la orden cambió de monto o de productos desde que se le preguntó
(Abasto la rehízo o el Comprador la ajustó) ya no aprueba lo nuevo.
"""

import hashlib
import re
import secrets
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import comprador, ordenes
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.permisos import MATRIZ, Accion
from abasto_api.revision_fila import comprobar_revision

Canal = Literal["app", "correo", "whatsapp", "teams"]
CANALES: Final = ("app", "correo", "whatsapp", "teams")
CANALES_SOLO_APP: Final = ("app",)
"""Gratis, prueba de 30 días y «1 sucursal»: solo la app. `canales_mensajeria` del plan (Premium, Corporativo) suma el resto."""
TEXTO_CANAL_NO_HABILITADO: Final = "Tu plan aprueba solo en la app. Correo, WhatsApp y Teams vienen con Premium y Corporativo."
VIGENCIA_ENLACE: Final = timedelta(hours=48)
"""TODO(definitiva): clave `abastin_enlace_aprobacion_horas` de `configuracion_plataforma`."""
MOTIVO_SOBRE_MAXIMO: Final = "Abasto no la trae: supera el monto máximo por pedido que fijó el dueño."
RESPUESTAS_SI: Final = frozenset({"dale", "si", "sí", "ok"})
RESPUESTAS_NO: Final = frozenset({"no"})
MOTIVO_NO_POR_CANAL: Final = "La persona respondió «no» al aviso de Abasto."
ROLES_APROBADORES: Final = tuple(sorted(a.value for a in MATRIZ[Accion.ORDENES_COMPRA_APROBAR]))
TEXTO_ENLACE_INVALIDO: Final = "Este enlace de aprobación ya no sirve: se usó, venció o no es de tu empresa. Revisa la bandeja."


def hash_de(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ConfigAprobacion:
    canal: Canal
    aprobadores: tuple[UUID, ...] | None
    monto_maximo_clp: Decimal | None
    dias: tuple[int, ...]
    hora: int | None
    ultima_en: datetime | None
    revision: int = 1


async def canales_permitidos(sesion: AsyncSession) -> tuple[str, ...]:
    """Los canales que el plan efectivo deja elegir (decisión del fundador del 18-11-2026)."""
    from abasto_api.planes import ClaveFuncion, funcion_habilitada  # noqa: PLC0415 -- planes importa avisos

    return CANALES if await funcion_habilitada(sesion, ClaveFuncion.CANALES_MENSAJERIA) else CANALES_SOLO_APP


async def leer(sesion: AsyncSession, *, bloquear: bool = False) -> ConfigAprobacion:
    """La configuración vigente. Si el plan ya no permite el canal guardado (bajó de plan o venció la prueba), rige `app`.

    `bloquear` toma la fila de la empresa (`FOR UPDATE`): para guardar, de modo que la revisión que se compara sea la última."""
    f = (
        await sesion.execute(
            text(
                "SELECT abastin_canal_aprobacion AS canal, abastin_aprobadores AS aprobadores, "
                "abastin_monto_maximo_clp AS monto, abastin_dias_revision AS dias, abastin_revision_hora AS hora, "
                "abastin_revision_ultima_en AS ultima_en, abastin_aprobacion_revision AS revision "
                "FROM abasto.empresa WHERE id = app.empresa_actual()" + (" FOR UPDATE" if bloquear else "")
            )
        )
    ).one()
    return ConfigAprobacion(
        f.canal if f.canal in await canales_permitidos(sesion) else "app",
        None if f.aprobadores is None else tuple(f.aprobadores),
        f.monto,
        tuple(sorted(f.dias)),
        f.hora,
        f.ultima_en,
        f.revision,
    )


async def personas_que_aprueban(sesion: AsyncSession) -> Sequence[Any]:
    """Las personas activas de la empresa con `ordenes_compra.aprobar` (la matriz de 00 §9), con su correo."""
    return (
        await sesion.execute(
            text(
                "SELECT u.id, coalesce(u.nombre, u.correo) AS nombre, u.correo FROM abasto.membresia m "
                "JOIN abasto.usuario u ON u.id = m.usuario_id "
                "WHERE m.estado = 'activa' AND m.rol = ANY(CAST(:roles AS text[])) AND u.eliminado_en IS NULL ORDER BY 2"
            ),
            {"roles": list(ROLES_APROBADORES)},
        )
    ).all()


async def guardar(
    sesion: AsyncSession,
    *,
    canal: Canal,
    aprobadores: Sequence[UUID] | None,
    monto_maximo_clp: Decimal | None,
    dias: Sequence[int],
    hora: int | None,
    revision: int | None = None,
) -> ConfigAprobacion:
    """Guarda la configuración del dueño, auditada. Los aprobadores deben tener el permiso de aprobar hoy."""
    if canal not in CANALES:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Elige app, correo, WhatsApp o Teams.")
    if canal not in await canales_permitidos(sesion):
        raise ErrorAbasto(
            CodigoError.FUNCION_NO_HABILITADA, mensaje=TEXTO_CANAL_NO_HABILITADO, detalle={"funcion": "canales_mensajeria"}
        )
    if not dias or any(d not in range(1, 8) for d in dias):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Elige al menos un día de revisión.")
    if aprobadores is not None:
        validos = {p.id for p in await personas_que_aprueban(sesion)}
        if not aprobadores or any(a not in validos for a in aprobadores):
            raise ErrorAbasto(
                CodigoError.VALIDACION, mensaje="Solo pueden aprobar personas de tu empresa con permiso para aprobar órdenes."
            )
    antes = await leer(sesion, bloquear=True)
    if revision is not None:
        comprobar_revision(antes.revision, revision)
    await sesion.execute(
        text(
            "UPDATE abasto.empresa SET abastin_aprobacion_revision = abastin_aprobacion_revision + 1, "
            "abastin_canal_aprobacion = :canal, abastin_aprobadores = CAST(:apr AS uuid[]), "
            "abastin_monto_maximo_clp = :monto, abastin_dias_revision = CAST(:dias AS smallint[]), "
            "abastin_revision_hora = :hora WHERE id = app.empresa_actual()"
        ),
        {
            "canal": canal,
            "apr": None if aprobadores is None else [str(a) for a in dict.fromkeys(aprobadores)],
            "monto": monto_maximo_clp,
            "dias": sorted(set(dias)),
            "hora": hora,
        },
    )
    despues = await leer(sesion)
    await registrar_auditoria(
        sesion, AccionAuditada.ABASTIN_APROBACION_CONFIGURADA, "empresa", None, _detalle(antes), _detalle(despues)
    )
    return despues


def _detalle(c: ConfigAprobacion) -> dict[str, Any]:
    return {
        "canal": c.canal,
        "aprobadores": None if c.aprobadores is None else [str(a) for a in c.aprobadores],
        "monto_maximo_clp": None if c.monto_maximo_clp is None else str(c.monto_maximo_clp),
        "dias": list(c.dias),
        "hora": c.hora,
    }


async def aplicar_monto_maximo(sesion: AsyncSession, armadas: Sequence[UUID]) -> list[UUID]:
    """Anula las OC armadas que superan el monto máximo del dueño (el monto lo calculó el motor) y devuelve las que quedan.

    No en silencio: por cada una avisa a los Administradores (bandeja y correo de `oc.por_aprobar`), también a quien pidió la
    revisión a mano, para que ajuste el máximo o la arme a mano. Los montos del texto son los del motor y los del dueño.
    """
    config = await leer(sesion)
    if config.monto_maximo_clp is None or not armadas:
        return list(armadas)
    sobre = list(
        await sesion.execute(
            text(
                "SELECT o.id, o.numero, o.monto_total_clp, coalesce(pv.nombre, 'sin proveedor') AS proveedor "
                "FROM abasto.orden_compra o LEFT JOIN abasto.proveedor pv ON pv.id = o.proveedor_id "
                "WHERE o.id = ANY(CAST(:ids AS uuid[])) AND o.monto_total_clp > :m"
            ),
            {"ids": [str(x) for x in armadas], "m": config.monto_maximo_clp},
        )
    )
    for f in sobre:
        await ordenes.anular(sesion, f.id, MOTIVO_SOBRE_MAXIMO)
    await _avisar_sobre_maximo(sesion, sobre, config.monto_maximo_clp)
    ids_sobre = {f.id for f in sobre}
    return [x for x in armadas if x not in ids_sobre]


def texto_sobre_maximo(numero: int, proveedor: str, monto: Decimal, maximo: Decimal) -> str:
    return (
        f"Abasto calculó la OC N° {numero} a {proveedor} por {comprador.texto_clp(monto)}, pero supera tu máximo por pedido "
        f"de {comprador.texto_clp(maximo)}, así que no te la traje. Si la necesitas, sube el máximo en Abasto o ármala a mano."
    )


_NADIE: Final = UUID(int=0)
"""Causante que no es nadie: el aviso del máximo llega también a quien pidió la revisión."""


async def _avisar_sobre_maximo(sesion: AsyncSession, sobre: Sequence[Any], maximo: Decimal) -> None:
    from abasto_api.avisos.emision import ContenidoEvento, emitir_evento  # noqa: PLC0415 -- evita el ciclo con avisos

    for f in sobre:
        await emitir_evento(
            sesion,
            "oc.por_aprobar",
            ContenidoEvento(
                proceso_id=f"oc.sobre_maximo:{f.id}",
                texto=texto_sobre_maximo(f.numero, f.proveedor, f.monto_total_clp, maximo),
                entidad="orden_compra",
                entidad_id=f.id,
                causante_id=_NADIE,
            ),
        )


async def exigir_bajo_maximo(sesion: AsyncSession, orden_id: UUID) -> None:
    """Una propuesta que el Comprador subió por sobre el monto máximo del dueño no se aprueba, por ningún camino."""
    config = await leer(sesion)
    if config.monto_maximo_clp is None:
        return
    monto = (
        await sesion.execute(text("SELECT monto_total_clp FROM abasto.orden_compra WHERE id = :id"), {"id": orden_id})
    ).scalar()
    if monto is not None and monto > config.monto_maximo_clp:
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA,
            mensaje="Esta OC supera el monto máximo que fijó el dueño para Abasto. Ajústala o sube el máximo.",
        )


@dataclass(frozen=True)
class Aviso:
    """Una pregunta por enviar después de confirmar: a quién, por qué canal y con qué enlaces (los tokens viajan solo aquí)."""

    canal: Literal["correo", "whatsapp", "teams"]
    usuario_id: UUID
    nombre: str
    correo: str
    orden_id: UUID
    numero: int
    proveedor: str
    monto_texto: str
    token: str
    destino: str | None = None
    """El número verificado o la conversación de Teams de la persona (`canal_persona`); sin él, el canal real no lo envía."""
    referencia: str | None = None
    """La referencia de un solo uso de `aviso_canal` que va en los botones «Dale» y «No» del mensaje."""
    canal_proveedor: str = "correo"
    """Por dónde sale la OC al proveedor una vez aprobada (`proveedor.canal_pedido`): correo, whatsapp o portal."""
    texto_pregunta: str = ""
    """«¿Envío la orden a X por $Y (n productos)?», con el prefijo de la re-pregunta si corresponde (`compras.preguntas`)."""
    token_ahora_no: str | None = None
    """El enlace «Ahora no» de un solo uso de la pregunta (correo)."""
    aprueba: bool = True
    """Si la persona aprueba; si no, su «dale» solo pide el visto bueno de un Administrador (el texto lo dice)."""
    envia: bool = True
    """Si «dale» sale al proveedor (plan con envío y proveedor sin portal)."""


def avisos_de(preguntas: Sequence[Any]) -> list[Aviso]:
    """Las preguntas recién hechas (`preguntas.PreguntaPreparada`) que salen por correo, WhatsApp o Teams, como avisos."""
    return [
        Aviso(
            p.canal,
            p.usuario_id,
            p.nombre,
            p.correo,
            p.orden_id,
            p.numero,
            p.proveedor,
            comprador.texto_clp(p.monto_clp),
            p.token_aprobar,
            p.destino,
            p.referencia,
            p.canal_proveedor,
            p.texto,
            p.token_ahora_no,
            p.aprueba,
            p.envia,
        )
        for p in preguntas
        if p.canal in ("correo", "whatsapp", "teams") and p.token_aprobar
    ]


@dataclass(frozen=True)
class EnlaceVigente:
    orden_id: UUID
    numero: int
    proveedor: str
    monto_texto: str


async def aprueba_propuestas(sesion: AsyncSession, usuario_id: UUID) -> bool:
    """Si la persona puede aprobar las propuestas de Abasto: tiene `ordenes_compra.aprobar` y el dueño no la dejó fuera de
    los aprobadores. Quien no, con «dale» solo pide la aprobación (05 RF-ABA-152)."""
    config = await leer(sesion)
    if config.aprobadores is not None and usuario_id not in config.aprobadores:
        return False
    return usuario_id in {p.id for p in await personas_que_aprueban(sesion)}


async def _puede_abrir(sesion: AsyncSession, usuario_id: UUID) -> None:
    """Abre el enlace quien puede aprobar las propuestas o el encargado de compras y su reemplazo (05 RF-ABA-150).

    Abrirlo no aprueba nada: al responder «dale», quien no aprueba solo pide la aprobación.
    """
    if await aprueba_propuestas(sesion, usuario_id):
        return
    from abasto_api.compras import encargado  # noqa: PLC0415

    destinatarios = await encargado.destinatarios_de_compras(sesion)
    if destinatarios is not None and usuario_id in destinatarios.ids:
        return
    raise ErrorAbasto(CodigoError.SIN_PERMISO, mensaje="El dueño no te dejó como persona que aprueba los pedidos de Abasto.")


_ENLACE_DE_LA_PERSONA = """
    SELECT o.id, o.numero, o.monto_total_clp, pv.nombre AS proveedor, q.monto_clp AS monto_preguntado,
           q.productos AS productos_preguntados,
           (SELECT count(*) FROM abasto.orden_compra_linea l WHERE l.orden_compra_id = o.id) AS productos
      FROM abasto.pregunta_compra q
      JOIN abasto.orden_compra o ON o.id = q.orden_compra_id
      JOIN abasto.proveedor pv ON pv.id = o.proveedor_id
     WHERE {donde} AND q.usuario_id = :u AND q.respondida_en IS NULL AND q.referencia_hash IS NOT NULL AND q.vence_en > now()
       AND o.origen = 'abastin' AND o.estado = ANY(CAST(:estados AS text[]))
     ORDER BY q.dia DESC LIMIT 1 FOR UPDATE OF o
"""
TEXTO_ORDEN_CAMBIO: Final = (
    "Esta orden cambió desde que te preguntamos (otro monto o otros productos). Revísala en Abasto y responde ahí."
)


async def _enlace_vigente(sesion: AsyncSession, donde: str, parametros: dict[str, Any], usuario_id: UUID) -> EnlaceVigente:
    """La pregunta de esta persona que sigue sin responder, con su enlace vigente y la orden tal como se le preguntó.

    El enlace es de la persona y de lo que se le preguntó: si la orden cambió de monto o de productos después (Abasto la rehízo
    o el Comprador la ajustó), no aprueba lo nuevo, que la persona no vio."""
    fila = (
        await sesion.execute(
            text(_ENLACE_DE_LA_PERSONA.format(donde=donde)),
            {**parametros, "u": usuario_id, "estados": list(comprador.ESTADOS_PROPUESTA)},
        )
    ).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje=TEXTO_ENLACE_INVALIDO)
    await _puede_abrir(sesion, usuario_id)
    if fila.monto_total_clp != fila.monto_preguntado or int(fila.productos) != int(fila.productos_preguntados):
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje=TEXTO_ORDEN_CAMBIO)
    return EnlaceVigente(fila.id, fila.numero, fila.proveedor, comprador.texto_clp(fila.monto_total_clp))


async def buscar_enlace(sesion: AsyncSession, token: str, usuario_id: UUID) -> EnlaceVigente:
    """La propuesta del enlace de esta persona, si sigue vigente. La RLS deja fuera las de otras empresas."""
    return await _enlace_vigente(sesion, "q.referencia_hash = :h", {"h": hash_de(token)}, usuario_id)


Resuelta = Literal["aprobada", "pospuesta", "aprobacion_pedida"]
_RESUELTA: Final[dict[str, Resuelta]] = {"dale": "aprobada", "pidio_aprobacion": "aprobacion_pedida", "ahora_no": "pospuesta"}


async def responder(
    sesion: AsyncSession,
    token: str,
    respuesta: str,
    usuario_id: UUID,
    canal: str,
    *,
    puede_aprobar: bool = True,
    motivo: str | None = None,
    texto_libre: str | None = None,
) -> tuple[Resuelta, comprador.Envio | None, EnlaceVigente]:
    """Por el enlace: «dale» aprueba (mismo camino que el botón) o, sin permiso de aprobar, pide la aprobación; «no» es «Ahora
    no» (no anula la orden: Abasto no vuelve a preguntar hoy). Descartar una propuesta queda solo en la app."""
    palabra = respuesta.strip().lower()
    if palabra not in RESPUESTAS_SI | RESPUESTAS_NO:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Responde «dale» para enviarla o «ahora no».")
    enlace = await buscar_enlace(sesion, token, usuario_id)
    pedida: Literal["dale", "ahora_no"] = "dale" if palabra in RESPUESTAS_SI else "ahora_no"
    await registrar_auditoria(
        sesion,
        AccionAuditada.ABASTIN_APROBACION_POR_CANAL,
        "orden_compra",
        enlace.orden_id,
        None,
        {"canal": canal, "respuesta": "dale" if pedida == "dale" else "no"},
    )
    from abasto_api.compras import preguntas  # noqa: PLC0415 -- preguntas importa comprador

    hecho = await preguntas.responder(
        sesion,
        enlace.orden_id,
        usuario_id,
        pedida,
        puede_aprobar=puede_aprobar,
        motivo=motivo,
        texto_libre=texto_libre,
        canal=canal,
    )
    return _RESUELTA[hecho.respuesta], hecho.envio, enlace


# -------------------------------------------------------------------------- B10: respuesta por el webhook de WhatsApp o Teams

TEXTO_SIN_RESPUESTA: Final = (
    "No entendí tu respuesta. Usa los botones del aviso, escribe «dale» o «ahora no» con el número de la orden "
    "(por ejemplo «dale 12» o «ahora no 12»), o revisa la app."
)


async def nuevo_aviso_canal(sesion: AsyncSession, canal: str, usuario_id: UUID, orden_id: UUID, destino: str) -> str:
    """Deja el `aviso_canal` de este aviso con su referencia de un solo uso (va en los botones) y la devuelve."""
    from abasto_api.canales import personas as canales_persona  # noqa: PLC0415

    referencia = secrets.token_urlsafe(16)
    await sesion.execute(
        text(
            "INSERT INTO abasto.aviso_canal (usuario_id, orden_compra_id, canal, destino_hash, referencia_hash, vence_en) "
            "VALUES (:u, :o, :c, :dh, :rh, now() + :v)"
        ),
        {
            "u": usuario_id,
            "o": orden_id,
            "c": canal,
            "dh": canales_persona.hash_de_destino(canal, destino),
            "rh": hash_de(referencia),
            "v": VIGENCIA_ENLACE,
        },
    )
    return referencia


async def buscar_por_orden(sesion: AsyncSession, orden_id: UUID, usuario_id: UUID) -> EnlaceVigente:
    """Como `buscar_enlace`, pero por la OC del `aviso_canal`: la persona debe tener su pregunta sin responder y vigente."""
    return await _enlace_vigente(sesion, "o.id = :orden", {"orden": orden_id}, usuario_id)


def palabra_de(respuesta: str) -> Literal["dale", "no"] | None:
    """La palabra de un botón (`dale` o `no`); cualquier otra cosa, `None`. El botón «No» es «Ahora no».

    Por el webhook, «sí», «ok» o un «dale» suelto no aprueban nada (revisión de seguridad A3): pueden ser la respuesta casual a
    otro mensaje. Escrito a mano vale solo con el número de la OC (`respuesta_escrita`)."""
    palabra = respuesta.strip().lower()
    if palabra == "dale":
        return "dale"
    return "no" if palabra == "no" else None


_RESPUESTA_ESCRITA = re.compile(r"(dale|ahora\s+no|no)\s+(?:(?:la\s+)?oc\s*)?(?:n[°º.o]?\s*)?#?\s*(\d{1,9})")


def respuesta_escrita(texto: str) -> tuple[Literal["dale", "no"], int] | None:
    """«dale 12», «Dale OC 12», «no N° 12», «ahora no 12» → `("dale", 12)` o `("no", 12)`; sin el número de la OC, `None`."""
    encontrada = _RESPUESTA_ESCRITA.fullmatch(texto.strip().lower().rstrip(".!¡?"))
    if encontrada is None:
        return None
    palabra: Literal["dale", "no"] = "dale" if encontrada.group(1) == "dale" else "no"
    return palabra, int(encontrada.group(2))


async def responder_por_aviso(
    sesion: AsyncSession,
    aviso_id: UUID,
    orden_id: UUID,
    respuesta: Literal["dale", "no"],
    usuario_id: UUID,
    canal: str,
    mensaje_externo: str | None,
    *,
    puede_aprobar: bool = True,
) -> tuple[Resuelta, comprador.Envio | None, EnlaceVigente] | None:
    """La respuesta del webhook, en el contexto de la persona dueña del número o de la conversación.

    El `aviso_canal` se marca respondido con un `UPDATE ... WHERE respondido_en IS NULL`: si otro mensaje (un reintento de Meta o
    un reenvío) llegó antes, no hace nada y devuelve `None`. Después exige lo mismo que el botón: la propuesta con su enlace
    vigente, que la persona pueda abrirla y el monto máximo. «dale» aprueba (o pide la aprobación si la persona no aprueba);
    «no» es «Ahora no»: la orden sigue igual y Abasto no vuelve a preguntar hoy.
    """
    marcado = (
        await sesion.execute(
            text(
                "UPDATE abasto.aviso_canal SET respondido_en = now(), respuesta = :r, mensaje_externo = :m "
                "WHERE id = :id AND usuario_id = :u AND respondido_en IS NULL AND vence_en > now() RETURNING id, creado_en"
            ),
            {"id": aviso_id, "u": usuario_id, "r": respuesta, "m": mensaje_externo},
        )
    ).first()
    if marcado is None:
        return None
    enlace = await buscar_por_orden(sesion, orden_id, usuario_id)
    await registrar_auditoria(
        sesion,
        AccionAuditada.ABASTIN_APROBACION_POR_CANAL,
        "orden_compra",
        enlace.orden_id,
        None,
        {"canal": canal, "respuesta": respuesta, "via": "webhook"},
    )
    from abasto_api.compras import preguntas  # noqa: PLC0415

    hecho = await preguntas.responder(
        sesion,
        enlace.orden_id,
        usuario_id,
        "dale" if respuesta == "dale" else "ahora_no",
        puede_aprobar=puede_aprobar,
        canal=canal,
        preguntado_en=marcado.creado_en,
    )
    return _RESUELTA[hecho.respuesta], hecho.envio, enlace
