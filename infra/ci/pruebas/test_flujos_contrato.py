"""Lo que los flujos prometen a las otras tareas (20, 22 y 24): disparadores, acciones fijadas, base de CI y uv con hash."""

import re
from typing import Any

import pytest

from infra.ci.pruebas.test_flujos import CARPETA_DE_FLUJOS, cargar_flujo
from infra.ci.verificaciones import VERIFICACIONES
from infra.rutas import RAIZ_REPO

SERVICIOS_CON_BASE = ("api", "migraciones", "aislamiento", "recorridos", "seguridad")
_SHA_DE_COMMIT = re.compile(r"[0-9a-f]{40}")


def _usos() -> list[tuple[str, str]]:
    usos: list[tuple[str, str]] = []
    for ruta in CARPETA_DE_FLUJOS.glob("*.yml"):
        flujo = cargar_flujo(ruta.name)
        for nombre, job in flujo["jobs"].items():
            if "uses" in job:
                usos.append((f"{ruta.name}:{nombre}", job["uses"]))
            usos.extend((f"{ruta.name}:{nombre}", paso["uses"]) for paso in job.get("steps", []) if "uses" in paso)
    return usos


def test_las_acciones_de_terceros_van_fijadas_por_el_sha_de_su_commit() -> None:
    for donde, uso in _usos():
        if uso.startswith("./"):
            continue
        assert _SHA_DE_COMMIT.fullmatch(uso.partition("@")[2]), (donde, uso)


def test_principal_solo_se_dispara_con_push_a_main_o_a_mano() -> None:
    """`workflow_dispatch` es la vuelta atrás de la Tarea 22 (`republicar`); nunca `push` fuera de `main` (D5)."""
    disparadores = cargar_flujo("principal.yml")["on"]
    assert set(disparadores) == {"push", "workflow_dispatch"} and disparadores["push"] == {"branches": ["main"]}


def test_verificaciones_no_se_dispara_con_push_y_pasa_solo_el_secreto_de_huellas() -> None:
    disparadores = cargar_flujo("verificaciones.yml")["on"]
    assert set(disparadores) == {"pull_request", "workflow_call"}
    assert disparadores["pull_request"]["types"] == ["opened", "synchronize", "reopened", "ready_for_review"]
    assert set(disparadores["workflow_call"]["inputs"]) == {"base"} and set(disparadores["workflow_call"]["secrets"]) == {
        "HASHES_PROHIBIDOS"
    }
    llamada = cargar_flujo("principal.yml")["jobs"]["verificaciones"]
    assert set(llamada["secrets"]) == {"HASHES_PROHIBIDOS"} and "inherit" not in str(llamada["secrets"])


def test_los_jobs_de_principal_dependen_en_orden() -> None:
    jobs = cargar_flujo("principal.yml")["jobs"]
    assert jobs["ya_verificado"]["needs"] == ["origen"]
    assert jobs["verificaciones"]["needs"] == ["origen", "ya_verificado"]
    assert "!= 'si'" in jobs["verificaciones"]["if"] and "ya_verificado.outputs.resultado" in jobs["verificaciones"]["if"]
    assert (
        set(jobs["avisar_rojo"]["needs"]) >= {"origen", "ya_verificado", "verificaciones"}
        and "failure()" in jobs["avisar_rojo"]["if"]
    )
    assert {"issues": "write"}.items() <= jobs["avisar_rojo"]["permissions"].items()


def test_ya_verificado_busca_las_mismas_nueve_verificaciones() -> None:
    from infra.ci import principal

    assert vars(principal)["VERIFICACIONES"] == VERIFICACIONES == tuple(cargar_flujo("verificaciones.yml")["jobs"])


def test_calidad_vigila_las_cuarentenas_con_permiso_de_lectura_de_issues() -> None:
    calidad = cargar_flujo("verificaciones.yml")["jobs"]["calidad"]
    assert calidad["permissions"] == {"contents": "read", "issues": "read"}
    [paso] = [p for p in calidad["steps"] if "infra.ci.cuarentena" in p.get("run", "")]
    assert paso["env"]["GH_TOKEN"] == "${{ github.token }}"


def test_el_servicio_de_postgres_calza_con_el_entorno_del_flujo() -> None:
    flujo = cargar_flujo("verificaciones.yml")
    entorno: dict[str, Any] = flujo["env"]
    for nombre in SERVICIOS_CON_BASE:
        servicio = flujo["jobs"][nombre]["services"]["postgres"]
        assert servicio["env"]["POSTGRES_PASSWORD"] == entorno["BD_CLAVE_POSTGRES"], nombre
        assert servicio["env"]["POSTGRES_DB"] == entorno["BD_NOMBRE"], nombre
        assert servicio["ports"] == [f"{entorno['BD_PUERTO']}:5432"], nombre
        # La misma intercalación que `infra/local/levantar.py` (C.UTF-8 propia de PostgreSQL), no la en_US.utf8 de la imagen.
        assert "--builtin-locale=C.UTF-8" in servicio["env"]["POSTGRES_INITDB_ARGS"], nombre
    for variable, rol, clave in (
        ("BD_ADMIN_URL", "postgres", "BD_CLAVE_POSTGRES"),
        ("BD_MIGRACIONES_URL", "abasto_migraciones", "BD_CLAVE_ABASTO_MIGRACIONES"),
        ("BD_API_URL", "abasto_api", "BD_CLAVE_ABASTO_API"),
        ("BD_TRABAJADOR_URL", "abasto_worker", "BD_CLAVE_ABASTO_WORKER"),
    ):
        assert (
            entorno[variable]
            == f"postgresql://{rol}:{entorno[clave]}@{entorno['BD_HOST']}:{entorno['BD_PUERTO']}/{entorno['BD_NOMBRE']}"
        )


def test_los_jobs_con_base_preparan_los_roles_y_recorridos_tambien_migra() -> None:
    jobs = cargar_flujo("verificaciones.yml")["jobs"]
    for nombre in SERVICIOS_CON_BASE:
        corre = " ".join(p.get("run", "") for p in jobs[nombre]["steps"])
        assert "infra.ci.preparar_bd" in corre, nombre
    assert "infra.ci.preparar_bd --migrar" in " ".join(p.get("run", "") for p in jobs["recorridos"]["steps"])


def test_uv_se_instala_con_hash_y_es_el_de_versiones() -> None:
    texto = (RAIZ_REPO / "infra/render/requisitos-uv.txt").read_text(encoding="utf-8")
    requisitos = [linea for linea in texto.splitlines() if linea and not linea.startswith("#")]
    assert requisitos[0].startswith("uv==0.13.6 ")
    assert all(re.fullmatch(r"\s+--hash=sha256:[0-9a-f]{64}( \\)?", r) for r in requisitos[1:])
    assert "| uv | 0.13.6 |" in (RAIZ_REPO / "docs/operacion/versiones.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("flujo", ["verificaciones.yml", "principal.yml"])
def test_cada_job_declara_su_limite_de_tiempo(flujo: str) -> None:
    for nombre, job in cargar_flujo(flujo)["jobs"].items():
        assert "uses" in job or "timeout-minutes" in job, (flujo, nombre)
