"""El calendario de fechas especiales de la empresa (spec 2026-11-27-temporadas): el de Chile que trae el motor o el que la
empresa editó, guardado entero en `empresa.fechas_especiales` (nulo = el de Chile). La RLS deja ver solo la empresa propia.

Cambiarlo pide `If-Match` con la revisión de la empresa y queda en la auditoría con antes y después. Los productos marcados
con una fecha la guardan por nombre (`producto.fechas_alta`) y siguen a la fecha si cambia de mes; por eso no se puede quitar
ni renombrar una fecha que algún producto tiene marcada (primero se quita del producto). Semana Santa es móvil: cae en el mes
de su Viernes Santo (marzo o abril).
"""

import json
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada, ModeloSalida
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.revision_fila import ModeloEditable
from abasto_motor.temporada_alta import (
    FECHAS_ESPECIALES_CHILE,
    LARGO_NOMBRE_MAX,
    MAX_FECHAS,
    FechaEspecial,
    clave_fecha,
)

TEXTO_CONFLICTO = "Alguien cambió el calendario mientras tanto. Revisa los datos nuevos."


Movil = Literal["semana_santa"]


class Fecha(ModeloSalida):
    nombre: str
    mes: int
    """El mes de la fecha; en una móvil, el de su próxima vez."""
    movil: Movil | None = None
    """`semana_santa`: cambia de mes según el año (el del Viernes Santo)."""


class FechaEntrada(ModeloEntrada):
    nombre: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=LARGO_NOMBRE_MAX)]
    mes: int = Field(ge=1, le=12)
    """En una fecha móvil se guarda, pero el motor usa el mes de cada año."""
    movil: Movil | None = None


def _sin_repetir(fechas: list[FechaEntrada] | None) -> list[FechaEntrada] | None:
    if fechas is not None:
        vistos = set()
        for f in fechas:
            clave = clave_fecha(f.nombre)
            if clave in vistos:
                raise ValueError(f"«{f.nombre}» está repetida: cada fecha va una vez.")
            vistos.add(clave)
    return fechas


class CambioFechas(ModeloEntrada):
    fechas: Annotated[list[FechaEntrada] | None, Field(max_length=MAX_FECHAS), AfterValidator(_sin_repetir)]
    """La lista completa; `null` vuelve al calendario de Chile."""


class FechasSalida(ModeloEditable):
    fechas: list[Fecha]
    es_de_chile: bool
    chile: list[Fecha]
    """El calendario de Chile, para volver a él."""


def _hoy() -> date:
    return datetime.now(ZONA_SANTIAGO).date()


def _fecha(f: FechaEspecial) -> Fecha:
    return Fecha(nombre=f.nombre, mes=f.proximo_mes(_hoy()) if f.movil else f.mes, movil=f.movil)  # type: ignore[arg-type]


def _chile() -> list[Fecha]:
    return [_fecha(f) for f in FECHAS_ESPECIALES_CHILE]


def _del_motor(propias: list[dict[str, Any]] | None) -> tuple[FechaEspecial, ...]:
    if propias is None:
        return FECHAS_ESPECIALES_CHILE
    return tuple(FechaEspecial(f["nombre"], int(f["mes"]), f.get("movil")) for f in propias)


async def _fila(sesion: AsyncSession, *, bloquear: bool = False) -> Any:
    consulta = "SELECT fechas_especiales, revision FROM abasto.empresa WHERE id = app.empresa_actual()"
    fila = (await sesion.execute(text(consulta + (" FOR UPDATE" if bloquear else "")))).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


def _salida(fila: Any) -> FechasSalida:
    propias = fila.fechas_especiales
    fechas = [_fecha(f) for f in _del_motor(propias)]
    return FechasSalida(fechas=fechas, es_de_chile=propias is None, chile=_chile(), revision=int(fila.revision))


async def ver(sesion: AsyncSession) -> FechasSalida:
    return _salida(await _fila(sesion))


async def vigentes(sesion: AsyncSession) -> tuple[FechaEspecial, ...]:
    """Las fechas con que calcula el motor."""
    return _del_motor((await _fila(sesion)).fechas_especiales)


async def cambiar(sesion: AsyncSession, revision: int, cambio: CambioFechas) -> FechasSalida:
    """Guarda la lista entera (o vuelve a la de Chile). Sin cambio real no toca la fila ni audita."""
    actual = await _fila(sesion, bloquear=True)
    if int(actual.revision) != revision:
        raise ErrorAbasto(
            CodigoError.REVISION_DESACTUALIZADA, mensaje=TEXTO_CONFLICTO, detalle={"revision_actual": int(actual.revision)}
        )
    nuevas = None if cambio.fechas is None else [_guardada(f) for f in cambio.fechas]
    if nuevas == actual.fechas_especiales:
        return _salida(actual)
    await _sin_quitar_fechas_marcadas(sesion, _del_motor(nuevas))
    await sesion.execute(
        text("UPDATE abasto.empresa SET fechas_especiales = CAST(:v AS jsonb) WHERE id = app.empresa_actual()"),
        {"v": None if nuevas is None else json.dumps(nuevas, ensure_ascii=False)},
    )
    await registrar_auditoria(
        sesion,
        AccionAuditada.EMPRESA_FECHAS_ESPECIALES_CAMBIADAS,
        "empresa",
        (await sesion.execute(text("SELECT app.empresa_actual()"))).scalar_one(),
        {"fechas_especiales": actual.fechas_especiales},
        {"fechas_especiales": nuevas},
    )
    return _salida(await _fila(sesion))


def _guardada(f: FechaEntrada) -> dict[str, Any]:
    return {"nombre": f.nombre, "mes": f.mes} | ({"movil": f.movil} if f.movil else {})


async def _sin_quitar_fechas_marcadas(sesion: AsyncSession, nuevas: tuple[FechaEspecial, ...]) -> None:
    """422 si el calendario nuevo deja sin su fecha a algún producto que la tiene marcada: el producto dejaría de comprar antes
    sin que nadie lo decida."""
    quedan = {clave_fecha(f.nombre) for f in nuevas}
    filas = await sesion.execute(
        text(
            "SELECT f AS nombre, count(*) AS productos FROM abasto.producto, unnest(fechas_alta) AS f"
            " WHERE eliminado_en IS NULL GROUP BY f ORDER BY f"
        )
    )
    faltan = [(f.nombre, int(f.productos)) for f in filas if clave_fecha(f.nombre) not in quedan]
    if faltan:
        nombre, productos = faltan[0]
        cuantos = "1 producto la tiene marcada" if productos == 1 else f"{productos} productos la tienen marcada"
        raise ErrorAbasto(
            CodigoError.VALIDACION,
            mensaje=f"No puedes quitar ni renombrar «{nombre}»: {cuantos}. Quítala primero de esos productos (en Meses fuertes "
            "del detalle de su sugerencia o en la columna Temporada de la planilla de productos).",
            detalle={"fechas_en_uso": [f for f, _ in faltan]},
        )
