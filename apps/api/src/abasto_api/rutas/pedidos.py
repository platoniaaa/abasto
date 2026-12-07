"""Flexibilidad de compras (bloque 4): «No reponer», compras calzadas y pedidos de sucursal.

Leer pide `productos.ver` (el Encargado ve los pedidos de sus sucursales por la RLS). Marcar «No reponer» pide
`no_reponer.editar`; las calzadas, `compras_calzadas.editar`; pedir para la sucursal, `solicitudes_sucursal.crear` (también el
Encargado), y aceptar o rechazar, `solicitudes_sucursal.resolver`. Ninguna ruta mira el plan: funciona en «Gratis para siempre»,
«Premium» y «Corporativo». Crear lleva `Idempotency-Key`; cambiar, `If-Match` con la revisión de la fila.
"""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import Field

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa
from abasto_api.compras import calzadas, no_reponer, solicitudes
from abasto_api.controles import dependencias_de_empresa
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.revision_fila import exigir_if_match

enrutador = APIRouter(tags=["pedidos"])

_VER = dependencias_de_empresa(Accion.PRODUCTOS_VER)
_NO_REPONER = dependencias_de_empresa(Accion.NO_REPONER_EDITAR)
_CALZADAS = dependencias_de_empresa(Accion.COMPRAS_CALZADAS_EDITAR)
_PEDIR = dependencias_de_empresa(Accion.SOLICITUDES_SUCURSAL_CREAR)
_RESOLVER = dependencias_de_empresa(Accion.SOLICITUDES_SUCURSAL_RESOLVER)
_control_crear = con_idempotencia(contexto_de_empresa)

Cantidad = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=4)]


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


# ------------------------------------------------------------------------------------------------------------ No reponer


class NoReponerEntrada(ModeloEntrada):
    sucursal_id: UUID | None = None
    """Sin sucursal: toda la empresa."""
    motivo_codigo: Literal["descontinuado_proveedor", "sale_de_linea", "otro"]
    motivo_texto: Annotated[str | None, Field(max_length=300)] = None
    """Obligatorio con `otro`."""
    vigente_desde: date | None = None
    """Desde cuándo deja de sugerirlo; por omisión, hoy."""


@enrutador.get("/productos/{producto_id}/no-reponer", response_model=list[no_reponer.NoReponerMarca], dependencies=_VER)
async def ver_no_reponer(solicitud: Request, producto_id: UUID) -> list[no_reponer.NoReponerMarca]:
    """Las marcas «No reponer» vigentes del producto: la de toda la empresa y las de cada sucursal."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await no_reponer.marcas(sesion, producto_id)


@enrutador.post(
    "/productos/{producto_id}/no-reponer",
    status_code=201,
    response_model=no_reponer.NoReponerMarca,
    dependencies=_NO_REPONER,
)
async def marcar_no_reponer(solicitud: Request, producto_id: UUID, cuerpo: NoReponerEntrada) -> no_reponer.NoReponerMarca:
    """Marca el producto como «No reponer»: el motor sugiere 0 desde esa fecha y la explicación dice por qué."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await no_reponer.marcar(
            sesion, producto_id, cuerpo.sucursal_id, cuerpo.motivo_codigo, cuerpo.motivo_texto, cuerpo.vigente_desde
        )


@enrutador.post("/no-reponer/{politica_id}/deshacer", status_code=204, dependencies=_NO_REPONER)
async def deshacer_no_reponer(solicitud: Request, politica_id: UUID) -> None:
    """«Volver a reponer»: el próximo cálculo vuelve a considerar el producto."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await no_reponer.deshacer(sesion, politica_id)


# -------------------------------------------------------------------------------------------------------- Compras calzadas


class CalzadaEntrada(ModeloEntrada):
    producto_id: UUID
    sucursal_id: UUID
    cantidad: Cantidad
    referencia_cliente: Annotated[str, Field(min_length=1, max_length=120)]
    """Un número de cotización o de nota de venta; sin datos personales del cliente."""
    necesita_para: date
    nota: Annotated[str | None, Field(max_length=300)] = None


class EntregaEntrada(ModeloEntrada):
    fecha_entrega: date | None = None


EstadoCalzada = Literal["pendiente", "en_orden", "entregada", "anulada"]


@enrutador.get("/compras-calzadas", response_model=list[calzadas.CompraCalzadaSalida], dependencies=_VER)
async def listar_calzadas(
    solicitud: Request, estado: Annotated[EstadoCalzada | None, Query()] = None
) -> list[calzadas.CompraCalzadaSalida]:
    """Las compras calzadas: primero las que faltan por agregar, luego por fecha en que el cliente las necesita."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await calzadas.listar(sesion, estado)


