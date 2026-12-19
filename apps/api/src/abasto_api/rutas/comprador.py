"""Rutas del comprador digital: bandeja "Abasto te trae", aprobación con "Dale", envío al proveedor y seguimiento (05 §3.15).

Permisos de 00 §9, los mismos del ciclo de la OC: ver pide `productos.ver`; revisar ahora, descartar y ajustar, `ordenes_compra.
editar`; aprobar, `ordenes_compra.aprobar` (solo el Administrador); enviar y el correo de seguimiento, `ordenes_compra.enviar`; el
correo de pedidos del proveedor, `proveedores.editar`; la hora de la revisión, `empresa.editar`. La empresa sale de la sesión y
la RLS la aísla. Nada se envía al proveedor sin una de estas rutas, que llama una persona; el modelo no tiene ninguna.

TODO(definitiva): el correo del proveedor y la hora pasan a PATCH con If-Match (revisión de la fila) en las rutas de 07
(`/abastin/propuestas` queda; el correo de la OC pasa a `/ordenes_compra/{id}/enviar_correo`).
"""

from datetime import date, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.autenticacion.tasa import exigir_tasa
from abasto_api.compras import comprador, proveedor_confirma, rebotes_oc, seguimiento
from abasto_api.compras import proveedores as fichas_proveedor
from abasto_api.controles import dependencias_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.permisos import Accion
from abasto_api.registros import obtener_registrador
from abasto_api.revision_fila import if_match_opcional
from abasto_api.trabajos.encolado import encolador_configurado

enrutador = APIRouter(tags=["comprador digital"])

_VER = dependencias_de_empresa(Accion.PRODUCTOS_VER)
_EDITAR = dependencias_de_empresa(Accion.ORDENES_COMPRA_EDITAR)
_APROBAR = dependencias_de_empresa(Accion.ORDENES_COMPRA_APROBAR)
_ENVIAR = dependencias_de_empresa(Accion.ORDENES_COMPRA_ENVIAR)

TEXTO_FALTA_CORREO = "La OC N° {numero} quedó aprobada, pero el proveedor no tiene correo de pedidos. Complétalo para enviarla."
TEXTO_EN_COLA = "Aprobaste la OC N° {numero}. La estoy enviando al proveedor con el PDF y el Excel."
TEXTO_WHATSAPP = "Aprobaste la OC N° {numero}. Se la mandé al proveedor por WhatsApp con el enlace para confirmar."
TEXTO_FALTA_WHATSAPP = (
    "La OC N° {numero} quedó aprobada, pero el proveedor no tiene WhatsApp de pedidos. Complétalo para enviarla."
)
TEXTO_WHATSAPP_FALLO = (
    "La OC N° {numero} quedó aprobada, pero el WhatsApp al proveedor no salió. Revisa su número de WhatsApp de pedidos, o "
    "descárgala y mándasela tú."
)
TEXTO_PORTAL = (
    "Aprobaste la OC N° {numero}. Carga este pedido en el portal de {proveedor}: te dejé el Excel y el CSV en la orden."
)
TEXTO_PORTAL_NO_DISPONIBLE = (
    "La OC N° {numero} quedó aprobada, pero el pedido por portal es de los planes Premium y Corporativo. "
    "Cambia el canal del proveedor."
)
TEXTO_SIN_ENVIO_EN_PLAN = "Quedó aprobada. Envíala tú desde Órdenes; con Premium Abasto la envía por ti."
"""Gratis para siempre (25-11-2026): en Gratis Abasto no envía ni carga el pedido; la persona lo envía desde la orden."""
TEXTO_FALTA_PORTAL = (
    "La OC N° {numero} quedó aprobada, pero falta la dirección del portal del proveedor. Complétala en Proveedores."
)


