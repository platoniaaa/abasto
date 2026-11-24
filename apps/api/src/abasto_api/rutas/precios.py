"""`GET /api/v1/precios`: los precios visibles de los planes, sin sesión (decisión del fundador del 18-11-2026; 01 §6.4).

La portada, `/plan` y el aviso de fin de prueba los muestran. Lee en una transacción de solo lectura con el contexto de
plataforma (como el trabajador al leer, `trabajos.contexto`) y solo `precios_planes`, `prueba_dias` y el enlace de agenda: nunca
datos de una empresa ni los datos de transferencia, que se muestran con sesión al contratar.

TODO(definitiva): servirla con caché de borde (los precios cambian pocas veces) y límite de tasa por IP.
"""

from typing import Any

from fastapi import APIRouter, Request
from sqlalchemy import text

from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, sesion_de_plataforma
from abasto_api.planes import CLAVE_DIAS_DE_PRUEBA
from abasto_api.plataforma import precios

enrutador = APIRouter(tags=["plan"])


def _contexto(solicitud: Request) -> ContextoC7:
    return ContextoC7(
        empresa_id=None,
        usuario_id=None,
        rol=RolContexto.PLATAFORMA,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=True,
        actor_tipo=ActorTipo.SISTEMA,
        solicitud_id=str(getattr(solicitud.state, "solicitud_id", "precios")),
    )


@enrutador.get("/precios")
async def ver_precios(solicitud: Request) -> dict[str, Any]:
    async with sesion_de_plataforma(solicitud.app.state.motores.api, _contexto(solicitud)) as sesion:
        await sesion.execute(text("SET TRANSACTION READ ONLY"))
        dias = await precios.valor(sesion, CLAVE_DIAS_DE_PRUEBA)
        return {
            "precios": await precios.valor(sesion, precios.CLAVE_PRECIOS),
            "enlace_agenda": await precios.valor(sesion, precios.CLAVE_AGENDA),
            # Es solo un dato de la bienvenida: si falta o no es un número de días, va en nulo y la portada sigue en pie.
            "prueba_dias": dias if type(dias) is int and dias > 0 else None,
        }
