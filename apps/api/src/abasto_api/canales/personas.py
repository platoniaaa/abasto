"""Canal de cada persona: número de WhatsApp verificado y conversación de Teams (B10, revisión `c4e6a8b0d2f3`).

- WhatsApp: la persona escribe su número; Abasto le manda un código de 6 dígitos por WhatsApp (en local, a la bandeja simulada
  `/dev/whatsapp`) y la persona lo escribe en la app. Hasta confirmarlo, el número no recibe avisos.
- Teams: la app le muestra un código de 12 caracteres (unos 59 bits al azar, `XXXX-XXXX-XXXX`; único entre los vigentes) y la
  persona se lo escribe al bot de Abasto en su chat personal de Teams; el webhook lo reconoce (`app.canal_por_codigo`) y guarda
  la conversación, la persona de Entra ID y el inquilino (`service_url|conversacion_id|aad_object_id|tenant_id`) de esa persona
  en esa empresa. Un código de 6 dígitos se adivinaba por fuerza bruta entre todas las empresas (revisión de seguridad A1).

Solo la propia persona escribe su fila (RLS restrictiva). Se guarda el SHA-256 del código, nunca el código. `destino_hash` es el
SHA-256 de `canal:clave` (el número E.164, o `conversacion_id|aad_object_id|tenant_id` en Teams), lo único que busca el webhook
entrante, que no tiene empresa: una respuesta de otra persona u otro inquilino en la misma conversación no calza.
"""

import hashlib
import hmac
import re
import secrets
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CodigoError, ErrorAbasto

CanalPersona = Literal["whatsapp", "teams"]
CANALES_PERSONA: Final = ("whatsapp", "teams")
VIGENCIA_CODIGO: Final = timedelta(minutes=10)
MAX_INTENTOS: Final = 5
_E164 = re.compile(r"\+[1-9]\d{7,14}")
TEXTO_CODIGO_WHATSAPP: Final = (
    "Tu código de Abasto para recibir los avisos de Abastín por WhatsApp es {codigo}. Vence en 10 minutos."
)
TEXTO_CODIGO_INVALIDO: Final = "El código no es correcto o venció. Pide uno nuevo."
TEXTO_SIN_INTENTOS: Final = "Hiciste demasiados intentos con este código. Pide uno nuevo."


