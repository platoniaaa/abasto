"""Rutas del prototipo del flujo de compra: cargas, cálculo, sugerencias y órdenes.

Leer pide `productos.ver`; cargar y calcular, `productos.editar` (y `proveedores.editar` la planilla de proveedores). Las órdenes
siguen 00 §9: `ordenes_compra.editar` arma y cambia borradores y pide aprobación, `ordenes_compra.aprobar` (solo el
Administrador) aprueba o rechaza, `ordenes_compra.enviar` marca la enviada y `recepciones.registrar` anota lo que llegó. La
empresa sale siempre de la sesión. TODO(definitiva): las rutas de 07 son `/ordenes_compra/...` y `/recepciones`.
"""

from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, Self, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field, model_validator

from abasto_api import planes
from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa
from abasto_api.autenticacion.tasa import exigir_tasa
from abasto_api.bd.adaptador import RolContexto
from abasto_api.compras import (
    ahorro,
    ahorro_medido,
    aislado,
    formato_sistema,
    indicadores,
    lector,
    ordenes,
    recepcion_insistente,
    servicio,
    simulacion,
)
from abasto_api.compras.documentos import orden_a_excel, orden_a_pdf
from abasto_api.compras.no_reponer import NoReponerMarca, marca_de
from abasto_api.compras.planillas import ErrorFila, Lectura, TipoPlanilla, plantilla
from abasto_api.controles import dependencias_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.ip_cliente import ip_del_cliente
from abasto_api.permisos import Accion, actor_de, permitido
from abasto_api.revision_fila import exigir_if_match, if_match_opcional
from abasto_api.rutas.comprador import encolar_correo_oc
from abasto_motor.reposicion import TEXTO_MOTIVO, Parametros

enrutador = APIRouter(tags=["compras"])

TEXTO_RECALCULA = "Recalcula para ver el detalle completo."
_CARGAR = [*dependencias_de_empresa(Accion.PRODUCTOS_EDITAR), Depends(exigir_tasa("tasa_cargas_por_hora"))]
_RECALCULAR = [*dependencias_de_empresa(Accion.PRODUCTOS_EDITAR), Depends(exigir_tasa("tasa_recalculo_por_hora"))]
"""Las cargas en un paso y el cálculo a pedido cuentan en su límite de 06 RF-SEG-017 (revisión 12-12-2026 #1 y #16): diez
`POST /calculos` seguidos tomaban las 10 conexiones del pool de toda la API."""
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
    punto_pedido: float | None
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
    plazo_dias_habiles: float | None = None
    modo: str | None = None
    """Política efectiva de 03 §3.8: `periodico`, `minimo_maximo`, `contra_pedido`, `minimo_fijo` o `no_comprar`."""
    origen_politica: str | None = None
    """De dónde sale el modo (03 RF-MOT-075.CA1): un alcance de `politica_asignada` o `arbol`."""
    clase_frecuencia: str | None = None
    clase_valor: str | None = None
    csl_objetivo: float | None = None
    semaforo: str | None = None
    es_referencial: bool = False
    sugerido_unidades_compra: float | None = None
    unidad_compra: str | None = None
    banderas: list[str] = []
    quiebres_esperados_anio: float | None = None
    banda_historia: str | None = None
    """Historia mínima (confianza T1): `sin_datos`, `rojo`, `amarillo` o `verde`; nula en corridas anteriores."""
    historia_meses: int | None = None
    tope_aplicado: str | None = None
    """El tope de seguridad que recortó la cantidad: `mes_mayor` o `cobertura`."""
    tope_unidades: float | None = None
    cantidad_minima_posible: float | None = None
    """Cuando un tope dejó la sugerencia en 0 por el mínimo del proveedor: ese mínimo, para que la persona decida."""
    producto_id: UUID | None = None
    modelo_elegido_por_ti: bool = False
    """El modo viene de una regla que guardó la persona (`politica_asignada.origen = 'usuario'`, confianza T4)."""
    no_reponer: NoReponerMarca | None = None
    """La marca «No reponer» que rige para el producto en esa sucursal (la de la sucursal o la de toda la empresa)."""


class Formula(BaseModel):
    simbolica: str
    con_numeros: str


class DatosUsados(BaseModel):
    meses_ventas: int
    dias_ventas: int
    banda_historia: str
    plazo_dias_habiles: float
    fuente_plazo: str
    fuente_plazo_texto: str
    n_recepciones_plazo: int
    stock: float | None
    transito: float
    comprometido: float
    semaforo: str
    semaforo_motivos: list[str]


class PasoExplicacion(BaseModel):
    codigo_paso: str
    titulo: str
    texto: str


class PoliticaElegida(BaseModel):
    motivo: str
    fecha: date


class VentaMes(BaseModel):
    mes: str
    unidades: float


class SugerenciaDetalle(BaseModel):
    sugerencia: Sugerencia
    ventas: list[VentaMes]
    explicacion_pasos: list[PasoExplicacion] = []
    formula: Formula | None = None
    """«¿Por qué esta cantidad?» (confianza T4): la fórmula del modelo en símbolos y con los números del producto."""
    datos_usados: DatosUsados | None = None
    origen_politica: str | None = None
    modelo_elegido_por_ti: bool = False
    politica_elegida: PoliticaElegida | None = None
    """Cuándo y por qué la persona eligió este modelo, si fue su decisión."""
    detalle_incompleto: str | None = None
    """En corridas anteriores a la fórmula: «Recalcula para ver el detalle completo.»"""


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
    motivo: Annotated[str | None, Field(max_length=300)] = None
    """Opcional (bloque 4): comprar más o menos que lo sugerido no pide justificarse."""


