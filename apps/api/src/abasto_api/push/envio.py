"""El envío de un aviso push: qué eventos lo llevan, qué dice y por dónde sale (proto/pwa).

- `EVENTOS_PUSH`: «orden lista para aprobar» y las alertas importantes. Los demás avisos quedan en la bandeja y el correo.
- `PushSimulado` (ambientes `local`, `ci` y `pruebas`): escribe cada mensaje en `.push/` (o `ABASTO_PUSH_DIR`), que la página
  `/dev/push` de la web muestra solo en local. No llama a ningún servicio externo. Un `endpoint` terminado en `/vencida` responde
  410, como un servicio real cuando la persona desinstaló la app o revocó el permiso.
- `WebPushVapid` (los demás): cifra con RFC 8291 y firma con VAPID; el servicio de push de cada navegador (FCM, Mozilla, Apple)
  lo entrega. Sin claves VAPID en el entorno no hay push y el aviso sigue en la bandeja y el correo.

El texto del aviso viaja cifrado de punta a punta, pero se ve en la pantalla bloqueada: lleva lo mismo que la bandeja, sin montos
ni datos de proveedores: el cuerpo sale de `PLANTILLAS`, no del texto de la bandeja.
"""

import ipaddress
import json
import os
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, Protocol
from urllib.parse import urlsplit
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


PLANTILLAS: Final[Mapping[str, tuple[str, str]]] = {
    "oc.por_aprobar": ("Orden lista para aprobar", "Tienes una orden de compra esperando tu aprobación. Toca para revisarla."),
    "oc.atrasada": ("Orden atrasada", "Una orden de compra no ha llegado a tiempo. Toca para ver cuál."),
    "oc.envio_fallido": ("No pudimos enviar una orden", "El envío de una orden de compra falló. Toca para revisarla."),
    "oc.correo_pausado": ("Envío de órdenes en pausa", "El correo de envío de órdenes quedó en pausa. Toca para revisarlo."),
    "corrida.fallida": ("El cálculo falló", "El cálculo de reposición no terminó. Toca para ver el detalle."),
    "carga.en_cuarentena": ("Carga en revisión", "Una carga de datos quedó en cuarentena. Toca para revisarla."),
    "traslado.con_diferencia": ("Traslado con diferencia", "Un traslado llegó con diferencias. Toca para revisarlo."),
    "ia.tope_alcanzado": (
        "Abastín llegó a su tope",
        "Se alcanzó el tope de uso de Abastín de este mes. Toca para ver el detalle.",
    ),
    "empresa.suspendida": ("Empresa suspendida", "Tu empresa quedó suspendida en Abasto. Toca para ver qué hacer."),
}
"""Lo que dice cada push. Se ve en la pantalla bloqueada: texto fijo por evento, nunca el `texto` libre de la bandeja (que puede
traer montos o proveedores). El detalle está al abrirlo, ya con sesión."""


def mensaje_de_aviso(evento: str, texto: str, entidad: str | None, entidad_id: UUID | None, notificacion_id: UUID) -> MensajePush:
    del texto  # a propósito: ver PLANTILLAS
    titulo, cuerpo = PLANTILLAS.get(evento, ("Abasto", "Tienes un aviso nuevo en Abasto. Toca para verlo."))
    return MensajePush(
        titulo, cuerpo, url_del_aviso(entidad, entidad_id, notificacion_id), f"aviso-{notificacion_id}", evento in URGENTES
    )


SERVICIOS_PUSH: Final = ("fcm.googleapis.com", "web.push.apple.com")
SUFIJOS_SERVICIOS_PUSH: Final = (".push.services.mozilla.com", ".notify.windows.com", ".push.apple.com")


def endpoint_permitido(endpoint: str) -> bool:
    """Solo `https` a un servicio de push conocido (FCM, Mozilla, Apple, Windows), en el puerto 443 y sin IP literal: así el
    servidor nunca hace un POST firmado a una dirección que eligió quien se suscribió (SSRF)."""
    try:
        url = urlsplit(endpoint)
        puerto = url.port
    except ValueError:
        return False
    host = (url.hostname or "").lower().rstrip(".")
    if url.scheme != "https" or not host or url.username or url.password or puerto not in (None, 443):
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return host in SERVICIOS_PUSH or host.endswith(SUFIJOS_SERVICIOS_PUSH)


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
        if not endpoint_permitido(destino.endpoint):
            return ResultadoPush.VENCIDA  # nunca se llama a un host que no sea un servicio de push conocido; la fila se borra
        cuerpo = cifrar(destino.p256dh, destino.auth, mensaje.carga())
        cabeceras = {
            "Authorization": cabecera_autorizacion(self.claves, destino.endpoint),
            "Content-Encoding": "aes128gcm",
            "Content-Type": "application/octet-stream",
            "TTL": str(TTL_SEGUNDOS),
            "Urgency": "high" if mensaje.urgente else "normal",
            "Topic": mensaje.etiqueta.replace("-", "")[:32],
        }
        cliente = self.cliente or httpx.AsyncClient(timeout=10, follow_redirects=False)
        try:
            respuesta = await cliente.post(destino.endpoint, content=cuerpo, headers=cabeceras, follow_redirects=False)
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
    if claves is None or not entorno.get("ABASTO_VAPID_CONTACTO", "").strip():
        return None  # fuera de local el contacto VAPID es obligatorio: nunca sale el de relleno
    return WebPushVapid(claves)