def hash_de(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def numero_normalizado(numero: str) -> str:
    """`+56912345678`: sin espacios, guiones ni paréntesis; con `+` y entre 8 y 15 dígitos (E.164). Si no, 422."""
    limpio = re.sub(r"[\s\-().]", "", numero)
    if not limpio.startswith("+"):
        limpio = "+" + limpio
    if not _E164.fullmatch(limpio):
        raise ErrorAbasto(
            CodigoError.VALIDACION, mensaje="Escribe tu número con el código del país, por ejemplo +56 9 1234 5678."
        )
    return limpio


def clave_de_destino(canal: str, destino: str) -> str:
    """La parte del destino que identifica a la persona en el canal: el número, o `conversacion|aad|tenant` en Teams."""
    if canal == "teams":
        return destino.partition("|")[2] or destino
    return re.sub(r"\D", "", destino)


def hash_de_destino(canal: str, destino: str) -> str:
    return hash_de(f"{canal}:{clave_de_destino(canal, destino)}")


def nuevo_codigo() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


ALFABETO_TEAMS: Final = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
"""Sin `I`, `L`, `O`, `0` ni `1`, que se confunden al copiarlos a mano."""
LARGO_CODIGO_TEAMS: Final = 12
_CODIGO_TEAMS = re.compile(rf"[{ALFABETO_TEAMS}]{{{LARGO_CODIGO_TEAMS}}}")


def nuevo_codigo_teams() -> str:
    """`XXXX-XXXX-XXXX` con 12 caracteres al azar de `ALFABETO_TEAMS` (31^12, unos 59 bits)."""
    crudo = "".join(secrets.choice(ALFABETO_TEAMS) for _ in range(LARGO_CODIGO_TEAMS))
    return "-".join(crudo[i : i + 4] for i in range(0, LARGO_CODIGO_TEAMS, 4))


def codigo_teams_normalizado(texto: str) -> str | None:
    """El código sin espacios ni guiones y en mayúsculas, si tiene la forma de un código de Teams; si no, `None`."""
    limpio = re.sub(r"[\s\-]", "", texto).upper()
    return limpio if _CODIGO_TEAMS.fullmatch(limpio) else None


VIGENCIA_ENLACE: Final = timedelta(minutes=5)
"""5 minutos (revisión de seguridad, hallazgo 1): menos tiempo para usar un QR fotografiado o un enlace del historial."""
ResultadoEnlace = Literal["pendiente", "invalido", "otro_numero", "ocupado"]
LARGO_CODIGO_ENLACE: Final = 20
"""20 caracteres de `ALFABETO_TEAMS` (31^20, unos 99 bits): nadie lo escribe a mano, va en el enlace wa.me y en su QR."""
PREFIJO_ENLACE: Final = "Conectar Abasto"
_CODIGO_ENLACE = re.compile(rf"\bAB-((?:[{ALFABETO_TEAMS}]{{5}}-){{3}}[{ALFABETO_TEAMS}]{{5}})\b")


def nuevo_codigo_enlace() -> str:
    """`AB-XXXXX-XXXXX-XXXXX-XXXXX`: el prefijo `AB-` lo distingue de un «dale» o de un código de Teams."""
    crudo = "".join(secrets.choice(ALFABETO_TEAMS) for _ in range(LARGO_CODIGO_ENLACE))
    return "AB-" + "-".join(crudo[i : i + 5] for i in range(0, LARGO_CODIGO_ENLACE, 5))


def codigo_enlace_en(texto: str) -> str | None:
    """El código del enlace dentro del mensaje (`Conectar Abasto: AB-...`), normalizado sin guiones; si no hay, `None`."""
    encontrado = _CODIGO_ENLACE.search(texto.upper())
    return None if encontrado is None else encontrado.group(1).replace("-", "")


def texto_del_enlace(codigo: str) -> str:
    """El mensaje que el enlace deja escrito en WhatsApp: la persona solo aprieta «Enviar»."""
    return f"{PREFIJO_ENLACE}: {codigo}"


async def iniciar_enlace(sesion: AsyncSession, usuario_id: UUID, sid: str) -> tuple[str, datetime]:
    """Un código de un solo uso para el enlace wa.me de la persona; reemplaza al anterior (y descarta un número pendiente). Queda
    ligado a la sesión que lo pidió (`enlace_sesion_hash`): solo ella confirma el número que llegue. El número verificado que ya
    tenga sigue recibiendo avisos."""
    codigo = nuevo_codigo_enlace()
    normalizado = codigo_enlace_en(codigo)
    assert normalizado is not None
    vence = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.canal_persona (usuario_id, canal, enlace_hash, enlace_vence_en, enlace_sesion_hash) "
                "VALUES (:u, 'whatsapp', :h, now() + :v, :s) "
                "ON CONFLICT (empresa_id, usuario_id, canal) DO UPDATE SET enlace_hash = EXCLUDED.enlace_hash, "
                "enlace_vence_en = EXCLUDED.enlace_vence_en, enlace_sesion_hash = EXCLUDED.enlace_sesion_hash, "
                "enlace_numero = NULL, enlace_numero_hash = NULL, actualizado_en = now() RETURNING enlace_vence_en"
            ),
            {"u": usuario_id, "h": hash_de(normalizado), "v": VIGENCIA_ENLACE, "s": hash_de(sid)},
        )
    ).scalar_one()
    return codigo, vence


async def dejar_pendiente_por_enlace(sesion: AsyncSession, usuario_id: UUID, numero: str, enlace_hash: str) -> ResultadoEnlace:
    """El webhook, ya en el contexto de la persona dueña del código: NO vincula todavía (revisión de seguridad del 21-11-2026:
    quien mandaba primero el código quedaba vinculado). Deja el número que mandó el mensaje como pendiente hasta que la misma
    sesión que pidió el enlace lo confirme en la app; vence con el código. `invalido` si el código ya no es el vigente o ya tiene
    un número pendiente (el primero queda, y la persona ve cuál es); `otro_numero` si ya tiene otro número verificado."""
    destino = numero_normalizado(numero)
    dh = hash_de_destino("whatsapp", destino)
    hecho = (
        await sesion.execute(
            text(
                "UPDATE abasto.canal_persona SET enlace_numero = :d, enlace_numero_hash = :dh, actualizado_en = now() "
                "WHERE usuario_id = :u AND canal = 'whatsapp' AND enlace_hash = :h AND enlace_vence_en > now() "
                "AND enlace_numero IS NULL AND (verificado_en IS NULL OR destino_hash = :dh) RETURNING id"
            ),
            {"u": usuario_id, "d": destino, "dh": dh, "h": enlace_hash},
        )
    ).first()
    if hecho is None:
        otro = (
            await sesion.execute(
                text(
                    "SELECT 1 FROM abasto.canal_persona WHERE usuario_id = :u AND canal = 'whatsapp' AND enlace_hash = :h "
                    "AND enlace_vence_en > now() AND enlace_numero IS NULL AND verificado_en IS NOT NULL "
                    "AND destino_hash IS DISTINCT FROM :dh"
                ),
                {"u": usuario_id, "h": enlace_hash, "dh": dh},
            )
        ).first()
        return "otro_numero" if otro is not None else "invalido"
    await registrar_auditoria(
        sesion,
        AccionAuditada.CANAL_PERSONA_PENDIENTE,
        "usuario",
        usuario_id,
        None,
        {"canal": "whatsapp", "via": "enlace", "destino": enmascarar_pendiente(destino)},
    )
    return "pendiente"