class OrdenResumen(BaseModel):
    id: UUID
    revision: int
    numero: int
    estado: str
    estado_texto: str
    proveedor: str
    sucursal: str
    monto_total_clp: float
    lineas: int
    creado_en: datetime
    fecha_envio: date | None
    aprobada_por: str | None
    aprobada_en: datetime | None
    motivo_rechazo: str | None
    medio_envio: str | None
    cerrada_en: datetime | None
    motivo_cierre_texto: str | None
    origen: str
    """`abastin` si la propuso el comprador digital (05 RF-ABA-140)."""
    es_atrasada: bool
    correo_estado: str | None
    correo_pedidos: str | None
    """El correo de pedidos del proveedor: el destinatario del envío por correo (04 RF-COM-011)."""
    canal_pedido: Literal["correo", "whatsapp", "portal"] = "correo"
    portal_url: str | None = None
    estado_proveedor: Literal["confirmada", "en_camino"] | None = None
    """Lo que marcó el proveedor en su enlace: `confirmada` (dio fecha) o `en_camino` (despachó)."""
    proveedor_fecha_entrega: date | None = None
    proveedor_confirmada_en: datetime | None = None
    proveedor_despachada_en: datetime | None = None
    portal_cargada_en: datetime | None = None


class CalzadaEnLinea(BaseModel):
    id: UUID
    referencia_cliente: str
    necesita_para: date
    cantidad: float
    estado: str


class PedidoEnLinea(BaseModel):
    id: UUID
    revision: int
    motivo: str
    cantidad: float
    estado: str


class OrdenLinea(BaseModel):
    id: UUID
    revision: int
    codigo: str
    descripcion: str
    cantidad: float
    costo_unitario_clp: float
    monto_linea_clp: float
    cantidad_sugerida: float | None
    motivo_cambio: str | None
    cantidad_recibida: float
    cantidad_cancelada: float
    saldo: float
    fecha_esperada: date | None
    es_atrasada: bool
    tipo_linea: Literal["reposicion", "calzada", "pedido_sucursal"] = "reposicion"
    calzadas: list[CalzadaEnLinea] = []
    """En una línea calzada: los pedidos de clientes que cubre (la referencia nunca va al proveedor)."""
    pedidos: list[PedidoEnLinea] = []
    """En una línea de pedido de sucursal: el pedido del Encargado, para aceptarlo o rechazarlo."""


class RecepcionResumen(BaseModel):
    id: UUID
    fecha_recepcion: date
    numero_documento: str | None
    registrada_por: str | None
    unidades: float


class OrdenDetalle(BaseModel):
    orden: OrdenResumen
    detalle: list[OrdenLinea]
    recepciones: list[RecepcionResumen]


class OrdenesArmadas(BaseModel):
    ordenes: list[UUID]
    pendientes_provisional: list[UUID] = []
    """Sugerencias referenciales que no entraron porque falta marcar «Entiendo que es provisional»."""
    ya_en_otra_orden: list[int] = []
    """El número de la OC de cada producto que ya estaba en otra y no se agregó, uno por producto (04 RF-COM-001.CA3)."""


class ArmarEntrada(ModeloEntrada):
    sugerencia_ids: Annotated[list[UUID] | None, Field(max_length=5000)] = None
    """Las sugerencias que van a la orden; sin la lista, todas las que tienen compra (04 RF-COM-001)."""
    provisionales_entendidas: Annotated[list[UUID], Field(max_length=5000)] = []
    """Las sugerencias referenciales para las que la persona marcó «Entiendo que es provisional» (confianza T1)."""


class LineaEntrada(ModeloEntrada):
    cantidad: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=4)]
    motivo: Annotated[str | None, Field(max_length=300)] = None


class MotivoEntrada(ModeloEntrada):
    motivo: Annotated[str, Field(min_length=3, max_length=300)]


MotivoAnulacion = Literal[
    "PROVEEDOR_SIN_STOCK",
    "PROVEEDOR_NO_ENTREGARA",
    "PROVEEDOR_NO_LA_TOMARA",
    "PRODUCTO_DESCONTINUADO",
    "YA_NO_SE_NECESITA",
    "ERROR_DE_DIGITACION",
    "OTRO",
]


class AnulacionEntrada(ModeloEntrada):
    """Anular una OC (04 RF-COM-019): motivo del catálogo de §3.0 y, solo si la persona lo aprueba, aviso al proveedor."""

    motivo: MotivoAnulacion
    motivo_texto: Annotated[str | None, Field(max_length=300)] = None
    """Obligatorio con `OTRO`."""
    avisar_proveedor: bool = False
    """Solo `true` explícito manda el correo de anulación al correo de pedidos del proveedor; por omisión no sale nada."""


class EnvioEntrada(ModeloEntrada):
    medio_envio: Literal["pdf", "excel", "externo"] = "externo"


class LineaRecibidaEntrada(ModeloEntrada):
    linea_id: UUID
    cantidad: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=4)]


class RecepcionEntrada(ModeloEntrada):
    orden_compra_id: UUID
    fecha_recepcion: date
    numero_documento: Annotated[str | None, Field(max_length=60)] = None
    lineas: Annotated[list[LineaRecibidaEntrada], Field(min_length=1, max_length=2000)]


