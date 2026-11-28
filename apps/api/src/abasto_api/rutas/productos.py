"""Los productos desde la app (especificación del 27-11-2026; 07 RF-API-009): listar, ver, crear y cambiar, con los mismos
campos y reglas que la planilla, incluida la marca de temporada (la bandera `ESTACIONAL_CANDIDATO` del motor pide
confirmarla). Ver pide `productos.ver`; crear y cambiar, `productos.editar`. Crear lleva `Idempotency-Key`; cambiar,
`If-Match` con la revisión de la fila (07 RF-API-005 y RF-API-006)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_lectura, abrir_transaccion, contexto_de_empresa
from abasto_api.compras import productos as servicio
from abasto_api.controles import dependencias_de_empresa
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.paginacion import RespuestaLista, leer_parametros
from abasto_api.permisos import Accion
from abasto_api.respuestas import respuesta_creada
from abasto_api.revision_fila import RespuestaEditable, etag_de, exigir_if_match

enrutador = APIRouter(prefix="/productos", tags=["productos"])


async def producto_existente(producto_id: UUID, solicitud: Request) -> None:
    """404 `NO_ENCONTRADO` si el producto no existe en la empresa (lo ajeno se ve igual que lo inexistente)."""
    async with abrir_transaccion(solicitud, solicitud.state.contexto_solicitud) as sesion:
        await servicio.producto(sesion, producto_id)


_LISTAR = dependencias_de_empresa(Accion.PRODUCTOS_VER)
_CREAR = dependencias_de_empresa(Accion.PRODUCTOS_EDITAR)
_VER = dependencias_de_empresa(Accion.PRODUCTOS_VER, existencia=producto_existente)
_EDITAR = dependencias_de_empresa(Accion.PRODUCTOS_EDITAR, existencia=producto_existente)
_control_crear = con_idempotencia(contexto_de_empresa)


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


@enrutador.get("", response_model=RespuestaLista[servicio.ProductoFila], status_code=200, dependencies=_LISTAR)
async def listar(solicitud: Request) -> RespuestaLista[servicio.ProductoFila]:
    """Los productos de la empresa por código, con su proveedor principal. Parámetros: `q` (código o descripción),
    `estado_ciclo_vida`, `es_critico` (`true` o `false`), `proveedor_id` (el principal), `limite` y `cursor`."""
    parametros = leer_parametros(dict(solicitud.query_params), servicio.ESPECIFICACION_PRODUCTOS, solicitud.app.state.claves)
    clave_hmac = solicitud.app.state.config.cursor_clave_hmac.get_secret_value().encode("utf-8")
    async with abrir_lectura(solicitud, _identidad(solicitud)) as sesion:
        return await servicio.listar(sesion, parametros, clave_hmac)


@enrutador.post(
    "", response_model=servicio.ProductoSalida, status_code=201, response_class=RespuestaEditable, dependencies=_CREAR
)
async def crear(
    solicitud: Request, _clave: Annotated[ClaveRegistrada, Depends(_control_crear)], cuerpo: servicio.NuevoProducto
) -> JSONResponse:
    """Crea un producto como una fila de la planilla de productos; el próximo cálculo lo usa. Pasar el límite del plan no
    lo detiene: la respuesta trae `aviso_plan`."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        nuevo = await servicio.crear(sesion, cuerpo)
    respuesta = respuesta_creada(nuevo, f"/api/v1/productos/{nuevo.id}")
    respuesta.headers["ETag"] = etag_de(nuevo.revision)
    return respuesta


@enrutador.get(
    "/{producto_id}", response_model=servicio.ProductoSalida, status_code=200, response_class=RespuestaEditable, dependencies=_VER
)
async def ver(solicitud: Request, producto_id: UUID) -> servicio.ProductoSalida:
    """Los datos del producto, su proveedor principal con el mínimo, el múltiplo y la unidad de compra, y la revisión."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return servicio.salida(await servicio.producto(sesion, producto_id))


@enrutador.patch(
    "/{producto_id}",
    response_model=servicio.ProductoSalida,
    status_code=200,
    response_class=RespuestaEditable,
    dependencies=_EDITAR,
)
async def cambiar(
    solicitud: Request,
    producto_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    cuerpo: servicio.CambioProducto,
) -> servicio.ProductoSalida:
    """Cambia lo que viene en el cuerpo (también «Sí, es de temporada»); el código no se cambia. Se nota en el próximo
    cálculo."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await servicio.cambiar(sesion, producto_id, revision, cuerpo)
