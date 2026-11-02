"""Antigüedad mínima de las dependencias nuevas (06 RF-ARQ-003.CA3, regla de 14 días)."""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from abasto_api.semilla import valores_configuracion_semilla
from infra.ci import antiguedad
from infra.ci.antiguedad import Paquete, fecha_publicacion, rechazadas, versiones_nuevas

LOCK_UV_BASE = """\
version = 1
revision = 5
requires-python = "==3.14.*"

[[package]]
name = "abasto-api"
version = "0.1.0"
source = { editable = "apps/api" }
dependencies = [
    { name = "fastapi" },
]

[[package]]
name = "fastapi"
version = "0.161.0"
source = { registry = "https://pypi.org/simple" }
"""

LOCK_UV_CABEZA = LOCK_UV_BASE.replace('version = "0.161.0"', 'version = "0.162.0"')

FASTAPI = Paquete("pypi", "fastapi", "0.162.0")
HOY = datetime(2026, 11, 1, tzinfo=UTC)


@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_rechaza_version_reciente() -> None:
    assert rechazadas({FASTAPI: datetime(2026, 10, 23, tzinfo=UTC)}, HOY, 14, set(), "") == [
        "fastapi 0.162.0 tiene 9 días de publicada (mínimo 14)"
    ]
    assert rechazadas({FASTAPI: datetime(2026, 10, 18, tzinfo=UTC)}, HOY, 14, set(), "") == []


@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_parche_de_seguridad_exime_solo_los_paquetes_citados() -> None:
    reciente = {FASTAPI: datetime(2026, 10, 30, tzinfo=UTC)}
    for cuerpo in (
        "fastapi 0.162.0: GHSA-abcd-efgh-ijkl",
        "Corrige un aviso.\r\n\r\n- fastapi 0.162.0: CVE-2026-12345\r\n",
        "* FastAPI 0.162.0: PYSEC-2026-77",  # los nombres de PyPI no distinguen mayúsculas
    ):
        assert rechazadas(reciente, HOY, 14, {"parche-seguridad"}, cuerpo) == [], cuerpo
    sin_linea = (
        "fastapi 0.162.0 tiene 2 días de publicada (mínimo 14) y el PR parche-seguridad no trae la línea "
        "`fastapi 0.162.0: <aviso>` (GHSA, CVE o PYSEC)"
    )
    for cuerpo in (
        "sin cita",
        "Corrige GHSA-abcd-efgh-ijkl",  # el aviso solo, sin decir de qué paquete
        "fastapi 0.161.9: GHSA-abcd-efgh-ijkl",  # otra versión
        "fastapi 0.162.0: sin aviso",
        "uvicorn 0.162.0: GHSA-abcd-efgh-ijkl",
        "fastapi 0.162.0.1: GHSA-abcd-efgh-ijkl",
    ):
        assert rechazadas(reciente, HOY, 14, {"parche-seguridad"}, cuerpo) == [sin_linea], cuerpo


@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_un_aviso_citado_no_exime_a_otro_paquete_joven() -> None:
    joven = Paquete("pypi", "certifi", "2026.10.18")
    arrastrado = Paquete("npm", "@scope/paquete-nuevo", "1.0.0")
    fechas = {joven: datetime(2026, 10, 25, tzinfo=UTC), arrastrado: datetime(2026, 10, 31, tzinfo=UTC)}
    assert rechazadas(fechas, HOY, 14, {"parche-seguridad"}, "certifi 2026.10.18: PYSEC-2026-4320") == [
        "@scope/paquete-nuevo 1.0.0 tiene 1 días de publicada (mínimo 14) y el PR parche-seguridad no trae la línea "
        "`@scope/paquete-nuevo 1.0.0: <aviso>` (GHSA, CVE o PYSEC)"
    ]
    cuerpo = "certifi 2026.10.18: PYSEC-2026-4320\n@scope/paquete-nuevo 1.0.0: GHSA-abcd-efgh-ijkl"
    assert rechazadas(fechas, HOY, 14, {"parche-seguridad"}, cuerpo) == []
    assert rechazadas(fechas, HOY, 14, set(), cuerpo) == [  # sin la etiqueta, la cita no exime
        "@scope/paquete-nuevo 1.0.0 tiene 1 días de publicada (mínimo 14)",
        "certifi 2026.10.18 tiene 7 días de publicada (mínimo 14)",
    ]


@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_la_etiqueta_sin_cita_no_molesta_si_nada_es_reciente() -> None:
    assert rechazadas({FASTAPI: datetime(2026, 9, 1, tzinfo=UTC)}, HOY, 14, {"parche-seguridad"}, "") == []


@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_versiones_nuevas_de_uv_lock() -> None:
    assert versiones_nuevas(LOCK_UV_BASE, LOCK_UV_CABEZA, "pypi") == [FASTAPI]  # abasto-api (editable) queda fuera
    assert valores_configuracion_semilla()["dependencia_antiguedad_min_dias_corridos"] == 14


