"""Las vistas de solo lectura de Stock, Ventas y Compras (especificación del 26-11-2026, sección 6).

Todas piden `productos.ver` y leen con `abrir_lectura`: cada respuesta sale de una sola foto de la base.
"""

from uuid import UUID

from fastapi import APIRouter, Request

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_lectura
from abasto_api.compras import frescura, servicio, ver, ver_compras, ver_ventas
from abasto_api.controles import dependencias_de_empresa
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.errores.catalogo import MENSAJE_POR_CAMPO
from abasto_api.paginacion import MAX_VALORES_POR_FILTRO, EspecificacionLista, ParametrosLista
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


@enrutador.get("/ventas", dependencies=_VER)
async def ver_ventas_por_producto(solicitud: Request) -> ver_ventas.VentasSalida:
    """Las unidades vendidas por producto y mes, con el resumen por mes, los totales de todo el filtro, los huecos y la
    frescura. Parámetros: `mes_desde` y `mes_hasta` (AAAA-MM; por defecto el mes en curso y los 2 anteriores; hasta 12 meses);
    `sucursal_id`, lista separada por comas; `q` (código o nombre); `orden` (`netas`, `codigo` o `descripcion`, con `-` para el
    inverso; por defecto `-netas`); `limite` y `cursor`."""
    parametros = ver_ventas.parametros_de_ventas(solicitud.query_params, servicio.hoy(), solicitud.app.state.claves)
    clave_hmac = solicitud.app.state.config.cursor_clave_hmac.get_secret_value().encode("utf-8")
    async with abrir_lectura(solicitud, _identidad(solicitud)) as sesion:
        return await ver_ventas.ventas(sesion, servicio.hoy(), parametros, clave_hmac)


@enrutador.get("/ventas/producto", dependencies=_VER)
async def ver_venta_de_producto(solicitud: Request) -> ver_ventas.VentaProductoSalida:
    """Lo vendido de un producto (`producto_id`) por día, o por mes si así se informó, y sucursal. Acepta `mes_desde`,
    `mes_hasta` y `sucursal_id` como `GET /ventas`."""
    parametros = ver_ventas.parametros_de_venta_producto(solicitud.query_params, servicio.hoy())
    async with abrir_lectura(solicitud, _identidad(solicitud)) as sesion:
        return await ver_ventas.venta_de_producto(sesion, servicio.hoy(), parametros)


def _parametros_de_compras(solicitud: Request, especificacion: EspecificacionLista) -> tuple[ParametrosLista, bytes]:
    """Los parámetros validados de una lista de Compras y la clave que firma su cursor."""
    parametros = ver_compras.parametros_de_compras(solicitud.query_params, especificacion, solicitud.app.state.claves)
    return parametros, solicitud.app.state.config.cursor_clave_hmac.get_secret_value().encode("utf-8")


@enrutador.get("/compras", dependencies=_VER)
async def ver_compras_por_orden(solicitud: Request) -> ver_compras.ComprasSalida:
    """Las órdenes enviadas desde Abasto, con su monto estimado y los totales de todo el filtro. Parámetros: `fecha_desde` y
    `fecha_hasta` (AAAA-MM-DD, la fecha de envío); `proveedor_id`, `sucursal_id` y `estado` (`enviada`, `recepcion_parcial`,
    `cerrada`, `cerrada_con_faltante`), listas separadas por comas; `q` (número de la orden o proveedor); `orden` (`fecha` o
    `numero`, con `-` para el inverso; por defecto `-fecha`); `limite` y `cursor`."""
    parametros, clave_hmac = _parametros_de_compras(solicitud, ver_compras.ESPECIFICACION_COMPRAS)
    async with abrir_lectura(solicitud, _identidad(solicitud)) as sesion:
        return await ver_compras.compras(sesion, parametros, clave_hmac)


@enrutador.get("/compras/lineas", dependencies=_VER)
async def ver_compras_por_linea(solicitud: Request) -> ver_compras.ComprasLineasSalida:
    """Los productos pedidos, una fila por línea de orden, con lo recibido, cancelado y pendiente y los totales por unidad.
    Parámetros como `GET /compras`, salvo `q` (código o nombre del producto) y `orden` (`fecha` o `codigo`)."""
    parametros, clave_hmac = _parametros_de_compras(solicitud, ver_compras.ESPECIFICACION_LINEAS)
    async with abrir_lectura(solicitud, _identidad(solicitud)) as sesion:
        return await ver_compras.lineas(sesion, parametros, clave_hmac)


@enrutador.get("/recepciones", dependencies=_VER)
async def ver_recepciones(solicitud: Request) -> ver_compras.RecepcionesSalida:
    """Las recepciones de las órdenes visibles. Parámetros: `fecha_desde` y `fecha_hasta` (la fecha de recepción);
    `proveedor_id` y `sucursal_id`, listas separadas por comas; `q` (código o nombre de un producto: trae las recepciones que
    lo incluyen, con lo recibido de él); `orden` (`fecha` o `-fecha`, por defecto `-fecha`); `limite` y `cursor`."""
    parametros, clave_hmac = _parametros_de_compras(solicitud, ver_compras.ESPECIFICACION_RECEPCIONES)
    async with abrir_lectura(solicitud, _identidad(solicitud)) as sesion:
        return await ver_compras.recepciones(sesion, parametros, clave_hmac)