class RecepcionRegistrada(BaseModel):
    estado: str
    estado_texto: str


class LineaPorLlegar(BaseModel):
    linea_id: UUID
    codigo: str
    descripcion: str
    unidad: str
    saldo: float
    tipo_linea: Literal["reposicion", "calzada", "pedido_sucursal"] = "reposicion"


class PreguntaRecepcionSalida(BaseModel):
    """«¿Llegó el pedido?» de una OC en camino cuya fecha esperada ya llegó (04 RF-COM-035)."""

    orden_id: UUID
    numero: int
    revision: int
    proveedor: str
    sucursal_id: UUID
    sucursal: str
    tipo: Literal["pregunta", "confirmar_inferida"]
    texto: str
    fecha_esperada: date
    dias_sin_confirmar: int
    """Días corridos desde la primera pregunta sin respuesta (0 si todavía no se avisó)."""
    alerta_fija: bool
    """Ya se avisó los 5 días hábiles: queda la alerta «Pedido sin confirmar hace N días» hasta que alguien responda."""
    lineas: list[LineaPorLlegar]


class PreguntasRecepcion(BaseModel):
    preguntas: list[PreguntaRecepcionSalida]


class RespuestaRecepcionEntrada(ModeloEntrada):
    """La respuesta de la persona: `lineas` solo con «Llegó parcial» y `fecha_nueva` solo con «No ha llegado».

    «Llegó parcial» sin cantidades no se rechaza aquí: lo rechaza el servicio con su texto para la persona (el de Pydantic se
    cambia por uno genérico)."""

    respuesta: Literal["completo", "parcial", "no_llego"]
    fecha_recepcion: date | None = None
    """Por defecto, hoy."""
    numero_documento: Annotated[str | None, Field(max_length=60)] = None
    lineas: Annotated[list[LineaRecibidaEntrada] | None, Field(max_length=2000)] = None
    fecha_nueva: date | None = None
    """«No ha llegado»: desde cuándo volver a preguntar. Sin ella, se pregunta el próximo día hábil."""
    canal: Literal["panel", "chat"] = "panel"

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if self.respuesta != "parcial" and self.lineas is not None:
            raise ValueError("Las cantidades solo van con «Llegó parcial».")
        if self.respuesta != "no_llego" and self.fecha_nueva is not None:
            raise ValueError("La fecha nueva solo va con «No ha llegado».")
        return self

    def a_respuesta(self, dia: date) -> recepcion_insistente.Respuesta:
        documento = (self.numero_documento or "").strip() or None
        fecha = self.fecha_recepcion or dia
        if self.respuesta == "completo":
            return recepcion_insistente.Completo(fecha, documento)
        if self.respuesta == "parcial":
            lineas = tuple(ordenes.LineaRecibida(x.linea_id, x.cantidad) for x in self.lineas or ())
            return recepcion_insistente.Parcial(fecha, lineas, documento)
        return recepcion_insistente.NoLlego(self.fecha_nueva)


class RespuestaRecepcionSalida(BaseModel):
    estado_texto: str
    mensaje: str
    seguimiento_disponible: bool
    """Con «No ha llegado» en una OC atrasada y si la persona puede enviar: el borrador de seguimiento al proveedor está listo
    en la bandeja de Abasto. Nunca se envía solo."""


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def _adjunto(contenido: bytes, tipo: str, nombre: str) -> Response:
    return Response(contenido, media_type=tipo, headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


async def _leer(tipo: TipoPlanilla, contenido: bytes) -> Lectura:
    """La subida en un paso lee igual que la carga en dos pasos, sin mapeo elegido (el .xlsx de la plantilla): en un proceso
    hijo con topes (`aislado`), con el turno de lecturas del proceso. La API sigue atendiendo a los demás mientras tanto."""
    try:
        return (await aislado.analizar_bytes(tipo, contenido, "archivo.xlsx")).lectura
    except lector.ArchivoInvalido as error:
        return Lectura(errores=[ErrorFila(0, "", str(error))])


async def _cargar(solicitud: Request, tipo: TipoPlanilla, politica: servicio.PoliticaReemplazo | None = None) -> CargaSalida:
    identidad = _identidad(solicitud)
    lectura = await _leer(tipo, await solicitud.body())
    async with abrir_transaccion(solicitud, identidad) as sesion:
        resultado = await servicio.cargar(sesion, tipo, lectura, politica)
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
    "/cargas/proveedores",
    response_model=CargaSalida,
    dependencies=[*dependencias_de_empresa(Accion.PROVEEDORES_EDITAR), Depends(exigir_tasa("tasa_cargas_por_hora"))],
)
async def cargar_proveedores(solicitud: Request) -> CargaSalida:
    """Sube la planilla de proveedores; el cuerpo es el .xlsx."""
    return await _cargar(solicitud, "proveedores")


@enrutador.post("/cargas/productos", response_model=CargaSalida, dependencies=_CARGAR)
async def cargar_productos(solicitud: Request) -> CargaSalida:
    """Sube la planilla de productos; el cuerpo es el .xlsx."""
    return await _cargar(solicitud, "productos")


