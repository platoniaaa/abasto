"""Rutas de la aprobación por canal (05 §3.15.2): configuración del dueño, respuesta por enlace y bandeja local de WhatsApp.

- `GET/PUT /abastin/aprobacion`: canal, aprobadores, monto máximo, días y hora. Ver: `productos.ver`; cambiar: `empresa.editar`.
- `POST /abastin/aprobacion/enlace` con `{token}` en el cuerpo: qué propuesta trae el enlace (sin aprobar nada). El token
  no va en la ruta, para que no quede en registros de acceso ni de proxies.
- `POST /abastin/aprobacion/responder`: «dale» o «ahora no» con el token. Exige la sesión de la persona y que trabaje con OC
  (`ordenes_compra.editar`); «dale» además exige la marca `confirmacion = "dale"` y, si la persona no tiene
  `ordenes_compra.aprobar` (Comprador), solo pide el «dale» a un Administrador. «No» es «Ahora no»: no anula la orden (05
  RF-ABA-146 y 152). El enlace es de un solo uso y vence.
- `GET /abastin/matutino`: el resumen matutino y las preguntas de Abasto para la persona (tarjeta de Inicio). Ver:
  `productos.ver`.
- `GET/PUT /abastin/encargado`: el encargado de compras y su reemplazo (05 RF-ABA-150). Ver: `productos.ver`; cambiar:
  `empresa.editar`, con `If-Match` y reautenticación.
- `GET/PUT /abastin/mi_canal`: dónde le habla Abasto a la persona (05 RF-ABA-151). Cada persona, solo la suya.
- `GET /dev/whatsapp`: los mensajes simulados de la persona en su empresa. Solo existe en el ambiente local (404 en los demás).
"""

from collections.abc import Sequence
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.abastin import matutino
from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.autenticacion.reautenticacion import verificar_reautenticacion_con_codigo
from abasto_api.canales import entrega, preferencia
from abasto_api.canales.mensajeria import CanalMensajeria, CanalNoDisponible, WhatsAppSimulado, crear_canal_whatsapp
from abasto_api.compras import aprobacion, comprador, encargado, preguntas
from abasto_api.compras.proveedor_confirma import AvisoDueno
from abasto_api.controles import dependencias_de_empresa
from abasto_api.correo.dependencias import adaptador_de_correo
from abasto_api.correo.opciones import WEB_URL_DEFECTO, opciones_de_correo
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.permisos import Accion, actor_de, permitido
from abasto_api.revision_fila import exigir_if_match
from abasto_api.rutas.comprador import EnvioSalida, _responder_envio

enrutador = APIRouter(tags=["comprador digital"])

TEXTO_RECHAZADA = "Listo, descarté la OC N° {numero}. No se envía nada al proveedor."
"""Ya no sale por el enlace (el «no» es «Ahora no»); queda por compatibilidad del contrato."""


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
    aprueba: bool = True
    """Si quien abre el enlace aprueba las propuestas (permiso y aprobadores del dueño); si no, su «dale» pide el visto bueno."""
    envia: bool = True
    """Si «dale» sale al proveedor (plan con envío y proveedor sin portal); si no, solo queda aprobada."""


class RespuestaEntrada(ModeloEntrada):
    token: Annotated[str, Field(min_length=20, max_length=100)]
    respuesta: Annotated[str, Field(min_length=1, max_length=10)]
    confirmacion: Literal["dale"] | None = None
    """«dale» exige la misma marca que el botón «Dale, aprobar y enviar»."""
    canal: Literal["correo", "whatsapp", "teams"] = "correo"
    motivo: Literal["sin_plata", "pedido_por_fuera", "espero_precio", "otro"] | None = None
    """Con «Ahora no»: el motivo corto, opcional."""
    texto: Annotated[str | None, Field(max_length=140)] = None
    """Con «Ahora no»: «¿Algo más?», opcional (se guardan 140 caracteres, sin correos ni teléfonos)."""