@dataclass(frozen=True)
class Pendiente:
    numero: str
    """Completo, solo para vincularlo; a la app va `enmascarar_pendiente`."""
    numero_hash: str


async def pendiente_de_enlace(sesion: AsyncSession, usuario_id: UUID, sid: str) -> Pendiente | None:
    """El número pendiente de confirmar de esta persona, solo para la sesión que pidió el enlace y mientras el código siga
    vigente. Otra persona no ve la fila (RLS) y otra sesión de la misma persona no lo ve."""
    consulta = (
        "SELECT enlace_numero, enlace_numero_hash, enlace_sesion_hash FROM abasto.canal_persona "
        "WHERE usuario_id = :u AND canal = 'whatsapp' AND enlace_numero IS NOT NULL AND enlace_vence_en > now()"
    )
    fila = (await sesion.execute(text(consulta), {"u": usuario_id})).first()
    if fila is None or fila.enlace_sesion_hash is None or not hmac.compare_digest(fila.enlace_sesion_hash, hash_de(sid)):
        return None
    return Pendiente(str(fila.enlace_numero), str(fila.enlace_numero_hash))


async def confirmar_enlace(sesion: AsyncSession, usuario_id: UUID, pendiente: Pendiente) -> bool:
    """«Sí, es mi número»: el número pendiente queda verificado y se borra el código. La ruta ya tomó el candado por número y
    revisó que no sea de otra persona. `False` si el pendiente cambió, venció o la persona ya tiene otro número verificado."""
    hecho = (
        await sesion.execute(
            text(
                "UPDATE abasto.canal_persona SET destino = enlace_numero, destino_hash = enlace_numero_hash, "
                "verificado_en = now(), enlace_hash = NULL, enlace_vence_en = NULL, enlace_sesion_hash = NULL, "
                "enlace_numero = NULL, enlace_numero_hash = NULL, codigo_hash = NULL, codigo_vence_en = NULL, intentos = 0, "
                "actualizado_en = now() WHERE usuario_id = :u AND canal = 'whatsapp' AND enlace_numero_hash = :dh "
                "AND enlace_vence_en > now() AND (verificado_en IS NULL OR destino_hash = :dh) RETURNING id"
            ),
            {"u": usuario_id, "dh": pendiente.numero_hash},
        )
    ).first()
    if hecho is None:
        return False
    await registrar_auditoria(
        sesion, AccionAuditada.CANAL_PERSONA_VERIFICADO, "usuario", usuario_id, None, {"canal": "whatsapp", "via": "enlace"}
    )
    return True


async def rechazar_enlace(sesion: AsyncSession, usuario_id: UUID, pendiente: Pendiente) -> None:
    """«No, no fui yo»: descarta el número pendiente y el código (que ya circuló); queda en la auditoría, enmascarado."""
    await sesion.execute(
        text(
            "UPDATE abasto.canal_persona SET enlace_hash = NULL, enlace_vence_en = NULL, enlace_sesion_hash = NULL, "
            "enlace_numero = NULL, enlace_numero_hash = NULL, actualizado_en = now() "
            "WHERE usuario_id = :u AND canal = 'whatsapp'"
        ),
        {"u": usuario_id},
    )
    await registrar_auditoria(
        sesion,
        AccionAuditada.CANAL_PERSONA_RECHAZADO,
        "usuario",
        usuario_id,
        {"canal": "whatsapp", "via": "enlace", "destino": enmascarar_pendiente(pendiente.numero)},
        None,
    )


