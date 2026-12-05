"""Respuestas entrantes de WhatsApp y Teams → `aprobacion.responder_por_aviso` (05 §3.15.2; B10).

El webhook ya verificó la firma de Meta o el JWT de Bot Framework. Aquí:

1. Se busca, entre empresas y solo con la función de puerta `app.canal_avisos_pendientes`, el aviso sin responder de ese número o
   conversación **verificado** (`canal_persona`; en Teams, la conversación personal con la misma persona de Entra ID y el mismo
   inquilino). Con la referencia del botón se toma ese aviso. Escrito a mano solo vale «dale» o «no» con el número de la OC
   («dale 12»), y solo si calza con exactamente un aviso pendiente: «sí», «ok» o un «dale» suelto no aplican nada (revisión de
   seguridad A3), porque pueden ser la respuesta casual a otro mensaje.
2. Se abre el contexto de la empresa como esa persona (`identidad_de_persona`: membresía activa, empresa activa, términos) y se
   exige que su rol trabaje con OC (`ordenes_compra.editar`: Administrador o Comprador), que el canal de esa persona
   (`canales.preferencia`) siga siendo este y que el plan lo permita.
3. `responder_por_aviso` marca el aviso respondido una sola vez y responde la pregunta con los mismos controles que el botón:
   «dale» aprueba (monto máximo, enlace vigente) o, si la persona no aprueba (Comprador), pide el «dale» a un Administrador; «no»
   es «Ahora no» y no anula la orden (05 RF-ABA-146 y 152).
   Un mensaje reenviado o un reintento de Meta encuentra el aviso ya respondido y no hace nada.

En Teams, el código de 12 caracteres que muestra la app vincula la conversación personal (`_vincular_teams`): a lo más
`tasa_vinculos_teams_por_hora` intentos por persona de Teams, y un correo a la persona cuando queda vinculada
(`canal_vinculado`, con la plantilla base común).

En WhatsApp (revisión `d2e4f6a8b0c3`), el mensaje del enlace «Conectar mi WhatsApp» (`Conectar Abasto: AB-...`) deja el número
que lo mandó pendiente para la persona que pidió el enlace (`vincular_whatsapp`; revisión `f6a8c0e2b4d5`: solo queda vinculado
cuando ella lo confirma en la app), y «salir» lo desconecta en todas sus empresas
(`salir_whatsapp`). Las respuestas de Abasto a esos mensajes son texto libre: van dentro de las 24 horas de Meta.

Nunca va al registro el número, el texto ni la referencia: solo cuántos mensajes se aplicaron o se ignoraron y por qué.
"""

from dataclasses import dataclass
from typing import Final, Literal, NamedTuple
from uuid import UUID

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.autenticacion.contexto import ContextoSolicitud, contexto_sin_empresa, identidad_de_persona
from abasto_api.bd import adaptador
from abasto_api.canales import aviso_vinculo, personas, preferencia, teams
from abasto_api.canales.estado import ESTADO
from abasto_api.canales.mensajeria import nuevo_mensaje
from abasto_api.claves import ClavesSolicitud
from abasto_api.compras import aprobacion
from abasto_api.compras.comprador import Envio
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.errores import ErrorAbasto
from abasto_api.permisos import MATRIZ, Accion
from abasto_api.registros import obtener_registrador

