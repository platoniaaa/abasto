"""La bodega central de la red del plan Pago (01 RF-PLAT-021; 00 §11 punto 7: a lo más una por empresa)."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.planes import ClaveFuncion, exigir_funcion

_HAY_BODEGA = text("SELECT EXISTS (SELECT 1 FROM abasto.sucursal WHERE rol = 'bodega_central' AND eliminado_en IS NULL)")


async def exigir_bodega_central_disponible(sesion: AsyncSession) -> None:
    """403 `FUNCION_NO_HABILITADA` sin `red_multisucursal`; 409 `TRANSICION_NO_PERMITIDA` si ya hay una bodega central."""
    await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
    if (await sesion.execute(_HAY_BODEGA)).scalar_one():
        raise ErrorAbasto(
            CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Tu empresa ya tiene una bodega central. Solo puede haber una."
        )
