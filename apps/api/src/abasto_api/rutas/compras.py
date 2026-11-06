"""Rutas del prototipo del flujo de compra: cargas, cálculo, sugerencias y órdenes.

Reusan las acciones de la matriz que ya existen: `productos.ver` para leer, `productos.editar` para operar y `proveedores.editar`
para subir proveedores. La empresa sale siempre de la sesión.
"""

from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.compras import indicadores, servicio
from abasto_api.compras.documentos import orden_a_excel, orden_a_pdf
from abasto_api.compras.planillas import TipoPlanilla, leer_planilla, plantilla
from abasto_api.controles import dependencias_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.permisos import Accion
from abasto_motor.reposicion import TEXTO_MOTIVO, Parametros

enrutador = APIRouter(tags=["compras"])

_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ErrorFilaSalida(BaseModel):
    fila: int
    columna: str
    mensaje: str


class CargaSalida(BaseModel):
    aceptada: bool
    filas_leidas: int
    filas_guardadas: int
    total_errores: int
    errores: list[ErrorFilaSalida]
    columnas_ignoradas: list[str]


class ResumenDatos(BaseModel):
    empresa: str
    proveedores: int
    productos: int
    ventas: int
    ventas_desde: date | None
    ventas_hasta: date | None
    stock: int
    stock_fecha: date | None


class CalculoEntrada(ModeloEntrada):
    nivel_servicio: Annotated[float, Field(ge=0.5, le=0.999)] = 0.95
    dias_recientes: Annotated[int, Field(ge=7, le=365)] = 90
    dias_cobertura: Annotated[int, Field(ge=0, le=120)] = 14


class CalculoSalida(BaseModel):
    corrida_id: UUID


class Sugerencia(BaseModel):
    id: UUID
    codigo: str
    descripcion: str | None
    sucursal: str
    proveedor: str | None
    dd: float
    plazo_dias: int | None
    stock_fisico: float | None
    transito: float
    stock_seguridad: float
    punto_pedido: float
    nivel_objetivo: float
    sugerido: float
    moq: float
    multiplo: float
    costo_unitario_clp: float | None
    es_riesgo_quiebre: bool
    dias_para_agotar: float | None
    exceso: float
    motivo: str
    motivo_texto: str
    explicacion: list[str]
    cantidad_ajustada: float | None
    motivo_ajuste: str | None
    cantidad_final: float


class VentaMes(BaseModel):
    mes: str
    unidades: float


class SugerenciaDetalle(BaseModel):
    sugerencia: Sugerencia
    ventas: list[VentaMes]


class Corrida(BaseModel):
    id: UUID
    fecha_corte: date
    dias_ventana: int
    nivel_servicio: float
    dias_cobertura: int
    creado_en: datetime


class SugerenciasSalida(BaseModel):
    corrida: Corrida | None
    sugerencias: list[Sugerencia]


class AjusteEntrada(ModeloEntrada):
    cantidad: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=4)]
    motivo: Annotated[str, Field(min_length=3, max_length=300)]


class OrdenResumen(BaseModel):
    id: UUID
    numero: int
    estado: str
    proveedor: str
    sucursal: str
    monto_total_clp: float
    lineas: int
    creado_en: datetime
    fecha_envio: date | None


class OrdenLinea(BaseModel):
    codigo: str
    descripcion: str
    cantidad: float
    costo_unitario_clp: float
    monto_linea_clp: float
    cantidad_sugerida: float | None
    motivo_cambio: str | None


class OrdenDetalle(BaseModel):
    orden: OrdenResumen
    detalle: list[OrdenLinea]


class OrdenesArmadas(BaseModel):
    ordenes: list[UUID]


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def _adjunto(contenido: bytes, tipo: str, nombre: str) -> Response:
    return Response(contenido, media_type=tipo, headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


async def _cargar(solicitud: Request, tipo: TipoPlanilla) -> CargaSalida:
    identidad = _identidad(solicitud)
    lectura = leer_planilla(tipo, await solicitud.body())
    async with abrir_transaccion(solicitud, identidad) as sesion:
        resultado = await servicio.cargar(sesion, tipo, lectura)
    errores = resultado.errores
    return CargaSalida(
        aceptada=not errores,
        filas_leidas=resultado.filas_leidas,
        filas_guardadas=resultado.filas_guardadas,
        total_errores=len(errores),
        errores=[ErrorFilaSalida(**asdict(e)) for e in errores[: servicio.MAX_ERRORES]],
        columnas_ignoradas=resultado.columnas_ignoradas,
    )


@enrutador.get("/cargas/plantillas/{tipo}", dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def descargar_plantilla(tipo: Literal["productos", "proveedores", "ventas", "stock"]) -> Response:
    """La plantilla .xlsx vacía de un tipo."""
    return _adjunto(plantilla(tipo), _XLSX, f"plantilla_{tipo}.xlsx")


@enrutador.post(
    "/cargas/proveedores", response_model=CargaSalida, dependencies=dependencias_de_empresa(Accion.PROVEEDORES_EDITAR)
)
async def cargar_proveedores(solicitud: Request) -> CargaSalida:
    """Sube la planilla de proveedores; el cuerpo es el .xlsx."""
    return await _cargar(solicitud, "proveedores")


@enrutador.post("/cargas/productos", response_model=CargaSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_EDITAR))
async def cargar_productos(solicitud: Request) -> CargaSalida:
    """Sube la planilla de productos; el cuerpo es el .xlsx."""
    return await _cargar(solicitud, "productos")


@enrutador.post("/cargas/ventas", response_model=CargaSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_EDITAR))
async def cargar_ventas(solicitud: Request) -> CargaSalida:
    """Sube la planilla de ventas; reemplaza el período que trae."""
    return await _cargar(solicitud, "ventas")


