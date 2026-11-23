"""El buzón de archivos: el correo local es una carpeta con un `.eml` y un `.json` por mensaje (D16; 06 RF-ARQ-011.CA3).

Formato (versión 1, el mismo en la API y en la web): `<AAAAMMDDTHHMMSSffffffZ>_<8 hex>.eml` y `.json`, con las claves, en
este orden, `v`, `id`, `creado_en`, `pieza`, `tipo`, `destinatario`, `remitente`, `asunto`, `enlaces`, `referencia` y
`archivo`. El `.json` se escribe después del `.eml`, de modo que un `.json` siempre tiene su par. Ningún error de este módulo
lleva una dirección, un enlace o un cuerpo: solo su código (06 RF-API-021.CA6).
"""

import asyncio
import email
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email import policy
from email.message import EmailMessage
from email.utils import format_datetime
from pathlib import Path
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from abasto_api.correo.lista_permitida import AMBIENTES_CON_LISTA, destinatario_permitido, validar_destinatario
from abasto_api.correo.mensaje import ErrorBuzon, MensajeCorreo, ResultadoEnvio
from abasto_api.correo.plantillas import limpiar_linea
from abasto_api.correo.remitentes import Remitentes

VERSION_DEL_FORMATO = 1
ZONA_SANTIAGO = ZoneInfo("America/Santiago")


def ahora_en_santiago() -> datetime:
    """El instante actual, con el desfase de America/Santiago."""
    return datetime.now(ZONA_SANTIAGO)


@dataclass(frozen=True)
class RegistroBuzon:
    """Un mensaje del buzón, leído de su `.json`. El cuerpo se lee del `.eml` solo cuando se pide."""

    id: UUID
    creado_en: datetime
    pieza: str
    tipo: str
    destinatario: str
    remitente: str
    asunto: str
    enlaces: tuple[str, ...]
    entidad: str | None
    entidad_id: UUID | None
    empresa_id: UUID | None
    ruta_eml: Path

    def _cuerpo(self, tipo: str) -> str:
        correo = email.message_from_bytes(self.ruta_eml.read_bytes(), policy=policy.default)
        parte = correo.get_body((tipo,))
        return str(parte.get_content()) if parte is not None else ""

    @property
    def texto(self) -> str:
        """El cuerpo de texto plano del correo."""
        return self._cuerpo("plain")

    @property
    def html(self) -> str:
        """El cuerpo HTML del correo."""
        return self._cuerpo("html")