async def desvincular_por_salir(sesion: AsyncSession, usuario_id: UUID) -> bool:
    """La persona escribió «salir» desde su número: se borra su WhatsApp en esta empresa y queda en la auditoría."""
    borrada = (
        await sesion.execute(
            text("DELETE FROM abasto.canal_persona WHERE usuario_id = :u AND canal = 'whatsapp' RETURNING id"),
            {"u": usuario_id},
        )
    ).first()
    if borrada is None:
        return False
    await registrar_auditoria(
        sesion, AccionAuditada.CANAL_PERSONA_QUITADO, "usuario", usuario_id, {"canal": "whatsapp", "via": "salir"}, None
    )
    return True


def enmascarar(canal: str, destino: str | None) -> str | None:
    if destino is None:
        return None
    if canal == "whatsapp":
        return f"{destino[:4]} ···· {destino[-4:]}"
    return "Conversación de Teams vinculada"


def enmascarar_pendiente(numero: str) -> str:
    """`+56 9 **** 1234` para un celular chileno; si no, `+XX **** 1234`. Lo que ve la persona al confirmar."""
    if numero.startswith("+569") and len(numero) == 12:
        return f"+56 9 **** {numero[-4:]}"
    return f"{numero[:3]} **** {numero[-4:]}"


@dataclass(frozen=True)
class EstadoCanal:
    canal: str
    destino: str | None
    """Enmascarado: la app no vuelve a mostrar el número completo."""
    verificado_en: datetime | None
    pendiente: bool
    """Hay un código vigente esperando confirmación."""


async def listar(sesion: AsyncSession, usuario_id: UUID) -> list[EstadoCanal]:
    filas = await sesion.execute(
        text(
            "SELECT canal, destino, verificado_en, codigo_vence_en > now() AS pendiente FROM abasto.canal_persona "
            "WHERE usuario_id = :u AND NOT (destino IS NULL AND codigo_hash IS NULL) ORDER BY canal"
        ),
        {"u": usuario_id},
    )
    return [EstadoCanal(f.canal, enmascarar(f.canal, f.destino), f.verificado_en, bool(f.pendiente)) for f in filas]


async def _guardar_codigo(sesion: AsyncSession, usuario_id: UUID, canal: str, codigo: str, destino: str | None) -> None:
    """Deja el código vigente y, si cambia el destino, lo deja sin verificar hasta confirmarlo."""
    await sesion.execute(
        text(
            "INSERT INTO abasto.canal_persona (usuario_id, canal, destino, destino_hash, codigo_hash, codigo_vence_en, intentos) "
            "VALUES (:u, :c, :d, :dh, :h, now() + :v, 0) "
            "ON CONFLICT (empresa_id, usuario_id, canal) DO UPDATE SET codigo_hash = EXCLUDED.codigo_hash, "
            "codigo_vence_en = EXCLUDED.codigo_vence_en, intentos = 0, actualizado_en = now(), "
            "destino = coalesce(EXCLUDED.destino, abasto.canal_persona.destino), "
            "destino_hash = coalesce(EXCLUDED.destino_hash, abasto.canal_persona.destino_hash), "
            "verificado_en = CASE WHEN EXCLUDED.destino IS NULL OR EXCLUDED.destino = abasto.canal_persona.destino "
            "THEN abasto.canal_persona.verificado_en END"
        ),
        {
            "u": usuario_id,
            "c": canal,
            "d": destino,
            "dh": None if destino is None else hash_de_destino(canal, destino),
            "h": hash_de(codigo),
            "v": VIGENCIA_CODIGO,
        },
    )


async def iniciar_whatsapp(sesion: AsyncSession, usuario_id: UUID, numero: str) -> tuple[str, str]:
    """Guarda el número sin verificar y un código nuevo; devuelve `(número normalizado, código)` para mandarlo después de
    confirmar la transacción. El número queda sin avisos hasta que la persona escriba el código."""
    destino = numero_normalizado(numero)
    codigo = nuevo_codigo()
    await _guardar_codigo(sesion, usuario_id, "whatsapp", codigo, destino)
    return destino, codigo


async def iniciar_teams(sesion: AsyncSession, usuario_id: UUID) -> str:
    """Un código para escribirle al bot de Teams. La conversación anterior, si había, sigue hasta que llegue la nueva."""
    codigo = nuevo_codigo_teams()
    normalizado = codigo_teams_normalizado(codigo)
    assert normalizado is not None
    await _guardar_codigo(sesion, usuario_id, "teams", normalizado, None)
    return codigo


