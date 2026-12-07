"""La ficha del proveedor (confianza T3): ver, cambiar con la revisión que vio la persona, aceptar la frecuencia óptima y los
productos que provee. Las rutas viejas de `rutas/comprador.py` (`/correo`, `/canal`) siguen igual para main.

Ver pide `proveedores.ver`; crear y cambiar, `proveedores.editar` (crear lleva `Idempotency-Key`, especificación del
27-11-2026). La empresa sale de la sesión y la RLS la aísla: un proveedor de otra
empresa es 404. Las escrituras llevan `If-Match` con la revisión de la fila (07 RF-API-006); si cambió, 412 con el texto de
la ficha. Abasto no tiene ninguna de estas rutas: su tarjeta «Guardar» la aprieta la persona desde la web.
"""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api import planes
from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa
from abasto_api.compras import proveedor_confirma
from abasto_api.compras import proveedores as servicio
from abasto_api.controles import dependencias_de_empresa
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.respuestas import respuesta_creada
from abasto_api.revision_fila import ModeloEditable, RespuestaEditable, etag_de, exigir_if_match
from abasto_motor.frecuencia import Frecuencia

enrutador = APIRouter(prefix="/proveedores", tags=["proveedores"])


async def proveedor_existente(proveedor_id: UUID, solicitud: Request) -> None:
    """404 `NO_ENCONTRADO` si el proveedor no existe en la empresa o está borrado (lo ajeno se ve igual que lo inexistente)."""
    async with abrir_transaccion(solicitud, solicitud.state.contexto_solicitud) as sesion:
        await servicio.proveedor(sesion, proveedor_id)


_VER = dependencias_de_empresa(Accion.PROVEEDORES_VER, existencia=proveedor_existente)
_EDITAR = dependencias_de_empresa(Accion.PROVEEDORES_EDITAR, existencia=proveedor_existente)
_CREAR = dependencias_de_empresa(Accion.PROVEEDORES_EDITAR)
_control_crear = con_idempotencia(contexto_de_empresa)


class FaltanteSalida(BaseModel):
    campo: str
    importancia: Literal["necesario", "util"]
    texto: str


class FrecuenciaSalida(BaseModel):
    """Lo que calculó el motor (`abasto_motor.frecuencia`); la pantalla y Abasto solo lo muestran."""

    estado: Literal["ok", "falta_costo_pedir", "sin_compras", "sin_actual"]
    revision_optima_dias_habiles: float | None
    revision_libro_dias_habiles: float | None
    revision_actual_dias_habiles: float | None
    pedidos_al_anio_optimo: float | None
    costo_anual_actual_clp: float | None
    costo_anual_optimo_clp: float | None
    ahorro_anual_clp: float | None
    valor_anual_clp: float
    costo_pedir_clp: float | None
    ciclo_minimo_dias_habiles: float | None
    formula: str
    formula_con_numeros: str
    vida_util_limita: bool = False
    """Con sus días de pedido no se alcanza a pedir dentro de la mitad de la vida útil de sus perecibles."""
    provisional: bool = False
    """El valor anual sale sobre todo de productos con poca historia de ventas (menos de 1 mes, o en rojo)."""
    aviso: str = servicio.TEXTO_PROXIMO_CALCULO


class ProductoDeProveedor(BaseModel):
    producto_id: UUID
    revision: int
    codigo: str
    nombre: str
    moq: float | None
    multiplo: float | None
    es_principal: bool