class RespuestaSalida(BaseModel):
    resultado: Literal["aprobada", "rechazada", "pospuesta", "aprobacion_pedida"]
    """`rechazada` ya no sale por el enlace: el «no» es «Ahora no» (`pospuesta`)."""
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
    """Después de confirmar: los avisos de Abasto al dueño sobre sus OC, por su canal."""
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
    dependencies=dependencias_de_empresa(Accion.ORDENES_COMPRA_EDITAR),
)
async def ver_enlace(solicitud: Request, cuerpo: EnlaceEntrada) -> EnlaceSalida:
    """Solo lee: el token va en el cuerpo, no en la ruta."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        enlace = await aprobacion.buscar_enlace(sesion, cuerpo.token, identidad.usuario_id)
        aprueba = puede_aprobar(identidad) and await aprobacion.aprueba_propuestas(sesion, identidad.usuario_id)
        canal_proveedor = await preguntas.canal_proveedor_de(sesion, enlace.orden_id)
        envia = preguntas.envia(await preguntas.envia_al_proveedor(sesion), canal_proveedor)
    return EnlaceSalida(**enlace.__dict__, aprueba=aprueba, envia=envia)


def puede_aprobar(identidad: ContextoSolicitud) -> bool:
    """Si la persona tiene `ordenes_compra.aprobar`: si no, su «dale» solo pide la aprobación (05 RF-ABA-152)."""
    return permitido(Accion.ORDENES_COMPRA_APROBAR, actor_de(identidad.contexto))


@enrutador.post(
    "/abastin/aprobacion/responder",
    response_model=RespuestaSalida,
    dependencies=dependencias_de_empresa(Accion.ORDENES_COMPRA_EDITAR),
)
async def responder(solicitud: Request, cuerpo: RespuestaEntrada) -> RespuestaSalida:
    palabra = cuerpo.respuesta.strip().lower()
    if palabra in aprobacion.RESPUESTAS_SI and cuerpo.confirmacion != "dale":
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Para aprobar falta la confirmación «dale».")
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        resultado, envio, enlace = await aprobacion.responder(
            sesion,
            cuerpo.token,
            palabra,
            identidad.usuario_id,
            cuerpo.canal,
            puede_aprobar=puede_aprobar(identidad),
            motivo=cuerpo.motivo,
            texto_libre=cuerpo.texto,
        )
    if envio is None:
        mensaje = preguntas.TEXTO_PIDIO_APROBACION if resultado == "aprobacion_pedida" else preguntas.TEXTO_AHORA_NO
        return RespuestaSalida(resultado=resultado, numero=enlace.numero, estado_envio=None, mensaje=mensaje)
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


class PreguntaSalida(BaseModel):
    """«¿Envío la orden a X por $Y (n productos)?»: los números salen de la OC que armó el motor; el texto, de una plantilla."""

    pregunta_id: UUID
    orden_id: UUID
    revision: int
    """La de la orden: se devuelve al responder «dale»."""
    numero: int
    proveedor: str
    monto_clp: float
    productos: int
    texto: str
    dias_esperando: int
    puede_aprobar: bool
    """Si es falso, «Dale» solo pide el visto bueno de un Administrador."""
    envia: bool = True
    """Si «Dale» sale al proveedor; si es falso (plan sin envío o proveedor con portal), «Dale» solo la aprueba."""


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
    preguntas: list[PreguntaSalida] = []
    """Las preguntas de Abasto que esperan la respuesta de esta persona (05 RF-ABA-152); vacía si no es el encargado ni el
    reemplazo."""
    esperas: list[str] = []
    """«La orden a X espera tu respuesta hace N días» (05 RF-ABA-153)."""


@enrutador.get("/abastin/matutino", response_model=MatutinoSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def ver_matutino(solicitud: Request) -> MatutinoSalida:
    """La tarjeta de Inicio: lo que conviene pedir hoy según la última revisión de Abasto (decisión del 18-11-2026) y, desde
    «Abasto como compañero», las preguntas por orden para esta persona."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        resumen = await matutino.armar(sesion)
        config = await aprobacion.leer(sesion)
        abiertas, esperas = await preguntas.abiertas(sesion, identidad.usuario_id)
        aprueba = puede_aprobar(identidad) and await aprobacion.aprueba_propuestas(sesion, identidad.usuario_id)
        # «te avisa por …»: el canal de esta persona (05 RF-ABA-151), no el de la empresa.
        mi_canal = (await preferencia.canal_de_persona(sesion, identidad.usuario_id)).canal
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
        canal=mi_canal,
        hora=config.hora,
        revisado_en=None if config.ultima_en is None else config.ultima_en.isoformat(),
        preguntas=[
            PreguntaSalida(
                pregunta_id=p.pregunta_id,
                orden_id=p.orden_id,
                revision=p.revision,
                numero=p.numero,
                proveedor=p.proveedor,
                monto_clp=float(p.monto_clp),
                productos=p.productos,
                texto=p.texto,
                dias_esperando=p.dias_esperando,
                puede_aprobar=aprueba,
                envia=p.envia,
            )
            for p in abiertas
        ],
        esperas=esperas,
    )


# ------------------------------------------------------------------------- encargado de compras (05 RF-ABA-150)


class PersonaCompras(BaseModel):
    id: UUID
    nombre: str


class CandidatoCompras(PersonaCompras):
    rol: Literal["administrador", "comprador"]


class EncargadoSalida(BaseModel):
    principal: PersonaCompras | None
    reemplazo: PersonaCompras | None
    por_defecto: bool
    """`True` si nadie lo eligió: es quien creó la empresa (o el Administrador más antiguo)."""
    candidatos: list[CandidatoCompras]
    """Las personas activas con rol Administrador o Comprador."""
    revision: int
    """La del `If-Match` (compartida con `PUT /abastin/aprobacion`)."""


class EncargadoEntrada(ModeloEntrada):
    principal_id: UUID
    reemplazo_id: UUID | None = None


