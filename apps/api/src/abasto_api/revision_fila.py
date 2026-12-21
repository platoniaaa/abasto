"""Control de concurrencia con la revisión de la fila (07 RF-API-006).

Toda respuesta con un recurso editable trae `revision` y el encabezado `ETag: "<revision>"`. Toda escritura sobre ese recurso
(`PATCH`, `PUT`, `DELETE` y las acciones marcadas "Rev" en 07 §3.12) trae `If-Match` con la revisión que la persona vio, y se hace
con `UPDATE … WHERE id = :id AND revision = :revision`: si otra persona cambió la fila antes, no se escribe nada y la API responde
412 con la revisión actual.

Convención de las rutas (Tareas 10 a 13): los parámetros van en el orden de 07 RF-API-007.CA1, contexto, existencia,
`exigir_if_match`, `con_idempotencia(...)` y cuerpo. Una ruta "Rev" compara con `comprobar_revision` antes de mirar el
estado de la
entidad (412 antes de 409) y escribe con `actualizar_con_revision`.
"""

import re
from collections.abc import Mapping
from typing import Annotated, Any, Final
from uuid import UUID

from fastapi import Header
from fastapi.responses import JSONResponse
from sqlalchemy import RowMapping, Table, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloSalida

CABECERA_IF_MATCH: Final = "If-Match"

SIN_IF_MATCH: Final[frozenset[tuple[str, str]]] = frozenset({("PUT", "/api/v1/preferencias_aviso")})
"""Las rutas de escritura que no piden `If-Match` (07 RF-API-006.CA2): reemplaza las preferencias del propio usuario, y solo
él."""

_REVISION_ENTRE_COMILLAS = re.compile(r'^"(\d+)"$')
_REVISION_SIN_COMILLAS = re.compile(r"^\d+$")


class ModeloEditable(ModeloSalida):
    """Base de la salida de un recurso editable: lleva su `revision`."""

    revision: int


class RespuestaEditable(JSONResponse):
    """`JSONResponse` que agrega `ETag: "<revision>"` cuando el contenido es un objeto con `revision` entera."""

    def __init__(self, content: Any = None, *args: Any, **kwargs: Any) -> None:
        super().__init__(content, *args, **kwargs)
        if isinstance(content, Mapping):
            revision = content.get("revision")
            if isinstance(revision, int) and not isinstance(revision, bool):
                self.headers["ETag"] = etag_de(revision)


def etag_de(revision: int) -> str:
    """El valor del encabezado `ETag` de esa revisión: `3` da `'"3"'`."""
    return f'"{revision}"'


async def exigir_if_match(if_match: Annotated[str | None, Header(alias=CABECERA_IF_MATCH)] = None) -> int:
    """La revisión de `If-Match`, entre comillas (`"7"`) o sin ellas (`7`); 428 `REVISION_REQUERIDA` si falta o tiene otra forma.

    Una forma débil (`W/"7"`), `*` o un texto cualquiera no dicen qué revisión se vio, así que se tratan como si faltara (T9-8).
    """
    if if_match is not None:
        valor = if_match.strip()
        for patron in (_REVISION_ENTRE_COMILLAS, _REVISION_SIN_COMILLAS):
            coincidencia = patron.match(valor)
            if coincidencia is not None:
                return int(coincidencia.group(1) if coincidencia.groups() else coincidencia.group(0))
    raise ErrorAbasto(CodigoError.REVISION_REQUERIDA)


async def if_match_opcional(if_match: Annotated[str | None, Header(alias=CABECERA_IF_MATCH)] = None) -> int | None:
    """La revisión de `If-Match` si viene (con la forma de `exigir_if_match`), o `None` si no viene: para una acción que se
    vuelve "Rev" sin romper a quien todavía no manda la revisión."""
    return None if if_match is None else await exigir_if_match(if_match)


def comprobar_revision(actual: int, pedida: int) -> None:
    """412 `REVISION_DESACTUALIZADA` con `detalle.revision_actual` si la revisión pedida no es la actual."""
    if actual != pedida:
        raise ErrorAbasto(CodigoError.REVISION_DESACTUALIZADA, detalle={"revision_actual": actual})


async def actualizar_con_revision(
    sesion: AsyncSession, tabla: Table, id_fila: UUID, revision: int, valores: Mapping[str, object]
) -> RowMapping:
    """`UPDATE … WHERE id = :id AND revision = :revision RETURNING *`; el disparador suma 1 a `revision`.

    Con 0 filas lee la fila: si no existe, 404 `NO_ENCONTRADO`; si existe, 412 con su `revision_actual` (nada cambió).
    """
    consulta = update(tabla).where(tabla.c.id == id_fila, tabla.c.revision == revision).values(**valores).returning(*tabla.c)
    fila = (await sesion.execute(consulta)).mappings().first()
    if fila is not None:
        return fila
    actual = (await sesion.execute(select(tabla.c.revision).where(tabla.c.id == id_fila))).scalar_one_or_none()
    if actual is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(int(actual), revision)
    raise ErrorAbasto(CodigoError.REVISION_DESACTUALIZADA, detalle={"revision_actual": int(actual)})