class FichaProveedor(ModeloEditable):
    id: UUID
    codigo: str
    nombre: str
    rut: str | None = None
    """Opcional; sale en las OC «para tu sistema»."""
    contacto_nombre: str | None
    contacto_telefono: str | None
    correo_pedidos: str | None
    canal_pedido: Literal["correo", "whatsapp", "portal"]
    whatsapp_pedidos: str | None
    portal_url: str | None
    portal_disponible: bool
    plazo_declarado_dias_corridos: int
    dias_pedido: list[int] | None
    dias_despacho: list[int] | None
    cada_dias_habiles: float | None
    monto_minimo_clp: float
    moq_defecto: float
    multiplo_defecto: float
    forma_envio: Literal["despacho", "retiro"] | None
    costo_pedir_clp: float | None
    es_importado: bool
    faltantes: list[FaltanteSalida]
    completo_pct: int
    en_plan: bool
    """En Gratis, solo los 10 proveedores de mayor compra tienen frecuencia óptima y ayuda de Abasto."""
    aviso_plan: str | None
    frecuencia: FrecuenciaSalida | None
    productos: list[ProductoDeProveedor]
    ayuda_costo_pedir: str = servicio.TEXTO_COSTO_PEDIR
    aviso: str | None = None
    """Lo que la persona debe saber de lo que acaba de hacer (p. ej. un producto que quedó sin principal)."""


def frecuencia_salida(fr: Frecuencia | None) -> FrecuenciaSalida | None:
    if fr is None:
        return None
    return FrecuenciaSalida.model_validate(
        {c: getattr(fr, c) for c in FrecuenciaSalida.model_fields if c != "aviso" and hasattr(fr, c)}
    )


async def armar_ficha(sesion: AsyncSession, proveedor_id: UUID, aviso: str | None = None) -> FichaProveedor:
    p = await servicio.proveedor(sesion, proveedor_id)
    lista = servicio.faltantes(p)
    optimizados = await servicio.optimizados(sesion)
    en_plan = optimizados is None or proveedor_id in optimizados
    aviso_plan = None
    if not en_plan:
        tope = await planes.limite(sesion, planes.ClaveLimite.LIMITE_PROVEEDORES)
        aviso_plan = servicio.texto_fuera_del_plan(int(tope or 0))
    frecuencia = (await servicio.frecuencias(sesion, proveedor_id)).get(proveedor_id) if en_plan else None
    return FichaProveedor(
        id=p["id"],
        revision=p["revision"],
        codigo=p["codigo"],
        nombre=p["nombre"],
        rut=p["rut"],
        contacto_nombre=p["contacto_nombre"],
        contacto_telefono=p["contacto_telefono"],
        correo_pedidos=p["correo_pedidos"],
        canal_pedido=p["canal_pedido"],
        whatsapp_pedidos=p["whatsapp_pedidos"],
        portal_url=p["portal_url"],
        portal_disponible=await proveedor_confirma.portal_disponible(sesion),
        plazo_declarado_dias_corridos=p["plazo_declarado_dias_corridos"],
        dias_pedido=list(p["dias_pedido"]) if p["dias_pedido"] else None,
        dias_despacho=list(p["dias_despacho"]) if p["dias_despacho"] else None,
        cada_dias_habiles=float(p["cada_dias_habiles"]) if p["cada_dias_habiles"] is not None else None,
        monto_minimo_clp=float(p["monto_minimo_clp"]),
        moq_defecto=float(p["moq_defecto"]),
        multiplo_defecto=float(p["multiplo_defecto"]),
        forma_envio=p["forma_envio"],
        costo_pedir_clp=float(p["costo_flete_clp"]) if p["costo_flete_clp"] is not None else None,
        es_importado=p["es_importado"],
        faltantes=[FaltanteSalida(campo=f.campo, importancia=f.importancia, texto=f.texto) for f in lista],
        completo_pct=servicio.completo_pct(lista),
        en_plan=en_plan,
        aviso_plan=aviso_plan,
        frecuencia=frecuencia_salida(frecuencia),
        productos=[ProductoDeProveedor.model_validate(x) for x in await servicio.productos(sesion, proveedor_id)],
        aviso=aviso,
    )


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


