"""Rutas del canal de cada persona para los avisos de Abastín: WhatsApp verificado y conversación de Teams (B10).

Todas son de la propia persona en la empresa activa (`cuenta.propia`): nadie cambia el canal de otra persona (la RLS lo impide).
Iniciar o quitar un canal es una acción delicada: pide la reautenticación con código (`exigir_reautenticacion_con_codigo`).
Pedir un código de WhatsApp o de Teams exige la función `canales_mensajeria` del plan (Premium y Corporativo): cada código de
WhatsApp es una plantilla pagada. Quitar un canal no la exige, para que nadie quede con un número que no puede borrar.

- `GET /abastin/mis_canales`: el estado de WhatsApp y Teams de la persona, con el número enmascarado.
- `POST /abastin/mis_canales/whatsapp` `{numero}`: guarda el número sin verificar y manda el código por WhatsApp (en local, a la
  bandeja `/dev/whatsapp`). Límites `tasa_codigos_canal_por_hora` por persona, `tasa_codigos_whatsapp_empresa_por_dia`,
  `tasa_codigos_whatsapp_destino_por_dia` (por número) y `tasa_codigos_whatsapp_plataforma_por_dia`.
- `POST /abastin/mis_canales/whatsapp/confirmar` `{codigo}`: verifica el número y manda el correo `canal_vinculado`. 422
  `CODIGO_2FA_INVALIDO` si no coincide.
- `POST /abastin/mis_canales/teams`: un código para escribirle al bot de Abasto en Teams, que vincula la conversación.
- `POST /abastin/mis_canales/quitar` `{canal}`: deja de recibir avisos por ese canal.
"""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.autenticacion.reautenticacion import exigir_reautenticacion_con_codigo
from abasto_api.canales import aviso_vinculo, personas
from abasto_api.canales.mensajeria import nuevo_mensaje
from abasto_api.controles import dependencias_de_empresa
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.dependencias import adaptador_de_correo
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.permisos import Accion
from abasto_api.planes import ClaveFuncion, funcion_habilitada
from abasto_api.registros import obtener_registrador
from abasto_api.rutas.aprobacion_canal import canal_whatsapp

enrutador = APIRouter(tags=["comprador digital"])

_PROPIA = dependencias_de_empresa(Accion.CUENTA_PROPIA)
_Reautenticado = Annotated[datetime, Depends(exigir_reautenticacion_con_codigo())]


class CanalSalida(BaseModel):
    canal: Literal["whatsapp", "teams"]
    destino: str | None
    verificado: bool
    pendiente: bool


class MisCanalesSalida(BaseModel):
    canales: list[CanalSalida]
    simulado: bool
    """`True` en local: el código de WhatsApp llega a la bandeja `/dev/whatsapp` en vez de a un teléfono."""


class NumeroEntrada(ModeloEntrada):
    numero: Annotated[str, Field(min_length=8, max_length=24)]


class CodigoEntrada(ModeloEntrada):
    codigo: Annotated[str, Field(pattern=r"^\s*\d{6}\s*$")]


class CodigoTeamsSalida(BaseModel):
    codigo: str
    """Se muestra una vez: la persona se lo escribe al bot de Abasto en Teams. Vence en 10 minutos."""


async def _exigir_canales_del_plan(sesion: AsyncSession) -> None:
    """403 `FUNCION_NO_HABILITADA` sin `canales_mensajeria` (07 §3.11, fila de la clave): Gratis no pide códigos de canal."""
    if not await funcion_habilitada(sesion, ClaveFuncion.CANALES_MENSAJERIA):
        raise ErrorAbasto(CodigoError.FUNCION_NO_HABILITADA, detalle={"funcion": ClaveFuncion.CANALES_MENSAJERIA.value})


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


async def _salida(solicitud: Request) -> MisCanalesSalida:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        estados = await personas.listar(sesion, identidad.usuario_id)
    return MisCanalesSalida(
        canales=[
            CanalSalida(canal=e.canal, destino=e.destino, verificado=e.verificado_en is not None, pendiente=e.pendiente)  # type: ignore[arg-type]
            for e in estados
        ],
        simulado=str(solicitud.app.state.config.ambiente) == "local",
    )


@enrutador.get("/abastin/mis_canales", response_model=MisCanalesSalida, dependencies=_PROPIA)
async def ver(solicitud: Request) -> MisCanalesSalida:
    return await _salida(solicitud)


