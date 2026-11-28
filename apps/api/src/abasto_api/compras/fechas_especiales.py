"""El calendario de fechas especiales de la empresa (spec 2026-11-27-temporadas): el de Chile que trae el motor o el que la
empresa editó, guardado entero en `empresa.fechas_especiales` (nulo = el de Chile). La RLS deja ver solo la empresa propia.

Cambiarlo pide `If-Match` con la revisión de la empresa y queda en la auditoría con antes y después.
"""

import json
from typing import Annotated, Any

from pydantic import AfterValidator, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada, ModeloSalida
from abasto_api.revision_fila import ModeloEditable
from abasto_motor.temporada_alta import FECHAS_ESPECIALES_CHILE, LARGO_NOMBRE_MAX, MAX_FECHAS, FechaEspecial

TEXTO_CONFLICTO = "Alguien cambió el calendario mientras tanto. Revisa los datos nuevos."


class Fecha(ModeloSalida):
    nombre: str
    mes: int


class FechaEntrada(ModeloEntrada):
    nombre: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=LARGO_NOMBRE_MAX)]
    mes: int = Field(ge=1, le=12)


def _sin_repetir(fechas: list[FechaEntrada] | None) -> list[FechaEntrada] | None:
    if fechas is not None:
        vistos = set()
        for f in fechas:
            clave = f.nombre.casefold()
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


def _chile() -> list[Fecha]:
    return [Fecha(nombre=f.nombre, mes=f.mes) for f in FECHAS_ESPECIALES_CHILE]


async def _fila(sesion: AsyncSession, *, bloquear: bool = False) -> Any:
    consulta = "SELECT fechas_especiales, revision FROM abasto.empresa WHERE id = app.empresa_actual()"
    fila = (await sesion.execute(text(consulta + (" FOR UPDATE" if bloquear else "")))).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


def _salida(fila: Any) -> FechasSalida:
    propias = fila.fechas_especiales
    fechas = _chile() if propias is None else [Fecha(nombre=f["nombre"], mes=int(f["mes"])) for f in propias]
    return FechasSalida(fechas=fechas, es_de_chile=propias is None, chile=_chile(), revision=int(fila.revision))


async def ver(sesion: AsyncSession) -> FechasSalida:
    return _salida(await _fila(sesion))


async def vigentes(sesion: AsyncSession) -> tuple[FechaEspecial, ...]:
    """Las fechas con que calcula el motor."""
    return tuple(FechaEspecial(f.nombre, f.mes) for f in (await ver(sesion)).fechas)


async def cambiar(sesion: AsyncSession, revision: int, cambio: CambioFechas) -> FechasSalida:
    """Guarda la lista entera (o vuelve a la de Chile). Sin cambio real no toca la fila ni audita."""
    actual = await _fila(sesion, bloquear=True)
    if int(actual.revision) != revision:
        raise ErrorAbasto(
            CodigoError.REVISION_DESACTUALIZADA, mensaje=TEXTO_CONFLICTO, detalle={"revision_actual": int(actual.revision)}
        )
    nuevas = None if cambio.fechas is None else [{"nombre": f.nombre, "mes": f.mes} for f in cambio.fechas]
    if nuevas == actual.fechas_especiales:
        return _salida(actual)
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
