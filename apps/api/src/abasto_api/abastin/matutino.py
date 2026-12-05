"""El mensaje matutino de Abasto (decisión del fundador del 18-11-2026; 05 §3.15.2).

A la hora de revisión que fijó el dueño, después de la revisión automática, Abasto manda un resumen de lo que conviene pedir
por el canal elegido (si el plan lo permite) con el porqué en números del motor y el enlace para revisar y aprobar. En la app
el mismo resumen es la tarjeta de Inicio (`GET /abastin/matutino`), para todos los planes.

Desde «Abasto como compañero» (decisión del fundador del 05-12-2026; 05 RF-ABA-152 y 153) el mensaje le habla al encargado de
compras (y a su reemplazo si tiene preguntas) por el canal de cada persona y, en vez de solo informar, pregunta por cada orden
lista: «¿Envío la orden a X por $Y (n productos)?». A lo más un mensaje de la mañana por persona y día (`matutino_persona`).

El texto se arma aquí con plantillas, no con el modelo: todos los números (cantidades, días para agotar, montos) salen de
`resultado_motor` y de las OC que armó el motor. No llama a Claude ni gasta tope de IA. Nada se aprueba ni se envía con este
mensaje: aprobar sigue pidiendo el «dale» de una persona.

Una vez por semana (los lunes) el resumen suma una línea con lo que habría ahorrado la empresa (confianza T6). La tarjeta de
Inicio la muestra solo si la prueba con el pasado ya está en caché (no la dispara porque tarda). El mensaje por correo o
WhatsApp lo arma el trabajador, en otro proceso y justo después de una corrida nueva, así que esa caché nunca le sirve: ahí
`linea_para_canal` calcula la prueba con el pasado en su propia transacción, antes de la revisión. Los números salen de
`compras.ahorro`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras import comprador, servicio

DIA_DEL_AHORRO: Final = 0
"""El lunes: el día de la semana en que el resumen trae la línea de lo que habrías ahorrado."""
DESTACADOS: Final = 3
"""Las líneas que el resumen explica una por una: primero las con riesgo de quiebre, luego las de mayor monto."""


@dataclass(frozen=True)
class Destacado:
    codigo: str
    descripcion: str
    cantidad: Decimal
    proveedor: str
    dias_para_agotar: Decimal | None
    riesgo_de_quiebre: bool
    porque: str | None
    """La primera línea de la explicación del motor."""


@dataclass(frozen=True)
class Pregunta:
    """Una pregunta de Abasto por una orden, con los enlaces del canal si se acaban de crear (los tokens viajan solo aquí)."""

    orden_id: UUID
    numero: int
    proveedor: str
    texto: str
    token_aprobar: str | None = None
    token_ahora_no: str | None = None
    aprueba: bool = True
    envia: bool = True


@dataclass(frozen=True)
class Matutino:
    ordenes: int
    total_clp: Decimal
    proveedores: tuple[str, ...]
    destacados: tuple[Destacado, ...] = field(default_factory=tuple)
    ahorro: str | None = None
    """La línea semanal de lo que habrías ahorrado (confianza T6), con los números de `compras.ahorro`."""
    preguntas: tuple[Pregunta, ...] = ()
    """Las preguntas por orden para esta persona (05 RF-ABA-152)."""
    esperas: tuple[str, ...] = ()
    """«La orden a X espera tu respuesta hace N días» (05 RF-ABA-153)."""

    @property
    def hay_pedido(self) -> bool:
        return self.ordenes > 0


def _numero(valor: Decimal) -> str:
    texto = f"{valor.normalize():f}"
    return texto.replace(".", ",")


EN_TEXTO: Final = 2
"""Las líneas que van en el mensaje (la tarjeta muestra `DESTACADOS` con su porqué): breve, para leer en el teléfono."""


def _linea(d: Destacado) -> str:
    texto = f"{d.descripcion or d.codigo}, {_numero(d.cantidad)} u"
    if d.dias_para_agotar is not None:
        texto += f" (quedan {_numero(round(d.dias_para_agotar, 1))} días)"
    return texto


def _preguntas_y_cierre(m: Matutino, con_ayuda: bool = False) -> str:
    from abasto_api.compras import preguntas  # noqa: PLC0415 -- preguntas importa comprador

    lineas = [f"{p.texto} {preguntas.ayuda_whatsapp(p.numero)}" if con_ayuda else p.texto for p in m.preguntas]
    partes = lineas + list(m.esperas) + [preguntas.CIERRE]
    if m.ahorro:
        partes.append(m.ahorro)
    return " ".join(partes)


def cuerpo(m: Matutino, con_ayuda: bool = False) -> str:
    """El resumen sin el saludo, corto. Solo formato: cada número viene del motor.

    `con_ayuda` (WhatsApp o Teams) suma a cada pregunta cómo responderla por escrito: «Responde «dale 12» o «ahora no 12»».
    """
    if m.preguntas:
        cuantas = "una orden lista" if len(m.preguntas) == 1 else f"{len(m.preguntas)} órdenes listas"
        return f"Tengo {cuantas} para tu respuesta: " + _preguntas_y_cierre(m, con_ayuda)
    extra = f" {m.ahorro}" if m.ahorro else ""
    esperas = "".join(f" {e}" for e in m.esperas)
    if not m.hay_pedido:
        return "Revisé tus datos y hoy no hace falta pedir nada." + esperas + extra
    cuantas = "1 orden" if m.ordenes == 1 else f"{m.ordenes} órdenes"
    resumen = f"Hoy conviene pedir {cuantas} por {comprador.texto_clp(m.total_clp)}."
    if m.destacados:
        resumen += " Lo más urgente: " + "; ".join(_linea(d) for d in m.destacados[:EN_TEXTO]) + "."
    return resumen + esperas + " Nada se envía sin tu «dale»." + extra


def texto(m: Matutino, nombre: str | None = None, con_ayuda: bool = False) -> str:
    """El resumen en palabras, con el saludo. Solo formato: cada número viene del motor."""
    if m.preguntas:
        from abasto_api.compras import preguntas  # noqa: PLC0415

        return f"{preguntas.encabezado(nombre, len(m.preguntas))} {_preguntas_y_cierre(m, con_ayuda)}"
    saludo = f"Buenos días {nombre}, soy Abasto." if nombre else "Buenos días, soy Abasto."
    return f"{saludo} {cuerpo(m)}"


def de_propuestas(lista: Sequence[comprador.Propuesta]) -> Matutino:
    pendientes = [p for p in lista if p.estado in comprador.ESTADOS_PROPUESTA]
    lineas = [(p, linea) for p in pendientes for linea in p.lineas]
    lineas.sort(key=lambda x: (not x[1].riesgo_de_quiebre, -x[1].monto_linea_clp, x[1].codigo))
    return Matutino(
        ordenes=len(pendientes),
        total_clp=sum((p.monto_total_clp for p in pendientes), Decimal(0)),
        proveedores=tuple(dict.fromkeys(p.proveedor for p in pendientes)),
        destacados=tuple(
            Destacado(
                linea.codigo,
                linea.descripcion,
                linea.cantidad,
                p.proveedor,
                linea.dias_para_agotar,
                linea.riesgo_de_quiebre,
                linea.explicacion[0] if linea.explicacion else None,
            )
            for p, linea in lineas[:DESTACADOS]
        ),
    )


async def linea_de_ahorro(sesion: AsyncSession) -> str | None:
    """Lo que habrías ahorrado, si la prueba con el pasado ya está en caché; si no, nada (no la calcula)."""
    from abasto_api.compras import ahorro  # noqa: PLC0415 -- ahorro importa proveedores, que importa más de compras

    resultado = await ahorro.ahorro(sesion, calcular=False)
    return None if resultado is None else ahorro.linea_semanal(resultado[0])


async def linea_para_canal(sesion: AsyncSession) -> str | None:
    """La línea del lunes para el mensaje por correo o WhatsApp: calcula la prueba con el pasado (tarda; solo en el trabajador).

    Otro día, o si la empresa aprueba solo en la app (la tarjeta de Inicio usa la caché), no calcula nada y devuelve `None`.
    """
    if servicio.hoy().weekday() != DIA_DEL_AHORRO:
        return None
    from abasto_api.canales import preferencia  # noqa: PLC0415 -- canales importa compras
    from abasto_api.compras import ahorro, encargado  # noqa: PLC0415 -- importan comprador

    destinatarios = await encargado.destinatarios_de_compras(sesion)
    if destinatarios is None or (await preferencia.canal_de_persona(sesion, destinatarios.principal.id)).canal == "app":
        return None
    resultado = await ahorro.ahorro(sesion, calcular=True)
    return None if resultado is None else ahorro.linea_semanal(resultado[0])


async def armar(sesion: AsyncSession, hoy: date | None = None, ahorro: str | None = None) -> Matutino:
    """El resumen de las propuestas de Abasto que esperan aprobación en la empresa del contexto (la RLS la aísla).

    Los lunes trae además la línea de lo que habrías ahorrado: la que ya calculó el trabajador (`ahorro`) o, si no, la de la
    caché.
    """
    resumen = de_propuestas(await comprador.propuestas(sesion))
    if (hoy or servicio.hoy()).weekday() != DIA_DEL_AHORRO:
        return resumen
    return replace(resumen, ahorro=ahorro or await linea_de_ahorro(sesion))


@dataclass(frozen=True)
class AvisoMatutino:
    """El mensaje de una persona, por entregar después de confirmar la revisión."""

    canal: str
    usuario_id: UUID
    nombre: str
    correo: str
    texto: str
    destino: str | None = None
    cuerpo: str = ""
    """El resumen sin el saludo: la variable `{{2}}` de la plantilla `abastin_resumen_matutino` de WhatsApp."""
    preguntas: tuple[Pregunta, ...] = ()
    """Las preguntas de esta persona, con sus enlaces «Dale, envíala» y «Ahora no» (en el correo van todas juntas)."""


_UNA_VEZ_AL_DIA = text(
    "INSERT INTO abasto.matutino_persona (usuario_id, dia, canal) VALUES (:u, :d, :c) "
    "ON CONFLICT (empresa_id, usuario_id, dia) DO NOTHING RETURNING usuario_id"
)


def _preguntas_de(preparadas: Sequence[Any], usuario_id: UUID) -> tuple[Pregunta, ...]:
    return tuple(
        Pregunta(
            p.orden_id,
            p.numero,
            p.proveedor,
            p.texto,
            p.token_aprobar,
            p.token_ahora_no,
            getattr(p, "aprueba", True),
            getattr(p, "envia", True),
        )
        for p in preparadas
        if p.usuario_id == usuario_id
    )


async def avisos(
    sesion: AsyncSession,
    ahorro: str | None = None,
    preparadas: Sequence[Any] = (),
    esperas: Mapping[UUID, Sequence[str]] | None = None,
    hoy: date | None = None,
) -> list[AvisoMatutino]:
    """Un mensaje por persona y día para el encargado de compras (y para su reemplazo si hoy tiene preguntas), por el canal de
    cada persona y que el plan permite. Con `app`, ninguno: la tarjeta de Inicio lo muestra.

    `preparadas` son las `preguntas.PreguntaPreparada` de la revisión. Quien ya recibió su mensaje hoy (`matutino_persona`) no
    recibe otro.
    """
    from abasto_api.canales import preferencia  # noqa: PLC0415 -- canales importa compras
    from abasto_api.compras import encargado  # noqa: PLC0415

    destinatarios = await encargado.destinatarios_de_compras(sesion)
    if destinatarios is None:
        return []
    personas = [destinatarios.principal]
    if destinatarios.reemplazo is not None and _preguntas_de(preparadas, destinatarios.reemplazo.id):
        personas.append(destinatarios.reemplazo)
    canales = await preferencia.canales_de_personas(sesion, [p.id for p in personas])
    if all(canales[p.id].canal == "app" for p in personas):
        return []
    resumen = await armar(sesion, ahorro=ahorro)
    dia = hoy or servicio.hoy()
    salida: list[AvisoMatutino] = []
    for p in personas:
        canal = canales[p.id]
        if canal.canal == "app":
            continue
        if (await sesion.execute(_UNA_VEZ_AL_DIA, {"u": p.id, "d": dia, "c": canal.canal})).first() is None:
            continue
        propias = _preguntas_de(preparadas, p.id)
        m = replace(resumen, preguntas=propias, esperas=tuple((esperas or {}).get(p.id, ())))
        # Por WhatsApp o Teams las preguntas no salen sueltas con botones: se responden por escrito con el número de la OC.
        ayuda = canal.canal in ("whatsapp", "teams")
        salida.append(
            AvisoMatutino(
                canal.canal, p.id, p.nombre, p.correo, texto(m, p.nombre, ayuda), canal.destino, cuerpo(m, ayuda), propias
            )
        )
    return salida
