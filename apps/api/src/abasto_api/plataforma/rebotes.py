"""Correos rebotados (06 RF-ARQ-010.CA5; docs/superpowers/specs/2026-11-27-cobro.md, §4).

El proveedor de correo (Resend) avisa los rebotes y las quejas con un webhook firmado al estilo Svix: cabeceras `svix-id`,
`svix-timestamp` y `svix-signature` (`v1,<base64>` separadas por espacios), HMAC-SHA256 de `<id>.<timestamp>.<cuerpo>` con el
secreto `whsec_<base64>` de `ABASTO_CORREO_WEBHOOK_SECRETO`. Sin ese secreto el webhook no existe (404), como los de canales.

Un rebote nunca dispara un reenvío; además, `correo.ciclo.destino_rebotado` deja de escribirle a esa dirección por 30 días, en
los correos del ciclo y en la cola `correo.enviar`. El rebote de un correo de OC marca la OC y puede pausar el correo de OC de la
empresa (`compras.rebotes_oc`; spec 2026-11-27-rebotes).
"""

import base64
import binascii
import hashlib
import hmac
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.bd.adaptador import ContextoC7, sesion_de_empresa, sesion_de_plataforma
from abasto_api.compras import rebotes_oc
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo

TOLERANCIA_SEGUNDOS: Final = 5 * 60
TIPOS: Final[Mapping[str, str]] = {"email.bounced": "rebote", "email.complained": "queja"}
DIAS_AVISO_EN_LA_APP: Final = 7
_PREFIJO_SECRETO: Final = "whsec_"


def _clave(secreto: str) -> bytes | None:
    crudo = secreto.removeprefix(_PREFIJO_SECRETO)
    try:
        return base64.b64decode(crudo, validate=True)
    except binascii.Error, ValueError:
        return None


def firma(secreto: str, mensaje_id: str, instante: str, cuerpo: bytes) -> str:
    """La firma `v1,<base64>` que manda el proveedor (también la usan las pruebas)."""
    clave = _clave(secreto)
    if clave is None:
        raise ValueError("secreto inválido")
    firmado = f"{mensaje_id}.{instante}.".encode() + cuerpo
    return "v1," + base64.b64encode(hmac.new(clave, firmado, hashlib.sha256).digest()).decode("ascii")


def firma_valida(
    secreto: str, mensaje_id: str | None, instante: str | None, firmas: str | None, cuerpo: bytes, ahora: datetime | None = None
) -> bool:
    """Comprueba la firma y que el instante esté dentro de 5 minutos (un reenvío viejo no sirve)."""
    if not (secreto and mensaje_id and instante and firmas) or _clave(secreto) is None:
        return False
    try:
        segundos = int(instante)
    except ValueError:
        return False
    if abs((ahora or datetime.now(UTC)).timestamp() - segundos) > TOLERANCIA_SEGUNDOS:
        return False
    esperada = firma(secreto, mensaje_id, instante, cuerpo)
    return any(hmac.compare_digest(esperada, f) for f in firmas.split() if f.startswith("v1,"))


def tipo_y_mensaje(datos: Mapping[str, Any]) -> tuple[str, str] | None:
    """`(rebote|queja, id del mensaje en el proveedor)` del evento, o `None` si es de otro tipo o viene incompleto."""
    tipo = TIPOS.get(str(datos.get("type") or ""))
    contenido = datos.get("data")
    mensaje = contenido.get("email_id") if isinstance(contenido, Mapping) else None
    if tipo is None or not isinstance(mensaje, str) or not mensaje.strip():
        return None
    return tipo, mensaje.strip()


_REGISTRAR = text("SELECT envio_correo_id, empresa_id, nuevo FROM app.registrar_rebote_correo(:mensaje, :tipo)")
_CANDADO_DEL_ENVIO = text("SELECT pg_advisory_xact_lock(hashtext('abasto.envio_correo.rebote:' || CAST(:id AS text)))")
_YA_APLICADO = text(
    "SELECT 1 FROM abasto.auditoria WHERE entidad = 'envio_correo' AND entidad_id = :id AND accion = :accion LIMIT 1"
)


async def registrar(motor: AsyncEngine, mensaje_id: str, tipo: str, traza: str) -> int:
    """Marca el envío `enviado → rebotado` una sola vez (función de puerta: el webhook no tiene empresa) y lo audita en la
    empresa del correo, con actor sistema. Devuelve cuántos envíos cambió (0 si ya estaba marcado o no es nuestro).

    Lo de la empresa (auditoría, OC rebotada, aviso y pausa) va en otra transacción. Si esa falla, el reintento del webhook lo
    aplica: la función devuelve también los envíos ya rebotados y aquí se aplica, una sola vez, a los que aún no tienen la
    auditoría `envio_correo.rebotado` (con un candado por envío, dos reintentos a la vez no lo duplican)."""
    async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(traza)) as sesion:
        filas = [
            (UUID(str(f.envio_correo_id)), None if f.empresa_id is None else UUID(str(f.empresa_id)), bool(f.nuevo))
            for f in await sesion.execute(_REGISTRAR, {"mensaje": mensaje_id, "tipo": tipo})
        ]
        for envio_id, empresa_id, nuevo in filas:
            if empresa_id is None and nuevo:
                await _auditar(sesion, envio_id, tipo, sin_empresa=True)
    for envio_id, empresa_id, _ in filas:
        if empresa_id is not None:
            async with sesion_de_empresa(motor, ContextoC7.de_trabajo(empresa_id, traza, None)) as sesion:
                await sesion.execute(_CANDADO_DEL_ENVIO, {"id": envio_id})
                aplicado = {"id": envio_id, "accion": Accion.ENVIO_CORREO_REBOTADO.value}
                if (await sesion.execute(_YA_APLICADO, aplicado)).first() is not None:
                    continue
                await _auditar(sesion, envio_id, tipo, sin_empresa=False)
                await rebotes_oc.al_rebotar(sesion, envio_id)  # OC rebotada y pausa del correo de OC (spec 2026-11-27-rebotes)
    return sum(1 for _, _, nuevo in filas if nuevo)


async def _auditar(sesion: AsyncSession, envio_id: UUID, tipo: str, *, sin_empresa: bool) -> None:
    await registrar_auditoria(
        sesion,
        Accion.ENVIO_CORREO_REBOTADO,
        "envio_correo",
        envio_id,
        {"id": envio_id, "estado": "enviado"},
        {"id": envio_id, "estado": "rebotado", "rebote_tipo": tipo},
        sin_empresa=sin_empresa,
    )


_RECIENTES = text(
    """
    SELECT DISTINCT ON (lower(destinatario)) id, destinatario, rebote_tipo, rebotado_en
      FROM abasto.envio_correo
     WHERE estado = 'rebotado' AND rebotado_en > now() - make_interval(days => :dias)
     ORDER BY lower(destinatario), rebotado_en DESC
    """
)


async def recientes(sesion: AsyncSession) -> list[dict[str, Any]]:
    """Los rebotes de la empresa del contexto en los últimos 7 días, uno por dirección (la RLS deja ver solo los suyos)."""
    filas = [dict(f) for f in (await sesion.execute(_RECIENTES, {"dias": DIAS_AVISO_EN_LA_APP})).mappings()]
    return sorted(filas, key=lambda f: f["rebotado_en"], reverse=True)
