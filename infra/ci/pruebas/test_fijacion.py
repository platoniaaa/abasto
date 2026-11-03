"""Corte de la regla de 14 días y elección de la versión más nueva que la cumple (06 RF-ARQ-003.CA2)."""

import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from infra.ci.fijacion import antiguedad_min_dias, corte_de, dependencias_directas, fila_de_tabla, main, mas_nueva_elegible

TIEMPOS = {
    "created": "2026-01-01T00:00:00.000Z",
    "modified": "2026-10-30T00:00:00.000Z",
    "1.7.9": "2026-10-10T12:00:00.000Z",
    "1.7.10": "2026-10-15T09:30:00.000Z",
    "1.7.11": "2026-10-18T23:59:59.000Z",
    "1.7.12": "2026-10-19T00:00:00.000Z",
    "1.7.14": "2026-10-26T08:00:00.000Z",
    "1.8.0-beta.1": "2026-10-05T00:00:00.000Z",
    "2.0.0": "2026-10-01T00:00:00.000Z",
}


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_la_antiguedad_minima_sale_de_la_semilla() -> None:
    assert antiguedad_min_dias() == 14


@pytest.mark.criterio("RF-ARQ-003.CA2")
@pytest.mark.parametrize(
    ("fecha", "esperado"),
    [(date(2026, 11, 1), date(2026, 10, 18)), (date(2026, 11, 2), date(2026, 10, 19)), (date(2026, 3, 1), date(2026, 2, 15))],
)
def test_el_corte_es_la_fecha_de_fijacion_menos_14_dias(fecha: date, esperado: date) -> None:
    assert corte_de(fecha) == esperado


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_mas_nueva_elegible_respeta_el_corte_la_serie_y_las_prereleases() -> None:
    corte = date(2026, 10, 19)
    assert mas_nueva_elegible(TIEMPOS, corte, mayor=1) == "1.7.11"  # 1.7.12 sale a las 00:00 del corte: no entra
    assert mas_nueva_elegible(TIEMPOS, corte, mayor=2) == "2.0.0"
    assert mas_nueva_elegible(TIEMPOS, corte) == "2.0.0"  # 1.8.0-beta.1 es prerelease: nunca
    assert mas_nueva_elegible(TIEMPOS, date(2026, 10, 9), mayor=1) is None
    assert mas_nueva_elegible(TIEMPOS, corte, mayor=3) is None


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_dependencias_directas_de_python_y_npm(tmp_path: Path) -> None:
    (tmp_path / "apps/api").mkdir(parents=True)
    (tmp_path / "packages/engine").mkdir(parents=True)
    (tmp_path / "apps/web").mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text(
        '[tool.uv.workspace]\nmembers = ["apps/api", "packages/engine"]\n'
        '[dependency-groups]\ndev = ["pytest", "psycopg[binary]>=3.3.6"]\n',
        encoding="utf-8",
    )
    (tmp_path / "apps/api/pyproject.toml").write_text(
        '[project]\nname = "abasto-api"\n'
        'dependencies = ["abasto-motor", "fastapi>=0.143.3", "PyJWT[crypto]>=2.15.1", "sqlalchemy[asyncio]>=2,<3"]\n',
        encoding="utf-8",
    )
    (tmp_path / "packages/engine/pyproject.toml").write_text(
        '[project]\nname = "abasto-motor"\ndependencies = []\n', encoding="utf-8"
    )
    paquetes = {
        "pytest": "9.1.1",
        "psycopg": "3.3.6",
        "fastapi": "0.143.3",
        "pyjwt": "2.15.1",
        "sqlalchemy": "2.1.5",
        "abasto-motor": "0.1.0",
    }
    (tmp_path / "uv.lock").write_text(
        "".join(f'[[package]]\nname = "{n}"\nversion = "{v}"\n\n' for n, v in paquetes.items()), encoding="utf-8"
    )
    (tmp_path / "package.json").write_text(
        json.dumps({"workspaces": ["apps/web"], "devDependencies": {"vercel": "64.5.0"}}), encoding="utf-8"
    )
    (tmp_path / "apps/web/package.json").write_text(
        json.dumps({"dependencies": {"next": "16.4.2", "better-auth": "1.7.10"}, "devDependencies": {"@types/pg": "8.15.5"}}),
        encoding="utf-8",
    )
    assert dependencias_directas(tmp_path) == {
        ("pypi", "pytest"): "9.1.1",
        ("pypi", "psycopg"): "3.3.6",
        ("pypi", "fastapi"): "0.143.3",
        ("pypi", "pyjwt"): "2.15.1",
        ("pypi", "sqlalchemy"): "2.1.5",
        ("npm", "vercel"): "64.5.0",
        ("npm", "next"): "16.4.2",
        ("npm", "better-auth"): "1.7.10",
        ("npm", "@types/pg"): "8.15.5",
    }


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_fila_de_tabla_de_versiones() -> None:
    publicada = datetime(2026, 10, 15, 9, 30, tzinfo=UTC)
    assert fila_de_tabla("next", "16.4.2", publicada, date(2026, 11, 2)) == "| next | 16.4.2 | 15-10-2026 | 18 | |"
    assert (
        fila_de_tabla("uv", "0.13.6", datetime(2026, 10, 27, tzinfo=UTC), date(2026, 11, 2), "Runtime")
        == "| uv | 0.13.6 | 27-10-2026 | 6 | Runtime |"
    )


@pytest.mark.criterio("RF-ARQ-003.CA2")
def test_subcomando_corte_imprime_la_fecha(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["corte", "--fecha", "2026-11-02"]) == 0
    assert capsys.readouterr().out == "2026-10-19\n"