@enrutador.post("", response_model=FichaProveedor, status_code=201, response_class=RespuestaEditable, dependencies=_CREAR)
async def crear(
    solicitud: Request, _clave: Annotated[ClaveRegistrada, Depends(_control_crear)], cuerpo: servicio.NuevoProveedor
) -> JSONResponse:
    """Crea un proveedor como una fila de la planilla de proveedores (código, nombre, plazo y los datos de la ficha, con el
    costo de pedir). Pasar el límite del plan no lo detiene: la ficha trae `en_plan` y `aviso_plan`."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        proveedor_id = await servicio.crear(sesion, cuerpo)
        ficha = await armar_ficha(sesion, proveedor_id)
    respuesta = respuesta_creada(ficha, f"/api/v1/proveedores/{ficha.id}/ficha")
    respuesta.headers["ETag"] = etag_de(ficha.revision)
    return respuesta


@enrutador.get(
    "/{proveedor_id}/ficha", response_model=FichaProveedor, status_code=200, response_class=RespuestaEditable, dependencies=_VER
)
async def ver_ficha(solicitud: Request, proveedor_id: UUID) -> FichaProveedor:
    """Todos los datos, lo que falta, la frecuencia óptima (si hay costo de pedir) y los productos que provee."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await armar_ficha(sesion, proveedor_id)


@enrutador.patch(
    "/{proveedor_id}", response_model=FichaProveedor, status_code=200, response_class=RespuestaEditable, dependencies=_EDITAR
)
async def cambiar(
    solicitud: Request,
    proveedor_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    cuerpo: servicio.CambioProveedor,
) -> FichaProveedor:
    """Cambia los datos de la ficha; `origen` dice si fue la persona o una propuesta de Abasto que ella confirmó."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await servicio.cambiar(sesion, proveedor_id, revision, cuerpo)
        return await armar_ficha(sesion, proveedor_id)


@enrutador.post(
    "/{proveedor_id}/frecuencia/aceptar",
    response_model=FichaProveedor,
    status_code=200,
    response_class=RespuestaEditable,
    dependencies=_EDITAR,
)
async def aceptar_frecuencia(
    solicitud: Request, proveedor_id: UUID, revision: Annotated[int, Depends(exigir_if_match)]
) -> FichaProveedor:
    """«Usar esta frecuencia»: guarda la frecuencia óptima como cada cuántos días hábiles se le pide."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await servicio.aceptar_frecuencia(sesion, proveedor_id, revision)
        return await armar_ficha(sesion, proveedor_id, servicio.TEXTO_PROXIMO_CALCULO)


@enrutador.patch(
    "/{proveedor_id}/productos/{producto_id}",
    response_model=FichaProveedor,
    status_code=200,
    response_class=RespuestaEditable,
    dependencies=_EDITAR,
)
async def cambiar_producto(
    solicitud: Request,
    proveedor_id: UUID,
    producto_id: UUID,
    revision: Annotated[int, Depends(exigir_if_match)],
    cuerpo: servicio.CambioProducto,
) -> FichaProveedor:
    """MOQ, múltiplo o principal; `If-Match` lleva la revisión de la fila del producto en este proveedor."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await servicio.cambiar_producto(sesion, proveedor_id, producto_id, revision, cuerpo)
        return await armar_ficha(sesion, proveedor_id)


@enrutador.post(
    "/{proveedor_id}/productos",
    response_model=FichaProveedor,
    status_code=200,
    response_class=RespuestaEditable,
    dependencies=_EDITAR,
)
async def asociar_producto(solicitud: Request, proveedor_id: UUID, cuerpo: servicio.NuevoProducto) -> FichaProveedor:
    """Agrega un producto que ya existe a los que provee este proveedor."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await servicio.asociar_producto(sesion, proveedor_id, cuerpo)
        return await armar_ficha(sesion, proveedor_id)


@enrutador.post(
    "/{proveedor_id}/productos/{producto_id}/quitar",
    response_model=FichaProveedor,
    status_code=200,
    response_class=RespuestaEditable,
    dependencies=_EDITAR,
)
async def quitar_producto(solicitud: Request, proveedor_id: UUID, producto_id: UUID) -> FichaProveedor:
    """Lo quita de los que provee (borrado lógico). Si era su principal, el producto queda sin principal y se avisa."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        aviso = await servicio.quitar_producto(sesion, proveedor_id, producto_id)
        return await armar_ficha(sesion, proveedor_id, aviso)
