"""La marca de temporada de un producto: `es_estacional_declarado` (se vende solo en una temporada; el motor lo pide con
`ESTACIONAL_CANDIDATO`) y sus meses fuertes si se vende todo el año (`meses_alta` y `factor_alta_declarado`, spec
2026-11-27-temporadas; el motor los pide con `TEMPORADA_ALTA_CANDIDATA` y `TEMPORADA_ALTA_SIN_FACTOR`). La empresa sale de la
sesión y la RLS la aísla: un producto de otra empresa es 404.

Los meses fuertes se marcan por mes (`meses_alta`, no se mueven) o por fecha especial del calendario de la empresa
(`fechas_alta`, por nombre: si la empresa mueve la fecha, el producto se compra antes del mes nuevo)."""

from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from pydantic import AfterValidator, BeforeValidator, Field, StringConstraints, model_validator
from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import fechas_especiales
from abasto_api.compras.planillas import ValorInvalido, leer_numero
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.revision_fila import ModeloEditable
from abasto_motor.temporada_alta import (
    FACTOR_DECLARADO_MAX,
    FACTOR_DECLARADO_MIN,
    LARGO_NOMBRE_MAX,
    MAX_FECHAS,
    clave_fecha,
)

TEXTO_CONFLICTO = "Alguien cambió este producto mientras tanto. Revisa los datos nuevos."


CAMPOS_TEMPORADA = ("es_estacional_declarado", "meses_alta", "fechas_alta", "factor_alta_declarado")


class ProductoSalida(ModeloEditable):
    id: UUID
    codigo: str
    descripcion: str | None
    es_estacional_declarado: bool
    meses_alta: list[int]
    """Meses fuertes (1 a 12) de un producto que se vende todo el año."""
    fechas_alta: list[str]
    """Fechas especiales marcadas (nombres del calendario de la empresa): siguen a la fecha si cambia de mes."""
    factor_alta_declarado: float | None
    """Cuántas veces más vende en un mes fuerte, si la persona lo dijo."""


def _a_la_chilena(valor: Any) -> Any:
    """«2,5» se lee como en las planillas (02 RF-DAT-052)."""
    if isinstance(valor, str):
        try:
            return leer_numero(valor)
        except ValorInvalido as error:
            raise ValueError(f"«{valor}» no es un número: usa coma para los decimales.") from error
    return valor


def _meses(valor: list[int] | None) -> list[int] | None:
    return None if valor is None else sorted(set(valor))


class CambioProducto(ModeloEntrada):
    """Lo que viene cambia; lo que no viene queda como estaba (al menos un campo)."""

    es_estacional_declarado: bool | None = None
    meses_alta: Annotated[list[Annotated[int, Field(ge=1, le=12)]] | None, AfterValidator(_meses)] = None
    fechas_alta: Annotated[
        list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=LARGO_NOMBRE_MAX)]] | None,
        Field(max_length=MAX_FECHAS),
    ] = None
    factor_alta_declarado: Annotated[
        Annotated[Decimal, Field(ge=FACTOR_DECLARADO_MIN, le=FACTOR_DECLARADO_MAX)] | None, BeforeValidator(_a_la_chilena)
    ] = None

    @model_validator(mode="after")
    def _algo(self) -> CambioProducto:
        if not self.model_fields_set:
            raise ValueError("Indica qué cambiar: si es de temporada, sus meses fuertes o cuánto sube.")
        if "es_estacional_declarado" in self.model_fields_set and self.es_estacional_declarado is None:
            raise ValueError("es_estacional_declarado es Sí o No.")
        if "meses_alta" in self.model_fields_set and self.meses_alta is None:
            raise ValueError("meses_alta es una lista; vacía para quitar los meses fuertes.")
        if "fechas_alta" in self.model_fields_set and self.fechas_alta is None:
            raise ValueError("fechas_alta es una lista; vacía para quitar las fechas especiales.")
        return self


