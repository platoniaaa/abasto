"""El mensaje matutino de Abastin (decisión del fundador del 18-11-2026; 05 §3.15.2).

A la hora de revisión que fijó el dueño, después de la revisión automática, Abastin manda un resumen de lo que conviene pedir
por el canal elegido (si el plan lo permite) con el porqué en números del motor y el enlace para revisar y aprobar. En la app
el mismo resumen es la tarjeta de Inicio (`GET /abastin/matutino`), para todos los planes.

El texto se arma aquí con plantillas, no con el modelo: todos los números (cantidades, días para agotar, montos) salen de
`resultado_motor` y de las OC que armó el motor. No llama a Claude ni gasta tope de IA. Nada se aprueba ni se envía con este
mensaje: aprobar sigue pidiendo el «dale» de una persona.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Final
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras import comprador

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

    @property
    def hay_pedido(self) -> bool:
        return self.ordenes > 0


def _numero(valor: Decimal) -> str:
    texto = f"{valor.normalize():f}"
    return texto.replace(".", ",")


def _linea(d: Destacado) -> str:
    partes = [f"{d.codigo} {d.descripcion}".strip() + f": {_numero(d.cantidad)} u a {d.proveedor}"]
    if d.dias_para_agotar is not None:
        partes.append(f"quedan para {_numero(round(d.dias_para_agotar, 1))} días")
    if d.riesgo_de_quiebre:
        partes.append("riesgo de quiebre")
    texto = ", ".join(partes)
    return f"{texto} ({d.porque})" if d.porque else texto


def cuerpo(m: Matutino) -> str:
    """El resumen sin el saludo. Solo formato: cada número viene del motor."""
    if not m.hay_pedido:
        return "Revisé tus datos y hoy no hace falta pedir nada."
    cuantas = "1 orden" if m.ordenes == 1 else f"{m.ordenes} órdenes"
    resumen = f"Hoy conviene pedir {cuantas} por {comprador.texto_clp(m.total_clp)} en total ({', '.join(m.proveedores)})."
    if m.destacados:
        resumen += " Lo principal: " + "; ".join(_linea(d) for d in m.destacados) + "."
    return resumen + " Nada se envía sin tu «dale»."


def texto(m: Matutino, nombre: str | None = None) -> str:
    """El resumen en palabras, con el saludo. Solo formato: cada número viene del motor."""
    saludo = f"Buenos días {nombre}, soy Abastin." if nombre else "Buenos días, soy Abastin."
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


async def armar(sesion: AsyncSession) -> Matutino:
    """El resumen de las propuestas de Abastin que esperan aprobación en la empresa del contexto (la RLS la aísla)."""
    return de_propuestas(await comprador.propuestas(sesion))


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


async def avisos(sesion: AsyncSession) -> list[AvisoMatutino]:
    """Un mensaje por persona que aprueba, por el canal que eligió el dueño y que el plan permite. Con `app`, ninguno: la
    tarjeta de Inicio lo muestra."""
    from abasto_api.compras import aprobacion  # noqa: PLC0415 -- aprobacion importa comprador

    config = await aprobacion.leer(sesion)
    if config.canal == "app":
        return []
    from abasto_api.canales import personas as canales_persona  # noqa: PLC0415

    resumen = await armar(sesion)
    personas = [
        p for p in await aprobacion.personas_que_aprueban(sesion) if config.aprobadores is None or p.id in config.aprobadores
    ]
    destinos = await canales_persona.destinos(sesion, config.canal, [p.id for p in personas])
    resto = cuerpo(resumen)
    return [
        AvisoMatutino(config.canal, p.id, p.nombre, p.correo, texto(resumen, p.nombre), destinos.get(p.id), resto)
        for p in personas
    ]
