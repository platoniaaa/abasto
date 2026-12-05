"""Dónde le habla Abasto a cada persona: solo en la app, por correo, por WhatsApp o por Teams (05 RF-ABA-151).

Decisión del fundador del 05-12-2026. Cada persona elige su canal (`canal_preferido`). Sin elección rige el canal que el dueño
eligió para la empresa (`empresa.abastin_canal_aprobacion`). Siempre queda acotado por el plan (`aprobacion.canales_permitidos`:
Gratis, solo la app) y por el destino: WhatsApp y Teams necesitan el número o la conversación verificados por la persona
(`canal_persona`); el correo es el de su cuenta. Si falta algo, rige la app (que siempre está disponible).

Reutiliza la infraestructura de canales que ya existe; no agrega ningún canal nuevo.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.canales import personas
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.revision_fila import comprobar_revision

Canal = Literal["app", "correo", "whatsapp", "teams"]
CANALES: Final[tuple[Canal, ...]] = ("app", "correo", "whatsapp", "teams")
TEXTO_SOLO_PREMIUM: Final = "Disponible en Premium y Corporativo."
TEXTO_SIN_VINCULO: Final = "Primero vincula tu WhatsApp."
TEXTO_SIN_TEAMS: Final = "Primero vincula tu conversación de Teams."


@dataclass(frozen=True)
class CanalEfectivo:
    canal: Canal
    destino: str | None = None
    """El número o la conversación verificados (WhatsApp, Teams) o el correo de la cuenta; con `app`, ninguno."""


@dataclass(frozen=True)
class Opcion:
    canal: Canal
    disponible: bool
    motivo: str | None = None


def efectivo(
    elegido: str | None, de_empresa: str, permitidos: Iterable[str], destino: str | None, correo: str | None
) -> CanalEfectivo:
    """La regla, sin base de datos: lo elegido (o el de la empresa), si el plan lo permite y hay a dónde mandarlo.

    WhatsApp o Teams elegidos por la persona sin el número o la conversación verificados (por ejemplo, porque los desvinculó)
    vuelven a la app. Si rige el canal de la empresa, se mantiene como hasta ahora: sin destino el canal real no entrega (la
    tarjeta de Inicio sigue) y el simulado de local y pruebas sí.
    """
    canal = elegido or de_empresa
    if canal not in CANALES or canal == "app" or canal not in tuple(permitidos):
        return CanalEfectivo("app")
    if canal == "correo":
        return CanalEfectivo("correo", correo) if correo else CanalEfectivo("app")
    if destino is None and elegido:
        return CanalEfectivo("app")
    return CanalEfectivo(canal, destino)


async def _contexto(sesion: AsyncSession) -> tuple[str, tuple[str, ...]]:
    from abasto_api.compras import aprobacion  # noqa: PLC0415 -- aprobacion importa canales.personas

    return (await aprobacion.leer(sesion)).canal, await aprobacion.canales_permitidos(sesion)


async def canales_de_personas(sesion: AsyncSession, usuario_ids: Iterable[UUID]) -> Mapping[UUID, CanalEfectivo]:
    """El canal efectivo de cada persona (la RLS deja solo las filas de la empresa del contexto)."""
    ids = list(dict.fromkeys(usuario_ids))
    if not ids:
        return {}
    de_empresa, permitidos = await _contexto(sesion)
    filas = (
        await sesion.execute(
            text(
                "SELECT u.id, u.correo, cp.canal FROM abasto.usuario u "
                "LEFT JOIN abasto.canal_preferido cp ON cp.usuario_id = u.id AND cp.empresa_id = app.empresa_actual() "
                "WHERE u.id = ANY(CAST(:ids AS uuid[]))"
            ),
            {"ids": [str(i) for i in ids]},
        )
    ).all()
    elegidos = {UUID(str(f.id)): (f.canal, f.correo) for f in filas}
    destinos = {c: await personas.destinos(sesion, c, ids) for c in ("whatsapp", "teams")}
    salida: dict[UUID, CanalEfectivo] = {}
    for uid in ids:
        elegido, correo = elegidos.get(uid, (None, None))
        canal = elegido or de_empresa
        salida[uid] = efectivo(elegido, de_empresa, permitidos, destinos.get(canal, {}).get(uid), correo)
    return salida


async def canal_de_persona(sesion: AsyncSession, usuario_id: UUID) -> CanalEfectivo:
    return (await canales_de_personas(sesion, [usuario_id]))[usuario_id]


async def elegido(sesion: AsyncSession, usuario_id: UUID) -> str | None:
    return (
        await sesion.execute(text("SELECT canal FROM abasto.canal_preferido WHERE usuario_id = :u"), {"u": usuario_id})
    ).scalar_one_or_none()


async def revision(sesion: AsyncSession, usuario_id: UUID) -> int:
    """La del `If-Match` de `PUT /abastin/mi_canal`: la de la fila de la persona, o 0 si nunca eligió."""
    valor = (
        await sesion.execute(text("SELECT revision FROM abasto.canal_preferido WHERE usuario_id = :u"), {"u": usuario_id})
    ).scalar_one_or_none()
    return 0 if valor is None else int(valor)


async def opciones(sesion: AsyncSession, usuario_id: UUID) -> list[Opcion]:
    """Lo que la persona puede elegir hoy y, si no puede, por qué (en palabras)."""
    _, permitidos = await _contexto(sesion)
    con_whatsapp = bool(await personas.destinos(sesion, "whatsapp", [usuario_id]))
    lista = [Opcion("app", True)]
    if "correo" not in permitidos:
        lista.append(Opcion("correo", False, TEXTO_SOLO_PREMIUM))
    else:
        lista.append(Opcion("correo", True))
    if "whatsapp" not in permitidos:
        lista.append(Opcion("whatsapp", False, TEXTO_SOLO_PREMIUM))
    else:
        lista.append(Opcion("whatsapp", con_whatsapp, None if con_whatsapp else TEXTO_SIN_VINCULO))
    return lista


async def guardar_canal(sesion: AsyncSession, usuario_id: UUID, canal: str, revision_vista: int | None = None) -> CanalEfectivo:
    """La persona elige dónde le habla Abasto (solo la suya: lo exige también la RLS). Auditado."""
    if revision_vista is not None:
        comprobar_revision(await revision(sesion, usuario_id), revision_vista)
    if canal not in CANALES:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Elige solo en la app, correo o WhatsApp.")
    _, permitidos = await _contexto(sesion)
    if canal not in permitidos:
        raise ErrorAbasto(
            CodigoError.FUNCION_NO_HABILITADA, mensaje=TEXTO_SOLO_PREMIUM, detalle={"funcion": "canales_mensajeria"}
        )
    if canal in ("whatsapp", "teams") and not await personas.destinos(sesion, canal, [usuario_id]):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_SIN_VINCULO if canal == "whatsapp" else TEXTO_SIN_TEAMS)
    antes = await elegido(sesion, usuario_id)
    await sesion.execute(
        text(
            "INSERT INTO abasto.canal_preferido (usuario_id, canal) VALUES (:u, :c) "
            "ON CONFLICT (empresa_id, usuario_id) DO UPDATE SET canal = EXCLUDED.canal"
        ),
        {"u": usuario_id, "c": canal},
    )
    await registrar_auditoria(
        sesion, AccionAuditada.ABASTIN_CANAL_PREFERIDO_CAMBIADO, "usuario", usuario_id, {"canal": antes}, {"canal": canal}
    )
    return await canal_de_persona(sesion, usuario_id)