class LineaPropuestaSalida(BaseModel):
    id: UUID
    revision: int
    codigo: str
    descripcion: str
    cantidad: float
    cantidad_sugerida: float | None
    costo_unitario_clp: float
    monto_linea_clp: float
    motivo_cambio: str | None
    motivo_texto: str | None
    riesgo_de_quiebre: bool
    dias_para_agotar: float | None
    explicacion: list[str]


class PropuestaSalida(BaseModel):
    id: UUID
    revision: int
    numero: int
    estado: str
    proveedor_id: UUID
    proveedor: str
    sucursal: str
    monto_total_clp: float
    correo_pedidos: str | None
    correo_estado: str | None
    """`pendiente` mientras el trabajador la envía; `fallido` si el correo no salió (se puede reintentar)."""
    creado_en: datetime
    canal_pedido: Literal["correo", "whatsapp", "portal"] = "correo"
    """Con `portal`, la OC aprobada espera que la persona la cargue en el portal del proveedor («Ya lo cargué»)."""
    lineas: list[LineaPropuestaSalida]


class SeguimientoSalida(BaseModel):
    id: UUID
    numero: int
    tipo: Literal["atrasada", "llega_hoy"]
    proveedor: str
    sucursal: str
    fecha_envio: date | None
    fecha_esperada: date | None
    correo_pedidos: str | None
    seguimiento_enviado_en: datetime | None
    pendiente: str
    asunto: str | None
    texto: str | None


class ConfiguracionComprador(BaseModel):
    hora: int | None
    """Hora de Santiago de la revisión diaria; nula = sin revisión automática."""
    ultima_en: datetime | None


class NovedadProveedor(BaseModel):
    """Una OC que el proveedor confirmó o despachó por su enlace (el aviso del canal `app`)."""

    id: UUID
    numero: int
    proveedor: str
    estado_proveedor: Literal["confirmada", "en_camino"]
    fecha_entrega: date | None
    confirmada_en: datetime | None
    despachada_en: datetime | None


class Bandeja(BaseModel):
    resumen: str
    propuestas: list[PropuestaSalida]
    seguimiento: list[SeguimientoSalida]
    configuracion: ConfiguracionComprador
    novedades: list[NovedadProveedor] = []


class RevisionSalida(BaseModel):
    ordenes: int
    atrasadas: int
    mensaje: str


class AprobarEntrada(ModeloEntrada):
    confirmacion: Literal["dale"]
    """La persona apretó «Dale, aprobar y enviar»: sin esta marca la API no aprueba."""


class EnvioSalida(BaseModel):
    estado: comprador.EstadoEnvio
    numero: int
    mensaje: str


class MotivoEntrada(ModeloEntrada):
    motivo: Annotated[str, Field(min_length=3, max_length=300)]


class HoraEntrada(ModeloEntrada):
    hora: Annotated[int | None, Field(ge=0, le=23)]


class CorreoEntrada(ModeloEntrada):
    correo_pedidos: Annotated[str | None, Field(max_length=254)]


class ProveedorSalida(BaseModel):
    id: UUID
    codigo: str
    nombre: str
    plazo_dias: int
    correo_pedidos: str | None
    canal_pedido: Literal["correo", "whatsapp", "portal"]
    whatsapp_pedidos: str | None
    portal_url: str | None
    portal_disponible: bool = False
    """El canal portal B2B es de Premium y Corporativo: en los demás se muestra como no disponible."""
    completo_pct: int | None = None
    """Qué tan completa está la ficha (confianza T3): necesarios × 2 + útiles, de 0 a 100."""
    n_faltantes: int | None = None
    costo_pedir_clp: float | None = None
    en_plan: bool = True
    """En Gratis, solo los 10 proveedores de mayor compra tienen frecuencia óptima y ayuda de Abasto."""


class CanalEntrada(ModeloEntrada):
    canal_pedido: Literal["correo", "whatsapp", "portal"]
    whatsapp_pedidos: Annotated[str | None, Field(max_length=30)] = None
    portal_url: Annotated[str | None, Field(max_length=500)] = None


