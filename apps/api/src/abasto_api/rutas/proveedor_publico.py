"""Rutas del canal de pedido y de la confirmación del proveedor (decisión del fundador del 18-11-2026).

Públicas (token), en la lista cerrada de `RUTAS_PUBLICAS` + `registrar_ruta_publica_con_token` (07 RF-API-002.CA1). El token
va en el cuerpo, nunca en la URL de la API, y es su único control:

- `POST /proveedor/pedido/consultar`: lo que ve el proveedor (lo mismo que la OC que recibió).
- `POST /proveedor/pedido/confirmar`: confirma la fecha de entrega o propone otra. Una vez.
- `POST /proveedor/pedido/despachar`: marca «despachado» después de confirmar. Una vez.

De empresa, con permiso de la matriz:

- `GET /ordenes/{id}/csv` (`productos.ver`): la lista para cargar en el portal del proveedor.
- `POST /ordenes/{id}/portal_cargado` (`ordenes_compra.enviar`): «Ya lo cargué»; la OC pasa a `enviada` por portal.

Las públicas cuentan por IP (`tasa_enlace_proveedor_por_minuto`) y por enlace (`tasa_enlace_proveedor_token_por_minuto`).
"""

import hashlib
from collections.abc import Sequence
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, registrar_ruta_publica_con_token
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, sesion_de_empresa
from abasto_api.canales import plantillas
from abasto_api.canales.mensajeria import nuevo_mensaje
from abasto_api.compras import enlace_proveedor, proveedor_confirma
from abasto_api.compras.enlace_proveedor import Enlace, EnlaceInvalido
from abasto_api.compras.proveedor_confirma import AvisoDueno
from abasto_api.compras.servicio import hoy
from abasto_api.controles import dependencias_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.ip_cliente import ip_del_cliente
from abasto_api.permisos import Accion
from abasto_api.registros import obtener_registrador
from abasto_api.rutas.aprobacion_canal import canal_whatsapp, entregar_al_dueno, web_url_base
from abasto_api.solicitud import solicitud_o_nueva

enrutador = APIRouter(tags=["proveedor"])

RUTA_CONSULTAR = "/api/v1/proveedor/pedido/consultar"
RUTA_CONFIRMAR = "/api/v1/proveedor/pedido/confirmar"
RUTA_DESPACHAR = "/api/v1/proveedor/pedido/despachar"
for _ruta in (RUTA_CONSULTAR, RUTA_CONFIRMAR, RUTA_DESPACHAR):
    registrar_ruta_publica_con_token("POST", _ruta)

CLAVE_TASA_POR_IP = "tasa_enlace_proveedor_por_minuto"
"""Consultas al enlace público por IP y minuto (`configuracion_plataforma`, 06 RF-SEG-017; revisión `f7b9d1e3a5c6`)."""
CLAVE_TASA_POR_TOKEN = "tasa_enlace_proveedor_token_por_minuto"
"""Consultas por enlace (token) y minuto: un enlace filtrado no sirve para martillar la API."""

PROVEEDOR_SIN_USUARIO = UUID(int=0)
"""El «usuario» de un mensaje simulado a un proveedor: el proveedor no tiene cuenta."""


