"""Respuestas entrantes de WhatsApp y Teams → `aprobacion.responder_por_aviso` (05 §3.15.2; B10).

El webhook ya verificó la firma de Meta o el JWT de Bot Framework. Aquí:

1. Se busca, entre empresas y solo con la función de puerta `app.canal_avisos_pendientes`, el aviso sin responder de ese número o
   conversación **verificado** (`canal_persona`; en Teams, la conversación personal con la misma persona de Entra ID y el mismo
   inquilino). Con la referencia del botón se toma ese aviso. Escrito a mano solo vale «dale» o «no» con el número de la OC
   («dale 12»), y solo si calza con exactamente un aviso pendiente: «sí», «ok» o un «dale» suelto no aplican nada (revisión de
   seguridad A3), porque pueden ser la respuesta casual a otro mensaje.
2. Se abre el contexto de la empresa como esa persona (`identidad_de_persona`: membresía activa, empresa activa, términos) y se
   exige que su rol apruebe OC (`ordenes_compra.aprobar`), que el canal elegido por el dueño siga siendo este y que el plan lo
   permita.
3. `responder_por_aviso` marca el aviso respondido una sola vez y aprueba o descarta con los mismos controles que el botón (monto
   máximo, aprobadores, enlace vigente).
   Un mensaje reenviado o un reintento de Meta encuentra el aviso ya respondido y no hace nada.

En Teams, el código de 12 caracteres que muestra la app vincula la conversación personal (`_vincular_teams`): a lo más
`tasa_vinculos_teams_por_hora` intentos por persona de Teams, y un correo a la persona cuando queda vinculada.

En WhatsApp (revisión `d2e4f6a8b0c3`), el mensaje del enlace «Conectar mi WhatsApp» (`Conectar Abasto: AB-...`) vincula el número
que lo mandó a la persona que pidió el enlace (`vincular_whatsapp`), y «salir» lo desconecta en todas sus empresas
(`salir_whatsapp`). Las respuestas de Abastín a esos mensajes son texto libre: van dentro de las 24 horas de Meta.

Nunca va al registro el número, el texto ni la referencia: solo cuántos mensajes se aplicaron o se ignoraron y por qué.
"""

from dataclasses import dataclass
from html import escape
from typing import Final, Literal, NamedTuple
from uuid import UUID

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.autenticacion.contexto import ContextoSolicitud, contexto_sin_empresa, identidad_de_persona
from abasto_api.bd import adaptador
from abasto_api.canales import personas, teams
from abasto_api.canales.estado import ESTADO
from abasto_api.canales.mensajeria import nuevo_mensaje
from abasto_api.claves import ClavesSolicitud
from abasto_api.compras import aprobacion
from abasto_api.compras.comprador import Envio
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.mensaje import MensajeCorreo
from abasto_api.errores import ErrorAbasto
from abasto_api.permisos import MATRIZ, Accion
from abasto_api.registros import obtener_registrador

