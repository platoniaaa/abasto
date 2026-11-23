"""Las sucursales de una invitación o de un cambio de membresía (T12-5; 01 RF-PLAT-030.CA5 y RF-PLAT-033.CA5; Tarea 12 de B1)."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.equipo import mensajes
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto

ROL_ENCARGADO = "encargado_sucursal"

_ACTIVAS = text(
    "SELECT id FROM abasto.sucursal WHERE id = ANY(CAST(:ids AS uuid[])) AND activa AND eliminado_en IS NULL ORDER BY codigo, id"
)


async def sucursales_activas(sesion: AsyncSession, ids: Sequence[UUID]) -> list[UUID]:
    """Las sucursales activas y no eliminadas de `ids` que la RLS deja ver (las de la empresa), ordenadas por `codigo`."""
    if not ids:
        return []
    return [UUID(str(f[0])) for f in (await sesion.execute(_ACTIVAS, {"ids": list(ids)})).all()]


def _no_permitidas(mensaje: str) -> ErrorAbasto:
    return ErrorAbasto(
        CodigoError.VALIDACION,
        campos=[CampoInvalido(campo="sucursal_ids", codigo=CodigoCampo.VALOR_NO_PERMITIDO, mensaje=mensaje)],
    )


async def validar_sucursales(sesion: AsyncSession, rol: str, pedidas: Sequence[UUID]) -> list[UUID]:
    """Las sucursales que se guardan para `rol`, ordenadas por `codigo`.

    Un rol que no es Encargado no lleva sucursales (422 `VALIDACION`, `VALOR_NO_PERMITIDO`). Un Encargado sin ninguna sucursal
    activa de la empresa entre las pedidas, 422 `ENCARGADO_SIN_SUCURSAL` (una sucursal de otra empresa no se ve por la RLS y
    cuenta como no elegida, sin revelar que existe); con alguna activa y otra que no lo es, el mismo 422 `VALIDACION`: mezclar en
    silencio guardaría algo distinto de lo pedido.
    """
    if rol != ROL_ENCARGADO:
        if pedidas:
            raise _no_permitidas(mensajes.SOLO_UN_ENCARGADO_LLEVA_SUCURSALES)
        return []
    activas = await sucursales_activas(sesion, pedidas)
    if not activas:
        raise ErrorAbasto(CodigoError.ENCARGADO_SIN_SUCURSAL)
    if set(activas) != set(pedidas):
        raise _no_permitidas(mensajes.SOLO_SUCURSALES_ACTIVAS)
    return activas