async def _encargado(sesion: AsyncSession) -> EncargadoSalida:
    destinatarios = await encargado.destinatarios_de_compras(sesion)
    candidatos = await encargado.miembros(sesion)
    return EncargadoSalida(
        principal=None
        if destinatarios is None
        else PersonaCompras(id=destinatarios.principal.id, nombre=destinatarios.principal.nombre),
        reemplazo=None
        if destinatarios is None or destinatarios.reemplazo is None
        else PersonaCompras(id=destinatarios.reemplazo.id, nombre=destinatarios.reemplazo.nombre),
        por_defecto=destinatarios is None or destinatarios.por_defecto,
        candidatos=[CandidatoCompras(id=m.id, nombre=m.nombre, rol=m.rol) for m in candidatos],  # type: ignore[arg-type]
        revision=await encargado.revision(sesion),
    )


@enrutador.get("/abastin/encargado", response_model=EncargadoSalida, dependencies=dependencias_de_empresa(Accion.PRODUCTOS_VER))
async def ver_encargado(solicitud: Request) -> EncargadoSalida:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await _encargado(sesion)


@enrutador.put("/abastin/encargado", response_model=EncargadoSalida, dependencies=dependencias_de_empresa(Accion.EMPRESA_EDITAR))
async def guardar_encargado(
    solicitud: Request, cuerpo: EncargadoEntrada, revision: Annotated[int, Depends(exigir_if_match)]
) -> EncargadoSalida:
    """El Administrador elige al encargado de compras y, si quiere, un reemplazo. Decide a quién le escribe Abasto: pide la
    reautenticación, igual que cambiar quiénes aprueban."""
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    identidad = _identidad(solicitud)
    verificar_reautenticacion_con_codigo(
        identidad,
        claves.reautenticacion_vigencia_minutos,
        bool(getattr(solicitud.app.state.config, "segunda_clave_obligatoria", False)),
    )
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await encargado.guardar(sesion, cuerpo.principal_id, cuerpo.reemplazo_id, revision)
        return await _encargado(sesion)


# ------------------------------------------------------------------------- canal de cada persona (05 RF-ABA-151)


class OpcionCanal(BaseModel):
    canal: Literal["app", "correo", "whatsapp", "teams"]
    disponible: bool
    motivo: str | None


class MiCanalSalida(BaseModel):
    canal: Literal["app", "correo", "whatsapp", "teams"]
    """Por dónde le habla hoy Abasto a la persona (lo elegido, si el plan y el vínculo lo permiten; si no, la app)."""
    elegido: Literal["app", "correo", "whatsapp", "teams"] | None
    """Lo que la persona eligió; nulo = rige el canal de la empresa."""
    opciones: list[OpcionCanal]
    revision: int
    """La del `If-Match` de `PUT /abastin/mi_canal` (0 si nunca eligió)."""


class MiCanalEntrada(ModeloEntrada):
    canal: Literal["app", "correo", "whatsapp"]


async def _mi_canal(sesion: AsyncSession, usuario_id: UUID) -> MiCanalSalida:
    efectivo = await preferencia.canal_de_persona(sesion, usuario_id)
    return MiCanalSalida(
        canal=efectivo.canal,
        elegido=await preferencia.elegido(sesion, usuario_id),  # type: ignore[arg-type]
        opciones=[
            OpcionCanal(canal=o.canal, disponible=o.disponible, motivo=o.motivo)
            for o in await preferencia.opciones(sesion, usuario_id)
        ],
        revision=await preferencia.revision(sesion, usuario_id),
    )


@enrutador.get("/abastin/mi_canal", response_model=MiCanalSalida, dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA))
async def ver_mi_canal(solicitud: Request) -> MiCanalSalida:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        return await _mi_canal(sesion, identidad.usuario_id)


@enrutador.put("/abastin/mi_canal", response_model=MiCanalSalida, dependencies=dependencias_de_empresa(Accion.CUENTA_PROPIA))
async def guardar_mi_canal(
    solicitud: Request, cuerpo: MiCanalEntrada, revision: Annotated[int, Depends(exigir_if_match)]
) -> MiCanalSalida:
    """La persona elige dónde le habla Abasto. Pasar a correo o WhatsApp pide la reautenticación (los avisos traen enlaces de
    aprobación); volver a «solo en la app» no."""
    identidad = _identidad(solicitud)
    if cuerpo.canal != "app":
        claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
        async with abrir_transaccion(solicitud, identidad) as sesion:
            antes = await preferencia.elegido(sesion, identidad.usuario_id)
        if antes != cuerpo.canal:
            verificar_reautenticacion_con_codigo(
                identidad,
                claves.reautenticacion_vigencia_minutos,
                bool(getattr(solicitud.app.state.config, "segunda_clave_obligatoria", False)),
            )
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await preferencia.guardar_canal(sesion, identidad.usuario_id, cuerpo.canal, revision)
        return await _mi_canal(sesion, identidad.usuario_id)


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
