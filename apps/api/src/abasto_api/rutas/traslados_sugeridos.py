"""`GET /api/v1/traslados_sugeridos` (07 §3.12; 04 RF-TRA-001): los traslados de la corrida vigente, solo con
`red_multisucursal`. El Encargado ve los de sus sucursales (origen o destino) por la RLS. Cada fila trae `en_traslado`, el
número del traslado que ya la tiene y todavía no sale (RF-TRA-001.CA4); el documento está en `rutas.traslados`.
"""

from typing import Any

from fastapi import APIRouter, Request

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.compras import servicio, traslados, traslados_ciclo
from abasto_api.controles import dependencias_de_empresa
from abasto_api.permisos import Accion
from abasto_api.planes import ClaveFuncion, exigir_funcion

enrutador = APIRouter(tags=["traslados"])


@enrutador.get("/traslados_sugeridos", dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def traslados_sugeridos(solicitud: Request) -> dict[str, Any]:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        corrida = await servicio.corrida_vigente(sesion)
        filas = [] if corrida is None else await traslados.traslados_de_la_corrida(sesion, corrida.id)
        abiertos = await traslados_ciclo.en_traslado_abierto(sesion)
    return {
        "corrida_id": None if corrida is None else corrida.id,
        "datos": [
            {
                **dict(f._mapping),
                "cantidad": float(f.cantidad),
                "valor_clp": None if f.valor_clp is None else float(f.valor_clp),
                "en_traslado": abiertos.get((f.producto_id, f.sucursal_origen_id, f.sucursal_destino_id)),
            }
            for f in filas
        ],
    }