@enrutador.post("/cargas/stock", response_model=CargaSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_EDITAR))
async def cargar_stock(solicitud: Request) -> CargaSalida:
    """Sube la planilla de stock."""
    return await _cargar(solicitud, "stock")


@enrutador.get("/cargas/resumen", response_model=ResumenDatos, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def resumen(solicitud: Request) -> ResumenDatos:
    """Cuánto hay cargado."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return ResumenDatos(**await servicio.resumen_de_datos(sesion))


@enrutador.post("/calculos", response_model=CalculoSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_EDITAR))
async def calcular(solicitud: Request, cuerpo: CalculoEntrada) -> CalculoSalida:
    """Calcula con lo cargado; la corrida nueva pasa a ser la vigente."""
    parametros = Parametros(cuerpo.nivel_servicio, cuerpo.dias_recientes, cuerpo.dias_cobertura)
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return CalculoSalida(corrida_id=await servicio.correr_calculo(sesion, parametros))


@enrutador.get("/sugerencias", response_model=SugerenciasSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def ver_sugerencias(solicitud: Request) -> SugerenciasSalida:
    """Las sugerencias de la corrida vigente."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        corrida = await servicio.corrida_vigente(sesion)
        if corrida is None:
            return SugerenciasSalida(corrida=None, sugerencias=[])
        filas = await servicio.sugerencias(sesion, corrida.id)
    return SugerenciasSalida(
        corrida=Corrida(**corrida._mapping),
        sugerencias=[Sugerencia(**f._mapping, motivo_texto=TEXTO_MOTIVO[f.motivo]) for f in filas],
    )


@enrutador.get(
    "/sugerencias/{sugerencia_id}", response_model=SugerenciaDetalle, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER)
)
async def ver_sugerencia(solicitud: Request, sugerencia_id: UUID) -> SugerenciaDetalle:
    """Una sugerencia de la corrida vigente y la venta de sus últimos meses."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        corrida = await servicio.corrida_vigente(sesion)
        filas = [] if corrida is None else await servicio.sugerencias(sesion, corrida.id)
        fila = next((f for f in filas if f.id == sugerencia_id), None)
        if fila is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        ventas = await indicadores.venta_mensual(sesion, sugerencia_id)
    return SugerenciaDetalle(
        sugerencia=Sugerencia(**fila._mapping, motivo_texto=TEXTO_MOTIVO[fila.motivo]), ventas=[VentaMes(**v) for v in ventas]
    )


@enrutador.get("/indicadores/tablero", dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def ver_tablero(solicitud: Request) -> dict[str, Any]:
    """Inicio e Indicadores: semáforo, cuánto comprar, borradores y salud de los datos."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await indicadores.tablero(sesion)


@enrutador.post(
    "/sugerencias/{sugerencia_id}/ajuste", status_code=204, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_EDITAR)
)
async def ajustar(solicitud: Request, sugerencia_id: UUID, cuerpo: AjusteEntrada) -> None:
    """Cambia la cantidad de una sugerencia, con su motivo."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await servicio.ajustar(sesion, sugerencia_id, cuerpo.cantidad, cuerpo.motivo.strip())


@enrutador.post("/ordenes", response_model=OrdenesArmadas, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_EDITAR))
async def armar(solicitud: Request) -> OrdenesArmadas:
    """Arma los borradores por proveedor y sucursal desde la corrida vigente."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return OrdenesArmadas(ordenes=await servicio.armar_ordenes(sesion))


@enrutador.get("/ordenes", response_model=list[OrdenResumen], dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def listar(solicitud: Request) -> list[OrdenResumen]:
    """Las órdenes de la empresa."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return [OrdenResumen(**f._mapping) for f in await servicio.listar_ordenes(sesion)]


@enrutador.get("/ordenes/{orden_id}", response_model=OrdenDetalle, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def ver(solicitud: Request, orden_id: UUID) -> OrdenDetalle:
    """Una orden con sus líneas."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        orden, lineas = await servicio.ver_orden(sesion, orden_id)
    return OrdenDetalle(orden=OrdenResumen(**orden._mapping), detalle=[OrdenLinea(**x._mapping) for x in lineas])


@enrutador.post("/ordenes/{orden_id}/enviar", status_code=204, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_EDITAR))
async def enviar(solicitud: Request, orden_id: UUID) -> None:
    """Marca la orden como enviada (no manda ningún correo)."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await servicio.enviar_orden(sesion, orden_id, identidad.usuario_id)


@enrutador.get("/ordenes/{orden_id}/excel", dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def descargar_excel(solicitud: Request, orden_id: UUID) -> Response:
    """La orden en Excel."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        orden = await servicio.orden_para_documento(sesion, orden_id)
    return _adjunto(orden_a_excel(orden), _XLSX, f"orden_compra_{orden.numero}.xlsx")


@enrutador.get("/ordenes/{orden_id}/pdf", dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def descargar_pdf(solicitud: Request, orden_id: UUID) -> Response:
    """La orden en PDF."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        orden = await servicio.orden_para_documento(sesion, orden_id)
    return _adjunto(orden_a_pdf(orden), "application/pdf", f"orden_compra_{orden.numero}.pdf")