class BuzonArchivos:
    """Un `AdaptadorCorreo` que escribe cada correo en una carpeta. Nada sale de la máquina."""

    def __init__(
        self,
        carpeta: Path,
        remitente: str | Remitentes,
        ambiente: str,
        pieza: str = "api",
        ahora: Callable[[], datetime] = ahora_en_santiago,
    ) -> None:
        self._carpeta = carpeta
        self._remitentes = remitente if isinstance(remitente, Remitentes) else Remitentes.unico(remitente)
        self._ambiente = ambiente
        self._pieza = pieza
        self._ahora = ahora

    async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio:
        """Escribe el correo. Fuera de la lista permitida (local, ci y pruebas) no escribe y devuelve `suprimido_en_pruebas`."""
        destinatario = validar_destinatario(mensaje.destinatario)
        if self._ambiente in AMBIENTES_CON_LISTA and not destinatario_permitido(destinatario, self._ambiente):
            return ResultadoEnvio("suprimido_en_pruebas", None)
        identificador, instante = uuid4(), self._ahora()
        nombre = f"{instante.astimezone(UTC):%Y%m%dT%H%M%S%f}Z_{identificador.hex[:8]}"
        asunto = limpiar_linea(mensaje.asunto)
        de, responder_a = self._remitentes.encabezados(mensaje)
        remitente = limpiar_linea(de)
        registro = {
            "v": VERSION_DEL_FORMATO,
            "id": str(identificador),
            "creado_en": instante.isoformat(),
            "pieza": self._pieza,
            "tipo": mensaje.plantilla,
            "destinatario": destinatario,
            "remitente": remitente,
            "asunto": asunto,
            "enlaces": list(mensaje.enlaces),
            "referencia": {
                "entidad": mensaje.entidad,
                "entidad_id": None if mensaje.entidad_id is None else str(mensaje.entidad_id),
                "empresa_id": None if mensaje.empresa_id is None else str(mensaje.empresa_id),
            },
            "archivo": f"{nombre}.eml",
        }
        eml = _armar_eml(mensaje, destinatario, remitente, asunto, identificador, instante, responder_a)
        contenido_json = (json.dumps(registro, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        try:
            await asyncio.to_thread(self._escribir, nombre, eml, contenido_json)
        except OSError:
            raise ErrorBuzon from None  # el error del sistema nombra rutas: no se propaga
        return ResultadoEnvio("enviado", f"buzon-{identificador}")

    def _escribir(self, nombre: str, eml: bytes, contenido_json: bytes) -> None:
        self._carpeta.mkdir(parents=True, exist_ok=True)
        for sufijo, datos in ((".eml", eml), (".json", contenido_json)):  # el `.json` va después: siempre tiene su par
            destino = self._carpeta / f"{nombre}{sufijo}"
            temporal = self._carpeta / f"{nombre}{sufijo}.tmp"
            try:
                temporal.write_bytes(datos)
                os.replace(temporal, destino)
            finally:
                temporal.unlink(missing_ok=True)


def _armar_eml(
    mensaje: MensajeCorreo,
    destinatario: str,
    remitente: str,
    asunto: str,
    identificador: UUID,
    instante: datetime,
    responder_a: str | None = None,
) -> bytes:
    correo = EmailMessage()
    correo["From"] = remitente
    correo["To"] = destinatario
    correo["Subject"] = asunto
    correo["Date"] = format_datetime(instante)
    correo["Message-ID"] = f"<{identificador}@abasto.test>"
    correo["X-Abasto-Tipo"] = mensaje.plantilla
    if responder_a is not None:
        correo["Reply-To"] = responder_a
    if mensaje.baja is not None:
        correo["List-Unsubscribe"] = f"<{limpiar_linea(mensaje.baja)}>"
        correo["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    correo.set_content(mensaje.texto, charset="utf-8", cte="base64")
    correo.add_alternative(mensaje.html, subtype="html", charset="utf-8", cte="base64")
    for adjunto in mensaje.adjuntos:
        principal, _, secundario = adjunto.tipo.partition("/")
        correo.add_attachment(adjunto.contenido, maintype=principal, subtype=secundario, filename=limpiar_linea(adjunto.nombre))
    return correo.as_bytes()


def _opcional(valor: object) -> UUID | None:
    return None if valor is None else UUID(str(valor))


def _leer_registro(ruta_json: Path) -> RegistroBuzon | None:
    """El registro de un `.json`, o `None` si está a medias, no se puede leer o es de otra versión."""
    try:
        datos = json.loads(ruta_json.read_text(encoding="utf-8"))
        if datos.get("v") != VERSION_DEL_FORMATO:
            return None
        ruta_eml = ruta_json.with_name(str(datos["archivo"]))
        if not ruta_eml.is_file():
            return None
        referencia = datos["referencia"]
        return RegistroBuzon(
            id=UUID(datos["id"]),
            creado_en=datetime.fromisoformat(datos["creado_en"]),
            pieza=str(datos["pieza"]),
            tipo=str(datos["tipo"]),
            destinatario=str(datos["destinatario"]),
            remitente=str(datos["remitente"]),
            asunto=str(datos["asunto"]),
            enlaces=tuple(str(e) for e in datos["enlaces"]),
            entidad=referencia["entidad"],
            entidad_id=_opcional(referencia["entidad_id"]),
            empresa_id=_opcional(referencia["empresa_id"]),
            ruta_eml=ruta_eml,
        )
    except OSError, ValueError, KeyError, TypeError, AttributeError:
        return None


def listar_mensajes(carpeta: Path, *, ultimos: int | None = None, para: str | None = None) -> list[RegistroBuzon]:
    """Los mensajes del buzón, el más nuevo primero. Ignora los `.json` sin `.eml`, los ilegibles y los de otra versión."""
    if not carpeta.is_dir():
        return []
    registros = [r for r in (_leer_registro(ruta) for ruta in carpeta.glob("*.json")) if r is not None]
    if para is not None:
        buscado = para.strip().lower()
        registros = [r for r in registros if r.destinatario == buscado]
    registros.sort(key=lambda r: (r.creado_en, r.ruta_eml.name), reverse=True)
    return registros if ultimos is None else registros[:ultimos]
