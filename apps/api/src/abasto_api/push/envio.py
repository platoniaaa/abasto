"""El envío de un aviso push: qué eventos lo llevan, qué dice y por dónde sale (proto/pwa).

- `EVENTOS_PUSH`: «orden lista para aprobar» y las alertas importantes. Los demás avisos quedan en la bandeja y el correo.
- `PushSimulado` (ambientes `local`, `ci` y `pruebas`): escribe cada mensaje en `.push/` (o `ABASTO_PUSH_DIR`), que la página
  `/dev/push` de la web muestra solo en local. No llama a ningún servicio externo. Un `endpoint` terminado en `/vencida` responde
  410, como un servicio real cuando la persona desinstaló la app o revocó el permiso.
- `WebPushVapid` (los demás): cifra con RFC 8291 y firma con VAPID; el servicio de push de cada navegador (FCM, Mozilla, Apple)
  lo entrega. Sin claves VAPID en el entorno no hay push y el aviso sigue en la bandeja y el correo.

El texto del aviso viaja cifrado de punta a punta, pero se ve en la pantalla bloqueada: lleva lo mismo que la bandeja, sin montos
ni datos de proveedores más allá del número de la OC.
"""

import json
import os
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, Protocol
from uuid import UUID, uuid4

import httpx

from abasto_api.canales.mensajeria import AMBIENTES_SIMULADOS
from abasto_api.push.vapid import ClavesVapid, cabecera_autorizacion, cifrar, claves_del_entorno
from abasto_api.ubicaciones import RAIZ_REPO

EVENTOS_PUSH: Final = frozenset(
    {
        "oc.por_aprobar",
        "oc.atrasada",
        "oc.envio_fallido",
        "oc.correo_pausado",
        "corrida.fallida",
        "carga.en_cuarentena",
        "traslado.con_diferencia",
        "ia.tope_alcanzado",
        "empresa.suspendida",
    }
)
"""Los avisos que también salen por push a quien lo activó (y no apagó ese aviso en sus preferencias)."""

URGENTES: Final = frozenset({"oc.por_aprobar", "oc.envio_fallido", "corrida.fallida"})
TTL_SEGUNDOS: Final = 24 * 3600
LARGO_MAXIMO_TEXTO: Final = 180


@dataclass(frozen=True)
class MensajePush:
    titulo: str
    cuerpo: str
    url: str
    etiqueta: str
    """`tag` de la notificación: una nueva del mismo aviso reemplaza a la anterior en vez de apilarse."""
    urgente: bool = False

    def carga(self) -> bytes:
        return json.dumps(
            {"titulo": self.titulo, "cuerpo": self.cuerpo, "url": self.url, "etiqueta": self.etiqueta}, ensure_ascii=False
        ).encode("utf-8")


def url_del_aviso(entidad: str | None, entidad_id: UUID | None, notificacion_id: UUID) -> str:
    """Ruta relativa que abre la notificación: la orden si el aviso es de una OC, si no la bandeja de Inicio."""
    if entidad == "orden_compra" and entidad_id is not None:
        return f"/ordenes/{entidad_id}"
    if entidad == "traslado" and entidad_id is not None:
        return f"/traslados/{entidad_id}"
    return f"/inicio?aviso={notificacion_id}"


def mensaje_de_aviso(evento: str, texto: str, entidad: str | None, entidad_id: UUID | None, notificacion_id: UUID) -> MensajePush:
    titulo = "Orden lista para aprobar" if evento == "oc.por_aprobar" else "Abasto"
    cuerpo = texto if len(texto) <= LARGO_MAXIMO_TEXTO else texto[: LARGO_MAXIMO_TEXTO - 1] + "…"
    return MensajePush(
        titulo, cuerpo, url_del_aviso(entidad, entidad_id, notificacion_id), f"aviso-{notificacion_id}", evento in URGENTES
    )


@dataclass(frozen=True)
class Destino:
    """Una suscripción, como la entregó el navegador."""

    id: UUID
    endpoint: str
    p256dh: str
    auth: str


class ResultadoPush:
    ENVIADO: Final = "enviado"
    VENCIDA: Final = "vencida"
    """El servicio respondió 404 o 410: la suscripción ya no existe y se borra."""
    FALLIDO: Final = "fallido"


