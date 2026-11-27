"""La marca de temporada de un producto (`es_estacional_declarado`), que el motor pide confirmar con la bandera
`ESTACIONAL_CANDIDATO`. La empresa sale de la sesión y la RLS la aísla: un producto de otra empresa es 404."""

from typing import Any
from uuid import UUID

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.revision_fila import ModeloEditable

TEXTO_CONFLICTO = "Alguien cambió este producto mientras tanto. Revisa los datos nuevos."


class ProductoSalida(ModeloEditable):
    id: UUID
    codigo: str
    descripcion: str | None
    es_estacional_declarado: bool


class CambioProducto(ModeloEntrada):
    es_estacional_declarado: bool


async def producto(sesion: AsyncSession, producto_id: UUID, *, bloquear: bool = False) -> RowMapping:
    """La fila del producto vigente; 404 `NO_ENCONTRADO` si no existe en la empresa o está borrado."""
    consulta = (
        "SELECT id, codigo, descripcion, es_estacional_declarado, revision FROM abasto.producto"
        " WHERE id = :id AND eliminado_en IS NULL" + (" FOR UPDATE" if bloquear else "")
    )
    fila = (await sesion.execute(text(consulta), {"id": producto_id})).mappings().first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return fila


def salida(fila: RowMapping | dict[str, Any]) -> ProductoSalida:
    return ProductoSalida.model_validate(dict(fila))


async def cambiar(sesion: AsyncSession, producto_id: UUID, revision: int, cambio: CambioProducto) -> ProductoSalida:
    """Marca o desmarca la temporada. Sin cambio real no toca la fila (la revisión no sube) ni audita."""
    actual = await producto(sesion, producto_id, bloquear=True)
    if int(actual["revision"]) != revision:
        raise ErrorAbasto(
            CodigoError.REVISION_DESACTUALIZADA, mensaje=TEXTO_CONFLICTO, detalle={"revision_actual": int(actual["revision"])}
        )
    antes = bool(actual["es_estacional_declarado"])
    if antes == cambio.es_estacional_declarado:
        return salida(actual)
    await sesion.execute(
        text("UPDATE abasto.producto SET es_estacional_declarado = :v WHERE id = :id"),
        {"id": producto_id, "v": cambio.es_estacional_declarado},
    )
    await registrar_auditoria(
        sesion,
        AccionAuditada.PRODUCTO_TEMPORADA_CAMBIADA,
        "producto",
        producto_id,
        {"es_estacional_declarado": antes},
        {"es_estacional_declarado": cambio.es_estacional_declarado},
    )
    return salida(await producto(sesion, producto_id))
