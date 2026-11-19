"""La interfaz de canal de mensajería y la implementación simulada de WhatsApp (05 §3.15.2).

`CanalMensajeria` es lo único que el comprador digital sabe de WhatsApp. En `local`, `ci` y `pruebas` rige `WhatsAppSimulado`:
cada mensaje es un `.json` en una carpeta (`ABASTO_WHATSAPP_DIR`, por defecto `.whatsapp/` en la raíz), que la bandeja
`/dev/whatsapp` de la web muestra solo en el ambiente local. No llama a ningún servicio externo ni guarda claves.

TODO(definitiva): `WhatsAppCloud`, contra WhatsApp Business Cloud API (plantilla aprobada con botón «Dale», número de la persona
verificado, webhook firmado que entrega la respuesta a `aprobacion.responder`). Las claves van al gestor de secretos, nunca a la
base ni al repositorio.
"""

import json
import os
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, Protocol
from uuid import UUID, uuid4

from abasto_api.ubicaciones import RAIZ_REPO

AMBIENTES_SIMULADOS: Final = ("local", "ci", "pruebas")


@dataclass(frozen=True)
class MensajeCanal:
    id: UUID
    creado_en: datetime
    empresa_id: UUID
    usuario_id: UUID
    nombre: str
    texto: str
    enlace: str
    orden_id: UUID | None
    canal: str = "whatsapp"
    """`whatsapp` o `teams`: Teams va simulado igual que WhatsApp (TODO(definitiva): Microsoft Graph)."""


class CanalMensajeria(Protocol):
    async def enviar(self, mensaje: MensajeCanal) -> None: ...


class WhatsAppSimulado:
    """Escribe cada mensaje en `carpeta` (uno por archivo, nombre ordenable por fecha)."""

    def __init__(self, carpeta: Path) -> None:
        self.carpeta = carpeta

    async def enviar(self, mensaje: MensajeCanal) -> None:
        self.carpeta.mkdir(parents=True, exist_ok=True)
        datos = {k: str(v) if isinstance(v, (UUID, datetime)) else v for k, v in asdict(mensaje).items()}
        nombre = f"{mensaje.creado_en.strftime('%Y%m%dT%H%M%S%fZ')}_{mensaje.id.hex[:8]}.json"
        temporal = self.carpeta / (nombre + ".tmp")
        temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
        temporal.replace(self.carpeta / nombre)

    def leer(self, empresa_id: UUID, usuario_id: UUID | None = None) -> list[dict[str, str]]:
        """Los mensajes de la empresa (y de la persona), del más nuevo al más viejo. Solo para la bandeja local."""
        if not self.carpeta.is_dir():
            return []
        salida = []
        for ruta in sorted(self.carpeta.glob("*.json"), reverse=True):
            try:
                datos = json.loads(ruta.read_text(encoding="utf-8"))
            except OSError, ValueError:
                continue
            if datos.get("empresa_id") == str(empresa_id) and (usuario_id is None or datos.get("usuario_id") == str(usuario_id)):
                salida.append(datos)
        return salida


def nuevo_mensaje(
    empresa_id: UUID, usuario_id: UUID, nombre: str, texto: str, enlace: str, orden_id: UUID | None, canal: str = "whatsapp"
) -> MensajeCanal:
    return MensajeCanal(uuid4(), datetime.now(UTC), empresa_id, usuario_id, nombre, texto, enlace, orden_id, canal)


def carpeta_whatsapp(entorno: Mapping[str, str] = os.environ) -> Path:
    valor = entorno.get("ABASTO_WHATSAPP_DIR", "").strip()
    return Path(valor) if valor else RAIZ_REPO / ".whatsapp"


class CanalNoDisponible(RuntimeError):  # noqa: N818 -- se lee como estado, igual que `AdaptadorNoDisponible`
    """Fuera de los ambientes simulados todavía no hay WhatsApp real (TODO(definitiva): `WhatsAppCloud`)."""


def crear_canal_whatsapp(ambiente: str) -> WhatsAppSimulado:
    if ambiente in AMBIENTES_SIMULADOS:
        return WhatsAppSimulado(carpeta_whatsapp())
    raise CanalNoDisponible("WhatsApp Business Cloud API queda para la versión definitiva")
