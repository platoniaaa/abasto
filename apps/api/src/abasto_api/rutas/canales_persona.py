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
- `POST /abastin/mis_canales/whatsapp/enlace`: «Conectar mi WhatsApp» con un toque, un enlace `wa.me` al número de Abastín con un
  código de un solo uso (5 minutos). El webhook firmado de Meta trae el número real de quien lo envía y lo deja pendiente.
- `POST /abastin/mis_canales/whatsapp/enlace/responder` `{es_mio}`: el número que mandó el código queda pendiente (revisión
  de seguridad del 21-11-2026); la misma sesión que pidió el enlace ve «¿Este es tu número? +56 9 **** 1234» y responde. Sí lo
  vincula (con el candado por número y las mismas revisiones), No lo descarta y avisa por correo. 404 si no hay pendiente.
- `GET /abastin/equipo/canales` (`usuarios.ver`): quién del equipo tiene WhatsApp o Teams conectado, sin números.
- `POST /abastin/equipo/canales/invitar` (`usuarios.gestionar`): correo a quienes aprueban para que conecten su WhatsApp. Nadie
  vincula el número de otra persona.
- `POST /dev/whatsapp/entrante`: solo en local, simula un mensaje a Abastín (mismo procesamiento que el webhook).

Modelo del fundador (20-11-2026): un solo número de WhatsApp Business de Abasto conversa con las personas de cada empresa
cliente; los clientes no necesitan cuenta de Meta. WhatsApp es de Premium y Corporativo; Gratis, solo la app.
"""

import os
import re
from datetime import datetime
from html import escape
from typing import Annotated, Literal
from urllib.parse import quote
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.autenticacion.reautenticacion import exigir_reautenticacion_con_codigo
from abasto_api.canales import aviso_vinculo, entrante, personas, plantillas
from abasto_api.canales.mensajeria import WhatsAppSimulado, nuevo_mensaje
from abasto_api.canales.whatsapp_cloud import MensajeEntrante
from abasto_api.compras import aprobacion
from abasto_api.controles import dependencias_de_empresa
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.dependencias import adaptador_de_correo
from abasto_api.correo.mensaje import MensajeCorreo
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.permisos import Accion
from abasto_api.planes import ClaveFuncion, funcion_habilitada
from abasto_api.registros import obtener_registrador
from abasto_api.rutas.aprobacion_canal import canal_whatsapp, web_url_base
from abasto_api.rutas.canales_webhook import procesar_whatsapp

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
    plan_con_whatsapp: bool = False
    """El plan de la empresa incluye WhatsApp (Premium y Corporativo; Gratis solo la app)."""
    whatsapp_disponible: bool = False
    """Se puede usar «Conectar mi WhatsApp»: el plan lo incluye y Abasto tiene su número de WhatsApp configurado."""
    numero_abastin: str | None = None
    """El número de WhatsApp de Abastín (solo dígitos), el mismo para todas las empresas."""
    aprueba: bool = False
    """La persona aprueba órdenes de compra: a ella le sirve conectar WhatsApp (el paso del arranque y el recordatorio)."""
    whatsapp_por_confirmar: str | None = None
    """El número que mandó el código del enlace, enmascarado (`+56 9 **** 1234`), esperando «¿Este es tu número?». Solo para la
    sesión que pidió el enlace y mientras el código siga vigente."""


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


NUMERO_ABASTIN_SIMULADO = "56900000000"
"""En local, ci y pruebas (WhatsApp simulado): un número de mentira para armar el enlace wa.me. Nadie lo marca de verdad."""


def numero_abastin(solicitud: Request) -> str | None:
    """`WHATSAPP_NUMERO_PUBLICO` en dígitos; con el canal simulado, `NUMERO_ABASTIN_SIMULADO`; si no, `None` (no hay botón)."""
    valor = re.sub(r"\D", "", os.environ.get("WHATSAPP_NUMERO_PUBLICO", ""))
    if valor:
        return valor
    return NUMERO_ABASTIN_SIMULADO if isinstance(canal_whatsapp(solicitud), WhatsAppSimulado) else None


async def _salida(solicitud: Request) -> MisCanalesSalida:
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        estados = await personas.listar(sesion, identidad.usuario_id)
        con_plan = "whatsapp" in await aprobacion.canales_permitidos(sesion)
        pendiente = await personas.pendiente_de_enlace(sesion, identidad.usuario_id, identidad.sid)
    numero = numero_abastin(solicitud)
    return MisCanalesSalida(
        canales=[
            CanalSalida(canal=e.canal, destino=e.destino, verificado=e.verificado_en is not None, pendiente=e.pendiente)  # type: ignore[arg-type]
            for e in estados
        ],
        simulado=str(solicitud.app.state.config.ambiente) == "local",
        plan_con_whatsapp=con_plan,
        whatsapp_disponible=con_plan and numero is not None,
        numero_abastin=numero,
        aprueba=str(identidad.contexto.rol) in entrante.ROLES_QUE_APRUEBAN,
        whatsapp_por_confirmar=None if pendiente is None else personas.enmascarar_pendiente(pendiente.numero),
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
                plantilla=plantillas.CODIGO_VINCULACION.nombre,
                variables=(codigo,),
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


# ------------------------------------------------------------------------------------------- WhatsApp con un toque


class EnlaceWhatsappSalida(BaseModel):
    url: str
    """`https://wa.me/<número de Abastín>?text=Conectar%20Abasto%3A%20AB-...`: abre WhatsApp con el mensaje escrito."""
    texto: str
    """El mensaje que queda escrito en WhatsApp (con el código de un solo uso): la persona solo aprieta «Enviar»."""
    vence_en: datetime
    numero_abastin: str
    simulado: bool
    """`True` en local: el mensaje se simula desde la bandeja `/dev/whatsapp`."""


@enrutador.post("/abastin/mis_canales/whatsapp/enlace", response_model=EnlaceWhatsappSalida, dependencies=_PROPIA)
async def enlace_whatsapp(solicitud: Request, _reautenticado: _Reautenticado) -> EnlaceWhatsappSalida:
    """«Conectar mi WhatsApp»: un enlace wa.me (y su QR, que arma la web) con un código de un solo uso de esta persona.

    Cuando la persona manda ese mensaje, el webhook firmado de Meta trae su número real y lo deja pendiente hasta que esta misma
    sesión lo confirme (`responder_enlace_whatsapp`). El código vence en
    5 minutos, sirve una vez y reemplaza al anterior. Gratis no tiene WhatsApp (403 `FUNCION_NO_HABILITADA`); tope
    `tasa_enlaces_whatsapp_por_hora` por persona."""
    identidad = _identidad(solicitud)
    numero = numero_abastin(solicitud)
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        if "whatsapp" not in await aprobacion.canales_permitidos(sesion):
            raise ErrorAbasto(CodigoError.FUNCION_NO_HABILITADA, mensaje=TEXTO_SIN_PLAN)
        if numero is None:
            raise ErrorAbasto(CodigoError.FUNCION_NO_HABILITADA, mensaje=TEXTO_NO_DISPONIBLE)
        solicitud.app.state.limitador.consumir(claves.limite("tasa_enlaces_whatsapp_por_hora"), str(identidad.usuario_id))
        codigo, vence = await personas.iniciar_enlace(sesion, identidad.usuario_id, identidad.sid)
    texto_mensaje = personas.texto_del_enlace(codigo)
    return EnlaceWhatsappSalida(
        url=f"https://wa.me/{numero}?text={quote(texto_mensaje)}",
        texto=texto_mensaje,
        vence_en=vence,
        numero_abastin=numero,
        simulado=str(solicitud.app.state.config.ambiente) == "local",
    )


class RespuestaEnlaceEntrada(ModeloEntrada):
    es_mio: bool
    """`True`: «Sí, es mi número». `False`: «No, no fui yo»."""


TEXTO_SIN_PENDIENTE = "No hay un número esperando tu confirmación, o el código ya venció. Pide un enlace nuevo."


@enrutador.post("/abastin/mis_canales/whatsapp/enlace/responder", response_model=MisCanalesSalida, dependencies=_PROPIA)
async def responder_enlace_whatsapp(
    solicitud: Request, cuerpo: RespuestaEnlaceEntrada, correo: Annotated[AdaptadorCorreo, Depends(adaptador_de_correo)]
) -> MisCanalesSalida:
    """«¿Este es tu número?» (revisión de seguridad del 21-11-2026): solo la sesión que pidió el enlace, y solo mientras el código
    siga vigente, ve y responde el número que lo mandó. Otra persona no ve la fila (RLS); otra sesión recibe 404.

    Sí: lo vincula con el candado por número y las mismas revisiones del webhook (plan con WhatsApp, número que no es de otra
    persona, sin otro número verificado), y manda la bienvenida de Abastín y el correo `canal_vinculado`. No: descarta el
    número y el código, queda en la auditoría (`canal_persona.rechazado`) y sale el correo `canal_rechazado`."""
    identidad = _identidad(solicitud)
    web = aviso_vinculo.web_de(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        pendiente = await personas.pendiente_de_enlace(sesion, identidad.usuario_id, identidad.sid)
        if pendiente is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje=TEXTO_SIN_PENDIENTE)
        if not cuerpo.es_mio:
            await personas.rechazar_enlace(sesion, identidad.usuario_id, pendiente)
            rechazo = await aviso_vinculo.leer_rechazo(sesion, identidad.usuario_id, pendiente.numero, web)
        else:
            if "whatsapp" not in await aprobacion.canales_permitidos(sesion):
                raise ErrorAbasto(CodigoError.FUNCION_NO_HABILITADA, mensaje=TEXTO_SIN_PLAN)
            if await entrante.numero_libre(sesion, identidad.usuario_id, pendiente.numero_hash) == "ocupado":
                raise ErrorAbasto(CodigoError.CONFLICTO_UNICIDAD, mensaje=entrante.TEXTO_NUMERO_OCUPADO)
            if not await personas.confirmar_enlace(sesion, identidad.usuario_id, pendiente):
                raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje=TEXTO_SIN_PENDIENTE)
            aviso = await aviso_vinculo.leer_aviso(sesion, identidad.usuario_id, "whatsapp", web)
            persona = (
                await sesion.execute(
                    text(
                        "SELECT coalesce(u.nombre, u.correo) AS nombre, e.nombre_fantasia FROM abasto.usuario u, "
                        "abasto.empresa e WHERE u.id = :u AND e.id = app.empresa_actual()"
                    ),
                    {"u": identidad.usuario_id},
                )
            ).first()
    if not cuerpo.es_mio:
        await aviso_vinculo.enviar_aviso(correo, rechazo)
        return await _salida(solicitud)
    empresa_id = identidad.contexto.empresa_id
    assert empresa_id is not None
    await entrante.dar_bienvenida(
        solicitud,
        pendiente.numero,
        empresa_id,
        identidad.usuario_id,
        str(persona.nombre) if persona is not None else "",
        str(persona.nombre_fantasia) if persona is not None else "tu empresa",
    )
    await aviso_vinculo.enviar_aviso(correo, aviso)
    return await _salida(solicitud)


TEXTO_SIN_PLAN = "WhatsApp es parte de los planes Premium y Corporativo. En Gratis, los avisos de Abastín quedan en la app."
TEXTO_NO_DISPONIBLE = "WhatsApp todavía no está disponible en Abasto."


# ----------------------------------------------------------------------------------- el equipo y su WhatsApp


class PersonaConCanales(BaseModel):
    usuario_id: UUID
    nombre: str
    rol: str
    aprueba: bool
    whatsapp: bool
    """Tiene WhatsApp verificado. Nunca se muestra el número de otra persona."""
    teams: bool
    soy_yo: bool


class EquipoCanalesSalida(BaseModel):
    personas: list[PersonaConCanales]
    plan_con_whatsapp: bool


_CANALES_DEL_EQUIPO = text(
    """
    SELECT u.id, coalesce(u.nombre, u.correo) AS nombre, u.correo, m.rol,
           EXISTS (SELECT 1 FROM abasto.canal_persona c WHERE c.usuario_id = u.id AND c.canal = 'whatsapp'
                    AND c.verificado_en IS NOT NULL) AS whatsapp,
           EXISTS (SELECT 1 FROM abasto.canal_persona c WHERE c.usuario_id = u.id AND c.canal = 'teams'
                    AND c.verificado_en IS NOT NULL) AS teams
      FROM abasto.membresia m JOIN abasto.usuario u ON u.id = m.usuario_id
     WHERE m.estado = 'activa' AND u.eliminado_en IS NULL
     ORDER BY 2
    """
)


@enrutador.get(
    "/abastin/equipo/canales",
    response_model=EquipoCanalesSalida,
    dependencies=dependencias_de_empresa(Accion.USUARIOS_VER),
)
async def canales_del_equipo(solicitud: Request) -> EquipoCanalesSalida:
    """Quién del equipo tiene WhatsApp o Teams conectado (sí o no, sin números). Lo ve quien ve a los usuarios."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        filas = (await sesion.execute(_CANALES_DEL_EQUIPO)).all()
        con_plan = "whatsapp" in await aprobacion.canales_permitidos(sesion)
    return EquipoCanalesSalida(
        personas=[
            PersonaConCanales(
                usuario_id=f.id,
                nombre=f.nombre,
                rol=f.rol,
                aprueba=f.rol in entrante.ROLES_QUE_APRUEBAN,
                whatsapp=bool(f.whatsapp),
                teams=bool(f.teams),
                soy_yo=f.id == identidad.usuario_id,
            )
            for f in filas
        ],
        plan_con_whatsapp=con_plan,
    )