Resultado = Literal["aplicada", "ya_respondida", "sin_aviso", "ambigua", "no_entendida", "rechazada", "vinculada", "desvinculada"]
ROLES_QUE_APRUEBAN: Final = frozenset(r.value for r in MATRIZ[Accion.ORDENES_COMPRA_APROBAR])
PLANTILLA_TEAMS_VINCULADO: Final = "canal_teams_vinculado"
TEXTO_TEAMS_VINCULADO: Final = (
    "Hola {nombre}: tu cuenta de Microsoft Teams quedó vinculada a Abasto en {empresa}. Desde ahora Abastín te avisará por "
    "Teams y podrás aprobar sus pedidos desde ahí. Si no fuiste tú, quita Teams en Abastín > Mis canales y avísanos."
)
PALABRAS_SALIR: Final = frozenset({"salir", "stop", "baja"})
PLANTILLA_WHATSAPP_VINCULADO: Final = "canal_whatsapp_vinculado"
TEXTO_BIENVENIDA: Final = (
    "Hola {nombre}, soy Abastín de Abasto. Este WhatsApp quedó conectado a tu cuenta en {empresa}. Por aquí te voy a avisar "
    "cuando tenga una orden de compra lista para aprobar (responde con los botones, o escribe «dale 12» o «no 12» con el número "
    "de la OC), te mando el resumen de la mañana y te aviso si una orden se atrasa. Los números los calcula Abasto; yo solo te "
    "los cuento, y nada sale a tus proveedores sin tu «dale». Para desconectar este WhatsApp, escribe «salir»."
)
TEXTO_WHATSAPP_VINCULADO: Final = (
    "Hola {nombre}: tu WhatsApp ({numero}) quedó conectado a Abasto en {empresa}. Desde ahora Abastín te avisará por WhatsApp y "
    "podrás aprobar sus pedidos desde el celular. Si no fuiste tú, quita WhatsApp en Abastín > Dónde te llegan los avisos, o "
    "escribe «salir» desde ese número, y avísanos."
)
TEXTO_ENLACE_INVALIDO: Final = (
    "Este enlace para conectar WhatsApp venció o ya se usó. Pide uno nuevo en Abasto: Abastín > «Conectar mi WhatsApp»."
)
TEXTO_NUMERO_OCUPADO: Final = (
    "Este número de WhatsApp ya está conectado a otra persona en Abasto. Si es tuyo, que esa persona escriba «salir» desde "
    "aquí o lo quite en la app, y vuelve a intentarlo."
)
TEXTO_SIN_PLAN: Final = (
    "Abastín por WhatsApp es parte de los planes Premium y Corporativo de Abasto. Mientras tanto, tus avisos siguen en la app."
)
TEXTO_SALIR: Final = (
    "Listo, desconecté este WhatsApp de Abasto. Ya no te llegarán avisos por aquí; siguen en la app. Para volver, aprieta "
    "«Conectar mi WhatsApp» en Abastín."
)
TEXTO_SALIR_SIN_VINCULO: Final = "Este WhatsApp no está conectado a Abasto, así que no hay nada que desconectar."
SIN_EMPRESA: Final = UUID(int=0)


@dataclass(frozen=True)
class Respuesta:
    """Lo que llegó por el canal, ya separado del formato de Meta o de Bot Framework."""

    canal: Literal["whatsapp", "teams"]
    clave: str
    """El número (`56912345678`) o, en Teams, `conversacion_id|aad_object_id|tenant_id` (`ActividadEntrante.clave`)."""
    texto: str
    referencia: str | None
    """La referencia de un solo uso del botón, si la respuesta vino por un botón."""
    palabra_del_boton: str | None
    mensaje_externo: str
    """El id del mensaje en Meta (`wamid`) o de la actividad de Teams; queda en `aviso_canal.mensaje_externo`."""
    service_url: str | None = None
    """Teams: la `serviceUrl` de la actividad, para guardar la conversación al vincularla."""
    remitente: str | None = None
    """Teams: `from.aadObjectId`, el sujeto del tope de intentos de vínculo."""


class _Pendiente(NamedTuple):
    aviso_id: UUID
    empresa_id: UUID
    usuario_id: UUID
    orden_id: UUID
    referencia_hash: str


def desde_payload(payload: str | None) -> tuple[str | None, str | None]:
    """`dale:<ref>` o `no:<ref>` → `(palabra, ref)`. Otro formato: `(None, None)`."""
    if not payload:
        return None, None
    palabra, separador, referencia = payload.partition(":")
    if not separador or palabra not in ("dale", "no") or not referencia:
        return None, None
    return palabra, referencia


async def _pendientes(motor: AsyncEngine, canal: str, destino_hash: str) -> list[_Pendiente]:
    async with adaptador.sesion_de_empresa(motor, contexto_sin_empresa()) as sesion:
        filas = await sesion.execute(
            text(
                "SELECT aviso_id, empresa_id, usuario_id, orden_compra_id, referencia_hash "
                "FROM app.canal_avisos_pendientes(CAST(:c AS text), CAST(:dh AS text))"
            ),
            {"c": canal, "dh": destino_hash},
        )
        return [_Pendiente(f.aviso_id, f.empresa_id, f.usuario_id, f.orden_compra_id, f.referencia_hash) for f in filas]


