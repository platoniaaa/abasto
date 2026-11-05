"""El lector del buzón de archivos: `uv run python -m infra.local.buzon` (Tarea 7a de B1, D16)."""

from datetime import datetime
from functools import partial
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from abasto_api.correo.buzon import BuzonArchivos
from abasto_api.correo.mensaje import MensajeCorreo
from infra.local.buzon import principal

SANTIAGO = ZoneInfo("America/Santiago")


async def enviar_tres(carpeta: Path) -> None:
    for n, (hora, tipo, para) in enumerate(
        [(0, "invitacion", "ana@abasto.test"), (5, "aviso", "ana@abasto.test"), (10, "invitacion", "luis@abasto.test")], start=1
    ):
        reloj = partial(datetime, 2026, 11, 2, 10, hora, tzinfo=SANTIAGO)
        buzon = BuzonArchivos(carpeta, remitente="Abasto <no-responder@abasto.test>", ambiente="local", ahora=reloj)
        enlace = f"http://localhost:3000/{'invitacion/TOKEN' if tipo == 'invitacion' else 'avisos?aviso='}{n}"
        await buzon.enviar(
            MensajeCorreo(
                plantilla=tipo, destinatario=para, asunto=f"Asunto {n}", texto=enlace, html=f"<p>{enlace}</p>", enlaces=(enlace,)
            )
        )


@pytest.mark.criterio("RF-ARQ-011.CA3")
async def test_lista_los_ultimos_con_sus_enlaces(tmp_path: Path, capsys) -> None:
    await enviar_tres(tmp_path)
    assert principal(["--carpeta", str(tmp_path), "--ultimos", "2"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "2026-11-02T10:10:00-03:00  invitacion  luis@abasto.test  Asunto 3",
        "  enlace: http://localhost:3000/invitacion/TOKEN3",
        "2026-11-02T10:05:00-03:00  aviso  ana@abasto.test  Asunto 2",
        "  enlace: http://localhost:3000/avisos?aviso=2",
    ]
    assert principal(["--carpeta", str(tmp_path), "--para", "luis@abasto.test"]) == 0
    assert capsys.readouterr().out.splitlines()[0].endswith("luis@abasto.test  Asunto 3")


def test_buzon_vacio(tmp_path: Path, capsys) -> None:
    assert principal(["--carpeta", str(tmp_path / "no-existe")]) == 0
    assert capsys.readouterr().out == f"El buzón está vacío ({tmp_path / 'no-existe'}).\n"


async def test_ignora_archivos_a_medias(tmp_path: Path, capsys) -> None:
    await enviar_tres(tmp_path)
    (tmp_path / "suelto.eml").write_text("sin par", encoding="utf-8")
    (tmp_path / "roto.json").write_text("{no es json", encoding="utf-8")
    (tmp_path / "viejo.json").write_text('{"v": 2}', encoding="utf-8")
    principal(["--carpeta", str(tmp_path)])
    assert capsys.readouterr().out.count("Asunto") == 3


def test_carpeta_por_defecto_es_la_del_entorno(tmp_path: Path, capsys, monkeypatch) -> None:
    monkeypatch.setenv("ABASTO_BUZON_DIR", str(tmp_path))
    principal([])
    assert str(tmp_path) in capsys.readouterr().out