class InvitarEntrada(ModeloEntrada):
    usuario_ids: Annotated[list[UUID], Field(max_length=200)] | None = None
    """Nula: todas las personas que aprueban y no tienen WhatsApp conectado (menos quien invita)."""


class InvitarSalida(BaseModel):
    invitadas: int
    omitidas: int
    """Ya tenían WhatsApp, no aprueban órdenes o son quien invita."""
    mensaje: str


PLANTILLA_CORREO_INVITACION = "canal_whatsapp_invitacion"
TEXTO_INVITACION = (
    "Hola {nombre}: {quien} te invita a conectar tu WhatsApp con Abastín en {empresa}, para aprobar pedidos desde el celular. "
    "Entra a Abasto y aprieta «Conectar mi WhatsApp»: se abre WhatsApp con un mensaje listo y solo lo envías. {enlace} "
    "Nadie más puede conectar tu número: lo haces tú, desde tu teléfono. Abasto nunca te pedirá claves por WhatsApp."
)


@enrutador.post(
    "/abastin/equipo/canales/invitar",
    response_model=InvitarSalida,
    dependencies=dependencias_de_empresa(Accion.USUARIOS_GESTIONAR),
)
async def invitar_al_equipo(
    solicitud: Request, cuerpo: InvitarEntrada, correo: Annotated[AdaptadorCorreo, Depends(adaptador_de_correo)]
) -> InvitarSalida:
    """El administrador manda por correo a su equipo el enlace a «Conectar mi WhatsApp». No vincula ningún número: cada persona
    lo hace con su propio teléfono (la RLS de `canal_persona` solo deja escribir la fila propia). Tope
    `tasa_invitaciones_whatsapp_por_dia` por empresa, un correo cada uno."""
    identidad = _identidad(solicitud)
    empresa_id = identidad.contexto.empresa_id
    if empresa_id is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    pedidas = None if cuerpo.usuario_ids is None else set(cuerpo.usuario_ids)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        if "whatsapp" not in await aprobacion.canales_permitidos(sesion):
            raise ErrorAbasto(CodigoError.FUNCION_NO_HABILITADA, mensaje=TEXTO_SIN_PLAN)
        filas = (await sesion.execute(_CANALES_DEL_EQUIPO)).all()
        empresa = (
            await sesion.execute(text("SELECT nombre_fantasia FROM abasto.empresa WHERE id = app.empresa_actual()"))
        ).scalar_one()
        destinatarios = [
            f
            for f in filas
            if (pedidas is None or f.id in pedidas)
            and f.rol in entrante.ROLES_QUE_APRUEBAN
            and not f.whatsapp
            and f.id != identidad.usuario_id
        ]
        quien = next((str(f.nombre) for f in filas if f.id == identidad.usuario_id), "Tu administrador")
        # Revisión de seguridad (hallazgo 5): el cupo de todos antes de auditar y de mandar; si no caben, 429 sin mandar nada.
        solicitud.app.state.limitador.consumir_varios(
            claves.limite("tasa_invitaciones_whatsapp_por_dia"), str(empresa_id), len(destinatarios)
        )
        await registrar_auditoria(
            sesion,
            AccionAuditada.CANAL_PERSONA_INVITACION_WHATSAPP,
            "empresa",
            empresa_id,
            None,
            {"personas": len(destinatarios)},
        )
    omitidas = (len(filas) if pedidas is None else len(pedidas)) - len(destinatarios)
    enlace = f"{web_url_base(solicitud).rstrip('/')}/abastin?conectar=whatsapp#mis-canales"
    for f in destinatarios:
        texto_correo = TEXTO_INVITACION.format(nombre=f.nombre, quien=quien, empresa=empresa, enlace=enlace)
        try:
            await correo.enviar(
                MensajeCorreo(
                    plantilla=PLANTILLA_CORREO_INVITACION,
                    destinatario=f.correo,
                    asunto="Abasto: conecta tu WhatsApp para aprobar pedidos desde el celular",
                    texto=texto_correo,
                    html=(
                        f"<p>{escape(texto_correo.replace(enlace + ' ', ''))}</p>"
                        f'<p><a href="{escape(enlace)}">Conectar mi WhatsApp</a></p>'
                    ),
                    enlaces=(enlace,),
                    entidad="usuario",
                    entidad_id=f.id,
                    empresa_id=empresa_id,
                )
            )
        except Exception as error:  # noqa: BLE001 -- la invitación es un aviso; se puede volver a mandar
            obtener_registrador("api").error(
                f"no salió la invitación a conectar WhatsApp ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
            )
    n = len(destinatarios)
    mensaje = (
        "No hay a quién invitar: quienes aprueban ya tienen WhatsApp conectado."
        if n == 0
        else f"Listo, invité a {n} {'persona' if n == 1 else 'personas'} a conectar su WhatsApp."
    )
    return InvitarSalida(invitadas=n, omitidas=max(omitidas, 0), mensaje=mensaje)