async def _de_la_orden(motor: AsyncEngine, pendientes: list[_Pendiente], numero: int) -> list[_Pendiente]:
    """Los avisos cuya OC tiene ese número, cada uno leído en el contexto de su persona y su empresa (la RLS de la OC)."""
    elegidos = []
    for p in pendientes:
        try:
            identidad = await identidad_de_persona(motor, p.usuario_id, p.empresa_id)
        except ErrorAbasto:
            continue
        async with adaptador.sesion_de_empresa(motor, identidad.contexto) as sesion:
            encontrado = (
                await sesion.execute(text("SELECT numero FROM abasto.orden_compra WHERE id = :o"), {"o": p.orden_id})
            ).scalar_one_or_none()
        if encontrado == numero:
            elegidos.append(p)
    return elegidos


async def procesar(solicitud: Request, respuesta: Respuesta, correo: AdaptadorCorreo | None = None) -> Resultado:
    """Aplica una respuesta entrante; devuelve qué pasó (para contar, nunca para el registro con datos)."""
    motor = solicitud.app.state.motores.api
    palabra = aprobacion.palabra_de(respuesta.palabra_del_boton or "") if respuesta.referencia is not None else None
    numero: int | None = None
    if palabra is None and respuesta.canal == "whatsapp":
        if (codigo_enlace := personas.codigo_enlace_en(respuesta.texto)) is not None:
            return await vincular_whatsapp(solicitud, respuesta, codigo_enlace, correo)
        if respuesta.texto.strip().lower().strip(".!¡ ") in PALABRAS_SALIR:
            return await salir_whatsapp(solicitud, respuesta)
    if palabra is None:
        if respuesta.canal == "teams" and (codigo := personas.codigo_teams_normalizado(respuesta.texto)) is not None:
            return "vinculada" if await _vincular_teams(solicitud, respuesta, codigo, correo) else "sin_aviso"
        escrita = aprobacion.respuesta_escrita(respuesta.texto)
        if escrita is None:
            return "no_entendida"
        palabra, numero = escrita
    pendientes = await _pendientes(motor, respuesta.canal, personas.hash_de(f"{respuesta.canal}:{respuesta.clave}"))
    if numero is None:
        buscado = personas.hash_de(respuesta.referencia or "")
        pendientes = [p for p in pendientes if p.referencia_hash == buscado]
        if not pendientes:
            return "ya_respondida"
    else:
        pendientes = await _de_la_orden(motor, pendientes, numero)
        if not pendientes:
            return "sin_aviso"
    if len(pendientes) > 1:
        return "ambigua"  # el mismo número de OC en dos empresas del mismo número: se responde con el botón o en la app
    aviso_id, empresa_id, usuario_id, orden_id, _ = pendientes[0]
    try:
        identidad = await identidad_de_persona(motor, usuario_id, empresa_id)
        if str(identidad.contexto.rol) not in ROLES_QUE_APRUEBAN:
            return "rechazada"
        async with adaptador.sesion_de_empresa(motor, identidad.contexto) as sesion:
            config = await aprobacion.leer(sesion)  # si el plan ya no permite el canal, `leer` devuelve `app`
            if config.canal != respuesta.canal:
                return "rechazada"
            hecho = await aprobacion.responder_por_aviso(
                sesion, aviso_id, orden_id, palabra, usuario_id, respuesta.canal, respuesta.mensaje_externo
            )
    except ErrorAbasto as error:
        obtener_registrador("api").info(
            f"respuesta por {respuesta.canal} no aplicada ({error.codigo})", extra={"empresa_id": str(empresa_id)}
        )
        return "rechazada"
    if hecho is None:
        return "ya_respondida"
    _, envio, _ = hecho
    if envio is not None:
        await _seguir_con_el_envio(solicitud, identidad, envio)
    return "aplicada"