@enrutador.post("/cargas/ventas", response_model=CargaSalida, dependencies=_CARGAR)
async def cargar_ventas(solicitud: Request, reemplazar: Literal["periodo", "pares"] | None = None) -> CargaSalida:
    """Sube la planilla de ventas; reemplaza el período que trae.

    `reemplazar=periodo` borra lo guardado de cada sucursal entre la primera y la última fecha del archivo;
    `reemplazar=pares`, solo lo de los productos que trae, entre sus fechas. Sin elegir, una carga que borraría ventas de
    productos que no vienen en ella responde `CONFIRMACION_REQUERIDA` con el detalle y no guarda nada.
    """
    politica = None if reemplazar is None else servicio.PoliticaReemplazo(reemplazar)
    return await _cargar(solicitud, "ventas", politica)


@enrutador.post("/cargas/stock", response_model=CargaSalida, dependencies=_CARGAR)
async def cargar_stock(solicitud: Request) -> CargaSalida:
    """Sube la planilla de stock."""
    return await _cargar(solicitud, "stock")


@enrutador.get("/cargas/resumen", response_model=ResumenDatos, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def resumen(solicitud: Request) -> ResumenDatos:
    """Cuánto hay cargado."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return ResumenDatos(**await servicio.resumen_de_datos(sesion))


@enrutador.post("/calculos", response_model=CalculoSalida, dependencies=_RECALCULAR)
async def calcular(solicitud: Request, cuerpo: CalculoEntrada) -> CalculoSalida:
    """Calcula con lo cargado; la corrida nueva pasa a ser la vigente."""
    parametros = Parametros(cuerpo.nivel_servicio, cuerpo.dias_recientes, cuerpo.dias_cobertura)
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return CalculoSalida(corrida_id=await servicio.correr_calculo(sesion, parametros))


def _sugerencia(fila: Any) -> Sugerencia:
    return Sugerencia(**fila._mapping, motivo_texto=TEXTO_MOTIVO[fila.motivo], no_reponer=marca_de(fila))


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
        sugerencias=[_sugerencia(f) for f in filas],
    )


@enrutador.get(
    "/sugerencias/{sugerencia_id}", response_model=SugerenciaDetalle, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER)
)
async def ver_sugerencia(solicitud: Request, sugerencia_id: UUID) -> SugerenciaDetalle:
    """Una sugerencia de la corrida vigente y la venta de sus últimos meses."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        corrida = await servicio.corrida_vigente(sesion)
        fila = None if corrida is None else await servicio.sugerencia(sesion, corrida.id, sugerencia_id)
        if fila is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        ventas = await indicadores.venta_mensual(sesion, sugerencia_id, await planes.desde_historial(sesion))
        pasos = await servicio.pasos_de_explicacion(sesion, sugerencia_id)
    detalle = {p.get("codigo_paso"): p.get("detalle") for p in pasos if isinstance(p, dict)}
    formula, datos = detalle.get("FORMULA"), detalle.get("DATOS_USADOS")
    elegida = None
    if fila.modelo_elegido_por_ti and fila.politica_actualizada_en is not None:
        elegida = PoliticaElegida(
            motivo=fila.motivo_politica, fecha=fila.politica_actualizada_en.astimezone(ZONA_SANTIAGO).date()
        )
    return SugerenciaDetalle(
        sugerencia=_sugerencia(fila),
        ventas=[VentaMes(**v) for v in ventas],
        explicacion_pasos=[PasoExplicacion(**{k: p[k] for k in ("codigo_paso", "titulo", "texto")}) for p in pasos],
        formula=Formula(**formula) if formula else None,
        datos_usados=DatosUsados(**datos) if datos else None,
        origen_politica=fila.origen_politica,
        modelo_elegido_por_ti=bool(fila.modelo_elegido_por_ti),
        politica_elegida=elegida,
        detalle_incompleto=None if formula and datos else TEXTO_RECALCULA,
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
    """Cambia la cantidad de una sugerencia; el motivo es opcional. Más del doble de lo sugerido se avisa en la pantalla."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await servicio.ajustar(sesion, sugerencia_id, cuerpo.cantidad, cuerpo.motivo)


@enrutador.post("/ordenes", response_model=OrdenesArmadas, dependencies=dependencias_de_empresa(Accion.ORDENES_COMPRA_EDITAR))
async def armar(solicitud: Request, cuerpo: ArmarEntrada | None = None) -> OrdenesArmadas:
    """Arma los borradores por proveedor y sucursal desde la corrida vigente, con todas las sugerencias o con las elegidas."""
    seleccion = None if cuerpo is None else cuerpo.sugerencia_ids
    entendidas = [] if cuerpo is None else cuerpo.provisionales_entendidas
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        armado = await servicio.armar_ordenes(sesion, seleccion, provisionales_entendidas=entendidas)
    return OrdenesArmadas(
        ordenes=armado.ordenes, pendientes_provisional=armado.pendientes_provisional, ya_en_otra_orden=armado.ya_en_otra_orden
    )


def _resumen(fila: Any) -> OrdenResumen:
    datos = {k: v for k, v in fila._mapping.items() if k in OrdenResumen.model_fields}
    return OrdenResumen(**datos, estado_texto=servicio.TEXTO_ESTADO_ORDEN[fila.estado])


@enrutador.get("/ordenes", response_model=list[OrdenResumen], dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def listar(solicitud: Request) -> list[OrdenResumen]:
    """Las órdenes de la empresa (el Encargado ve solo las de sus sucursales)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return [_resumen(f) for f in await servicio.listar_ordenes(sesion, await planes.desde_historial(sesion))]


# OC en formato para tu sistema (bloque 5): CSV, Excel o JSON con una fila por línea, para el sistema de compras o contabilidad.

_ARCHIVOS_SISTEMA: dict[int | str, dict[str, Any]] = {
    200: {
        "content": {tipo: {} for tipo in formato_sistema.TIPO_DE_CONTENIDO.values()},
        "description": "El archivo: CSV, Excel o JSON",
    }
}


def _archivo_privado(contenido: bytes, formato: formato_sistema.FormatoArchivo, nombre: str) -> Response:
    return Response(
        contenido,
        media_type=formato_sistema.TIPO_DE_CONTENIDO[formato],
        headers={"Content-Disposition": f'attachment; filename="{nombre}.{formato}"', "Cache-Control": "no-store"},
    )


async def _auditar_descarga(
    solicitud: Request,
    sesion: Any,
    orden_id: UUID | None,
    formato: str,
    filas: list[formato_sistema.FilaSistema],
    configuracion: formato_sistema.FormatoOC,
    filtros: dict[str, str | None] | None = None,
) -> None:
    """Cada descarga queda en la auditoría (`exportacion.generada`, con la IP), en la misma transacción."""
    detalle: dict[str, object] = {
        "tipo": "oc_para_sistema",
        "formato": formato,
        "ordenes": formato_sistema.cuantas_ordenes(filas),
        "lineas": len(filas),
        "avisos": formato_sistema.cuantas_con_aviso(filas, formato, configuracion),
    }
    if filtros is not None:
        detalle["filtros"] = filtros
    await registrar_auditoria(
        sesion,
        AccionAuditada.EXPORTACION_GENERADA,
        "orden_compra",
        orden_id,
        None,
        None,
        detalle,
        ip_origen=ip_del_cliente(solicitud),
    )


# Solo Administrador, Comprador y Encargado (el soporte no se lleva los datos); cada archivo, de una OC o de varias, cuenta contra
# `tasa_exportaciones_por_hora` (06 RF-SEG-016.CA7).
_DESCARGAR_SISTEMA = [
    *dependencias_de_empresa(Accion.ORDENES_COMPRA_DESCARGAR_SISTEMA),
    Depends(exigir_tasa("tasa_exportaciones_por_hora")),
]


@enrutador.get(
    "/ordenes/sistema",
    response_class=Response,
    responses=_ARCHIVOS_SISTEMA,
    dependencies=_DESCARGAR_SISTEMA,
)
async def descargar_lote_sistema(
    solicitud: Request,
    desde: date,
    hasta: date,
    formato: formato_sistema.FormatoArchivo = "csv",
    sucursal_id: UUID | None = None,
    proveedor_id: UUID | None = None,
) -> Response:
    """Todas las OC aprobadas o enviadas (y las ya recibidas o cerradas) de un rango de hasta 3 meses, en un solo archivo.

    No incluye las anuladas ni las importadas desde el sistema del cliente. El Encargado solo ve las de sus sucursales.
    """
    identidad = _identidad(solicitud)
    formato_sistema.validar_rango(desde, hasta)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        filas = await formato_sistema.filas_de_lote(
            sesion, desde, hasta, sucursal_id, proveedor_id, await planes.desde_historial(sesion)
        )
        if not filas:
            mensaje, motivo = formato_sistema.TEXTO_SIN_ORDENES, "sin_ordenes"
            if identidad.contexto.rol == RolContexto.ENCARGADO_SUCURSAL:
                mensaje = mensaje.removesuffix(".") + formato_sistema.TEXTO_SIN_ORDENES_ENCARGADO + "."
                motivo = "sin_ordenes_sucursales"
            # `detalle.motivo` es lo que la web traduce a su texto (no muestra textos que vengan en la dirección).
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje=mensaje, detalle={"motivo": motivo})
        configuracion = await formato_sistema.leer_formato(sesion)
        filtros = {
            "desde": desde.isoformat(),
            "hasta": hasta.isoformat(),
            "sucursal_id": None if sucursal_id is None else str(sucursal_id),
            "proveedor_id": None if proveedor_id is None else str(proveedor_id),
        }
        # El archivo se arma antes de auditar: si fallara, la transacción se deshace y no queda una descarga que no ocurrió.
        contenido = formato_sistema.archivo(filas, formato, configuracion)
        await _auditar_descarga(solicitud, sesion, None, formato, filas, configuracion, filtros)
    return _archivo_privado(contenido, formato, f"ordenes_compra_{desde.isoformat()}_{hasta.isoformat()}")


@enrutador.get("/ordenes/{orden_id}", response_model=OrdenDetalle, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def ver(solicitud: Request, orden_id: UUID) -> OrdenDetalle:
    """Una orden con sus líneas, lo recibido y sus recepciones."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        orden, lineas = await servicio.ver_orden(sesion, orden_id)
        recibidas = await ordenes.recepciones(sesion, orden_id)
    return OrdenDetalle(
        orden=_resumen(orden),
        detalle=[OrdenLinea(**x._mapping) for x in lineas],
        recepciones=[RecepcionResumen(**r._mapping) for r in recibidas],
    )


_control_recepcion = con_idempotencia(contexto_de_empresa)
_EDITAR = dependencias_de_empresa(Accion.ORDENES_COMPRA_EDITAR)
_APROBAR = dependencias_de_empresa(Accion.ORDENES_COMPRA_APROBAR)


@enrutador.patch("/ordenes/{orden_id}/lineas/{linea_id}", status_code=204, dependencies=_EDITAR)
async def cambiar_linea(
    solicitud: Request,
    orden_id: UUID,
    linea_id: UUID,
    cuerpo: LineaEntrada,
    revision: Annotated[int, Depends(exigir_if_match)],
) -> None:
    """Cambia la cantidad de una línea; el motivo de apartarse de lo sugerido es opcional. Una OC aprobada vuelve a borrador."""
    motivo = cuerpo.motivo.strip() if cuerpo.motivo else None
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await ordenes.cambiar_linea(sesion, orden_id, linea_id, revision, cuerpo.cantidad, motivo or None)


@enrutador.delete("/ordenes/{orden_id}/lineas/{linea_id}", status_code=204, dependencies=_EDITAR)
async def quitar_linea(
    solicitud: Request, orden_id: UUID, linea_id: UUID, revision: Annotated[int, Depends(exigir_if_match)]
) -> None:
    """Quita una línea del borrador."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await ordenes.quitar_linea(sesion, orden_id, linea_id, revision)


@enrutador.post("/ordenes/{orden_id}/pedir_aprobacion", status_code=204, dependencies=_EDITAR)
async def pedir_aprobacion(solicitud: Request, orden_id: UUID) -> None:
    """`borrador` → `por_aprobar` (04 RF-COM-006)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await ordenes.pedir_aprobacion(sesion, orden_id)


@enrutador.post("/ordenes/{orden_id}/retirar", status_code=204, dependencies=_EDITAR)
async def retirar(solicitud: Request, orden_id: UUID) -> None:
    """`por_aprobar` → `borrador`, por quien la creó o un Administrador (04 RF-COM-006.CA4)."""
    identidad = _identidad(solicitud)
    es_admin = identidad.contexto.rol is RolContexto.ADMINISTRADOR
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await ordenes.retirar(sesion, orden_id, identidad.usuario_id, es_admin)


@enrutador.post("/ordenes/{orden_id}/aprobar", status_code=204, dependencies=_APROBAR)
async def aprobar(solicitud: Request, orden_id: UUID, revision: Annotated[int | None, Depends(if_match_opcional)] = None) -> None:
    """`borrador` o `por_aprobar` → `aprobada` (04 RF-COM-007). Con `If-Match`, 412 si la OC cambió desde que se vio."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await ordenes.aprobar(sesion, orden_id, identidad.usuario_id, revision)


@enrutador.post("/ordenes/{orden_id}/rechazar", status_code=204, dependencies=_APROBAR)
async def rechazar(solicitud: Request, orden_id: UUID, cuerpo: MotivoEntrada) -> None:
    """`por_aprobar` → `borrador` con el motivo (04 RF-COM-007.CA4)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await ordenes.rechazar(sesion, orden_id, cuerpo.motivo.strip())


@enrutador.post(
    "/ordenes/{orden_id}/marcar_enviada", status_code=204, dependencies=dependencias_de_empresa(Accion.ORDENES_COMPRA_ENVIAR)
)
async def marcar_enviada(solicitud: Request, orden_id: UUID, cuerpo: EnvioEntrada | None = None) -> None:
    """`aprobada` → `enviada` después de descargarla o enviarla por otro medio (04 RF-COM-012). No manda ningún correo."""
    identidad = _identidad(solicitud)
    medio = "externo" if cuerpo is None else cuerpo.medio_envio
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await ordenes.marcar_enviada(sesion, orden_id, identidad.usuario_id, medio)


@enrutador.post("/ordenes/{orden_id}/cerrar_con_faltante", status_code=204, dependencies=_EDITAR)
async def cerrar_con_faltante(solicitud: Request, orden_id: UUID, cuerpo: MotivoEntrada) -> None:
    """Deja de esperar el saldo (04 RF-COM-018): deja de ser tránsito."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await ordenes.cerrar_con_faltante(sesion, orden_id, cuerpo.motivo.strip())


_control_anular = con_idempotencia(contexto_de_empresa)


@enrutador.post("/ordenes/{orden_id}/anular", status_code=204, dependencies=_EDITAR)
async def anular(
    solicitud: Request,
    orden_id: UUID,
    cuerpo: AnulacionEntrada,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_control_anular)],
) -> None:
    """→ `anulada` con motivo (04 RF-COM-019). Ya enviada, solo un Administrador y sin recepciones; deja de ser tránsito.

    Avisa al proveedor por correo solo con `avisar_proveedor: true` (la persona lo aprobó); si no, no sale nada.
    """
    identidad = _identidad(solicitud)
    es_admin = identidad.contexto.rol is RolContexto.ADMINISTRADOR
    pedido = ordenes.Anulacion(cuerpo.motivo, cuerpo.motivo_texto, cuerpo.avisar_proveedor)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        avisar = await ordenes.anular_por_persona(sesion, orden_id, revision, pedido, identidad.usuario_id, es_admin)
    if avisar:
        await encolar_correo_oc(identidad, "oc_anulada", orden_id)