# ------------------------------------------------------------------------------------- bandeja simulada (local)


class EntranteSimulado(ModeloEntrada):
    numero: Annotated[str, Field(min_length=8, max_length=24)]
    texto: Annotated[str, Field(min_length=1, max_length=500)]


@enrutador.post("/dev/whatsapp/entrante", dependencies=_PROPIA)
async def simular_entrante(
    solicitud: Request, cuerpo: EntranteSimulado, correo: Annotated[AdaptadorCorreo, Depends(adaptador_de_correo)]
) -> dict[str, int]:
    """Solo en local (404 en los demás): simula que un número le escribe a Abastín, con el mismo procesamiento que el webhook
    firmado de Meta (vincular con el código del enlace, «salir», «dale 12»)."""
    # Revisión de seguridad (hallazgo 4): además de `local`, nunca con el proveedor real de WhatsApp, por si un despliegue quedara
    # mal configurado como local.
    if str(solicitud.app.state.config.ambiente) != "local" or not isinstance(canal_whatsapp(solicitud), WhatsAppSimulado):
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    numero = personas.numero_normalizado(cuerpo.numero).lstrip("+")
    mensaje = MensajeEntrante(f"wamid.simulado.{uuid4().hex}", numero, cuerpo.texto, None)
    return await procesar_whatsapp(solicitud, [mensaje], correo)
