"""La vigilancia del trabajador: las cargas huérfanas de todas las empresas.

docs/superpowers/specs/2026-11-27-robustez.md §1.4.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.bd.adaptador import sesion_de_empresa, sesion_de_plataforma
from abasto_api.compras import cargas_previas
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo, contexto_de_trabajo


async def recuperar_cargas(motor: AsyncEngine, trabajo_id: str) -> int:
    """Da por interrumpidas las cargas huérfanas de todas las empresas y avisa a quien las subió; devuelve cuántas marcó.

    La función de puerta `app.cargas_interrumpidas` solo dice `empresa_id` e `id`; cada carga se marca en su propia transacción
    con el contexto `sistema` de su empresa (la RLS la aísla) y solo si nadie la tiene tomada.
    """
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        candidatas = (
            await sesion.execute(
                text("SELECT empresa_id, id FROM app.cargas_interrumpidas(:m)"), {"m": cargas_previas.MINUTOS_GRACIA_CARGA}
            )
        ).all()
    marcadas = 0
    for empresa_id, carga_id in candidatas:
        try:
            async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
                marcadas += await cargas_previas.recuperar_si_interrumpida(sesion, carga_id, avisar=True)
        except Exception as error:  # noqa: BLE001 -- una carga no detiene a las demás; el error va al monitoreo
            capturar_excepcion(error, trabajo_id)
    return marcadas