class SeguimientoEntrada(ModeloEntrada):
    nota: Annotated[str | None, Field(max_length=seguimiento.NOTA_MAX)] = None


class ActividadTotales(BaseModel):
    propuestas: int
    aprobadas: int
    enviadas: int
    descartadas: int
    esperando: int
    gasto_clp: float


class ActividadOrden(BaseModel):
    id: UUID
    numero: int
    estado: str
    proveedor: str
    monto_total_clp: float
    creado_en: datetime
    aprobada_en: datetime | None
    enviada_en: datetime | None
    aprobada_por: str | None
    motivo_rechazo: str | None
    correo_estado: str | None
    es_atrasada: bool


class ActividadSalida(BaseModel):
    desde: datetime
    configuracion: ConfiguracionComprador
    totales: ActividadTotales
    ordenes: list[ActividadOrden]


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


async def encolar_correo_oc(identidad: ContextoSolicitud, tipo: str, orden_id: UUID) -> None:
    """Pide el correo al trabajador, después de confirmar. Si la cola falla, la OC queda con `correo_estado = 'pendiente'`."""
    encolador = encolador_configurado()
    empresa_id = identidad.contexto.empresa_id
    if encolador is None or empresa_id is None:
        obtener_registrador("api").error(f"sin encolador para {tipo}", extra={"empresa_id": str(empresa_id)})
        return
    try:
        await encolador.encolar_correo(
            tipo=tipo, referencia_id=orden_id, empresa_id=empresa_id, disparado_por=identidad.usuario_id
        )
    except Exception as error:  # noqa: BLE001 -- la aprobación ya está confirmada; el envío se puede reintentar
        obtener_registrador("api").error(
            f"no se pudo encolar {tipo} ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
        )


@enrutador.get("/abastin/propuestas", response_model=Bandeja, dependencies=_VER)
async def bandeja(solicitud: Request) -> Bandeja:
    """«Abasto te trae»: las OC que calculó Abasto y esperan a una persona, y las enviadas que piden atención hoy."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        lista = await comprador.propuestas(sesion)
        pendientes = await seguimiento.seguimientos(sesion)
        config = await comprador.configuracion(sesion)
        novedades = await proveedor_confirma.novedades_recientes(sesion)
    return Bandeja(
        resumen=comprador.resumen(lista),
        propuestas=[PropuestaSalida.model_validate(p, from_attributes=True) for p in lista],
        seguimiento=[SeguimientoSalida.model_validate(x, from_attributes=True) for x in pendientes],
        configuracion=ConfiguracionComprador(**config._mapping),
        novedades=[NovedadProveedor(**n._mapping) for n in novedades],
    )


@enrutador.post(
    "/abastin/revision",
    response_model=RevisionSalida,
    # Corre el cálculo: mismo límite que /calculos, con su propio contador para no gastar los cálculos que la web lanza sola
    # al terminar una carga (revisión 12-12-2026 #19).
    dependencies=[*_EDITAR, Depends(exigir_tasa("tasa_recalculo_por_hora", ambito="revision"))],
)
async def revisar_ahora(solicitud: Request) -> RevisionSalida:
    """«Revisar ahora»: la misma revisión del trabajador, con los datos vigentes (05 RF-ABA-140.CA4)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        revision = await comprador.revisar(sesion, "manual")
        lista = await comprador.propuestas(sesion)
    from abasto_api.rutas.aprobacion_canal import entregar_al_dueno, entregar_avisos  # noqa: PLC0415 -- evita el ciclo

    await entregar_avisos(solicitud, revision.avisos, _identidad(solicitud).contexto.empresa_id)
    await entregar_al_dueno(solicitud, revision.novedades, _identidad(solicitud).contexto.empresa_id)
    mensaje = revision.motivo or comprador.resumen(lista)
    return RevisionSalida(ordenes=len(revision.ordenes), atrasadas=len(revision.atrasadas), mensaje=mensaje)