@enrutador.post(
    "/recepciones",
    status_code=201,
    response_model=RecepcionRegistrada,
    dependencies=dependencias_de_empresa(Accion.RECEPCIONES_REGISTRAR),
)
async def registrar_recepcion(
    solicitud: Request,
    cuerpo: RecepcionEntrada,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_control_recepcion)],
) -> RecepcionRegistrada:
    """Registra una recepción total o parcial (04 RF-COM-014); la OC queda en `recepcion_parcial` o `cerrada`."""
    identidad = _identidad(solicitud)
    lineas = [ordenes.LineaRecibida(x.linea_id, x.cantidad) for x in cuerpo.lineas]
    documento = cuerpo.numero_documento.strip() if cuerpo.numero_documento else None
    async with abrir_transaccion(solicitud, identidad) as sesion:
        estado = await ordenes.registrar_recepcion(
            sesion, cuerpo.orden_compra_id, revision, cuerpo.fecha_recepcion, documento or None, lineas, identidad.usuario_id
        )
    return RecepcionRegistrada(estado=estado, estado_texto=servicio.TEXTO_ESTADO_ORDEN[estado])


@enrutador.get(
    "/recepciones/preguntas",
    response_model=PreguntasRecepcion,
    dependencies=dependencias_de_empresa(Accion.RECEPCIONES_REGISTRAR),
)
async def ver_preguntas_recepcion(solicitud: Request, orden_id: UUID | None = None) -> PreguntasRecepcion:
    """Las preguntas «¿Llegó el pedido?» de hoy (04 RF-COM-035), en todos los planes. El Encargado ve las de sus sucursales."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        lista = await recepcion_insistente.pendientes(sesion, orden_id=orden_id)
    return PreguntasRecepcion(
        preguntas=[
            PreguntaRecepcionSalida(
                orden_id=p.orden_id,
                numero=p.numero,
                revision=p.revision,
                proveedor=p.proveedor,
                sucursal_id=p.sucursal_id,
                sucursal=p.sucursal,
                tipo=p.tipo,
                texto=p.texto,
                fecha_esperada=p.fecha_esperada,
                dias_sin_confirmar=p.dias_sin_confirmar,
                alerta_fija=p.alerta_fija,
                lineas=[
                    LineaPorLlegar(
                        linea_id=x.linea_id,
                        codigo=x.codigo,
                        descripcion=x.descripcion,
                        unidad=x.unidad,
                        saldo=float(x.saldo),
                        tipo_linea=cast("Literal['reposicion', 'calzada', 'pedido_sucursal']", x.tipo_linea),
                    )
                    for x in p.lineas
                ],
            )
            for p in lista
        ]
    )


_control_pregunta = con_idempotencia(contexto_de_empresa)


@enrutador.post(
    "/ordenes/{orden_id}/pregunta-recepcion",
    response_model=RespuestaRecepcionSalida,
    dependencies=dependencias_de_empresa(Accion.RECEPCIONES_REGISTRAR),
)
async def responder_pregunta_recepcion(
    solicitud: Request,
    orden_id: UUID,
    cuerpo: RespuestaRecepcionEntrada,
    revision: Annotated[int, Depends(exigir_if_match)],
    _clave: Annotated[ClaveRegistrada, Depends(_control_pregunta)],
) -> RespuestaRecepcionSalida:
    """Responde «¿Llegó el pedido?» (04 RF-COM-035): llegó completo o parcial (registra la recepción) o no ha llegado (con
    fecha nueva opcional). Queda auditado quién respondió, cuándo y qué."""
    identidad = _identidad(solicitud)
    puede_enviar = permitido(Accion.ORDENES_COMPRA_ENVIAR, actor_de(identidad.contexto))
    async with abrir_transaccion(solicitud, identidad) as sesion:
        resultado = await recepcion_insistente.responder(
            sesion,
            orden_id,
            revision,
            cuerpo.a_respuesta(servicio.hoy()),
            identidad.usuario_id,
            cuerpo.canal,
            puede_enviar=puede_enviar,
        )
    return RespuestaRecepcionSalida(
        estado_texto=resultado.estado_texto,
        mensaje=resultado.mensaje,
        seguimiento_disponible=resultado.seguimiento_disponible,
    )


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


@enrutador.get(
    "/ordenes/{orden_id}/sistema",
    response_class=Response,
    responses=_ARCHIVOS_SISTEMA,
    dependencies=_DESCARGAR_SISTEMA,
)
async def descargar_sistema(solicitud: Request, orden_id: UUID, formato: formato_sistema.FormatoArchivo = "csv") -> Response:
    """La orden en formato para tu sistema: una fila por línea, con las columnas que configuró el Administrador."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        orden = await formato_sistema.filas_de_orden(sesion, orden_id)
        configuracion = await formato_sistema.leer_formato(sesion)
        contenido = formato_sistema.archivo(orden.filas, formato, configuracion)
        await _auditar_descarga(solicitud, sesion, orden_id, formato, orden.filas, configuracion)
    return _archivo_privado(contenido, formato, f"oc_{orden.numero}_para_tu_sistema")


