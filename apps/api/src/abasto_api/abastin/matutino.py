"""El mensaje matutino de Abastín (decisión del fundador del 18-11-2026; 05 §3.15.2).

A la hora de revisión que fijó el dueño, después de la revisión automática, Abastín manda un resumen de lo que conviene pedir
por el canal elegido (si el plan lo permite) con el porqué en números del motor y el enlace para revisar y aprobar. En la app
el mismo resumen es la tarjeta de Inicio (`GET /abastin/matutino`), para todos los planes.

El texto se arma aquí con plantillas, no con el modelo: todos los números (cantidades, días para agotar, montos) salen de
`resultado_motor` y de las OC que armó el motor. No llama a Claude ni gasta tope de IA. Nada se aprueba ni se envía con este
mensaje: aprobar sigue pidiendo el «dale» de una persona.

Una vez por semana (los lunes) el resumen suma una línea con lo que habría ahorrado la empresa (confianza T6). La tarjeta de
Inicio la muestra solo si la prueba con el pasado ya está en caché (no la dispara porque tarda). El mensaje por correo o
WhatsApp lo arma el trabajador, en otro proceso y justo después de una corrida nueva, así que esa caché nunca le sirve: ahí
`linea_para_canal` calcula la prueba con el pasado en su propia transacción, antes de la revisión. Los números salen de
`compras.ahorro`.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from typing import Final
from uuid import UUID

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
class Matutino:
    ordenes: int
    total_clp: Decimal
    proveedores: tuple[str, ...]
    destacados: tuple[Destacado, ...] = field(default_factory=tuple)
    ahorro: str | None = None
    """La línea semanal de lo que habrías ahorrado (confianza T6), con los números de `compras.ahorro`."""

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


def cuerpo(m: Matutino) -> str:
    """El resumen sin el saludo, corto. Solo formato: cada número viene del motor."""
    extra = f" {m.ahorro}" if m.ahorro else ""
    if not m.hay_pedido:
        return "Revisé tus datos y hoy no hace falta pedir nada." + extra
    cuantas = "1 orden" if m.ordenes == 1 else f"{m.ordenes} órdenes"
    resumen = f"Hoy conviene pedir {cuantas} por {comprador.texto_clp(m.total_clp)}."
    if m.destacados:
        resumen += " Lo más urgente: " + "; ".join(_linea(d) for d in m.destacados[:EN_TEXTO]) + "."
    return resumen + " Nada se envía sin tu «dale»." + extra


def texto(m: Matutino, nombre: str | None = None) -> str:
    """El resumen en palabras, con el saludo. Solo formato: cada número viene del motor."""
    saludo = f"Buenos días {nombre}, soy Abastín." if nombre else "Buenos días, soy Abastín."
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
    from abasto_api.compras import ahorro, aprobacion  # noqa: PLC0415 -- importan comprador

    if (await aprobacion.leer(sesion)).canal == "app":
        return None
    resultado = await ahorro.ahorro(sesion, calcular=True)
    return None if resultado is None else ahorro.linea_semanal(resultado[0])


async def armar(sesion: AsyncSession, hoy: date | None = None, ahorro: str | None = None) -> Matutino:
    """El resumen de las propuestas de Abastín que esperan aprobación en la empresa del contexto (la RLS la aísla).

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


async def avisos(sesion: AsyncSession, ahorro: str | None = None) -> list[AvisoMatutino]:
    """Un mensaje por persona que aprueba, por el canal que eligió el dueño y que el plan permite. Con `app`, ninguno: la
    tarjeta de Inicio lo muestra."""
    from abasto_api.compras import aprobacion  # noqa: PLC0415 -- aprobacion importa comprador

    config = await aprobacion.leer(sesion)
    if config.canal == "app":
        return []
    from abasto_api.canales import personas as canales_persona  # noqa: PLC0415

    resumen = await armar(sesion, ahorro=ahorro)
    personas = [
        p for p in await aprobacion.personas_que_aprueban(sesion) if config.aprobadores is None or p.id in config.aprobadores
    ]
    destinos = await canales_persona.destinos(sesion, config.canal, [p.id for p in personas])
    resto = cuerpo(resumen)
    return [
        AvisoMatutino(config.canal, p.id, p.nombre, p.correo, texto(resumen, p.nombre), destinos.get(p.id), resto)
        for p in personas
    ]
