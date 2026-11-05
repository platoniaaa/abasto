"""El encolado del correo de una invitación (T12-7; 06 RF-ARQ-010; Tarea 12 de B1).

La API encola después de confirmar la transacción (D25: la fila nace con un `token_hash` provisional y el trabajador pone el
definitivo). Nunca cancela trabajos: su rol solo puede insertarlos (revisión `encolado_api`).
"""

from uuid import UUID

import procrastinate

from abasto_api.registros import obtener_registrador
from abasto_api.trabajos.encolado import encolar_correo


async def encolar_correo_invitacion(
    cola: procrastinate.App, invitacion_id: UUID, empresa_id: UUID, disparado_por: UUID | None
) -> bool:
    """Pide `correo.enviar` de la invitación. `False` si ya hay un trabajo de la misma invitación esperando, que es el que
    enviará el token nuevo, o si encolar falló.

    Una falla no se relanza ni lleva el correo: la invitación queda con `correo_estado = "pendiente"` y el Administrador puede
    reenviarla.
    """
    try:
        return await encolar_correo(
            cola, tipo="invitacion", referencia_id=invitacion_id, empresa_id=empresa_id, disparado_por=disparado_por
        )
    except Exception as error:  # noqa: BLE001 -- una cola caída no puede deshacer una invitación ya confirmada
        obtener_registrador("api").error(
            f"no se pudo encolar el correo de una invitación ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
        )
        return False
