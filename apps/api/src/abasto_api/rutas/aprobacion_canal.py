"""Rutas de la aprobación por canal (05 §3.15.2): configuración del dueño, respuesta por enlace y bandeja local de WhatsApp.

- `GET/PUT /abastin/aprobacion`: canal, aprobadores, monto máximo, días y hora. Ver: `productos.ver`; cambiar: `empresa.editar`.
- `POST /abastin/aprobacion/enlace` con `{token}` en el cuerpo: qué propuesta trae el enlace (sin aprobar nada). El token
  no va en la ruta, para que no quede en registros de acceso ni de proxies.
- `POST /abastin/aprobacion/responder`: «dale» o «no» con el token. Exige la sesión de la persona y `ordenes_compra.aprobar`,
  igual que el botón; «dale» además exige la marca `confirmacion = "dale"`. El enlace es de un solo uso y vence.
- `GET /abastin/matutino`: el resumen matutino de lo que conviene pedir (tarjeta de Inicio). Ver: `productos.ver`.
- `GET /dev/whatsapp`: los mensajes simulados de la persona en su empresa. Solo existe en el ambiente local (404 en los demás).
"""

from collections.abc import Sequence
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from abasto_api.abastin import matutino
from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.autenticacion.reautenticacion import verificar_reautenticacion_con_codigo
from abasto_api.canales import entrega
from abasto_api.canales.mensajeria import CanalMensajeria, CanalNoDisponible, WhatsAppSimulado, crear_canal_whatsapp
from abasto_api.compras import aprobacion, comprador
from abasto_api.compras.proveedor_confirma import AvisoDueno
from abasto_api.controles import dependencias_de_empresa
from abasto_api.correo.dependencias import adaptador_de_correo
from abasto_api.correo.opciones import WEB_URL_DEFECTO, opciones_de_correo
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.permisos import Accion
from abasto_api.revision_fila import exigir_if_match
from abasto_api.rutas.comprador import EnvioSalida, _responder_envio

enrutador = APIRouter(tags=["comprador digital"])

TEXTO_RECHAZADA = "Listo, descarté la OC N° {numero}. No se envía nada al proveedor."


class PersonaAprobadora(BaseModel):
    id: UUID
    nombre: str


class ConfigAprobacionSalida(BaseModel):
    canal: Literal["app", "correo", "whatsapp", "teams"]
    aprobadores: list[UUID] | None
    """Nula = todas las personas con permiso de aprobar."""
    monto_maximo_clp: float | None
    dias: list[int]
    hora: int | None
    personas: list[PersonaAprobadora]
    canales_permitidos: list[str]
    """Los que el plan deja elegir: Gratis, prueba y «1 sucursal» solo `app`; Premium y Corporativo, todos."""
    whatsapp_simulado: bool
    """`True` en local: el canal WhatsApp escribe en la bandeja `/dev/whatsapp` en vez de enviar."""
    revision: int
    """La del `If-Match` de `PUT /abastin/aprobacion`."""


class ConfigAprobacionEntrada(ModeloEntrada):
    canal: Literal["app", "correo", "whatsapp", "teams"]
    aprobadores: list[UUID] | None = None
    monto_maximo_clp: Annotated[Decimal | None, Field(gt=0, le=Decimal("999999999999"))] = None
    dias: Annotated[list[Annotated[int, Field(ge=1, le=7)]], Field(min_length=1, max_length=7)]
    hora: Annotated[int | None, Field(ge=0, le=23)]


class EnlaceSalida(BaseModel):
    orden_id: UUID
    numero: int
    proveedor: str
    monto_texto: str


class RespuestaEntrada(ModeloEntrada):
    token: Annotated[str, Field(min_length=20, max_length=100)]
    respuesta: Annotated[str, Field(min_length=1, max_length=10)]
    confirmacion: Literal["dale"] | None = None
    """«dale» exige la misma marca que el botón «Dale, aprobar y enviar»."""
    canal: Literal["correo", "whatsapp", "teams"] = "correo"


class RespuestaSalida(BaseModel):
    resultado: Literal["aprobada", "rechazada"]
    numero: int
    estado_envio: comprador.EstadoEnvio | None
    mensaje: str


class MensajeWhatsApp(BaseModel):
    id: str
    creado_en: str
    nombre: str
    texto: str
    enlace: str
    token: str
    canal: str = "whatsapp"


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def _ambiente(solicitud: Request) -> str:
    return str(solicitud.app.state.config.ambiente)


