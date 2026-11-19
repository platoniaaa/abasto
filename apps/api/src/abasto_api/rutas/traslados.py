"""Rutas del documento de traslado (07 RF-API-013; 04 RF-TRA-002 a 007 y 009), solo con `red_multisucursal`.

Decisión del fundador del 18-11-2026: `traslados.editar` (Administrador y Comprador) arma los borradores desde lo sugerido y anula
un borrador; `traslados.aprobar` (solo el Administrador) aprueba; `traslados.despachar` (Administrador y Encargado) prepara y
despacha, y `traslados.recibir` (Administrador y Encargado) recibe. Que el Encargado sea del origen o del destino lo revisa
`traslados_ciclo` (403 `SUCURSAL_NO_PERMITIDA`). Leer pide `productos.ver`; la RLS le deja al Encargado solo los traslados que
tocan sus sucursales.

TODO(definitiva): con la función apagada, seguir permitiendo recibir y anular lo abierto (04 RF-TRA-008.CA2).
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa
from abasto_api.bd.adaptador import RolContexto
from abasto_api.compras import indicadores_traslados, traslados_ciclo
from abasto_api.compras.documentos import LineaTraslado, TrasladoDocumento, traslado_a_pdf
from abasto_api.compras.servicio import hoy
from abasto_api.controles import dependencias_de_empresa
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.planes import ClaveFuncion, exigir_funcion
from abasto_api.revision_fila import exigir_if_match

enrutador = APIRouter(tags=["traslados"])

_VER = dependencias_de_empresa(Accion.PRODUCTOS_VER)
_EDITAR = dependencias_de_empresa(Accion.TRASLADOS_EDITAR)
_APROBAR = dependencias_de_empresa(Accion.TRASLADOS_APROBAR)
_DESPACHAR = dependencias_de_empresa(Accion.TRASLADOS_DESPACHAR)
_RECIBIR = dependencias_de_empresa(Accion.TRASLADOS_RECIBIR)
_control = con_idempotencia(contexto_de_empresa)


class DesdeSugeridosEntrada(ModeloEntrada):
    resultado_traslado_ids: Annotated[list[UUID] | None, Field(max_length=2000)] = None


class Creados(BaseModel):
    traslados: list[UUID]


class LineaEntrada(ModeloEntrada):
    cantidad: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=4)]
    motivo: Annotated[str | None, Field(max_length=300)] = None


class CantidadLinea(ModeloEntrada):
    traslado_linea_id: UUID
    cantidad: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=4)]


class EnvioEntrada(ModeloEntrada):
    fecha_envio: date | None = None
    lineas: Annotated[list[CantidadLinea], Field(max_length=2000)] = []


class RecepcionEntrada(ModeloEntrada):
    fecha_recepcion: date | None = None
    lineas: Annotated[list[CantidadLinea], Field(max_length=2000)] = []
    terminar: bool = False


class MotivoEntrada(ModeloEntrada):
    motivo: Annotated[str, Field(min_length=3, max_length=300)]


class Estado(BaseModel):
    estado: str
    estado_texto: str


class TrasladoResumen(BaseModel):
    id: UUID
    revision: int
    numero: int
    estado: str
    estado_texto: str
    tipo: str
    origen: str
    destino: str
    fecha_envio: date | None
    fecha_recepcion: date | None
    tiene_diferencia: bool
    motivo_anulacion: str | None
    lineas: int
    valor_clp: float
    origen_mio: bool
    destino_mio: bool
    creado_por: str | None
    creado_en: datetime
    aprobado_por: str | None
    aprobado_en: datetime | None
    preparado_por: str | None
    preparado_en: datetime | None
    enviado_por: str | None
    enviado_en: datetime | None
    recibido_en: datetime | None


class TrasladoLineaSalida(BaseModel):
    id: UUID
    codigo: str
    descripcion: str | None
    unidad_base: str | None
    cantidad_sugerida: float | None
    cantidad_enviada: float
    cantidad_recibida: float
    costo_unitario_clp: float | None
    motivo_cambio: str | None


class RecepcionSalida(BaseModel):
    id: UUID
    fecha_recepcion: date
    codigo: str
    cantidad: float
    registrada_por: str | None


class TrasladoDetalle(BaseModel):
    traslado: TrasladoResumen
    lineas: list[TrasladoLineaSalida]
    recepciones: list[RecepcionSalida]


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def _resumen(fila: Any) -> TrasladoResumen:
    datos = dict(fila._mapping)
    datos.pop("sucursal_origen_id")
    datos.pop("sucursal_destino_id")
    datos.pop("creado_en_orden", None)
    return TrasladoResumen(
        **{**datos, "valor_clp": float(datos["valor_clp"]), "estado_texto": traslados_ciclo.TEXTO_ESTADO[datos["estado"]]}
    )


def _f(valor: Any) -> float | None:
    return None if valor is None else float(valor)


@enrutador.get("/traslados", dependencies=_VER)
async def listar(solicitud: Request) -> dict[str, list[TrasladoResumen]]:
    """Los traslados de la empresa (el Encargado, los que tocan sus sucursales)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        filas = await traslados_ciclo.listar(sesion)
    return {"datos": [_resumen(f) for f in filas]}


