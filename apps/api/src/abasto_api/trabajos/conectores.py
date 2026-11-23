"""El trabajo `conectores.sincronizar`: cada `MINUTOS_ENTRE_PASADAS` minutos sincroniza los conectores que ya toca (RF-DAT-202).

Lee en contexto de plataforma (solo lectura, política `conector_plataforma_lectura`) los conectores activos cuya
`proxima_ejecucion_en` ya llegó, y sincroniza cada uno en su propia transacción con el contexto de sistema de su empresa: la RLS
la aísla. La clave de idempotencia es el turno (`programada:<proxima_ejecucion_en>`), así dos pasadas o dos trabajadores no
corren el mismo turno dos veces. Que un conector falle no detiene a los demás: queda en su bitácora y el error va al monitoreo.
"""

from typing import Any, Final

import procrastinate
from procrastinate.job_context import JobContext
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.bd.adaptador import sesion_de_empresa, sesion_de_plataforma
from abasto_api.conectores import servicio
from abasto_api.conectores.cifrado import ClaveCifrado
from abasto_api.conectores.http import ClienteHttp, Dormir
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.registros import obtener_registrador
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo, contexto_de_trabajo

NOMBRE_TRABAJO: Final = "conectores.sincronizar"
COLA_CONECTORES: Final = "conectores"
MINUTOS_ENTRE_PASADAS: Final = 5


async def sincronizar_pendientes(
    motor: AsyncEngine, trabajo_id: str, clave: ClaveCifrado, http: ClienteHttp, dormir: Dormir | None = None
) -> dict[str, int]:
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(trabajo_id)) as sesion:
        turnos = await servicio.pendientes(sesion)
    resultados: dict[str, int] = {}
    for empresa_id, conector_id, proxima in turnos:
        try:
            async with sesion_de_empresa(motor, contexto_de_trabajo(empresa_id, trabajo_id, None)) as sesion:
                ejecucion = await servicio.sincronizar(
                    sesion, clave, conector_id, "programada", http,
                    clave_idempotencia=f"programada:{proxima.isoformat()}", dormir=dormir,
                )  # fmt: skip
            nombre = "repetida" if ejecucion.get("repetida") else str(ejecucion["resultado"])
        except Exception as error:  # noqa: BLE001 -- un conector no detiene a los demás; el error va al monitoreo
            capturar_excepcion(error, trabajo_id)
            nombre = "error"
        resultados[nombre] = resultados.get(nombre, 0) + 1
    obtener_registrador("trabajador").info(
        f"{NOMBRE_TRABAJO}: {sum(resultados.values())} conectores", extra={"trabajo": NOMBRE_TRABAJO, **resultados}
    )
    return resultados


def registrar_sincronizacion(app: procrastinate.App, motor: AsyncEngine, clave: ClaveCifrado, http: ClienteHttp) -> None:
    """Declara la tarea periódica en la cola `conectores`."""

    @app.periodic(cron=f"*/{MINUTOS_ENTRE_PASADAS} * * * *", periodic_id=NOMBRE_TRABAJO)
    @app.task(name=NOMBRE_TRABAJO, queue=COLA_CONECTORES, pass_context=True, queueing_lock=NOMBRE_TRABAJO)
    async def sincronizar(contexto: JobContext, timestamp: int) -> Any:
        del timestamp
        return await sincronizar_pendientes(motor, str(contexto.job.id), clave, http)