def web_url_base(solicitud: Request) -> str:
    try:
        return opciones_de_correo(solicitud.app.state.config).web_url_base
    except Exception:  # noqa: BLE001 -- sin opciones de correo el enlace usa la web por defecto
        return WEB_URL_DEFECTO


def canal_whatsapp(solicitud: Request) -> CanalMensajeria | None:
    try:
        return crear_canal_whatsapp(_ambiente(solicitud))
    except CanalNoDisponible:
        return None


async def entregar_avisos(solicitud: Request, avisos: tuple[aprobacion.Aviso, ...], empresa_id: UUID | None) -> int:
    """Después de confirmar: manda los avisos de una revisión manual por su canal."""
    if not avisos or empresa_id is None:
        return 0
    return await entrega.entregar(
        avisos, empresa_id, web_url_base(solicitud), adaptador_de_correo(solicitud), canal_whatsapp(solicitud)
    )


async def entregar_al_dueno(solicitud: Request, avisos: Sequence[AvisoDueno], empresa_id: UUID | None) -> int:
    """Después de confirmar: los avisos de Abastín al dueño sobre sus OC, por su canal."""
    if not avisos or empresa_id is None:
        return 0
    return await entrega.entregar_al_dueno(
        avisos, empresa_id, web_url_base(solicitud), adaptador_de_correo(solicitud), canal_whatsapp(solicitud)
    )


async def _salida(solicitud: Request, config: aprobacion.ConfigAprobacion) -> ConfigAprobacionSalida:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        personas = await aprobacion.personas_que_aprueban(sesion)
        permitidos = await aprobacion.canales_permitidos(sesion)
    return ConfigAprobacionSalida(
        canal=config.canal,
        aprobadores=None if config.aprobadores is None else list(config.aprobadores),
        monto_maximo_clp=None if config.monto_maximo_clp is None else float(config.monto_maximo_clp),
        dias=list(config.dias),
        hora=config.hora,
        personas=[PersonaAprobadora(id=p.id, nombre=p.nombre) for p in personas],
        canales_permitidos=list(permitidos),
        whatsapp_simulado=_ambiente(solicitud) == "local",
        revision=config.revision,
    )


@enrutador.get(
    "/abastin/aprobacion", response_model=ConfigAprobacionSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER)
)
async def ver_configuracion(solicitud: Request) -> ConfigAprobacionSalida:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        config = await aprobacion.leer(sesion)
    return await _salida(solicitud, config)


def _como_conjunto(aprobadores: Sequence[UUID] | None) -> frozenset[UUID] | None:
    """`None` es «todos los que aprueban»; una lista, esas personas sin importar el orden."""
    return None if aprobadores is None else frozenset(aprobadores)


@enrutador.put(
    "/abastin/aprobacion", response_model=ConfigAprobacionSalida, dependencies=dependencias_de_empresa(Accion.EMPRESA_EDITAR)
)
async def guardar_configuracion(
    solicitud: Request, cuerpo: ConfigAprobacionEntrada, revision: Annotated[int, Depends(exigir_if_match)]
) -> ConfigAprobacionSalida:
    """El dueño elige canal, aprobadores, monto máximo, días y hora; `If-Match` con la `revision` que vio (412 si cambió).

    Cambiar el canal, el monto máximo o quiénes aprueban (sumar a otra persona, sacar al dueño o volver a «todos») es una acción
    delicada (B10; revisión de seguridad A5): pide el código de la segunda clave (o la contraseña de quien no la tiene ni la
    necesita) de hace `reautenticacion_vigencia_minutos` o menos. Los días y la hora de la revisión no la piden.
    """
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        antes = await aprobacion.leer(sesion)
        if (
            antes.canal != cuerpo.canal
            or antes.monto_maximo_clp != cuerpo.monto_maximo_clp
            or _como_conjunto(antes.aprobadores) != _como_conjunto(cuerpo.aprobadores)
        ):
            verificar_reautenticacion_con_codigo(
                _identidad(solicitud),
                claves.reautenticacion_vigencia_minutos,
                bool(getattr(solicitud.app.state.config, "segunda_clave_obligatoria", False)),
            )
        config = await aprobacion.guardar(
            sesion,
            canal=cuerpo.canal,
            aprobadores=cuerpo.aprobadores,
            monto_maximo_clp=cuerpo.monto_maximo_clp,
            dias=cuerpo.dias,
            hora=cuerpo.hora,
            revision=revision,
        )
    return await _salida(solicitud, config)


class EnlaceEntrada(ModeloEntrada):
    token: Annotated[str, Field(min_length=20, max_length=100)]