class TokenEntrada(ModeloEntrada):
    token: Annotated[str, Field(min_length=40, max_length=200, pattern=r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")]


class ConfirmarEntrada(TokenEntrada):
    fecha_entrega: date


class LineaPedido(BaseModel):
    codigo: str
    descripcion: str
    unidad: str
    cantidad: float


class PedidoProveedor(BaseModel):
    """Solo lo que ya trae la OC que recibió el proveedor: sin ids, correos, montos ni datos de otras OC."""

    numero: int
    empresa: str
    sucursal: str
    fecha_envio: date | None
    fecha_esperada: date | None
    fecha_entrega: date | None
    estado_proveedor: Literal["confirmada", "en_camino"] | None
    puede_confirmar: bool
    puede_despachar: bool
    lineas: list[LineaPedido]


class AccionProveedorSalida(BaseModel):
    mensaje: str
    pedido: PedidoProveedor


def _clave(solicitud: Request) -> bytes:
    return enlace_proveedor.clave_de(solicitud.app.state.config.clave_enlaces_proveedor)


async def _limitar(solicitud: Request, token: str | None) -> None:
    """Cuenta la petición por IP y, si viene, por token (huella SHA-256, el token no queda en memoria) o responde 429. Los
    topes son claves `tasa_*` de `configuracion_plataforma`: el fundador los cambia sin código."""
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    limitador = solicitud.app.state.limitador
    if token is None:
        limitador.consumir(claves.limite(CLAVE_TASA_POR_IP), ip_del_cliente(solicitud))
    else:
        limitador.consumir(claves.limite(CLAVE_TASA_POR_TOKEN), hashlib.sha256(token.encode()).hexdigest())


async def _enlace(solicitud: Request, token: str) -> Enlace:
    """Primero el tope por IP; el tope por token se cuenta solo con la firma ya verificada: un token inventado no deja un
    contador propio en memoria (revisión 12-12-2026 #18)."""
    await _limitar(solicitud, None)
    try:
        enlace = enlace_proveedor.verificar(_clave(solicitud), token)
    except EnlaceInvalido:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje=proveedor_confirma.TEXTO_ENLACE_NO_SIRVE) from None
    await _limitar(solicitud, token)
    return enlace


def _contexto(enlace: Enlace) -> ContextoC7:
    """El de la empresa que firmó el enlace, con rol `sistema`: nadie inició sesión. La RLS sigue aislando la empresa."""
    return ContextoC7(
        empresa_id=enlace.empresa_id,
        usuario_id=None,
        rol=RolContexto.SISTEMA,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
        actor_tipo=ActorTipo.SISTEMA,
        solicitud_id=solicitud_o_nueva(),
    )


def _salida(p: proveedor_confirma.PedidoPublico) -> PedidoProveedor:
    return PedidoProveedor(
        numero=p.numero,
        empresa=p.empresa,
        sucursal=p.sucursal,
        fecha_envio=p.fecha_envio,
        fecha_esperada=p.fecha_esperada,
        fecha_entrega=p.fecha_entrega,
        estado_proveedor=p.estado_proveedor,  # type: ignore[arg-type]
        puede_confirmar=p.puede_confirmar,
        puede_despachar=p.puede_despachar,
        lineas=[
            LineaPedido(codigo=x.codigo, descripcion=x.descripcion, unidad=x.unidad, cantidad=float(x.cantidad)) for x in p.lineas
        ],
    )


@enrutador.post(RUTA_CONSULTAR.removeprefix("/api/v1"), response_model=PedidoProveedor)
async def consultar(solicitud: Request, cuerpo: TokenEntrada) -> PedidoProveedor:
    enlace = await _enlace(solicitud, cuerpo.token)
    async with sesion_de_empresa(solicitud.app.state.motores.api, _contexto(enlace)) as sesion:
        return _salida(await proveedor_confirma.consultar(sesion, enlace))


async def _avisar(solicitud: Request, empresa_id: UUID, avisos: Sequence[AvisoDueno]) -> None:
    await entregar_al_dueno(solicitud, avisos, empresa_id)


@enrutador.post(RUTA_CONFIRMAR.removeprefix("/api/v1"), response_model=AccionProveedorSalida)
async def confirmar(solicitud: Request, cuerpo: ConfirmarEntrada) -> AccionProveedorSalida:
    enlace = await _enlace(solicitud, cuerpo.token)
    async with sesion_de_empresa(solicitud.app.state.motores.api, _contexto(enlace)) as sesion:
        novedad = await proveedor_confirma.confirmar(sesion, enlace, cuerpo.fecha_entrega, hoy())
        avisos = await proveedor_confirma.avisos_al_dueno(
            sesion, novedad.orden_id, f"Abasto: {novedad.proveedor} confirmó la OC N° {novedad.numero}", novedad.texto
        )
        pedido = await proveedor_confirma.consultar(sesion, enlace)
    await _avisar(solicitud, enlace.empresa_id, avisos)
    fecha = enlace_proveedor.fecha_texto(cuerpo.fecha_entrega)
    return AccionProveedorSalida(mensaje=f"Gracias. Le avisamos al cliente que entregas el {fecha}.", pedido=_salida(pedido))


@enrutador.post(RUTA_DESPACHAR.removeprefix("/api/v1"), response_model=AccionProveedorSalida)
async def despachar(solicitud: Request, cuerpo: TokenEntrada) -> AccionProveedorSalida:
    enlace = await _enlace(solicitud, cuerpo.token)
    async with sesion_de_empresa(solicitud.app.state.motores.api, _contexto(enlace)) as sesion:
        novedad = await proveedor_confirma.despachar(sesion, enlace)
        avisos = await proveedor_confirma.avisos_al_dueno(
            sesion, novedad.orden_id, f"Abasto: la OC N° {novedad.numero} va en camino", novedad.texto
        )
        pedido = await proveedor_confirma.consultar(sesion, enlace)
    await _avisar(solicitud, enlace.empresa_id, avisos)
    return AccionProveedorSalida(mensaje="Listo, le avisamos al cliente que el pedido va en camino.", pedido=_salida(pedido))


# ----------------------------------------------------------------------------------------- envío por WhatsApp y por portal


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def detalle_whatsapp(lineas: Sequence[object]) -> str:
    return "; ".join(f"{x.codigo} {x.descripcion}: {format(x.cantidad.normalize(), 'f')} {x.unidad_base}" for x in lineas)  # type: ignore[attr-defined]


def texto_whatsapp(datos: proveedor_confirma.DatosEnvio, lineas: Sequence[object], url: str) -> str:
    detalle = detalle_whatsapp(lineas)
    return (
        f"Hola {datos.proveedor}, {datos.empresa} te envía la orden de compra N° {datos.numero} para despachar a "
        f"{datos.sucursal}: {detalle}. Confirma la fecha de entrega y avisa cuando despaches aquí: {url}"
    )


async def enviar_por_whatsapp(solicitud: Request, identidad: ContextoSolicitud, orden_id: UUID) -> bool:
    """La OC aprobada sale por WhatsApp con el enlace de confirmación y, solo si salió, queda `enviada` por WhatsApp.

    Devuelve si salió. Si el canal falla, la OC sigue `aprobada` y quien aprobó recibe el aviso de que no salió.

    En local va a la bandeja `/dev/whatsapp`; en la nube, por WhatsApp Cloud al número del proveedor (`whatsapp_cloud.py`).
    """
    empresa_id = identidad.contexto.empresa_id
    if empresa_id is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    canal = canal_whatsapp(solicitud)
    if canal is None:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="WhatsApp todavía no está disponible en este ambiente.")
    token, enlace = enlace_proveedor.emitir(_clave(solicitud), empresa_id, orden_id)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        datos = await proveedor_confirma.datos_de_envio(sesion, orden_id)
        if datos is None or datos.whatsapp is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        lineas = await proveedor_confirma.lineas_para_portal(sesion, orden_id)
        await proveedor_confirma.guardar_enlace(sesion, enlace)
    url = enlace_proveedor.url_de(web_url_base(solicitud), token)
    try:
        await canal.enviar(
            nuevo_mensaje(
                empresa_id,
                PROVEEDOR_SIN_USUARIO,
                datos.proveedor,
                texto_whatsapp(datos, lineas, url),
                url,
                orden_id,
                destino=datos.whatsapp,
                plantilla=plantillas.OC_PROVEEDOR.nombre,
                variables=(
                    datos.proveedor,
                    datos.empresa,
                    str(datos.numero),
                    datos.sucursal,
                    detalle_whatsapp(lineas),
                    url,
                ),
            )
        )
    except Exception as error:  # noqa: BLE001 -- cualquier falla del canal: la OC sigue aprobada y la persona lo sabe
        # Revisión 12-12-2026 #17: antes la OC ya quedaba `enviada` y la persona leía «se la mandé» aunque Meta lo rechazara.
        obtener_registrador("api").error(
            f"no salió el WhatsApp al proveedor ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
        )
        return False
    # Recién con el mensaje afuera la OC pasa a `enviada` y su saldo cuenta como en camino.
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await proveedor_confirma.marcar_enviada_por(sesion, orden_id, "whatsapp", identidad.usuario_id)
    return True