@enrutador.get("/traslados/indicadores", dependencies=_VER)
async def indicadores(solicitud: Request) -> dict[str, Any]:
    """Venta perdida estimada y plata liberada de la bodega, o `faltan_datos` con el motivo (04 RF-TRA-009)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        return {"datos": await indicadores_traslados.calcular(sesion)}


@enrutador.post("/traslados/desde_sugeridos", status_code=201, response_model=Creados, dependencies=_EDITAR)
async def desde_sugeridos(
    solicitud: Request,
    _clave: Annotated[ClaveRegistrada, Depends(_control)],
    cuerpo: DesdeSugeridosEntrada | None = None,
) -> Creados:
    """Un borrador por origen × destino con lo sugerido (04 RF-TRA-002.CA1). Las cantidades salen del motor."""
    seleccion = None if cuerpo is None else cuerpo.resultado_traslado_ids
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        creados = await traslados_ciclo.crear_desde_sugeridos(sesion, seleccion)
    return Creados(traslados=creados)


@enrutador.get("/traslados/{traslado_id}", response_model=TrasladoDetalle, dependencies=_VER)
async def detalle(solicitud: Request, traslado_id: UUID) -> TrasladoDetalle:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        traslado, lineas, recepciones = await traslados_ciclo.detalle(sesion, traslado_id)
    return TrasladoDetalle(
        traslado=_resumen(traslado),
        lineas=[
            TrasladoLineaSalida(
                id=x.id,
                codigo=x.codigo,
                descripcion=x.descripcion,
                unidad_base=x.unidad_base,
                cantidad_sugerida=_f(x.cantidad_sugerida),
                cantidad_enviada=float(x.cantidad_enviada),
                cantidad_recibida=float(x.cantidad_recibida),
                costo_unitario_clp=_f(x.costo_unitario_clp),
                motivo_cambio=x.motivo_cambio,
            )
            for x in lineas
        ],
        recepciones=[
            RecepcionSalida(
                id=r.id,
                fecha_recepcion=r.fecha_recepcion,
                codigo=r.codigo,
                cantidad=float(r.cantidad),
                registrada_por=r.registrada_por,
            )
            for r in recepciones
        ],
    )


@enrutador.get("/traslados/{traslado_id}/pdf", dependencies=_VER)
async def documento(solicitud: Request, traslado_id: UUID) -> Response:
    """El documento de traslado para preparar el despacho y firmar la entrega (04 RF-TRA-007.CA3)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        traslado, lineas, _ = await traslados_ciclo.detalle(sesion, traslado_id)
        empresa = await traslados_ciclo.empresa(sesion)
    pdf = traslado_a_pdf(
        TrasladoDocumento(
            empresa=empresa,
            numero=traslado.numero,
            origen=traslado.origen,
            destino=traslado.destino,
            estado=traslado.estado,
            fecha_envio=traslado.fecha_envio,
            lineas=tuple(
                LineaTraslado(x.codigo, x.descripcion or "", x.unidad_base or "unidad", x.cantidad_enviada) for x in lineas
            ),
        )
    )
    nombre = f"traslado_{traslado.numero}.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