@enrutador.post("/abastin/propuestas/{orden_id}/aprobar", response_model=EnvioSalida, dependencies=_APROBAR)
async def aprobar(
    solicitud: Request,
    orden_id: UUID,
    cuerpo: AprobarEntrada,
    revision: Annotated[int | None, Depends(if_match_opcional)] = None,
) -> EnvioSalida:
    """«Dale, aprobar y enviar»: aprueba con el ciclo de 04 y encola el correo al proveedor con el PDF y el Excel.

    Con `If-Match`, 412 si la propuesta cambió desde que se vio: no se aprueba un monto que nadie miró."""
    del cuerpo  # la marca `dale` ya la validó el modelo de entrada
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        envio = await comprador.aprobar(sesion, orden_id, identidad.usuario_id, revision)
    return await _responder_envio(solicitud, identidad, envio)


async def _responder_envio(solicitud: Request, identidad: ContextoSolicitud, envio: comprador.Envio) -> EnvioSalida:
    """Después de confirmar la aprobación: sigue por el canal del proveedor (correo, WhatsApp simulado o portal)."""
    numero = envio.numero
    if envio.estado == "en_cola":
        await encolar_correo_oc(identidad, "oc_proveedor", envio.orden_id)
        return EnvioSalida(estado="en_cola", numero=numero, mensaje=TEXTO_EN_COLA.format(numero=numero))
    if envio.estado == "whatsapp":
        from abasto_api.rutas.proveedor_publico import enviar_por_whatsapp  # noqa: PLC0415 -- evita el ciclo entre rutas

        if not await enviar_por_whatsapp(solicitud, identidad, envio.orden_id):
            return EnvioSalida(estado="falta_whatsapp", numero=numero, mensaje=TEXTO_WHATSAPP_FALLO.format(numero=numero))
        return EnvioSalida(estado="whatsapp", numero=numero, mensaje=TEXTO_WHATSAPP.format(numero=numero))
    if envio.estado == "portal":
        from abasto_api.rutas.proveedor_publico import avisar_portal  # noqa: PLC0415

        proveedor = await avisar_portal(solicitud, identidad, envio.orden_id)
        return EnvioSalida(estado="portal", numero=numero, mensaje=TEXTO_PORTAL.format(numero=numero, proveedor=proveedor))
    textos = {
        "falta_correo": TEXTO_FALTA_CORREO,
        "falta_whatsapp": TEXTO_FALTA_WHATSAPP,
        "falta_portal": TEXTO_FALTA_PORTAL,
        "portal_no_disponible": TEXTO_PORTAL_NO_DISPONIBLE,
        "sin_envio_en_plan": TEXTO_SIN_ENVIO_EN_PLAN,
        "correo_pausado": rebotes_oc.TEXTO_PAUSA,
    }
    return EnvioSalida(estado=envio.estado, numero=numero, mensaje=textos[envio.estado].format(numero=numero))


@enrutador.post("/abastin/propuestas/{orden_id}/rechazar", status_code=204, dependencies=_EDITAR)
async def rechazar(solicitud: Request, orden_id: UUID, cuerpo: MotivoEntrada) -> None:
    """Descarta la propuesta con su motivo: la OC queda anulada."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await comprador.rechazar(sesion, orden_id, cuerpo.motivo.strip())


@enrutador.get("/proveedores", response_model=list[ProveedorSalida], dependencies=dependencias_de_empresa(Accion.PROVEEDORES_VER))
async def proveedores(solicitud: Request) -> list[ProveedorSalida]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        portal = await proveedor_confirma.portal_disponible(sesion)
        fichas = {p["id"]: p for p in await fichas_proveedor.todos(sesion)}
        optimizados = await fichas_proveedor.optimizados(sesion)
        salida = []
        for f in await comprador.proveedores(sesion):
            ficha = fichas.get(f.id)
            lista = fichas_proveedor.faltantes(ficha) if ficha else []
            costo = ficha["costo_flete_clp"] if ficha else None
            salida.append(
                ProveedorSalida(
                    **f._mapping,
                    portal_disponible=portal,
                    completo_pct=fichas_proveedor.completo_pct(lista) if ficha else None,
                    n_faltantes=len(lista) if ficha else None,
                    costo_pedir_clp=float(costo) if costo is not None else None,
                    en_plan=optimizados is None or f.id in optimizados,
                )
            )
        return salida


@enrutador.post(
    "/proveedores/{proveedor_id}/correo",
    response_model=ProveedorSalida,
    dependencies=dependencias_de_empresa(Accion.PROVEEDORES_EDITAR),
)
async def cambiar_correo(solicitud: Request, proveedor_id: UUID, cuerpo: CorreoEntrada) -> ProveedorSalida:
    """El correo de pedidos del proveedor, el único destinatario de sus OC (04 RF-COM-011.CA4)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await comprador.cambiar_correo_proveedor(sesion, proveedor_id, (cuerpo.correo_pedidos or "").strip() or None)
        fila = next((f for f in await comprador.proveedores(sesion) if f.id == proveedor_id), None)
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return ProveedorSalida(**fila._mapping)


