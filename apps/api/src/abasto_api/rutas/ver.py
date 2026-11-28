"""Las vistas de solo lectura de Stock, Ventas y Compras (especificación del 26-11-2026, sección 6).

Todas piden `productos.ver` y leen con `abrir_lectura`: cada respuesta sale de una sola foto de la base.
"""

from uuid import UUID

from fastapi import APIRouter, Request

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_lectura
from abasto_api.compras import frescura, servicio
from abasto_api.controles import dependencias_de_empresa
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_CAMPO
from abasto_api.paginacion import MAX_VALORES_POR_FILTRO
from abasto_api.permisos import Accion

enrutador = APIRouter(tags=["ver"])

_VER = dependencias_de_empresa(Accion.PRODUCTOS_VER)


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def _ids(solicitud: Request, nombre: str) -> list[UUID] | None:
    """Los ids separados por coma del parámetro `nombre`, o `None` si no viene; 422 `VALIDACION` si alguno está mal."""
    texto = solicitud.query_params.get(nombre)
    if texto is None:
        return None
    valores = texto.split(",")
    codigo = CodigoCampo.FUERA_DE_RANGO
    if len(valores) <= MAX_VALORES_POR_FILTRO:
        try:
            return [UUID(v) for v in valores]
        except ValueError:
            codigo = CodigoCampo.FORMATO_INVALIDO
    raise ErrorAbasto(
        CodigoError.VALIDACION, campos=[CampoInvalido(campo=nombre, codigo=codigo, mensaje=MENSAJE_POR_CAMPO[codigo])]
    )


@enrutador.get("/datos/frescura", dependencies=_VER)
async def ver_frescura(solicitud: Request) -> frescura.Frescura:
    """De qué fecha son el stock y las ventas de cada sucursal visible, y cómo quedaron las sincronizaciones.
    `sucursal_id` admite una lista separada por comas."""
    sucursales = _ids(solicitud, "sucursal_id")
    async with abrir_lectura(solicitud, _identidad(solicitud)) as sesion:
        return await frescura.frescura(sesion, servicio.hoy(), sucursales)