@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_sin_base_todo_el_bloqueo_es_nuevo_y_sin_cambios_no_hay_nada() -> None:
    assert versiones_nuevas(None, LOCK_UV_CABEZA, "pypi") == [FASTAPI]
    assert versiones_nuevas(LOCK_UV_CABEZA, LOCK_UV_CABEZA, "pypi") == []


def _lock_npm(version: str) -> str:
    return json.dumps(
        {
            "lockfileVersion": 3,
            "packages": {
                "": {"name": "abasto"},
                "apps/web": {"name": "web"},
                "node_modules/web": {"resolved": "apps/web", "link": True},
                "node_modules/next": {"version": version},
                "node_modules/@sentry/nextjs/node_modules/@scope/pieza": {"version": "1.0.0"},
            },
        }
    )


@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_versiones_nuevas_de_package_lock() -> None:
    assert versiones_nuevas(_lock_npm("16.4.1"), _lock_npm("16.4.2"), "npm") == [Paquete("npm", "next", "16.4.2")]
    assert versiones_nuevas(None, _lock_npm("16.4.2"), "npm") == [
        Paquete("npm", "@scope/pieza", "1.0.0"),
        Paquete("npm", "next", "16.4.2"),
    ]


@pytest.mark.criterio("RF-ARQ-003.CA3")
async def test_fecha_de_publicacion_de_pypi_es_la_primera_subida() -> None:
    def responder(peticion: httpx.Request) -> httpx.Response:
        assert str(peticion.url) == "https://pypi.org/pypi/fastapi/0.162.0/json"
        archivos = [
            {"upload_time_iso_8601": "2026-10-20T10:00:00.000000Z"},
            {"upload_time_iso_8601": "2026-10-19T08:30:00.000000Z"},
        ]
        return httpx.Response(200, json={"urls": archivos})

    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as cliente:
        assert await fecha_publicacion(cliente, FASTAPI) == datetime(2026, 10, 19, 8, 30, tzinfo=UTC)


@pytest.mark.criterio("RF-ARQ-003.CA3")
async def test_fecha_de_publicacion_de_npm() -> None:
    def responder(peticion: httpx.Request) -> httpx.Response:
        assert str(peticion.url) == "https://registry.npmjs.org/next"
        return httpx.Response(200, json={"time": {"16.4.2": "2026-10-15T12:00:00.000Z"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as cliente:
        assert await fecha_publicacion(cliente, Paquete("npm", "next", "16.4.2")) == datetime(2026, 10, 15, 12, tzinfo=UTC)


@pytest.mark.criterio("RF-ARQ-003.CA3")
async def test_fecha_de_publicacion_de_un_paquete_con_alcance_npm_codifica_la_barra() -> None:
    def responder(peticion: httpx.Request) -> httpx.Response:
        assert peticion.url.raw_path == b"/@sentry%2Fnextjs"
        return httpx.Response(200, json={"time": {"11.8.0": "2026-10-15T12:00:00.000Z"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as cliente:
        fecha = await fecha_publicacion(cliente, Paquete("npm", "@sentry/nextjs", "11.8.0"))
    assert fecha.year == 2026


def _git(raiz: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(raiz), *args], check=True, capture_output=True)


@pytest.mark.criterio("RF-ARQ-003.CA3")
def test_la_cli_rechaza_una_version_reciente(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "uv.lock").write_text(LOCK_UV_BASE, encoding="utf-8")
    _git(tmp_path, "add", "uv.lock")
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@abasto.test", "commit", "-q", "-m", "base")
    (tmp_path / "uv.lock").write_text(LOCK_UV_CABEZA, encoding="utf-8")
    monkeypatch.delenv("ETIQUETAS_PR", raising=False)
    monkeypatch.delenv("CUERPO_PR", raising=False)

    async def fechas(_cliente: httpx.AsyncClient, paquete: Paquete) -> datetime:
        return datetime(2026, 10, 30, tzinfo=UTC)

    monkeypatch.setattr(antiguedad, "fecha_publicacion", fechas)
    assert antiguedad.main(["--base", "HEAD"], raiz=tmp_path, hoy=HOY) == 1
    assert "fastapi 0.162.0 tiene 2 días de publicada (mínimo 14)" in capsys.readouterr().err

    monkeypatch.setenv("ETIQUETAS_PR", "parche-seguridad, otra")
    monkeypatch.setenv("CUERPO_PR", "Corrige GHSA-abcd-efgh-ijkl")  # el aviso sin el paquete no exime
    assert antiguedad.main(["--base", "HEAD"], raiz=tmp_path, hoy=HOY) == 1
    monkeypatch.setenv("CUERPO_PR", "Corrige:\n\nfastapi 0.162.0: GHSA-abcd-efgh-ijkl")
    assert antiguedad.main(["--base", "HEAD"], raiz=tmp_path, hoy=HOY) == 0
