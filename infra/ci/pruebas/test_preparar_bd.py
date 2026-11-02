"""`preparar_bd` deja la base de un job de CI con sus roles (y migraciones), sin el PostgreSQL portátil del equipo (Tarea 21)."""

from collections.abc import Mapping

import pytest

from infra.ci import preparar_bd


def test_aplica_roles_con_los_roles_de_supabase_simulados_y_luego_migra(monkeypatch: pytest.MonkeyPatch) -> None:
    llamadas: list[tuple[str, object]] = []
    monkeypatch.setattr(
        preparar_bd,
        "aplicar_roles",
        lambda url, entorno, simular_supabase: llamadas.append(("roles", (url, simular_supabase))),
    )
    monkeypatch.setattr(preparar_bd, "aplicar_migraciones", lambda url: llamadas.append(("migraciones", url)))
    entorno: Mapping[str, str] = {"BD_ADMIN_URL": "postgresql://admin", "BD_MIGRACIONES_URL": "postgresql://migraciones"}
    preparar_bd.preparar(entorno, migrar=False)
    assert llamadas == [("roles", ("postgresql://admin", True))]
    preparar_bd.preparar(entorno, migrar=True)
    assert llamadas[1:] == [("roles", ("postgresql://admin", True)), ("migraciones", "postgresql://migraciones")]


def test_sin_variables_falla_nombrando_la_que_falta(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.delenv("BD_ADMIN_URL", raising=False)
    assert preparar_bd.main([]) == 1
    assert "BD_ADMIN_URL" in capsys.readouterr().err
