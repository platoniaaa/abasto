"""La invitación de calendario (.ics, RFC 5545) de la reunión de puesta en marcha (01 RF-PLAT-074.CA5).

- `DTSTART` y `DTEND` van en hora de Santiago con `TZID=America/Santiago`, y el `VTIMEZONE` se arma desde la base de zonas
  (tzdata) con los cambios de horario reales alrededor de la reunión: así el calendario la muestra a la hora correcta aunque
  Chile cambie de horario entre medio. `DTSTAMP` va en UTC.
- `UID` es estable (`reunion-<id>@abasto`): reprogramar manda el mismo `UID` con `SEQUENCE` mayor y el calendario la mueve;
  cancelar manda `METHOD:CANCEL` y `STATUS:CANCELLED` con ese `UID`.
- Los textos se escapan (`\\`, `;`, `,` y saltos de línea) y las líneas se doblan a 75 octetos.
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

ZONA = "America/Santiago"
_ZONA = ZoneInfo(ZONA)
Metodo = Literal["REQUEST", "CANCEL"]


@dataclass(frozen=True)
class InvitacionReunion:
    reunion_id: UUID
    secuencia: int
    inicia_en: datetime
    termina_en: datetime
    resumen: str
    descripcion: str
    organizador: str
    """Obligatorio: iTIP (RFC 5546) exige `ORGANIZER` en `REQUEST` y en `CANCEL`."""
    asistentes: tuple[str, ...]
    enlace_videollamada: str | None


def uid_de(reunion_id: UUID) -> str:
    return f"reunion-{reunion_id}@abasto"


_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_DIRECCION = re.compile(r"[^\s\x00-\x1f\x7f\";,:<>@]+@[^\s\x00-\x1f\x7f\";,:<>@]+")
_ENLACE = re.compile(r"https://[^\s\x00-\x1f\x7f\";,<>]+")


def _escapar(texto: str) -> str:
    """RFC 5545 §3.3.11. Un `\\r` suelto también es salto de línea; los demás caracteres de control se quitan."""
    limpio = _CONTROL.sub("", texto.replace("\r\n", "\n").replace("\r", "\n"))
    return limpio.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _direccion(correo: str) -> str:
    """Correo que va sin escapar tras `mailto:`: sin espacios, control, comillas, `;`, `,` ni `:` (inyectarían parámetros)."""
    if not _DIRECCION.fullmatch(correo):
        raise ValueError("correo no apto para el .ics")
    return correo


def _enlace(url: str) -> str:
    if not _ENLACE.fullmatch(url):
        raise ValueError("enlace no apto para el .ics")
    return url


def _doblar(linea: str) -> str:
    """RFC 5545 §3.1: líneas de a lo más 75 octetos; la continuación parte con un espacio. No corta un carácter UTF-8."""
    partes: list[str] = []
    actual = ""
    for caracter in linea:
        limite = 75 if not partes else 74
        if len((actual + caracter).encode("utf-8")) > limite:
            partes.append(actual)
            actual = caracter
        else:
            actual += caracter
    partes.append(actual)
    return "\r\n ".join(partes)


def _utc(instante: datetime) -> str:
    return instante.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _local(instante: datetime) -> str:
    return instante.astimezone(_ZONA).strftime("%Y%m%dT%H%M%S")


def _desfase(delta: timedelta | None) -> str:
    minutos = int((delta or timedelta()).total_seconds() // 60)
    signo = "+" if minutos >= 0 else "-"
    return f"{signo}{abs(minutos) // 60:02d}{abs(minutos) % 60:02d}"


def cambios_de_horario(desde: datetime, hasta: datetime) -> list[tuple[datetime, timedelta, timedelta, bool]]:
    """Los cambios de desfase de Santiago entre `desde` y `hasta`: `(instante UTC, desfase previo, nuevo, es_verano)`.

    Recorre de a un día (unas 730 consultas por .ics: los cambios de Chile están a meses de distancia)
    y afina cada cambio por bisección al minuto: no supone reglas fijas, lee las de tzdata.
    """
    cambios: list[tuple[datetime, timedelta, timedelta, bool]] = []
    t = desde.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    fin = hasta.astimezone(UTC)
    previo = t.astimezone(_ZONA).utcoffset()
    while t < fin:
        siguiente = t + timedelta(days=1)
        nuevo = siguiente.astimezone(_ZONA).utcoffset()
        if nuevo != previo:
            bajo, alto = t, siguiente
            while alto - bajo > timedelta(minutes=1):
                medio = bajo + (alto - bajo) / 2
                if medio.astimezone(_ZONA).utcoffset() == previo:
                    bajo = medio
                else:
                    alto = medio
            verano = bool(alto.astimezone(_ZONA).dst())
            cambios.append((alto, previo or timedelta(), nuevo or timedelta(), verano))
            previo = nuevo
        t = siguiente
    return cambios


def _vtimezone(inicia_en: datetime) -> list[str]:
    """`VTIMEZONE` con el desfase vigente un año antes de la reunión y cada cambio hasta un año después."""
    desde = inicia_en - timedelta(days=366)
    hasta = inicia_en + timedelta(days=366)
    lineas = ["BEGIN:VTIMEZONE", f"TZID:{ZONA}", f"X-LIC-LOCATION:{ZONA}"]
    base = desde.astimezone(_ZONA)
    componente = "DAYLIGHT" if base.dst() else "STANDARD"
    lineas += [
        f"BEGIN:{componente}",
        f"DTSTART:{base.strftime('%Y%m%dT%H%M%S')}",
        f"TZOFFSETFROM:{_desfase(base.utcoffset())}",
        f"TZOFFSETTO:{_desfase(base.utcoffset())}",
        f"TZNAME:{base.tzname()}",
        f"END:{componente}",
    ]
    for instante, previo, nuevo, verano in cambios_de_horario(desde, hasta):
        componente = "DAYLIGHT" if verano else "STANDARD"
        # El inicio de la observación va en la hora local de antes del cambio (RFC 5545 §3.6.5).
        inicio_local = (instante + previo).replace(tzinfo=None)
        lineas += [
            f"BEGIN:{componente}",
            f"DTSTART:{inicio_local.strftime('%Y%m%dT%H%M%S')}",
            f"TZOFFSETFROM:{_desfase(previo)}",
            f"TZOFFSETTO:{_desfase(nuevo)}",
            f"TZNAME:{instante.astimezone(_ZONA).tzname()}",
            f"END:{componente}",
        ]
    lineas.append("END:VTIMEZONE")
    return lineas


def armar_ics(invitacion: InvitacionReunion, metodo: Metodo, ahora: datetime | None = None) -> bytes:
    """El archivo .ics de la invitación (`REQUEST`) o de su cancelación (`CANCEL`)."""
    sello = ahora or datetime.now(UTC)
    descripcion = invitacion.descripcion
    if invitacion.enlace_videollamada:
        descripcion += f"\n\nVideollamada: {invitacion.enlace_videollamada}"
    lineas = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Abasto//Agenda de puesta en marcha//ES",
        "CALSCALE:GREGORIAN",
        f"METHOD:{metodo}",
        *_vtimezone(invitacion.inicia_en),
        "BEGIN:VEVENT",
        f"UID:{uid_de(invitacion.reunion_id)}",
        f"SEQUENCE:{invitacion.secuencia}",
        f"DTSTAMP:{_utc(sello)}",
        f"DTSTART;TZID={ZONA}:{_local(invitacion.inicia_en)}",
        f"DTEND;TZID={ZONA}:{_local(invitacion.termina_en)}",
        f"SUMMARY:{_escapar(invitacion.resumen)}",
        f"DESCRIPTION:{_escapar(descripcion)}",
        f"STATUS:{'CANCELLED' if metodo == 'CANCEL' else 'CONFIRMED'}",
        "TRANSP:OPAQUE",
    ]
    if invitacion.enlace_videollamada:
        enlace = _enlace(invitacion.enlace_videollamada)
        lineas += [f"LOCATION:{_escapar(enlace)}", f"URL:{enlace}"]
    lineas.append(f"ORGANIZER;CN=Abasto:mailto:{_direccion(invitacion.organizador)}")
    lineas += [
        f"ATTENDEE;ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION;RSVP=TRUE:mailto:{_direccion(correo)}"
        for correo in invitacion.asistentes
    ]
    if metodo == "REQUEST":
        lineas += ["BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:Reunión con Abasto", "TRIGGER:-PT30M", "END:VALARM"]
    lineas += ["END:VEVENT", "END:VCALENDAR"]
    return ("\r\n".join(_doblar(linea) for linea in lineas) + "\r\n").encode("utf-8")