@enrutador.post(
    "/proveedores/{proveedor_id}/canal",
    response_model=ProveedorSalida,
    dependencies=dependencias_de_empresa(Accion.PROVEEDORES_EDITAR),
)
async def cambiar_canal(solicitud: Request, proveedor_id: UUID, cuerpo: CanalEntrada) -> ProveedorSalida:
    """Por dónde se le pide a este proveedor: correo, WhatsApp o su portal B2B (decisión del fundador del 18-11-2026)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await proveedor_confirma.cambiar_canal(
            sesion, proveedor_id, cuerpo.canal_pedido, cuerpo.whatsapp_pedidos, cuerpo.portal_url
        )
        fila = next((f for f in await comprador.proveedores(sesion) if f.id == proveedor_id), None)
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return ProveedorSalida(**fila._mapping)


@enrutador.post("/abastin/seguimiento/{orden_id}/enviar", status_code=202, dependencies=_ENVIAR)
async def enviar_seguimiento(solicitud: Request, orden_id: UUID, cuerpo: SeguimientoEntrada) -> dict[str, str]:
    """La persona revisó el borrador de seguimiento y lo envía: solo agrega una nota; el resto es fijo (RF-COM-024)."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        numero = await seguimiento.preparar_seguimiento(sesion, orden_id, cuerpo.nota)
    await encolar_correo_oc(identidad, "oc_seguimiento", orden_id)
    return {"mensaje": f"Estoy enviando el seguimiento de la OC N° {numero} al proveedor."}


@enrutador.post(
    "/abastin/configuracion", response_model=ConfiguracionComprador, dependencies=dependencias_de_empresa(Accion.EMPRESA_EDITAR)
)
async def fijar_hora(solicitud: Request, cuerpo: HoraEntrada) -> ConfiguracionComprador:
    """La hora de la revisión diaria de la empresa; nula la apaga (los botones siguen funcionando)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await comprador.fijar_hora(sesion, cuerpo.hora)
        config = await comprador.configuracion(sesion)
    return ConfiguracionComprador(**config._mapping)


@enrutador.get("/abastin/actividad", response_model=ActividadSalida, dependencies=_VER)
async def actividad(solicitud: Request, dias: Annotated[int, Query(ge=1, le=365)] = 30) -> ActividadSalida:
    """Lo que hizo Abasto en los últimos `dias`: qué propuso, qué se aprobó y envió, y cuánto suman las enviadas."""
    desde = datetime.now(ZONA_SANTIAGO) - timedelta(days=dias)
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        totales, recientes = await comprador.actividad(sesion, desde)
        config = await comprador.configuracion(sesion)
    return ActividadSalida(
        desde=desde,
        configuracion=ConfiguracionComprador(**config._mapping),
        totales=ActividadTotales(**totales._mapping),
        ordenes=[ActividadOrden(**f._mapping) for f in recientes],
    )