async def avisar_portal(solicitud: Request, identidad: ContextoSolicitud, orden_id: UUID) -> str:
    """«Carga este pedido en el portal de X»: por el canal del dueño. La OC queda `aprobada` hasta «Ya lo cargué»."""
    async with abrir_transaccion(solicitud, identidad) as sesion:
        datos = await proveedor_confirma.datos_de_envio(sesion, orden_id)
        if datos is None or datos.portal_url is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        avisos = await proveedor_confirma.avisos_al_dueno(
            sesion,
            orden_id,
            f"Abasto: carga la OC N° {datos.numero} en el portal de {datos.proveedor}",
            proveedor_confirma.texto_portal(datos.numero, datos.proveedor, datos.portal_url),
        )
    await entregar_al_dueno(solicitud, avisos, identidad.contexto.empresa_id)
    return datos.proveedor


@enrutador.get("/ordenes/{orden_id}/csv", dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def descargar_csv(solicitud: Request, orden_id: UUID) -> Response:
    """La lista para cargar en el portal del proveedor: código;descripción;unidad;cantidad."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        datos = await proveedor_confirma.datos_de_envio(sesion, orden_id)
        if datos is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        contenido = proveedor_confirma.csv_para_portal(await proveedor_confirma.lineas_para_portal(sesion, orden_id))
    return Response(
        contenido,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="orden_compra_{datos.numero}.csv"'},
    )


@enrutador.post(
    "/ordenes/{orden_id}/portal_cargado", status_code=204, dependencies=dependencias_de_empresa(Accion.ORDENES_COMPRA_ENVIAR)
)
async def portal_cargado(solicitud: Request, orden_id: UUID) -> None:
    """«Ya lo cargué»: la persona cargó la OC en el portal del proveedor; desde aquí su saldo cuenta como en camino."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await proveedor_confirma.exigir_portal_pendiente(sesion, orden_id)
        await proveedor_confirma.marcar_enviada_por(sesion, orden_id, "portal", identidad.usuario_id)