@enrutador.post("/compras-calzadas", status_code=201, response_model=calzadas.CompraCalzadaSalida, dependencies=_CALZADAS)
async def crear_calzada(
    solicitud: Request, cuerpo: CalzadaEntrada, _clave: Annotated[ClaveRegistrada, Depends(_control_crear)]
) -> calzadas.CompraCalzadaSalida:
    """«Guardar y agregar a la orden». Sin proveedor principal queda «Por agregar» y la respuesta trae `aviso`."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await calzadas.crear(
            sesion,
            cuerpo.producto_id,
            cuerpo.sucursal_id,
            cuerpo.cantidad,
            cuerpo.referencia_cliente,
            cuerpo.necesita_para,
            cuerpo.nota,
        )


@enrutador.post(
    "/compras-calzadas/{calzada_id}/agregar-a-orden", response_model=calzadas.CompraCalzadaSalida, dependencies=_CALZADAS
)
async def agregar_calzada(
    solicitud: Request, calzada_id: UUID, revision: Annotated[int, Depends(exigir_if_match)]
) -> calzadas.CompraCalzadaSalida:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await calzadas.agregar_a_orden(sesion, calzada_id, revision)


@enrutador.post("/compras-calzadas/{calzada_id}/entregada", response_model=calzadas.CompraCalzadaSalida, dependencies=_CALZADAS)
async def entregar_calzada(
    solicitud: Request,
    calzada_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    cuerpo: EntregaEntrada | None = None,
) -> calzadas.CompraCalzadaSalida:
    """«Marcar entregada»: deja de estar comprometida y la venta de ese día no cuenta como demanda normal."""
    fecha = None if cuerpo is None else cuerpo.fecha_entrega
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await calzadas.marcar_entregada(sesion, calzada_id, revision, fecha)


@enrutador.post("/compras-calzadas/{calzada_id}/anular", response_model=calzadas.CompraCalzadaSalida, dependencies=_CALZADAS)
async def anular_calzada(
    solicitud: Request, calzada_id: UUID, revision: Annotated[int, Depends(exigir_if_match)]
) -> calzadas.CompraCalzadaSalida:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await calzadas.anular(sesion, calzada_id, revision)


# ------------------------------------------------------------------------------------------------------- Pedidos de sucursal


class SolicitudEntrada(ModeloEntrada):
    sucursal_id: UUID
    producto_id: UUID | None = None
    texto_producto: Annotated[str | None, Field(max_length=200)] = None
    """Si no está en el catálogo: el producto descrito con sus palabras."""
    cantidad: Cantidad
    motivo: Annotated[str, Field(min_length=1, max_length=300)]
    """«¿Para qué lo necesitas?»"""


class ResolucionEntrada(ModeloEntrada):
    decision: Literal["aceptar", "rechazar"]
    cantidad: Cantidad | None = None
    """Al aceptar, otra cantidad si hace falta."""
    respuesta: Annotated[str | None, Field(max_length=300)] = None
    """Obligatoria al rechazar: se la contamos a la sucursal."""


EstadoSolicitud = Literal["pendiente", "aceptada", "rechazada"]


@enrutador.get("/solicitudes-sucursal", response_model=list[solicitudes.SolicitudSucursalSalida], dependencies=_VER)
async def listar_solicitudes(
    solicitud: Request, estado: Annotated[EstadoSolicitud | None, Query()] = None
) -> list[solicitudes.SolicitudSucursalSalida]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await solicitudes.listar(sesion, estado)


@enrutador.post("/solicitudes-sucursal", status_code=201, response_model=solicitudes.SolicitudSucursalSalida, dependencies=_PEDIR)
async def crear_solicitud(
    solicitud: Request, cuerpo: SolicitudEntrada, _clave: Annotated[ClaveRegistrada, Depends(_control_crear)]
) -> solicitudes.SolicitudSucursalSalida:
    """«Pedir un producto»: avisa al Comprador; si ya hay borrador del proveedor principal para la sucursal, entra ahí."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        return await solicitudes.crear(
            sesion,
            cuerpo.sucursal_id,
            identidad.contexto.sucursal_ids,
            cuerpo.producto_id,
            cuerpo.texto_producto,
            cuerpo.cantidad,
            cuerpo.motivo,
        )


@enrutador.post(
    "/solicitudes-sucursal/{pedido_id}/resolver", response_model=solicitudes.SolicitudSucursalSalida, dependencies=_RESOLVER
)
async def resolver_solicitud(
    solicitud: Request, pedido_id: UUID, cuerpo: ResolucionEntrada, revision: Annotated[int, Depends(exigir_if_match)]
) -> solicitudes.SolicitudSucursalSalida:
    """Aceptar o rechazar un pedido de sucursal; la sucursal recibe el aviso con la decisión."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        return await solicitudes.resolver(
            sesion, pedido_id, revision, cuerpo.decision, identidad.usuario_id, cuerpo.cantidad, cuerpo.respuesta
        )