async def _seguir_con_el_envio(solicitud: Request, identidad: ContextoSolicitud, envio: Envio) -> None:
    """Después de confirmar: igual que el botón, la OC sigue al proveedor por su canal (correo en cola, WhatsApp o portal)."""
    from abasto_api.rutas.comprador import _responder_envio  # noqa: PLC0415 -- evita el ciclo entre rutas y canales

    try:
        await _responder_envio(solicitud, identidad, envio)
    except Exception as error:  # noqa: BLE001 -- la aprobación ya está confirmada; el envío se reintenta desde la OC
        obtener_registrador("api").error(
            f"no siguió el envío de la OC aprobada por canal ({type(error).__name__})",
            extra={"empresa_id": str(identidad.contexto.empresa_id)},
        )


def _dentro_del_tope_de_vinculos(solicitud: Request, claves: ClavesSolicitud, remitente: str) -> bool:
    try:
        solicitud.app.state.limitador.consumir(
            claves.limite("tasa_vinculos_teams_por_hora"), personas.hash_de(f"teams-remitente:{remitente}")
        )
    except ErrorAbasto:
        return False
    return True


async def _vincular_teams(solicitud: Request, respuesta: Respuesta, codigo: str, correo: AdaptadorCorreo | None) -> bool:
    """El código que la app le mostró a la persona: guarda esta conversación personal como su canal de Teams.

    Cuenta cada intento por persona de Teams (`tasa_vinculos_teams_por_hora`), no por IP (la de Microsoft es de todos). Si el
    código calza con más de una fila (no debería: el índice `canal_persona_codigo_teams_unico` lo impide), no vincula nada.
    """
    motor = solicitud.app.state.motores.api
    service_url = respuesta.service_url
    if not respuesta.remitente or not service_url or not teams.service_url_permitida(service_url):
        return False
    claves: ClavesSolicitud = await solicitud.app.state.claves_solicitud.vigentes(motor)
    if not _dentro_del_tope_de_vinculos(solicitud, claves, respuesta.remitente):
        return False
    codigo_hash = personas.hash_de(codigo)
    async with adaptador.sesion_de_empresa(motor, contexto_sin_empresa()) as sesion:
        filas = (
            await sesion.execute(
                text("SELECT empresa_id, usuario_id FROM app.canal_por_codigo('teams', CAST(:h AS text))"), {"h": codigo_hash}
            )
        ).all()
    if len(filas) != 1:
        return False
    empresa_id, usuario_id = filas[0].empresa_id, filas[0].usuario_id
    try:
        identidad = await identidad_de_persona(motor, usuario_id, empresa_id)
    except ErrorAbasto:
        return False
    async with adaptador.sesion_de_empresa(motor, identidad.contexto) as sesion:
        if not await personas.vincular_teams(sesion, usuario_id, service_url, respuesta.clave, codigo_hash):
            return False
        persona = (
            await sesion.execute(
                text(
                    "SELECT u.correo, u.nombre, e.nombre_fantasia FROM abasto.usuario u, abasto.empresa e "
                    "WHERE u.id = :u AND e.id = app.empresa_actual()"
                ),
                {"u": usuario_id},
            )
        ).first()
    if persona is not None and correo is not None:
        await _avisar_vinculo(correo, empresa_id, usuario_id, persona.correo, persona.nombre, persona.nombre_fantasia)
    return True


async def _avisar_vinculo(
    correo: AdaptadorCorreo, empresa_id: UUID, usuario_id: UUID, destinatario: str, nombre: str, empresa: str
) -> None:
    """Correo a la persona: su Teams quedó vinculado. Si no fue ella, lo ve y lo quita (revisión de seguridad A1)."""
    texto = TEXTO_TEAMS_VINCULADO.format(nombre=nombre, empresa=empresa)
    try:
        await correo.enviar(
            MensajeCorreo(
                plantilla=PLANTILLA_TEAMS_VINCULADO,
                destinatario=destinatario,
                asunto="Abasto: tu Microsoft Teams quedó vinculado",
                texto=texto,
                html=f"<p>{escape(texto)}</p>",
                entidad="usuario",
                entidad_id=usuario_id,
                empresa_id=empresa_id,
            )
        )
    except Exception as error:  # noqa: BLE001 -- el vínculo ya quedó auditado; el correo es un aviso
        obtener_registrador("api").error(
            f"no salió el correo de Teams vinculado ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
        )


