"""La invitación .ics de la reunión de puesta en marcha (01 RF-PLAT-074.CA5)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from abasto_api.plataforma.ics import InvitacionReunion, armar_ics, cambios_de_horario

SANTIAGO = ZoneInfo("America/Santiago")


def _invitacion(**extra: object) -> InvitacionReunion:
    inicio = datetime(2027, 3, 10, 15, 0, tzinfo=SANTIAGO)
    datos: dict[str, object] = {
        "reunion_id": uuid4(),
        "secuencia": 0,
        "inicia_en": inicio,
        "termina_en": inicio + timedelta(minutes=45),
        "resumen": "Puesta en marcha",
        "descripcion": "Hola",
        "organizador": "fundador@abasto.test",
        "asistentes": ("ana@abasto.test",),
        "enlace_videollamada": "https://meet.example.test/abc",
        **extra,
    }
    return InvitacionReunion(**datos)  # type: ignore[arg-type]


def _lineas(ics: bytes) -> list[str]:
    return ics.decode("utf-8").replace("\r\n ", "").split("\r\n")


def test_un_cr_suelto_no_abre_una_linea_nueva() -> None:
    ics = armar_ics(_invitacion(resumen="Ferretería\rATTENDEE:mailto:intruso@x.test\nEND:VEVENT"), "REQUEST")
    lineas = _lineas(ics)
    assert not any(linea.startswith("ATTENDEE:mailto:intruso") for linea in lineas)
    assert sum(linea == "END:VEVENT" for linea in lineas) == 1
    assert b"\r" not in ics.replace(b"\r\n", b"")


def test_comas_y_punto_y_coma_se_escapan_y_el_control_se_quita() -> None:
    lineas = _lineas(armar_ics(_invitacion(resumen="Uno, dos; tres\\ \x07fin"), "REQUEST"))
    assert "SUMMARY:Uno\\, dos\\; tres\\\\ fin" in lineas


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("asistentes", ("ana@abasto.test\r\nATTENDEE:mailto:x@y.test",)),
        ("asistentes", ('ana"@abasto.test',)),
        ("asistentes", ("ana;RSVP=FALSE@abasto.test",)),
        ("organizador", "a b@abasto.test"),
        ("enlace_videollamada", "https://x.test/a b"),
        ("enlace_videollamada", "http://x.test/"),
    ],
)
def test_correos_y_enlaces_que_inyectarian_se_rechazan(campo: str, valor: object) -> None:
    with pytest.raises(ValueError):
        armar_ics(_invitacion(**{campo: valor}), "REQUEST")


def test_request_y_cancel_llevan_organizador() -> None:
    for metodo in ("REQUEST", "CANCEL"):
        assert "ORGANIZER;CN=Abasto:mailto:fundador@abasto.test" in _lineas(armar_ics(_invitacion(), metodo))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "inicio",
    [datetime(2027, 4, 3, 23, 30, tzinfo=SANTIAGO), datetime(2027, 9, 4, 23, 30, tzinfo=SANTIAGO)],
    ids=["abril", "septiembre"],
)
def test_reunion_junto_al_cambio_de_horario(inicio: datetime) -> None:
    lineas = _lineas(armar_ics(_invitacion(inicia_en=inicio, termina_en=inicio.astimezone(UTC) + timedelta(hours=1)), "REQUEST"))
    assert f"DTSTART;TZID=America/Santiago:{inicio.strftime('%Y%m%dT%H%M%S')}" in lineas
    fin = (inicio.astimezone(UTC) + timedelta(hours=1)).astimezone(SANTIAGO)
    assert f"DTEND;TZID=America/Santiago:{fin.strftime('%Y%m%dT%H%M%S')}" in lineas
    cambios = cambios_de_horario(inicio - timedelta(days=2), inicio + timedelta(days=2))
    assert len(cambios) == 1
    instante, previo, nuevo, _ = cambios[0]
    assert instante.astimezone(SANTIAGO).utcoffset() == nuevo != previo
    assert (instante - timedelta(minutes=1)).astimezone(SANTIAGO).utcoffset() == previo
