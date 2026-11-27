"""Las vistas de solo lectura de Stock, Ventas y Compras (especificación del 26-11-2026, sección 6).

Todas piden `productos.ver` y leen con `abrir_lectura`: cada respuesta sale de una sola foto de la base.
"""

from uuid import UUID

from fastapi import APIRouter, Request

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_lectura
from abasto_api.compras import frescura, servicio, ver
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


@enrutador.get("/stock", dependencies=_VER)
async def ver_stock(solicitud: Request) -> ver.StockSalida:
    """Lo último que informó el sistema de la empresa por producto y sucursal, con los totales de todo el filtro. Parámetros:
    `sucursal_id` y `situacion` (`cero`, `negativo`, `atrasado`, `sin_dato`), listas separadas por comas; `q` (código o
    nombre); `orden` (`codigo`, `descripcion` o `fecha_stock`, con `-` para el inverso); `limite` y `cursor`."""
    parametros = ver.parametros_de_stock(solicitud.query_params, solicitud.app.state.claves)
    clave_hmac = solicitud.app.state.config.cursor_clave_hmac.get_secret_value().encode("utf-8")
    async with abrir_lectura(solicitud, _identidad(solicitud)) as sesion:
        return await ver.stock(sesion, servicio.hoy(), parametros, clave_hmac)