# Prueba con el pasado (confianza T5)


class ProductoSimulacion(BaseModel):
    producto_id: str
    sucursal_id: str
    codigo: str
    descripcion: str | None
    sucursal: str | None
    dias_quiebre_real: int | None
    dias_quiebre_abasto: int
    venta_perdida_abasto_unidades: float
    inmovilizado_real_clp: int | None
    inmovilizado_abasto_clp: int
    pedidos_abasto: int
    pedidos_reales: int | None
    evaluable: bool
    motivo_no_evaluable: str | None
    texto_no_evaluable: str | None


class SimulacionSalida(BaseModel):
    titulo: str
    meses: int
    desde: date
    hasta: date
    suficiente: bool
    texto_insuficiente: str | None
    dias_quiebre_real: int
    dias_quiebre_abasto: int
    """Sobre los mismos productos que tienen días sin stock reales (`n_comparables_quiebre`)."""
    inmovilizado_real_clp: int
    inmovilizado_abasto_clp: int
    """Promedio diario de stock × costo, sobre los productos con fotos (`n_comparables_inmovilizado`)."""
    pedidos_reales: int | None
    pedidos_abasto: int
    texto_sin_pedidos: str | None
    n_evaluables: int
    n_total: int
    n_comparables_quiebre: int
    n_comparables_inmovilizado: int
    destacados: list[ProductoSimulacion]
    no_evaluables: list[ProductoSimulacion]
    nota: str


