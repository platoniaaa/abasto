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
from abasto_api.claves import ClavesSolicitud
from abasto_api.compras import aprobacion
from abasto_api.compras.comprador import Envio
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.mensaje import MensajeCorreo
from abasto_api.errores import ErrorAbasto
from abasto_api.permisos import MATRIZ, Accion
from abasto_api.registros import obtener_registrador

Resultado = Literal["aplicada", "ya_respondida", "sin_aviso", "ambigua", "no_entendida", "rechazada", "vinculada"]
ROLES_QUE_APRUEBAN: Final = frozenset(r.value for r in MATRIZ[Accion.ORDENES_COMPRA_APROBAR])
PLANTILLA_TEAMS_VINCULADO: Final = "canal_teams_vinculado"
TEXTO_TEAMS_VINCULADO: Final = (
    "Hola {nombre}: tu cuenta de Microsoft Teams quedó vinculada a Abasto en {empresa}. Desde ahora Abastín te avisará por "
    "Teams y podrás aprobar sus pedidos desde ahí. Si no fuiste tú, quita Teams en Abastín > Mis canales y avísanos."
)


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