@enrutador.post(
    "/abastin/aprobacion/enlace",
    response_model=EnlaceSalida,
    dependencies=dependencias_de_empresa(Accion.ORDENES_COMPRA_APROBAR),
)
async def ver_enlace(solicitud: Request, cuerpo: EnlaceEntrada) -> EnlaceSalida:
    """Solo lee: el token va en el cuerpo, no en la ruta."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        enlace = await aprobacion.buscar_enlace(sesion, cuerpo.token, identidad.usuario_id)
    return EnlaceSalida(**enlace.__dict__)


@enrutador.post(
    "/abastin/aprobacion/responder",
    response_model=RespuestaSalida,
    dependencies=dependencias_de_empresa(Accion.ORDENES_COMPRA_APROBAR),
)
async def responder(solicitud: Request, cuerpo: RespuestaEntrada) -> RespuestaSalida:
    palabra = cuerpo.respuesta.strip().lower()
    if palabra in aprobacion.RESPUESTAS_SI and cuerpo.confirmacion != "dale":
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Para aprobar falta la confirmación «dale».")
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        resultado, envio, enlace = await aprobacion.responder(sesion, cuerpo.token, palabra, identidad.usuario_id, cuerpo.canal)
    if envio is None:
        return RespuestaSalida(
            resultado=resultado, numero=enlace.numero, estado_envio=None, mensaje=TEXTO_RECHAZADA.format(numero=enlace.numero)
        )
    salida: EnvioSalida = await _responder_envio(solicitud, identidad, envio)
    return RespuestaSalida(resultado=resultado, numero=salida.numero, estado_envio=salida.estado, mensaje=salida.mensaje)


class DestacadoSalida(BaseModel):
    codigo: str
    descripcion: str
    cantidad: float
    proveedor: str
    dias_para_agotar: float | None
    riesgo_de_quiebre: bool
    porque: str | None


class MatutinoSalida(BaseModel):
    ordenes: int
    total_clp: float
    proveedores: list[str]
    destacados: list[DestacadoSalida]
    texto: str
    """El mismo resumen que llega por el canal: números del motor, sin el modelo."""
    ahorro: str | None = None
    """Los lunes, la línea de lo que habrías ahorrado (ya va también en `texto`), si la prueba con el pasado está en caché."""
    canal: Literal["app", "correo", "whatsapp", "teams"]
    hora: int | None
    revisado_en: str | None


@enrutador.get("/abastin/matutino", response_model=MatutinoSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def ver_matutino(solicitud: Request) -> MatutinoSalida:
    """La tarjeta de Inicio: lo que conviene pedir hoy según la última revisión de Abastín (decisión del 18-11-2026)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        resumen = await matutino.armar(sesion)
        config = await aprobacion.leer(sesion)
    return MatutinoSalida(
        ordenes=resumen.ordenes,
        total_clp=float(resumen.total_clp),
        proveedores=list(resumen.proveedores),
        destacados=[
            DestacadoSalida(
                codigo=d.codigo,
                descripcion=d.descripcion,
                cantidad=float(d.cantidad),
                proveedor=d.proveedor,
                dias_para_agotar=None if d.dias_para_agotar is None else float(d.dias_para_agotar),
                riesgo_de_quiebre=d.riesgo_de_quiebre,
                porque=d.porque,
            )
            for d in resumen.destacados
        ],
        texto=matutino.texto(resumen),
        ahorro=resumen.ahorro,
        canal=config.canal,
        hora=config.hora,
        revisado_en=None if config.ultima_en is None else config.ultima_en.isoformat(),
    )


@enrutador.get("/dev/whatsapp", response_model=list[MensajeWhatsApp], dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA))
async def bandeja_whatsapp(solicitud: Request) -> list[MensajeWhatsApp]:
    """Solo en local: lo que «WhatsApp» le mandó a esta persona en esta empresa y a los proveedores de la empresa."""
    if _ambiente(solicitud) != "local":
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    identidad = _identidad(solicitud)
    empresa_id = identidad.contexto.empresa_id
    if empresa_id is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    canal = crear_canal_whatsapp("local")
    assert isinstance(canal, WhatsAppSimulado)  # en local siempre es el simulado
    return [
        MensajeWhatsApp(
            id=m["id"],
            creado_en=m["creado_en"],
            nombre=m["nombre"],
            texto=m["texto"],
            enlace=m["enlace"],
            token=m["enlace"].rsplit("/", 1)[-1],
            canal=m.get("canal", "whatsapp"),
        )
        for m in sorted(
            [*canal.leer(empresa_id, identidad.usuario_id), *canal.leer(empresa_id, UUID(int=0))],
            key=lambda m: m["creado_en"],
            reverse=True,
        )
    ]