@enrutador.post("/abastin/mis_canales/whatsapp", response_model=MisCanalesSalida, dependencies=_PROPIA)
async def iniciar_whatsapp(solicitud: Request, cuerpo: NumeroEntrada, _reautenticado: _Reautenticado) -> MisCanalesSalida:
    identidad = _identidad(solicitud)
    destino = personas.numero_normalizado(cuerpo.numero)
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    limitador = solicitud.app.state.limitador
    # Cada código es una plantilla pagada que llega a un número cualquiera (revisión A8): topes por persona, por empresa, por
    # número de destino (su SHA-256, nunca el número) y de toda la plataforma.
    # Sin canal configurado no se guarda el número ni se gasta un código (revisión de la unión).
    canal = canal_whatsapp(solicitud)
    empresa_id = identidad.contexto.empresa_id
    if canal is None or empresa_id is None:
        raise ErrorAbasto(CodigoError.FUNCION_NO_HABILITADA, mensaje="WhatsApp todavía no está disponible en Abasto.")
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await _exigir_canales_del_plan(sesion)
        limitador.consumir(claves.limite("tasa_codigos_canal_por_hora"), str(identidad.usuario_id))
        limitador.consumir(claves.limite("tasa_codigos_whatsapp_empresa_por_dia"), str(empresa_id))
        limitador.consumir(claves.limite("tasa_codigos_whatsapp_destino_por_dia"), personas.hash_de_destino("whatsapp", destino))
        limitador.consumir(claves.limite("tasa_codigos_whatsapp_plataforma_por_dia"), "plataforma")
        numero, codigo = await personas.iniciar_whatsapp(sesion, identidad.usuario_id, destino)
    try:
        await canal.enviar(
            nuevo_mensaje(
                empresa_id,
                identidad.usuario_id,
                "",
                personas.TEXTO_CODIGO_WHATSAPP.format(codigo=codigo),
                "",
                None,
                "whatsapp",
                numero,
            )
        )
    except Exception as error:  # noqa: BLE001 -- el número queda sin verificar; la persona pide otro código
        obtener_registrador("api").error(
            f"no salió el código de WhatsApp ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
        )
    return await _salida(solicitud)


@enrutador.post("/abastin/mis_canales/whatsapp/confirmar", response_model=MisCanalesSalida, dependencies=_PROPIA)
async def confirmar_whatsapp(
    solicitud: Request, cuerpo: CodigoEntrada, correo: Annotated[AdaptadorCorreo, Depends(adaptador_de_correo)]
) -> MisCanalesSalida:
    identidad = _identidad(solicitud)
    aviso = None
    async with abrir_transaccion(solicitud, identidad) as sesion:
        estado = await personas.confirmar(sesion, identidad.usuario_id, "whatsapp", cuerpo.codigo)
        if estado is not None:
            aviso = await aviso_vinculo.leer_aviso(sesion, identidad.usuario_id, "whatsapp", aviso_vinculo.web_de(solicitud))
    if estado is None:  # el intento fallido ya quedó contado
        raise ErrorAbasto(CodigoError.CODIGO_2FA_INVALIDO, mensaje=personas.TEXTO_CODIGO_INVALIDO)
    # Después de confirmar: el correo `canal_vinculado` (plantilla base común) avisa a la persona; si no fue ella, quita el canal.
    await aviso_vinculo.enviar_aviso(correo, aviso)
    return await _salida(solicitud)


@enrutador.post("/abastin/mis_canales/teams", response_model=CodigoTeamsSalida, dependencies=_PROPIA)
async def iniciar_teams(solicitud: Request, _reautenticado: _Reautenticado) -> CodigoTeamsSalida:
    identidad = _identidad(solicitud)
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await _exigir_canales_del_plan(sesion)
        solicitud.app.state.limitador.consumir(claves.limite("tasa_codigos_canal_por_hora"), str(identidad.usuario_id))
        codigo = await personas.iniciar_teams(sesion, identidad.usuario_id)
    return CodigoTeamsSalida(codigo=codigo)


class QuitarEntrada(ModeloEntrada):
    canal: Literal["whatsapp", "teams"]


@enrutador.post("/abastin/mis_canales/quitar", response_model=MisCanalesSalida, dependencies=_PROPIA)
async def quitar(solicitud: Request, cuerpo: QuitarEntrada, _reautenticado: _Reautenticado) -> MisCanalesSalida:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await personas.quitar(sesion, identidad.usuario_id, cuerpo.canal)
    return await _salida(solicitud)
