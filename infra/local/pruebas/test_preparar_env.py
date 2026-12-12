"""`preparar_env` crea el `.env` de un worktree: valores locales, claves propias y un puerto libre."""

import os
import socket
from pathlib import Path

import pytest

from infra.local.bd_local import leer_env
from infra.local.preparar_env import (
    URL_DE_ROL,
    VARIABLES_DE_PUERTO,
    completar_env,
    preparar_env,
    puerto_de_worktree,
    puerto_libre,
    reescribir_puerto,
)
from infra.pruebas_comunes import cargar_env
from infra.rutas import RAIZ_REPO

VARIABLES = {
    "ABASTO_IA_PROVEEDOR",
    "ABASTO_IA_MODELO",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "ABASTO_GEMINI_MODO",
    "ABASTO_GEMINI_EMPRESAS_SIMULADAS",
    "ABASTO_CORREO_PROVEEDOR",
    "ABASTO_IP_CABECERA",
    "ABASTO_IP_SALTOS",
    "ABASTO_IP_CLAVE_WEB",
    "ABASTO_WEB_IP_CABECERA",
    "ABASTO_CANALES_PROVEEDOR",
    "ABASTO_WHATSAPP_DIR",
    "WHATSAPP_TOKEN",
    "WHATSAPP_NUMERO_ID",
    "WHATSAPP_IDIOMA",
    "WHATSAPP_NUMERO_PUBLICO",
    "WHATSAPP_SECRETO_APP",
    "WHATSAPP_TOKEN_VERIFICACION",
    "TEAMS_APP_ID",
    "TEAMS_APP_SECRETO",
    "TEAMS_TENANT",
    "RESPALDO_DESTINO",
    "BD_RESPALDO_URL",
    "RESTAURACION_ADMIN_URL",
    "RESPALDO_CLAVE_PUBLICA",
    "RESPALDO_CLAVE_PRIVADA",
    "RESPALDO_S3_ENDPOINT",
    "BD_RESPALDO_REGISTRO_URL",
    "RESPALDO_ARCHIVOS_ORIGEN",
    "RESPALDO_ARCHIVOS_DESTINO",
    "ALMACENAMIENTO_S3_ENDPOINT",
    "ALMACENAMIENTO_AWS_PROFILE",
    "ALMACENAMIENTO_AWS_ACCESS_KEY_ID",
    "ALMACENAMIENTO_AWS_SECRET_ACCESS_KEY",
    "ALMACENAMIENTO_AWS_SESSION_TOKEN",
    "ALMACENAMIENTO_AWS_DEFAULT_REGION",
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_DEFAULT_REGION",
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
    "BD_WEB_URL",
    "BETTER_AUTH_URL",
    "BETTER_AUTH_SECRET",
    "API_URL",
    "GOOGLE_CLIENT_ID",
    "GOOGLE_CLIENT_SECRET",
    "ABASTO_WHATSAPP_AYUDA",
    "ABASTO_2FA_OBLIGATORIA",
    "MICROSOFT_CLIENT_ID",
    "MICROSOFT_CLIENT_SECRET",
    "MICROSOFT_TENANT_ID",
    "ABASTO_OAUTH_SIMULADO",
    "ABASTO_VAPID_PUBLICA",
    "ABASTO_VAPID_PRIVADA",
    "ABASTO_VAPID_CONTACTO",
    "ABASTO_PG_BIN",
    "ABASTO_GITLEAKS",
    "PLAYWRIGHT_BROWSERS_PATH",
    "TRABAJADOR_EN_PROCESO",
    "CURSOR_CLAVE_HMAC",
    "ABASTO_ENLACES_CLAVE",
    "CONECTORES_CLAVE_CIFRADO",
    "ABASTO_WEB_ORIGEN",
    "ABASTO_WEB_JWKS_URL",
    "SENTRY_DSN_API",
    "NEXT_PUBLIC_SENTRY_DSN",
    "HASHES_PROHIBIDOS",
    "ABASTO_BUZON_DIR",
    "ABASTO_WEB_URL",
    "ABASTO_CORREO_REMITENTE",
    "ABASTO_CORREO_REMITENTE_ABASTIN",
    "ABASTO_CORREO_REMITENTE_FACTURACION",
    "ABASTO_CORREO_PEDIDOS",
    "ABASTO_CORREO_RESPONDER_A",
    "CORREO_CLAVE_TRABAJADOR",
    "CORREO_CLAVE_WEB",
    "ABASTO_CORREO_WEBHOOK_SECRETO",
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
    assert env["BD_WEB_URL"] == f"postgresql://abasto_auth:{env['BD_CLAVE_ABASTO_AUTH']}@127.0.0.1:{env['BD_PUERTO']}/abasto"
    assert env["BETTER_AUTH_URL"] == "http://localhost:3000" and env["API_URL"] == "http://127.0.0.1:8000"
    assert len(env["BETTER_AUTH_SECRET"]) >= 32
    assert env["GOOGLE_CLIENT_ID"] == "" and env["GOOGLE_CLIENT_SECRET"] == ""  # D17: los escribe el fundador
    assert env["ABASTO_WEB_ORIGEN"] == "http://localhost:3000"
    assert env["ABASTO_WEB_JWKS_URL"] == "http://localhost:3000/api/auth/jwks"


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


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_reescribir_puerto_cambia_solo_el_puerto_y_las_cinco_url(tmp_path: Path) -> None:
    preparar_env(tmp_path)
    antes = leer_env(tmp_path / ".env")
    lineas_antes = (tmp_path / ".env").read_text(encoding="utf-8").splitlines()
    nuevo = int(antes["BD_PUERTO"]) + 1
    reescribir_puerto(tmp_path, nuevo)
    despues = leer_env(tmp_path / ".env")
    assert {k for k in antes if antes[k] != despues[k]} == set(VARIABLES_DE_PUERTO) == {"BD_PUERTO", *URL_DE_ROL}
    assert despues["BD_PUERTO"] == str(nuevo)
    for variable in URL_DE_ROL:
        assert (
            despues[variable]
            == antes[variable].replace(f"@127.0.0.1:{antes['BD_PUERTO']}/", f"@127.0.0.1:{nuevo}/")
            != antes[variable]
        )
    # Los comentarios, el orden y las claves quedan donde estaban: solo cambian esas seis líneas.
    lineas_despues = (tmp_path / ".env").read_text(encoding="utf-8").splitlines()
    assert len(lineas_despues) == len(lineas_antes)
    assert sum(a != d for a, d in zip(lineas_antes, lineas_despues, strict=True)) == 6
    assert not (tmp_path / ".env.nuevo").exists()


@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_cargar_env_no_pisa_el_entorno_salvo_las_variables_con_prioridad(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".env").write_text("BD_PUERTO=20111\nBD_CLAVE_POSTGRES=del-archivo\nSOLO_EN_EL_ARCHIVO=si\n", encoding="utf-8")
    monkeypatch.setenv("BD_PUERTO", "20999")
    monkeypatch.setenv("BD_CLAVE_POSTGRES", "del-entorno")
    monkeypatch.setenv("SOLO_EN_EL_ARCHIVO", "marca")  # así monkeypatch la quita al terminar aunque la cargue cargar_env
    monkeypatch.delenv("SOLO_EN_EL_ARCHIVO")
    cargar_env(tmp_path)
    assert (os.environ["BD_PUERTO"], os.environ["BD_CLAVE_POSTGRES"], os.environ["SOLO_EN_EL_ARCHIVO"]) == (
        "20999",
        "del-entorno",
        "si",
    )
    cargar_env(tmp_path, con_prioridad=("BD_PUERTO",))
    assert (os.environ["BD_PUERTO"], os.environ["BD_CLAVE_POSTGRES"]) == ("20111", "del-entorno")


def test_preparar_env_fija_el_buzon_y_la_web(tmp_path) -> None:
    assert preparar_env(tmp_path)
    valores = leer_env(tmp_path / ".env")
    assert valores["ABASTO_BUZON_DIR"] == (tmp_path / ".buzon").as_posix()
    assert valores["ABASTO_WEB_URL"] == "http://localhost:3000" and valores["CORREO_CLAVE_WEB"] == ""


@pytest.mark.criterio("RF-ARQ-006.CA2")
def test_completar_env_agrega_lo_que_falta_sin_tocar_lo_demas(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("ABASTO_AMBIENTE=local\nBD_CLAVE_ABASTO_AUTH=clave-que-ya-estaba\n", encoding="utf-8")
    agregadas = completar_env(tmp_path)
    env = leer_env(tmp_path / ".env")
    assert {"BD_WEB_URL", "BETTER_AUTH_URL", "BETTER_AUTH_SECRET", "API_URL", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"} <= set(
        agregadas
    )
    assert env["BD_CLAVE_ABASTO_AUTH"] == "clave-que-ya-estaba"
    assert "clave-que-ya-estaba" in env["BD_WEB_URL"]  # la URL nueva usa la clave del rol que ya existía
    assert env["GOOGLE_CLIENT_ID"] == "" and env["GOOGLE_CLIENT_SECRET"] == ""  # D17: los escribe el fundador
    assert completar_env(tmp_path) == []