Resultado = Literal[
    "aplicada", "ya_respondida", "sin_aviso", "ambigua", "no_entendida", "rechazada", "vinculada", "desvinculada", "pendiente"
]
ROLES_QUE_APRUEBAN: Final = frozenset(r.value for r in MATRIZ[Accion.ORDENES_COMPRA_APROBAR])
ROLES_QUE_RESPONDEN: Final = frozenset(r.value for r in MATRIZ[Accion.ORDENES_COMPRA_EDITAR])
"""Responder una pregunta de Abasto (Administrador y Comprador): «dale» de quien no aprueba solo pide la aprobación."""
PALABRAS_SALIR: Final = frozenset({"salir", "stop", "baja"})
TEXTO_BIENVENIDA: Final = (
    "Hola {nombre}, soy Abasto. Este WhatsApp quedó conectado a tu cuenta en {empresa}. Por aquí te voy a avisar "
    "cuando tenga una orden de compra lista (responde con los botones, o escribe «dale 12» o «ahora no 12» con el número "
    "de la OC), te mando el resumen de la mañana y te aviso si una orden se atrasa. Las cantidades salen del "
    "modelo de reposición con tus datos, y nada sale a tus proveedores sin tu «dale». "
    "Para desconectar este WhatsApp, escribe «salir»."
)
TEXTO_CONFIRMA_EN_APP: Final = (
    "Recibí tu código. Para terminar, vuelve a Abasto y confirma que este es tu número: aprieta «Sí, es mi número». "
    "Hasta que lo confirmes no te escribo por aquí."
)
TEXTO_ENLACE_INVALIDO: Final = (
    "Este enlace para conectar WhatsApp venció o ya se usó. Pide uno nuevo en Abasto, en «Conectar mi WhatsApp»."
)
TEXTO_NUMERO_OCUPADO: Final = (
    "Este número de WhatsApp ya está conectado a otra persona en Abasto. Si es tuyo, que esa persona escriba «salir» desde "
    "aquí o lo quite en la app, y vuelve a intentarlo."
)
TEXTO_YA_TIENE_OTRO: Final = (
    "Tu cuenta en Abasto ya tiene otro WhatsApp conectado. Por seguridad no lo cambio desde aquí: quítalo primero en la app "
    "(Abasto > Mis canales) y vuelve a pedir el enlace."
)
TEXTO_SIN_PLAN: Final = (
    "Abasto por WhatsApp es parte de los planes Premium y Corporativo de Abasto. Mientras tanto, tus avisos siguen en la app."
)
TEXTO_SALIR: Final = (
    "Listo, desconecté este WhatsApp de Abasto. Ya no te llegarán avisos por aquí; siguen en la app. Para volver, aprieta "
    "«Conectar mi WhatsApp» en Abasto."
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


def una_por_orden(pendientes: list[_Pendiente]) -> list[_Pendiente]:
    """Un aviso por persona y OC: la re-pregunta del día siguiente deja otro aviso vigente de la misma orden (05 RF-ABA-153).

    Los dos son de la misma persona y la misma OC, así que da lo mismo cuál se marca: la respuesta escrita («dale 12») no queda
    «ambigua» por eso. Sigue siéndolo el mismo número de OC en dos empresas, o en dos personas, que se responden con el botón o en
    la app.
    """
    vistos: set[tuple[UUID, UUID, UUID]] = set()
    salida = []
    for p in pendientes:
        clave = (p.empresa_id, p.usuario_id, p.orden_id)
        if clave not in vistos:
            vistos.add(clave)
            salida.append(p)
    return salida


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
        pendientes = una_por_orden(await _de_la_orden(motor, pendientes, numero))
        if not pendientes:
            return "sin_aviso"
    if len(pendientes) > 1:
        return "ambigua"  # el mismo número de OC en dos empresas del mismo número: se responde con el botón o en la app
    aviso_id, empresa_id, usuario_id, orden_id, _ = pendientes[0]
    try:
        identidad = await identidad_de_persona(motor, usuario_id, empresa_id)
        rol = str(identidad.contexto.rol)
        if rol not in ROLES_QUE_RESPONDEN:
            return "rechazada"
        async with adaptador.sesion_de_empresa(motor, identidad.contexto) as sesion:
            # El canal de la persona (05 RF-ABA-151); si el plan ya no lo permite o falta el destino, rige `app`.
            if (await preferencia.canal_de_persona(sesion, usuario_id)).canal != respuesta.canal:
                return "rechazada"
            hecho = await aprobacion.responder_por_aviso(
                sesion,
                aviso_id,
                orden_id,
                palabra,
                usuario_id,
                respuesta.canal,
                respuesta.mensaje_externo,
                puede_aprobar=rol in ROLES_QUE_APRUEBAN,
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
        aviso = await aviso_vinculo.leer_aviso(sesion, usuario_id, "teams", aviso_vinculo.web_de(solicitud))
    await aviso_vinculo.enviar_aviso(correo, aviso)
    return True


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
    """La persona mandó el mensaje del enlace wa.me: el número que escribió (Meta lo da en el webhook firmado) queda PENDIENTE
    en la empresa donde pidió el enlace, y Abasto le pide confirmarlo en la app. Revisión de seguridad (21-11-2026): quien
    mandaba primero el código quedaba vinculado; ahora solo vincula «Sí, es mi número» en la misma sesión que pidió el enlace
    (`rutas.canales_persona.responder_enlace_whatsapp`), con el mismo candado por número y las mismas revisiones.

    Cuenta cada intento por número remitente (`tasa_vinculos_whatsapp_por_hora`, su SHA-256), no por IP. No deja nada pendiente
    si el código venció, ya se usó o ya tiene un número pendiente, si el número ya es de otra persona en Abasto, si la persona ya
    tiene otro número verificado en esa empresa, si la membresía no está activa o si el plan no incluye WhatsApp.
    """
    del correo  # el correo «Se vinculó tu WhatsApp» sale al confirmar en la app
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
        resultado: personas.ResultadoEnlace = "invalido"
        if con_plan:
            resultado = await numero_libre(sesion, usuario_id, personas.hash_de_destino("whatsapp", numero))
            if resultado != "ocupado":
                resultado = await personas.dejar_pendiente_por_enlace(sesion, usuario_id, "+" + numero, enlace_hash)
    if not con_plan:
        await _responder_whatsapp(solicitud, numero, TEXTO_SIN_PLAN, empresa_id, usuario_id)
        return "rechazada"
    if resultado == "ocupado":
        await _responder_whatsapp(solicitud, numero, TEXTO_NUMERO_OCUPADO, empresa_id, usuario_id)
        return "rechazada"
    if resultado == "otro_numero":
        await _responder_whatsapp(solicitud, numero, TEXTO_YA_TIENE_OTRO, empresa_id, usuario_id)
        return "rechazada"
    if resultado != "pendiente":
        await _responder_whatsapp(solicitud, numero, TEXTO_ENLACE_INVALIDO, empresa_id, usuario_id)
        return "sin_aviso"
    await _responder_whatsapp(solicitud, numero, TEXTO_CONFIRMA_EN_APP, empresa_id, usuario_id)
    return "pendiente"


async def numero_libre(sesion: AsyncSession, usuario_id: UUID, destino_hash: str) -> personas.ResultadoEnlace:
    """Revisión de seguridad (hallazgo 2): un candado por número, hasta el commit, serializa la revisión «un número por persona»
    y el UPDATE; dos mensajes (o dos «Sí») casi juntos con códigos de personas distintas no dejan el número a las dos.
    `ocupado` si el número ya está verificado por otra persona en Abasto; si no, `pendiente` (sigue)."""
    await sesion.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:dh, 0))"), {"dh": destino_hash})
    ocupado = await sesion.execute(
        text("SELECT 1 FROM app.canal_vinculos_de_destino('whatsapp', CAST(:dh AS text)) WHERE usuario_id <> :u"),
        {"dh": destino_hash, "u": usuario_id},
    )
    return "ocupado" if ocupado.first() is not None else "pendiente"


async def dar_bienvenida(solicitud: Request, numero: str, empresa_id: UUID, usuario_id: UUID, nombre: str, empresa: str) -> None:
    """Al confirmar en la app: la bienvenida fija de Abasto por WhatsApp (responde dentro de las 24 horas del mensaje)."""
    ESTADO.vinculos += 1
    await _responder_whatsapp(
        solicitud, numero.lstrip("+"), TEXTO_BIENVENIDA.format(nombre=nombre, empresa=empresa), empresa_id, usuario_id
    )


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