class AdaptadorPush(Protocol):
    async def enviar(self, destino: Destino, mensaje: MensajePush, *, empresa_id: UUID, usuario_id: UUID) -> str: ...


class PushSimulado:
    """Escribe cada mensaje en `carpeta` (uno por archivo, nombre ordenable por fecha). Nunca guarda el endpoint ni las claves."""

    def __init__(self, carpeta: Path) -> None:
        self.carpeta = carpeta

    async def enviar(self, destino: Destino, mensaje: MensajePush, *, empresa_id: UUID, usuario_id: UUID) -> str:
        if destino.endpoint.endswith("/vencida"):
            return ResultadoPush.VENCIDA
        self.carpeta.mkdir(parents=True, exist_ok=True)
        ahora = datetime.now(UTC)
        datos = {
            "id": str(uuid4()),
            "creado_en": ahora.isoformat(),
            "empresa_id": str(empresa_id),
            "usuario_id": str(usuario_id),
            "suscripcion_id": str(destino.id),
            **asdict(mensaje),
        }
        nombre = f"{ahora.strftime('%Y%m%dT%H%M%S%fZ')}_{datos['id'][:8]}.json"
        temporal = self.carpeta / (nombre + ".tmp")
        temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
        temporal.replace(self.carpeta / nombre)
        return ResultadoPush.ENVIADO

    def leer(self, empresa_id: UUID, usuario_id: UUID) -> list[dict[str, object]]:
        """Los mensajes de la persona en la empresa, del más nuevo al más viejo. Solo para la página local."""
        if not self.carpeta.is_dir():
            return []
        salida: list[dict[str, object]] = []
        for ruta in sorted(self.carpeta.glob("*.json"), reverse=True):
            try:
                datos = json.loads(ruta.read_text(encoding="utf-8"))
            except OSError, ValueError:
                continue
            if datos.get("empresa_id") == str(empresa_id) and datos.get("usuario_id") == str(usuario_id):
                salida.append(datos)
        return salida


class WebPushVapid:
    """El envío real. TODO(definitiva): probarlo contra los servicios de Chrome, Firefox y Safari antes de abrirlo a clientes."""

    def __init__(self, claves: ClavesVapid, cliente: httpx.AsyncClient | None = None) -> None:
        self.claves = claves
        self.cliente = cliente

    async def enviar(self, destino: Destino, mensaje: MensajePush, *, empresa_id: UUID, usuario_id: UUID) -> str:
        del empresa_id, usuario_id
        cuerpo = cifrar(destino.p256dh, destino.auth, mensaje.carga())
        cabeceras = {
            "Authorization": cabecera_autorizacion(self.claves, destino.endpoint),
            "Content-Encoding": "aes128gcm",
            "Content-Type": "application/octet-stream",
            "TTL": str(TTL_SEGUNDOS),
            "Urgency": "high" if mensaje.urgente else "normal",
            "Topic": mensaje.etiqueta.replace("-", "")[:32],
        }
        cliente = self.cliente or httpx.AsyncClient(timeout=10)
        try:
            respuesta = await cliente.post(destino.endpoint, content=cuerpo, headers=cabeceras)
        finally:
            if self.cliente is None:
                await cliente.aclose()
        if respuesta.status_code in (404, 410):
            return ResultadoPush.VENCIDA
        if 200 <= respuesta.status_code < 300:
            return ResultadoPush.ENVIADO
        return ResultadoPush.FALLIDO


def carpeta_push(entorno: Mapping[str, str] = os.environ) -> Path:
    valor = entorno.get("ABASTO_PUSH_DIR", "").strip()
    return Path(valor) if valor else RAIZ_REPO / ".push"


def es_simulado(ambiente: str) -> bool:
    return ambiente in AMBIENTES_SIMULADOS


def crear_adaptador_push(ambiente: str, entorno: Mapping[str, str] = os.environ) -> AdaptadorPush | None:
    """El simulado en local, CI y pruebas; el real si hay claves VAPID; si no, ninguno (no hay push, el resto sigue)."""
    if es_simulado(ambiente):
        return PushSimulado(carpeta_push(entorno))
    claves = claves_del_entorno(entorno)
    return None if claves is None else WebPushVapid(claves)
