"""Rutas de «Abasto como compañero» (05 RF-ABA-152 y 153): responder las preguntas de Abasto por orden.

- `POST /abastin/preguntas/{orden_id}/responder`: «Dale, envíala», «Quiero ajustarla» o «Ahora no» (con motivo corto opcional).
  Exige la sesión de la persona y que trabaje con OC (`ordenes_compra.editar`) y `Idempotency-Key`. «Dale» exige además la marca
  `confirmacion = "dale"` y aprueba con el flujo de siempre si la persona tiene `ordenes_compra.aprobar`; si no (Comprador), pide
  el «dale» a un Administrador. Nada sale al proveedor sin ese clic.
- `POST /abastin/ahora_no/enlace` con `{token}` en el cuerpo: qué pregunta trae el enlace «Ahora no» del correo (solo lee).
- `POST /abastin/ahora_no/responder`: «Ahora no» desde ese enlace, con su motivo. El enlace es de un solo uso, de la persona a la
  que se le preguntó, y vence a las 48 horas.
- `POST /abastin/ajustar/responder`: «Quiero ajustarla» desde el mismo enlace del correo: queda anotada (Abasto no vuelve a
  preguntar mañana como si nadie hubiera respondido) y devuelve el borrador. Mismas reglas: un solo uso, de la persona y vence.

Los números salen de la OC que armó el motor; los textos, de plantillas (`compras.preguntas`). La IA no interviene.
"""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa
from abasto_api.canales.entrega import enlace_de_orden
from abasto_api.compras import comprador, preguntas
from abasto_api.controles import dependencias_de_empresa
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.rutas.aprobacion_canal import puede_aprobar, web_url_base

enrutador = APIRouter(tags=["comprador digital"])

_EDITAR = dependencias_de_empresa(Accion.ORDENES_COMPRA_EDITAR)
_control_responder = con_idempotencia(contexto_de_empresa)

MotivoAhoraNo = Literal["sin_plata", "pedido_por_fuera", "espero_precio", "otro"]


class PreguntaRespuestaEntrada(ModeloEntrada):
    respuesta: Literal["dale", "ajustar", "ahora_no"]
    confirmacion: Literal["dale"] | None = None
    """«Dale, envíala» exige la misma marca que el botón «Dale, aprobar y enviar»."""
    revision: Annotated[int | None, Field(ge=1)] = None
    """La revisión de la orden que mostraba la pregunta: «dale» responde 412 si la orden cambió después."""
    motivo: MotivoAhoraNo | None = None
    texto: Annotated[str | None, Field(max_length=140)] = None
    """«¿Algo más?» de «Ahora no» (opcional; se guarda sin correos, RUT ni teléfonos)."""


class PreguntaRespuestaSalida(BaseModel):
    respuesta: Literal["dale", "pidio_aprobacion", "ajustar", "ahora_no"]
    orden_id: UUID
    numero: int
    mensaje: str
    estado_envio: comprador.EstadoEnvio | None = None
    """Con «dale»: cómo siguió la OC al proveedor (en cola, WhatsApp, portal o lo que falta)."""
    url: str | None = None
    """Con «Quiero ajustarla»: el borrador de la orden."""


class EnlaceAhoraNoEntrada(ModeloEntrada):
    token: Annotated[str, Field(min_length=20, max_length=100)]


class EnlaceAhoraNoSalida(BaseModel):
    orden_id: UUID
    numero: int
    proveedor: str
    texto: str


class AhoraNoEntrada(EnlaceAhoraNoEntrada):
    motivo: MotivoAhoraNo | None = None
    texto: Annotated[str | None, Field(max_length=140)] = None


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


async def _salida(solicitud: Request, identidad: ContextoSolicitud, hecho: preguntas.Resultado) -> PreguntaRespuestaSalida:
    if hecho.envio is not None:
        from abasto_api.rutas.comprador import _responder_envio  # noqa: PLC0415 -- evita el ciclo entre rutas

        envio = await _responder_envio(solicitud, identidad, hecho.envio)
        return PreguntaRespuestaSalida(
            respuesta=hecho.respuesta,
            orden_id=hecho.orden_id,
            numero=envio.numero,
            mensaje=envio.mensaje,
            estado_envio=envio.estado,
        )
    url = enlace_de_orden(web_url_base(solicitud), hecho.orden_id) if hecho.respuesta == "ajustar" else None
    return PreguntaRespuestaSalida(
        respuesta=hecho.respuesta, orden_id=hecho.orden_id, numero=hecho.numero, mensaje=hecho.mensaje, url=url
    )


@enrutador.post("/abastin/preguntas/{orden_id}/responder", response_model=PreguntaRespuestaSalida, dependencies=_EDITAR)
async def responder_pregunta(
    solicitud: Request,
    orden_id: UUID,
    cuerpo: PreguntaRespuestaEntrada,
    _clave: Annotated[ClaveRegistrada, Depends(_control_responder)],
) -> PreguntaRespuestaSalida:
    """La respuesta a «¿Envío la orden a X por $Y?» desde la tarjeta de Inicio."""
    if cuerpo.respuesta == "dale" and cuerpo.confirmacion != "dale":
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Para enviarla falta la confirmación «dale».")
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        hecho = await preguntas.responder(
            sesion,
            orden_id,
            identidad.usuario_id,
            cuerpo.respuesta,
            puede_aprobar=puede_aprobar(identidad),
            motivo=cuerpo.motivo,
            texto_libre=cuerpo.texto,
            revision=cuerpo.revision,
        )
    return await _salida(solicitud, identidad, hecho)


@enrutador.post("/abastin/ahora_no/enlace", response_model=EnlaceAhoraNoSalida, dependencies=_EDITAR)
async def ver_enlace_ahora_no(solicitud: Request, cuerpo: EnlaceAhoraNoEntrada) -> EnlaceAhoraNoSalida:
    """Solo lee: el token va en el cuerpo, no en la ruta (no queda en registros de acceso ni de proxies)."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        enlace = await preguntas.por_token(sesion, cuerpo.token, identidad.usuario_id)
    return EnlaceAhoraNoSalida(orden_id=enlace.orden_id, numero=enlace.numero, proveedor=enlace.proveedor, texto=enlace.texto)


@enrutador.post("/abastin/ahora_no/responder", response_model=PreguntaRespuestaSalida, dependencies=_EDITAR)
async def responder_ahora_no(solicitud: Request, cuerpo: AhoraNoEntrada) -> PreguntaRespuestaSalida:
    """«Ahora no» desde el enlace del correo: de un solo uso y vence; la orden no cambia."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        hecho = await preguntas.responder_por_token(
            sesion, cuerpo.token, identidad.usuario_id, cuerpo.motivo, cuerpo.texto, puede_aprobar(identidad)
        )
    return await _salida(solicitud, identidad, hecho)


@enrutador.post("/abastin/ajustar/responder", response_model=PreguntaRespuestaSalida, dependencies=_EDITAR)
async def responder_ajustar(solicitud: Request, cuerpo: EnlaceAhoraNoEntrada) -> PreguntaRespuestaSalida:
    """«Quiero ajustarla» desde el enlace del correo: queda anotada, de un solo uso y vence; la orden no cambia."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        hecho = await preguntas.responder_por_token(
            sesion, cuerpo.token, identidad.usuario_id, None, None, puede_aprobar(identidad), respuesta="ajustar"
        )
    return await _salida(solicitud, identidad, hecho)