# ------------------------------------------------------------------------------------ WhatsApp con un toque y «salir»


async def _responder_whatsapp(
    solicitud: Request, numero: str, texto_respuesta: str, empresa_id: UUID = SIN_EMPRESA, usuario_id: UUID = SIN_EMPRESA
) -> None:
    """Texto libre al número que acaba de escribir (dentro de la ventana de 24 horas de Meta: no necesita plantilla)."""
    from abasto_api.rutas.aprobacion_canal import canal_whatsapp  # noqa: PLC0415 -- evita el ciclo entre rutas y canales

    canal = canal_whatsapp(solicitud)
    if canal is None:
        return
    try:
        await canal.enviar(
            nuevo_mensaje(empresa_id, usuario_id, "", texto_respuesta, "", None, "whatsapp", "+" + numero.lstrip("+"))
        )
    except Exception as error:  # noqa: BLE001 -- la respuesta es un aviso; lo hecho ya quedó
        ESTADO.error(type(error).__name__)
        obtener_registrador("api").error(f"no salió la respuesta de WhatsApp ({type(error).__name__})")


async def _vinculos_de(motor: AsyncEngine, numero: str) -> list[tuple[UUID, UUID]]:
    """Las (empresa, persona) que tienen este número verificado, entre empresas (función de puerta)."""
    async with adaptador.sesion_de_empresa(motor, contexto_sin_empresa()) as sesion:
        filas = await sesion.execute(
            text("SELECT empresa_id, usuario_id FROM app.canal_vinculos_de_destino('whatsapp', CAST(:dh AS text))"),
            {"dh": personas.hash_de_destino("whatsapp", numero)},
        )
        return [(f.empresa_id, f.usuario_id) for f in filas]


async def vincular_whatsapp(solicitud: Request, respuesta: Respuesta, codigo: str, correo: AdaptadorCorreo | None) -> Resultado:
    """La persona mandó el mensaje del enlace wa.me: el número que escribió (Meta lo da en el webhook firmado) queda verificado
    como su WhatsApp en la empresa donde pidió el enlace.

    Cuenta cada intento por número remitente (`tasa_vinculos_whatsapp_por_hora`, su SHA-256), no por IP. No vincula si el código
    venció o ya se usó, si el número ya es de otra persona en Abasto, si la membresía no está activa o si el plan no incluye
    WhatsApp (Gratis: solo la app). Al vincular manda la bienvenida de Abastín por WhatsApp y el correo «Se vinculó tu WhatsApp».
    """
    motor = solicitud.app.state.motores.api
    numero = respuesta.clave
    claves: ClavesSolicitud = await solicitud.app.state.claves_solicitud.vigentes(motor)
    try:
        solicitud.app.state.limitador.consumir(
            claves.limite("tasa_vinculos_whatsapp_por_hora"), personas.hash_de(f"whatsapp-vinculo:{numero}")
        )
    except ErrorAbasto:
        return "rechazada"
    enlace_hash = personas.hash_de(codigo)
    async with adaptador.sesion_de_empresa(motor, contexto_sin_empresa()) as sesion:
        filas = (
            await sesion.execute(
                text("SELECT empresa_id, usuario_id FROM app.canal_por_enlace(CAST(:h AS text))"), {"h": enlace_hash}
            )
        ).all()
    if len(filas) != 1:
        await _responder_whatsapp(solicitud, numero, TEXTO_ENLACE_INVALIDO)
        return "sin_aviso"
    empresa_id, usuario_id = filas[0].empresa_id, filas[0].usuario_id
    if any(u != usuario_id for _, u in await _vinculos_de(motor, numero)):
        await _responder_whatsapp(solicitud, numero, TEXTO_NUMERO_OCUPADO, empresa_id, usuario_id)
        return "rechazada"
    try:
        identidad = await identidad_de_persona(motor, usuario_id, empresa_id)
    except ErrorAbasto:
        return "rechazada"
    async with adaptador.sesion_de_empresa(motor, identidad.contexto) as sesion:
        con_plan = "whatsapp" in await aprobacion.canales_permitidos(sesion)
        if con_plan and not await personas.vincular_por_enlace(sesion, usuario_id, "+" + numero, enlace_hash):
            vinculado = False
        else:
            vinculado = con_plan
        persona = (
            await sesion.execute(
                text(
                    "SELECT u.correo, coalesce(u.nombre, u.correo) AS nombre, e.nombre_fantasia FROM abasto.usuario u, "
                    "abasto.empresa e WHERE u.id = :u AND e.id = app.empresa_actual()"
                ),
                {"u": usuario_id},
            )
        ).first()
    if not con_plan:
        await _responder_whatsapp(solicitud, numero, TEXTO_SIN_PLAN, empresa_id, usuario_id)
        return "rechazada"
    if not vinculado:
        await _responder_whatsapp(solicitud, numero, TEXTO_ENLACE_INVALIDO, empresa_id, usuario_id)
        return "sin_aviso"
    ESTADO.vinculos += 1
    nombre = str(persona.nombre) if persona is not None else ""
    empresa = str(persona.nombre_fantasia) if persona is not None else "tu empresa"
    await _responder_whatsapp(solicitud, numero, TEXTO_BIENVENIDA.format(nombre=nombre, empresa=empresa), empresa_id, usuario_id)
    if persona is not None and correo is not None:
        await _avisar_whatsapp_vinculado(correo, empresa_id, usuario_id, str(persona.correo), nombre, empresa, numero)
    return "vinculada"


