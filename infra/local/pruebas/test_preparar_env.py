"""`preparar_env` crea el `.env` de un worktree: valores locales, claves propias y un puerto libre."""

import socket
from pathlib import Path

import pytest

from infra.local.bd_local import leer_env
from infra.local.preparar_env import preparar_env, puerto_de_worktree, puerto_libre
from infra.rutas import RAIZ_REPO

VARIABLES = {
    "ABASTO_AMBIENTE",
    "ABASTO_VERSION",
    "PORT",
    "BD_HOST",
    "BD_PUERTO",
    "BD_NOMBRE",
    "BD_CLAVE_POSTGRES",
    "BD_CLAVE_ABASTO_MIGRACIONES",
    "BD_CLAVE_ABASTO_API",
    "BD_CLAVE_ABASTO_WORKER",
    "BD_CLAVE_ABASTO_AUTH",
    "BD_CLAVE_ABASTO_RESPALDO",
    "BD_ADMIN_URL",
    "BD_MIGRACIONES_URL",
    "BD_API_URL",
    "BD_TRABAJADOR_URL",
    "ABASTO_PG_BIN",
    "ABASTO_GITLEAKS",
    "PLAYWRIGHT_BROWSERS_PATH",
    "TRABAJADOR_EN_PROCESO",
    "CURSOR_CLAVE_HMAC",
    "SENTRY_DSN_API",
    "NEXT_PUBLIC_SENTRY_DSN",
    "HASHES_PROHIBIDOS",
}


@pytest.mark.criterio("RF-ARQ-002.CA4")
def test_env_example_trae_los_nombres_y_ningun_valor() -> None:
    ejemplo = leer_env(RAIZ_REPO / ".env.example")
    assert set(ejemplo) == VARIABLES
    assert not any(ejemplo.values())


@pytest.mark.criterio("RF-MET-010.CA1")
def test_preparar_env_crea_valores_locales(tmp_path: Path) -> None:
    assert preparar_env(tmp_path) is True
    env = leer_env(tmp_path / ".env")
    assert env["ABASTO_AMBIENTE"] == "local" and env["BD_HOST"] == "127.0.0.1"
    assert env["BD_PUERTO"] == str(puerto_de_worktree(tmp_path))
    assert all(env[k] for k in env if k.startswith("BD_CLAVE_")) and env["BD_CLAVE_ABASTO_API"] != env["BD_CLAVE_ABASTO_WORKER"]
    assert not any(d in v for v in env.values() for d in ("supabase", "onrender", "vercel", "sentry.io"))


def test_preparar_env_no_sobrescribe(tmp_path: Path) -> None:
    preparar_env(tmp_path)
    antes = (tmp_path / ".env").read_text()
    assert preparar_env(tmp_path) is False and (tmp_path / ".env").read_text() == antes


@pytest.mark.criterio("RF-MET-010.CA1")
def test_preparar_env_arma_las_url_por_rol_contra_el_puerto_elegido(tmp_path: Path) -> None:
    preparar_env(tmp_path)
    env = leer_env(tmp_path / ".env")
    destino = f"@127.0.0.1:{env['BD_PUERTO']}/abasto"
    assert set(env) == VARIABLES
    assert env["BD_ADMIN_URL"] == f"postgresql://postgres:{env['BD_CLAVE_POSTGRES']}{destino}"
    assert env["BD_MIGRACIONES_URL"] == f"postgresql://abasto_migraciones:{env['BD_CLAVE_ABASTO_MIGRACIONES']}{destino}"
    assert env["BD_API_URL"] == f"postgresql://abasto_api:{env['BD_CLAVE_ABASTO_API']}{destino}"
    assert env["BD_TRABAJADOR_URL"] == f"postgresql://abasto_worker:{env['BD_CLAVE_ABASTO_WORKER']}{destino}"
    assert env["PORT"] == "8000" and env["TRABAJADOR_EN_PROCESO"] == "no" and env["ABASTO_VERSION"] == "local"
    assert len(env["CURSOR_CLAVE_HMAC"]) >= 32


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_puerto_de_worktree_cae_fuera_de_los_puertos_dinamicos_de_windows(tmp_path: Path) -> None:
    assert 20000 <= puerto_de_worktree(tmp_path, lambda puerto: True) < 21000


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_puerto_de_worktree_avanza_al_siguiente_si_esta_ocupado(tmp_path: Path) -> None:
    primero = puerto_de_worktree(tmp_path, lambda puerto: True)
    assert puerto_de_worktree(tmp_path, lambda puerto: puerto > primero) == primero + 1
    assert puerto_de_worktree(tmp_path, lambda puerto: puerto > primero + 1) == primero + 2


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_puerto_de_worktree_es_estable_para_la_misma_carpeta(tmp_path: Path) -> None:
    assert puerto_de_worktree(tmp_path, lambda puerto: True) == puerto_de_worktree(
        tmp_path / ".." / tmp_path.name, lambda puerto: True
    )


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_puerto_libre_detecta_un_puerto_ocupado() -> None:
    with socket.socket() as ocupante:
        ocupante.bind(("127.0.0.1", 0))
        puerto = ocupante.getsockname()[1]
        assert puerto_libre(puerto) is False
    assert puerto_libre(puerto) is True