@enrutador.get("/simulacion", response_model=SimulacionSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def ver_simulacion(solicitud: Request, meses: Annotated[int, Query(ge=1, le=12)] = 3) -> SimulacionSalida:
    """«Si hubieras seguido a Abasto los últimos 3 meses»: la política simulada con las ventas reales, sin guardar nada."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        resultado = await simulacion.correr_simulacion(sesion, meses)
        return SimulacionSalida(**await simulacion.salida(sesion, resultado, meses))


# Lo que habrías ahorrado (confianza T6)


class ParteAhorro(BaseModel):
    parte: Literal["horas", "quiebres", "inmovilizado", "costo_pedidos"]
    valor: float | None
    formula: str
    formula_con_numeros: str
    origen: str
    falta: Literal["historia", "fotos_stock", "costo_pedir", "frecuencia_actual"] | None
    texto_falta: str | None
    sin_ganancia: bool
    """La prueba con el pasado dice que Abasto lo habría hecho peor: el ahorro queda en 0 y se dice."""
    texto_sin_ganancia: str | None
    provisional: bool


class AhorroSalida(BaseModel):
    disponible: bool
    """Falso solo con `en_cache=true` si la prueba con el pasado no está calculada: la pantalla muestra el botón."""
    horas_mes: float | None
    minutos_por_producto: float | None
    minutos_por_pedido: float | None
    quiebres_evitados_dias: int | None
    inmovilizado_liberado_clp: int | None
    costo_pedidos_ahorro_anual_clp: int | None
    partes_sin_dato: list[str]
    partes: list[ParteAhorro]
    desde: date | None
    hasta: date | None
    leyenda: str
    nota: str


@enrutador.get("/ahorro", response_model=AhorroSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def ver_ahorro(solicitud: Request, en_cache: bool = False) -> AhorroSalida:
    """Lo que habrías ahorrado con Abasto: horas, días sin stock evitados, plata parada y costo de pedir, por separado.

    Con `en_cache=true` no corre la prueba con el pasado (tarda): usa la que ya esté calculada o responde `disponible=false`.
    """
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        resultado = await ahorro.ahorro(sesion, calcular=not en_cache)
        if resultado is None:
            return AhorroSalida(**ahorro.sin_calcular())
        return AhorroSalida(**ahorro.salida(*resultado))


# Ahorro medido (spec 2026-11-27): lo que de verdad cambió contra la línea base desde la historia


class ParteAhorroMedido(BaseModel):
    parte: Literal["quiebres", "inmovilizado", "costo_mantener", "horas"]
    valor: float | None
    """Nunca negativo; `None` si falta un dato (`falta` dice cuál)."""
    rotulo: Literal["en el período", "una sola vez", "al año", "al mes"]
    formula: str
    formula_con_numeros: str
    origen: str
    falta: str | None
    sin_ganancia: bool
    """Lo medido salió peor que en la línea base: el valor queda en 0 y `texto_aviso` lo dice."""
    es_ahorro: bool
    """Falso si el valor es 0, si salió peor o si bajó el inventario a costa de la disponibilidad (RF-IND-014.CA6)."""
    texto_aviso: str | None
    estimado: bool
    rango: list[int] | None


class PeriodoAhorroMedido(BaseModel):
    desde: date
    hasta: date
    disponibilidad: float | None
    tasa_quiebre: float | None
    dias_inventario: float | None
    inventario_promedio_clp: int | None
    venta_a_costo_clp: int
    dias_habiles: int


class SupuestosAhorroMedido(BaseModel):
    pares_panel: int
    pares_con_venta: int
    pares_nuevos: int
    pares_que_salieron: int
    pares_sin_costo: int
    costo_mantener_anual: float
    costo_mantener_por_defecto: bool
    costos: str
    minutos_por_producto: float
    minutos_por_pedido: float


class AhorroMedidoSalida(BaseModel):
    estado: Literal["medido", "sin_uso", "sin_linea_base", "poco_tiempo", "faltan_fotos", "sin_panel"]
    texto: str | None
    """Por qué todavía no se puede comparar; `None` si `estado = medido`."""
    inicio_uso: date | None
    antes: PeriodoAhorroMedido | None
    ahora: PeriodoAhorroMedido | None
    cambio_disponibilidad_pp: float | None
    cambio_dias_inventario_pct: float | None
    partes: list[ParteAhorroMedido]
    supuestos: SupuestosAhorroMedido | None
    avisos: list[str]


@enrutador.get("/ahorro/medido", response_model=AhorroMedidoSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def ver_ahorro_medido(solicitud: Request) -> AhorroMedidoSalida:
    """Lo que de verdad cambió desde tu primer pedido desde sugerencias, contra tu línea base: días sin stock, plata parada,
    costo de mantener y horas. Cada parte con su fórmula; sin datos suficientes, el motivo y ningún número. No guarda nada."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return AhorroMedidoSalida(**ahorro_medido.salida(*await ahorro_medido.medir(sesion)))