async def salir_whatsapp(solicitud: Request, respuesta: Respuesta) -> Resultado:
    """«salir» desde el número: se desconecta en todas las empresas donde estaba verificado; cada baja queda en la auditoría de
    su empresa, hecha por la propia persona (como si la quitara en la app)."""
    motor = solicitud.app.state.motores.api
    numero = respuesta.clave
    hechas = 0
    ultima = (SIN_EMPRESA, SIN_EMPRESA)
    for empresa_id, usuario_id in await _vinculos_de(motor, numero):
        try:
            identidad = await identidad_de_persona(motor, usuario_id, empresa_id)
        except ErrorAbasto:
            continue
        async with adaptador.sesion_de_empresa(motor, identidad.contexto) as sesion:
            if await personas.desvincular_por_salir(sesion, usuario_id):
                hechas += 1
                ultima = (empresa_id, usuario_id)
    if not hechas:
        await _responder_whatsapp(solicitud, numero, TEXTO_SALIR_SIN_VINCULO)
        return "sin_aviso"
    ESTADO.salidas += 1
    await _responder_whatsapp(solicitud, numero, TEXTO_SALIR, *ultima)
    return "desvinculada"


def numero_visible(numero: str) -> str:
    """`+569 ···· 4321`: el correo no repite el número completo."""
    return personas.enmascarar("whatsapp", "+" + numero.lstrip("+")) or ""


async def _avisar_whatsapp_vinculado(
    correo: AdaptadorCorreo, empresa_id: UUID, usuario_id: UUID, destinatario: str, nombre: str, empresa: str, numero: str
) -> None:
    """Correo «Se vinculó tu WhatsApp»: si no fue la persona, lo ve y lo quita."""
    texto = TEXTO_WHATSAPP_VINCULADO.format(nombre=nombre, empresa=empresa, numero=numero_visible(numero))
    try:
        await correo.enviar(
            MensajeCorreo(
                plantilla=PLANTILLA_WHATSAPP_VINCULADO,
                destinatario=destinatario,
                asunto="Abasto: se vinculó tu WhatsApp",
                texto=texto,
                html=f"<p>{escape(texto)}</p>",
                entidad="usuario",
                entidad_id=usuario_id,
                empresa_id=empresa_id,
            )
        )
    except Exception as error:  # noqa: BLE001 -- el vínculo ya quedó auditado; el correo es un aviso
        obtener_registrador("api").error(
            f"no salió el correo de WhatsApp vinculado ({type(error).__name__})", extra={"empresa_id": str(empresa_id)}
        )