@enrutador.patch("/traslados/{traslado_id}/lineas/{linea_id}", status_code=204, dependencies=_EDITAR)
async def cambiar_linea(
    solicitud: Request,
    traslado_id: UUID,
    linea_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    cuerpo: LineaEntrada,
) -> None:
    """Cambia la cantidad de una línea del borrador (04 RF-TRA-002.CA4)."""
    motivo = cuerpo.motivo.strip() if cuerpo.motivo else None
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        await traslados_ciclo.cambiar_linea(sesion, traslado_id, linea_id, revision, cuerpo.cantidad, motivo or None)


@enrutador.post("/traslados/{traslado_id}/aprobar", status_code=204, dependencies=_APROBAR)
async def aprobar(solicitud: Request, traslado_id: UUID, revision: Annotated[int, Depends(exigir_if_match)]) -> None:
    """`borrador` → `aprobado`, solo el Administrador."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        await traslados_ciclo.aprobar(sesion, traslado_id, revision, identidad.usuario_id)


@enrutador.post("/traslados/{traslado_id}/preparar", status_code=204, dependencies=_DESPACHAR)
async def preparar(solicitud: Request, traslado_id: UUID, revision: Annotated[int, Depends(exigir_if_match)]) -> None:
    """`aprobado` → `en_preparacion`, por el origen."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        await traslados_ciclo.preparar(sesion, traslado_id, revision, identidad.usuario_id)


@enrutador.post("/traslados/{traslado_id}/enviar", status_code=200, response_model=Estado, dependencies=_DESPACHAR)
async def enviar(
    solicitud: Request,
    traslado_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_control)],
    cuerpo: EnvioEntrada | None = None,
) -> Estado:
    """`aprobado` o `en_preparacion` → `enviado` con lo que salió (04 RF-TRA-003)."""
    identidad = _identidad(solicitud)
    datos = cuerpo or EnvioEntrada()
    cantidades = [traslados_ciclo.Cantidad(x.traslado_linea_id, x.cantidad) for x in datos.lineas]
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        await traslados_ciclo.enviar(sesion, traslado_id, revision, datos.fecha_envio or hoy(), cantidades, identidad.usuario_id)
    return Estado(estado="enviado", estado_texto=traslados_ciclo.TEXTO_ESTADO["enviado"])


@enrutador.post("/traslados/{traslado_id}/recibir", status_code=200, response_model=Estado, dependencies=_RECIBIR)
async def recibir(
    solicitud: Request,
    traslado_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_control)],
    cuerpo: RecepcionEntrada | None = None,
) -> Estado:
    """Recepción total o parcial (04 RF-TRA-004); con `terminar`, deja de esperar lo que falta."""
    identidad = _identidad(solicitud)
    datos = cuerpo or RecepcionEntrada()
    cantidades = [traslados_ciclo.Cantidad(x.traslado_linea_id, x.cantidad) for x in datos.lineas]
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        estado = await traslados_ciclo.recibir(
            sesion, traslado_id, revision, datos.fecha_recepcion or hoy(), cantidades, datos.terminar, identidad.usuario_id
        )
    return Estado(estado=estado, estado_texto=traslados_ciclo.TEXTO_ESTADO[estado])


@enrutador.post("/traslados/{traslado_id}/anular", status_code=204, dependencies=_EDITAR)
async def anular(
    solicitud: Request,
    traslado_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_control)],
    cuerpo: MotivoEntrada,
) -> None:
    """Anula un traslado que no ha salido; uno aprobado, solo el Administrador (04 RF-TRA-005)."""
    identidad = _identidad(solicitud)
    es_admin = identidad.contexto.rol is RolContexto.ADMINISTRADOR
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.RED_MULTISUCURSAL)
        await traslados_ciclo.anular(sesion, traslado_id, revision, cuerpo.motivo.strip(), es_admin)