async def confirmar(sesion: AsyncSession, usuario_id: UUID, canal: str, codigo: str) -> EstadoCanal | None:
    """La persona escribe el código que le llegó por WhatsApp: si coincide y sigue vigente, el número queda verificado.

    Con un código equivocado suma el intento y devuelve `None`: la ruta confirma la transacción (el intento cuenta) y responde
    422 `CODIGO_2FA_INVALIDO`."""
    fila = (
        await sesion.execute(
            text(
                "SELECT id, codigo_hash, codigo_vence_en > now() AS vigente, intentos, destino FROM abasto.canal_persona "
                "WHERE usuario_id = :u AND canal = :c FOR UPDATE"
            ),
            {"u": usuario_id, "c": canal},
        )
    ).first()
    if fila is None or fila.codigo_hash is None or not fila.vigente or fila.destino is None:
        raise ErrorAbasto(CodigoError.CODIGO_2FA_INVALIDO, mensaje=TEXTO_CODIGO_INVALIDO)
    if fila.intentos >= MAX_INTENTOS:
        raise ErrorAbasto(CodigoError.CODIGO_2FA_INVALIDO, mensaje=TEXTO_SIN_INTENTOS)
    if not hmac.compare_digest(fila.codigo_hash, hash_de(codigo.strip())):
        await sesion.execute(text("UPDATE abasto.canal_persona SET intentos = intentos + 1 WHERE id = :id"), {"id": fila.id})
        return None
    await sesion.execute(
        text(
            "UPDATE abasto.canal_persona SET verificado_en = now(), codigo_hash = NULL, codigo_vence_en = NULL, intentos = 0, "
            "actualizado_en = now() WHERE id = :id"
        ),
        {"id": fila.id},
    )
    await registrar_auditoria(sesion, AccionAuditada.CANAL_PERSONA_VERIFICADO, "usuario", usuario_id, None, {"canal": canal})
    return next(e for e in await listar(sesion, usuario_id) if e.canal == canal)


async def vincular_teams(sesion: AsyncSession, usuario_id: UUID, service_url: str, clave: str, codigo_hash: str) -> bool:
    """El webhook de Teams, ya en el contexto de la persona dueña del código: guarda su conversación personal (con su persona
    de Entra ID y su inquilino, `clave`) como verificada. `False` si el código ya no es el vigente (pidió otro o venció)."""
    destino = f"{service_url.rstrip('/')}|{clave}"
    hecho = (
        await sesion.execute(
            text(
                "UPDATE abasto.canal_persona SET destino = :d, destino_hash = :dh, verificado_en = now(), codigo_hash = NULL, "
                "codigo_vence_en = NULL, intentos = 0, actualizado_en = now() "
                "WHERE usuario_id = :u AND canal = 'teams' AND codigo_hash = :h AND codigo_vence_en > now() RETURNING id"
            ),
            {"u": usuario_id, "d": destino, "dh": hash_de_destino("teams", destino), "h": codigo_hash},
        )
    ).first()
    if hecho is None:
        return False
    await registrar_auditoria(sesion, AccionAuditada.CANAL_PERSONA_VERIFICADO, "usuario", usuario_id, None, {"canal": "teams"})
    return True


async def quitar(sesion: AsyncSession, usuario_id: UUID, canal: str) -> None:
    await sesion.execute(
        text("DELETE FROM abasto.canal_persona WHERE usuario_id = :u AND canal = :c"), {"u": usuario_id, "c": canal}
    )
    await registrar_auditoria(sesion, AccionAuditada.CANAL_PERSONA_QUITADO, "usuario", usuario_id, {"canal": canal}, None)


async def destinos(sesion: AsyncSession, canal: str, usuario_ids: Iterable[UUID]) -> Mapping[UUID, str]:
    """El destino verificado de cada persona en este canal y esta empresa (la RLS la aísla). Sin fila, la persona no está."""
    ids = [str(u) for u in usuario_ids]
    if canal not in CANALES_PERSONA or not ids:
        return {}
    filas = await sesion.execute(
        text(
            "SELECT usuario_id, destino FROM abasto.canal_persona WHERE canal = :c AND verificado_en IS NOT NULL "
            "AND usuario_id = ANY(CAST(:ids AS uuid[]))"
        ),
        {"c": canal, "ids": ids},
    )
    return {UUID(str(f.usuario_id)): str(f.destino) for f in filas}