async def producto(sesion: AsyncSession, producto_id: UUID, *, bloquear: bool = False) -> RowMapping:
    """La fila del producto vigente; 404 `NO_ENCONTRADO` si no existe en la empresa o está borrado."""
    consulta = (
        "SELECT id, codigo, descripcion, es_estacional_declarado, meses_alta, fechas_alta, factor_alta_declarado::float8 AS"
        " factor_alta_declarado, revision FROM abasto.producto"
        " WHERE id = :id AND eliminado_en IS NULL" + (" FOR UPDATE" if bloquear else "")
    )
    fila = (await sesion.execute(text(consulta), {"id": producto_id})).mappings().first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


def salida(fila: RowMapping | dict[str, Any]) -> ProductoSalida:
    return ProductoSalida.model_validate(dict(fila))


async def cambiar(sesion: AsyncSession, producto_id: UUID, revision: int, cambio: CambioProducto) -> ProductoSalida:
    """Cambia la marca de temporada o los meses fuertes. Sin cambio real no toca la fila (la revisión no sube) ni audita."""
    actual = await producto(sesion, producto_id, bloquear=True)
    if int(actual["revision"]) != revision:
        raise ErrorAbasto(
            CodigoError.REVISION_DESACTUALIZADA, mensaje=TEXTO_CONFLICTO, detalle={"revision_actual": int(actual["revision"])}
        )
    pedido = cambio.model_dump(include=cambio.model_fields_set)
    if "factor_alta_declarado" in pedido and pedido["factor_alta_declarado"] is not None:
        pedido["factor_alta_declarado"] = float(pedido["factor_alta_declarado"])
    if pedido.get("fechas_alta") is not None:
        pedido["fechas_alta"] = await fechas_del_calendario(sesion, pedido["fechas_alta"])
    antes, despues = diferencias(actual, pedido)
    if not despues:
        return salida(actual)
    await guardar_temporada(sesion, producto_id, {**{c: actual[c] for c in CAMPOS_TEMPORADA}, **despues})
    await registrar_auditoria(sesion, AccionAuditada.PRODUCTO_TEMPORADA_CAMBIADA, "producto", producto_id, antes, despues)
    return salida(await producto(sesion, producto_id))


def diferencias(actual: RowMapping | dict[str, Any], pedido: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """(antes, después) solo de los campos de temporada que cambian, para la auditoría."""
    antes: dict[str, Any] = {}
    despues: dict[str, Any] = {}
    for campo in CAMPOS_TEMPORADA:
        if campo not in pedido:
            continue
        viejo = _comparable(campo, actual[campo])
        if viejo != pedido[campo]:
            antes[campo], despues[campo] = viejo, pedido[campo]
    return antes, despues


def _comparable(campo: str, valor: Any) -> Any:
    if campo == "meses_alta":
        return sorted(valor or ())
    if campo == "fechas_alta":
        return list(valor or ())
    if campo == "factor_alta_declarado":
        return None if valor is None else float(valor)
    return bool(valor)


async def guardar_temporada(sesion: AsyncSession, producto_id: UUID, valores: dict[str, Any]) -> None:
    await sesion.execute(
        text(
            "UPDATE abasto.producto SET es_estacional_declarado = :e, meses_alta = CAST(:m AS smallint[]),"
            " fechas_alta = CAST(:n AS text[]), factor_alta_declarado = :f WHERE id = :id"
        ),
        {
            "id": producto_id,
            "e": valores["es_estacional_declarado"],
            "m": list(valores["meses_alta"]),
            "n": list(valores["fechas_alta"]),
            "f": valores["factor_alta_declarado"],
        },
    )


async def fechas_del_calendario(sesion: AsyncSession, nombres: list[str]) -> list[str]:
    """Los nombres como están en el calendario de la empresa, sin repetir y en su orden; 422 si alguno no está."""
    por_clave = {clave_fecha(f.nombre): f.nombre for f in await fechas_especiales.vigentes(sesion)}
    salida: list[str] = []
    for nombre in nombres:
        encontrado = por_clave.get(clave_fecha(nombre))
        if encontrado is None:
            raise ErrorAbasto(
                CodigoError.VALIDACION,
                mensaje=f"«{nombre}» no está en tu calendario de fechas especiales. Agrégala en Configuración o marca el mes.",
            )
        if encontrado not in salida:
            salida.append(encontrado)
    orden = list(por_clave.values())
    return sorted(salida, key=orden.index)
