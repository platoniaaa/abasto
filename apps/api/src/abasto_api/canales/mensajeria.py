"""La interfaz de canal de mensajería y la implementación simulada de WhatsApp (05 §3.15.2).

`CanalMensajeria` es lo único que el comprador digital sabe de WhatsApp. En `local`, `ci` y `pruebas` rige `WhatsAppSimulado`:
cada mensaje es un `.json` en una carpeta (`ABASTO_WHATSAPP_DIR`, por defecto `.whatsapp/` en la raíz), que la bandeja
`/dev/whatsapp` de la web muestra solo en el ambiente local. No llama a ningún servicio externo ni guarda claves.

En la nube (B10), con `ABASTO_CANALES_PROVEEDOR=real`, `crear_canal_whatsapp` devuelve `CanalReal`: WhatsApp Business Cloud API
de Meta (`canales/whatsapp_cloud.py`) y Microsoft Teams por Bot Framework (`canales/teams.py`), cada uno solo si están sus
variables. Las claves van al gestor de secretos del proveedor de nube, nunca a la base ni al repositorio.

El número verificado de cada persona y su conversación de Teams viven en `canal_persona` (`canales/personas.py`, revisión
`c4e6a8b0d2f3`): los avisos de Abastín llevan ese `destino`. Sin él, el canal real no envía y la propuesta sigue en la bandeja de
la app. El mensaje al proveedor lleva su número (`proveedor.whatsapp_pedidos`).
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
    """`whatsapp` o `teams`."""
    destino: str | None = None
    """WhatsApp: número E.164 (`+56912345678`). Teams: `service_url|conversacion_id` de Bot Framework. El simulado no lo usa."""
    referencia: str | None = None
    """La referencia de un solo uso del aviso de aprobación (`aviso_canal`): va en los botones «Dale» y «No»."""
    plantilla: str | None = None
    """El nombre de la plantilla aprobada de WhatsApp (`canales/plantillas.py`). `None`: texto libre, solo como respuesta dentro
    de las 24 horas siguientes a un mensaje de la persona (bienvenida al vincular, confirmación de «salir»)."""
    variables: tuple[str, ...] = ()
    """Las variables `{{1}}`, `{{2}}`... de la plantilla, en orden. Teams y el simulado usan `texto`."""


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
    empresa_id: UUID,
    usuario_id: UUID,
    nombre: str,
    texto: str,
    enlace: str,
    orden_id: UUID | None,
    canal: str = "whatsapp",
    destino: str | None = None,
    referencia: str | None = None,
    *,
    plantilla: str | None = None,
    variables: tuple[str, ...] = (),
) -> MensajeCanal:
    return MensajeCanal(
        uuid4(),
        datetime.now(UTC),
        empresa_id,
        usuario_id,
        nombre,
        texto,
        enlace,
        orden_id,
        canal,
        destino,
        referencia,
        plantilla,
        tuple(variables),
    )


def carpeta_whatsapp(entorno: Mapping[str, str] = os.environ) -> Path:
    valor = entorno.get("ABASTO_WHATSAPP_DIR", "").strip()
    return Path(valor) if valor else RAIZ_REPO / ".whatsapp"


class CanalNoDisponible(RuntimeError):  # noqa: N818 -- se lee como estado, igual que `AdaptadorNoDisponible`
    """El canal no está configurado en este ambiente, o el mensaje no trae `destino`. El texto nunca lleva datos personales."""


class ErrorCanal(RuntimeError):  # noqa: N818 -- igual que `ErrorCorreo`
    """El proveedor del canal rechazó o no respondió el envío. Solo lleva un código, nunca el número ni el texto."""


class CanalReal:
    """Reparte cada mensaje por su `canal` al adaptador real que esté configurado."""

    def __init__(self, whatsapp: CanalMensajeria | None, teams: CanalMensajeria | None) -> None:
        self.whatsapp = whatsapp
        self.teams = teams

    async def enviar(self, mensaje: MensajeCanal) -> None:
        adaptador = self.teams if mensaje.canal == "teams" else self.whatsapp
        if adaptador is None:
            raise CanalNoDisponible(f"el canal {mensaje.canal} no está configurado")
        if not mensaje.destino:
            raise CanalNoDisponible("el mensaje no tiene destino")
        await adaptador.enviar(mensaje)


def crear_canal_whatsapp(ambiente: str, entorno: Mapping[str, str] = os.environ) -> CanalMensajeria:
    """Simulado en `local`, `ci` y `pruebas` salvo `ABASTO_CANALES_PROVEEDOR=real` (no en local/ci); real en la nube."""
    real = entorno.get("ABASTO_CANALES_PROVEEDOR", "").strip().lower() == "real"
    if ambiente in ("local", "ci") or (ambiente in AMBIENTES_SIMULADOS and not real):
        return WhatsAppSimulado(carpeta_whatsapp(entorno))
    if not real:
        raise CanalNoDisponible("ABASTO_CANALES_PROVEEDOR no es real")
    from abasto_api.canales.teams import TeamsBot  # noqa: PLC0415 -- solo en la nube
    from abasto_api.canales.whatsapp_cloud import WhatsAppCloud  # noqa: PLC0415

    whatsapp = WhatsAppCloud.del_entorno(entorno)
    teams = TeamsBot.del_entorno(entorno)
    if whatsapp is None and teams is None:
        raise CanalNoDisponible("faltan las variables de WhatsApp y de Teams")
    return CanalReal(whatsapp, teams)
