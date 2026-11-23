"""El buzón local es una carpeta y está documentado así (Tarea 7a de B1, D16)."""

from abasto_api.ubicaciones import RUTA_ENV_EJEMPLO
from infra.local.bd_local import leer_env
from infra.rutas import RAIZ_REPO, RUTA_06, RUTA_PLAN


def test_d1_y_la_fila_local_dicen_buzon_de_archivos() -> None:
    d1 = next(f for f in RUTA_PLAN.read_text(encoding="utf-8").splitlines() if f.startswith("| D1 |"))
    assert "Mailpit" not in d1 and "carpeta de archivos" in d1 and "D16" in d1
    local = next(f for f in RUTA_06.read_text(encoding="utf-8").splitlines() if f.startswith("| Local |"))
    assert "ABASTO_BUZON_DIR" in local and "infra.local.buzon" in local and "Mailpit" not in local


def test_variables_y_carpeta_del_buzon() -> None:
    nombres = {
        "ABASTO_BUZON_DIR",
        "ABASTO_WEB_URL",
        "ABASTO_CORREO_REMITENTE",
        "ABASTO_CORREO_RESPONDER_A",
        "CORREO_CLAVE_TRABAJADOR",
        "CORREO_CLAVE_WEB",
    }
    assert nombres <= set(leer_env(RUTA_ENV_EJEMPLO))
    assert ".buzon/" in (RAIZ_REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
    secretos = (RAIZ_REPO / "docs/operacion/secretos.md").read_text(encoding="utf-8")
    assert "`CORREO_CLAVE_WEB`" in secretos and "`CORREO_CLAVE_TRABAJADOR`" in secretos
