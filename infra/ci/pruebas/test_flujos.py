"""Los flujos de GitHub Actions (Tarea 21): las 9 verificaciones, la publicación de `main` y sus reglas de secretos y de caché."""

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml  # type: ignore[import-untyped]

from infra.ci.ganchos import _problemas_de_flujos, secretos_citados
from infra.ci.verificaciones import VERIFICACIONES
from infra.rutas import RAIZ_REPO

CARPETA_DE_FLUJOS = RAIZ_REPO / ".github" / "workflows"
SECRETOS_DE_DESPLIEGUE = {"BD_MIGRACIONES_PRUEBAS_URL", "BD_RESPALDO_PRUEBAS_URL", "RENDER_GANCHO_PRUEBAS", "VERCEL_TOKEN"}
SECRETOS_DE_RESPALDO = {"BD_RESPALDO_PRODUCCION_URL"}
SECRETOS_POR_FLUJO = {"principal.yml": SECRETOS_DE_DESPLIEGUE, "respaldo.yml": SECRETOS_DE_RESPALDO}
CARPETAS_IGNORADAS = {"node_modules", ".venv"}
MODULOS_QUE_LLAMAN_A_GH = ("infra.ci.cuarentena", "infra.ci.principal")
_GH_EN_UNA_ORDEN = re.compile(r"(?<![\w./-])gh\s+[a-z]")
_RUTA = re.compile(r"[\w.\-]+(?:/[\w.\-]+)+/?")
_IGNORAR = re.compile(r"--ignore(?:=|\s+)(\S+)")


def cargar_flujo(nombre: str) -> dict[str, Any]:
    """Lee `.github/workflows/<nombre>`; PyYAML lee `on:` como la clave booleana `True`, y aquí vuelve a ser `"on"`."""
    flujo: dict[Any, Any] = yaml.safe_load((CARPETA_DE_FLUJOS / nombre).read_text(encoding="utf-8"))
    return {("on" if clave is True else clave): valor for clave, valor in flujo.items()}


def pasos_con_gh(flujo: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Los pasos `(job, paso)` cuyo `run` llama a `gh` o a un módulo de Abasto que lo usa por dentro."""
    pasos: list[tuple[str, dict[str, Any]]] = []
    for job, definicion in flujo["jobs"].items():
        for paso in definicion.get("steps", []):
            corre = paso.get("run", "")
            if _GH_EN_UNA_ORDEN.search(corre) or any(modulo in corre for modulo in MODULOS_QUE_LLAMAN_A_GH):
                pasos.append((job, paso))
    return pasos


def _es_ignorada(relativo: Path) -> bool:
    return any(parte in CARPETAS_IGNORADAS or parte.startswith(".") for parte in relativo.parts)


def carpetas_de_prueba(raiz: Path) -> set[str]:
    """Las carpetas (relativas a `raiz`, con `/`) con algún `test_*.py`, sin `node_modules`, `.venv` ni carpetas ocultas."""
    carpetas: set[str] = set()
    for archivo in raiz.rglob("test_*.py"):
        relativo = archivo.relative_to(raiz)
        if not _es_ignorada(relativo.parent):
            carpetas.add(relativo.parent.as_posix())
    return carpetas


def _ordenes_de(corre: str) -> list[str]:
    """Las órdenes de un `run`: una por línea, con las continuaciones con barra invertida unidas."""
    return [orden for orden in corre.replace("\\\n", " ").splitlines() if orden.strip()]


def _con_subcarpetas(carpeta: str) -> set[str]:
    base = RAIZ_REPO / carpeta
    resultado = {carpeta}
    for hija in base.rglob("*"):
        if hija.is_dir() and not _es_ignorada(hija.relative_to(base)):
            resultado.add(hija.relative_to(RAIZ_REPO).as_posix())
    return resultado


def carpetas_en_jobs(flujo: dict[str, Any]) -> set[str]:
    """Las carpetas que nombra algún `run`, con sus subcarpetas, menos las que esa misma orden deja fuera con `--ignore`."""
    cubiertas: set[str] = set()
    for definicion in flujo["jobs"].values():
        for paso in definicion.get("steps", []):
            for orden in _ordenes_de(paso.get("run", "")):
                fuera = {ruta.strip("/") for ruta in _IGNORAR.findall(orden)}
                nombradas = {ruta.strip("/") for ruta in _RUTA.findall(orden)} - fuera
                de_la_orden: set[str] = set()
                for nombre in nombradas:
                    if (RAIZ_REPO / nombre).is_dir():
                        de_la_orden |= _con_subcarpetas(nombre)
                for nombre in fuera:
                    de_la_orden = {c for c in de_la_orden if c != nombre and not c.startswith(f"{nombre}/")}
                cubiertas |= de_la_orden
    return cubiertas


@pytest.mark.criterio("RF-PRU-006.CA1")
def test_nueve_verificaciones_en_linux() -> None:
    flujo = cargar_flujo("verificaciones.yml")
    assert tuple(flujo["jobs"]) == VERIFICACIONES
    assert all(j["runs-on"] == "ubuntu-24.04" and "draft == false" in j["if"] for j in flujo["jobs"].values())
    assert flujo["concurrency"]["cancel-in-progress"] is True


@pytest.mark.criterio("RF-PRU-006.CA5", "RF-PRU-003.CA7")
def test_aislamiento_sin_tolerancia() -> None:
    job = cargar_flujo("verificaciones.yml")["jobs"]["aislamiento"]
    assert "continue-on-error" not in job and any("apps/api/pruebas/aislamiento" in p.get("run", "") for p in job["steps"])


def test_misma_version_menor_de_postgres() -> None:
    imagen = tomllib.loads((RAIZ_REPO / "infra/local/binarios.toml").read_text(encoding="utf-8"))["postgres"]["ci"]["imagen"]
    assert "@sha256:" in imagen
    imagenes = {
        j["services"]["postgres"]["image"] for j in cargar_flujo("verificaciones.yml")["jobs"].values() if "services" in j
    }
    assert imagenes == {imagen}


@pytest.mark.criterio("RF-PRU-004.CA3")
def test_artefactos_de_recorridos_por_7_dias() -> None:
    pasos = cargar_flujo("verificaciones.yml")["jobs"]["recorridos"]["steps"]
    assert [p["with"]["retention-days"] for p in pasos if p.get("uses", "").startswith("actions/upload-artifact")] == [7]


@pytest.mark.criterio("RF-PRU-006.CA6", "RF-SEG-014.CA3")
def test_secretos_de_despliegue_solo_en_principal() -> None:
    for ruta in CARPETA_DE_FLUJOS.glob("*.yml"):
        texto, flujo = ruta.read_text(encoding="utf-8"), cargar_flujo(ruta.name)
        usados = set(re.findall(r"secrets\.([A-Z_]+)", texto))
        assert usados <= ({"HASHES_PROHIBIDOS"} | SECRETOS_POR_FLUJO.get(ruta.name, set())), ruta.name
        assert "pull_request_target" not in flujo["on"], ruta.name
        assert not isinstance(flujo["on"], dict) or flujo["on"].get("push", {}).get("branches", ["main"]) == ["main"], ruta.name


def test_principal_reverifica_y_detecta_empujes() -> None:
    jobs = cargar_flujo("principal.yml")["jobs"]
    assert jobs["verificaciones"]["uses"] == "./.github/workflows/verificaciones.yml"
    assert {"origen", "ya_verificado", "avisar_rojo"} <= set(jobs)
    assert any("exit 1" in p.get("run", "") or "infra.ci.principal origen" in p.get("run", "") for p in jobs["origen"]["steps"])
    assert cargar_flujo("principal.yml")["concurrency"]["cancel-in-progress"] is False


@pytest.mark.criterio("RF-ARQ-002.CA5")
def test_calidad_corre_ruff_mypy_eslint_tsc() -> None:
    corre = " ; ".join(p.get("run", "") for p in cargar_flujo("verificaciones.yml")["jobs"]["calidad"]["steps"])
    assert all(
        c in corre for c in ("ruff format --check", "ruff check", "mypy", "npm run lint -w apps/web", "npm run tipos -w apps/web")
    )


def test_gh_con_token_y_permisos() -> None:
    for nombre in ("verificaciones.yml", "principal.yml", "respaldo.yml"):
        flujo = cargar_flujo(nombre)
        assert flujo["permissions"] == {"contents": "read"}
        for job, paso in pasos_con_gh(flujo):
            assert paso["env"]["GH_TOKEN"] == "${{ github.token }}" and "permissions" in flujo["jobs"][job], (nombre, job)


def test_base_con_historia_completa() -> None:
    for nombre, job in cargar_flujo("verificaciones.yml")["jobs"].items():
        if any(t in p.get("run", "") for p in job["steps"] for t in ("origin/main", "inputs.base", "<base>", "$BASE")):
            assert any(
                p.get("uses", "").startswith("actions/checkout") and p["with"]["fetch-depth"] == 0 for p in job["steps"]
            ), nombre


def test_cache_de_uv_npm_y_navegadores() -> None:
    jobs = cargar_flujo("verificaciones.yml")["jobs"]
    rutas = {
        n: " ".join(str(p["with"]["path"]) for p in j["steps"] if p.get("uses", "").startswith("actions/cache"))
        for n, j in jobs.items()
    }
    assert all("~/.cache/uv" in rutas[n] for n, j in jobs.items() if any("uv sync" in p.get("run", "") for p in j["steps"]))
    assert all("~/.npm" in rutas[n] for n, j in jobs.items() if any("npm ci" in p.get("run", "") for p in j["steps"]))
    assert "~/.cache/ms-playwright" in rutas["recorridos"]


@pytest.mark.criterio("RF-ETP-020.CA3")
def test_cada_carpeta_de_pruebas_corre_en_algun_job() -> None:
    assert carpetas_de_prueba(RAIZ_REPO) <= carpetas_en_jobs(cargar_flujo("verificaciones.yml"))


@pytest.mark.criterio("RF-ARQ-012.CA2", "RF-ARQ-012.CA4", "RF-BD-028.CA7", "RF-MET-010.CA2")
def test_despliegue_espera_las_verificaciones() -> None:
    job = cargar_flujo("principal.yml")["jobs"]["desplegar_pruebas"]
    assert set(job["needs"]) == {"origen", "ya_verificado", "verificaciones"}
    assert "vars.DESPLIEGUE_PRUEBAS_ACTIVO == 'si'" in job["if"] and "needs.origen.result == 'success'" in job["if"]
    nombres = [p["name"] for p in job["steps"] if "name" in p]
    assert nombres.index("Volcar pruebas") < nombres.index("Migrar pruebas") < nombres.index("Publicar API")
    assert nombres.index("Publicar API") < nombres.index("Publicar web")
    volcado = next(p for p in job["steps"] if p.get("name") == "Volcar pruebas")["run"]
    assert "-n abasto" in volcado and "BD_RESPALDO_PRUEBAS_URL" in volcado
    assert "produccion" not in json.dumps(cargar_flujo("principal.yml"))


def test_despliegue_fija_el_commit() -> None:
    pasos = {p.get("name"): p for p in cargar_flujo("principal.yml")["jobs"]["desplegar_pruebas"]["steps"]}
    assert "${{ github.sha }}" in pasos["Publicar API"]["run"] and "publicar_web" in pasos["Publicar web"]["run"]
    assert "GANCHO" not in pasos["Publicar web"]["run"]


@pytest.mark.criterio("RF-ARQ-012.CA7")
def test_republicar_sin_migrar() -> None:
    flujo = cargar_flujo("principal.yml")
    assert set(flujo["on"]["workflow_dispatch"]["inputs"]) == {"ref", "piezas"}
    job = flujo["jobs"]["republicar"]
    assert "workflow_dispatch" in job["if"] and not any(p.get("name") == "Migrar pruebas" for p in job["steps"])


@pytest.mark.criterio("RF-BD-028.CA7")
def test_volcado_usa_la_imagen_de_postgres_de_ci_y_dura_7_dias() -> None:
    imagen = tomllib.loads((RAIZ_REPO / "infra/local/binarios.toml").read_text(encoding="utf-8"))["postgres"]["ci"]["imagen"]
    pasos = cargar_flujo("principal.yml")["jobs"]["desplegar_pruebas"]["steps"]
    assert imagen in next(p for p in pasos if p.get("name") == "Volcar pruebas")["run"]
    assert [p["with"]["retention-days"] for p in pasos if p.get("uses", "").startswith("actions/upload-artifact")] == [7]


@pytest.mark.criterio("RF-ARQ-012.CA6", "RF-ARQ-012.CA7", "RF-BD-028.CA5")
def test_la_vuelta_atras_avisa_y_pide_republicar() -> None:
    job = cargar_flujo("principal.yml")["jobs"]["desplegar_pruebas"]
    paso = next(p for p in job["steps"] if p.get("name") == "Volver atrás")
    assert paso["if"] == "${{ failure() }}" and "gh workflow run principal.yml" in paso["run"]
    assert "gh issue create --label despliegue-fallido" in paso["run"]
    assert job["permissions"] == {"contents": "read", "issues": "write", "actions": "write"}


@pytest.mark.criterio("RF-OPS-007.CA2", "RF-OPS-007.CA5", "RF-OPS-007.CA6")
def test_respaldo_diario_cifrado_y_registrado_despues_de_subir() -> None:
    ruta = ".github/workflows/respaldo.yml"
    texto, flujo = (RAIZ_REPO / ruta).read_text(encoding="utf-8"), cargar_flujo("respaldo.yml")
    assert _problemas_de_flujos({ruta: texto}) == []
    assert set(flujo["on"]) == {"schedule", "workflow_dispatch"} and len(flujo["on"]["schedule"]) == 1
    assert "CLAVE_PRIVADA" not in texto and "actions/cache" not in texto and "env" not in flujo
    assert list(flujo["jobs"]) == ["respaldar"]
    job = flujo["jobs"]["respaldar"]
    assert "secrets." not in json.dumps(job["env"])
    pasos = job["steps"]
    corre = [p.get("run", "") + p.get("uses", "") for p in pasos]

    def posicion(que: str) -> int:
        return next(i for i, c in enumerate(corre) if que in c)

    orden = ["respaldo comprobar", "respaldo respaldar", "ABASTORESP2", "actions/upload-artifact", "respaldo registrar-exito"]
    assert [posicion(q) for q in orden] == sorted(posicion(q) for q in orden)
    subida = pasos[posicion("actions/upload-artifact")]["with"]
    assert subida["retention-days"] == 30 and subida["if-no-files-found"] == "error"
    assert all(linea.endswith((".dump.cifrado", ".manifiesto.json")) for linea in subida["path"].split())
    assert "--sin-registrar" in corre[posicion("respaldo respaldar")]
    assert secretos_citados(texto) == SECRETOS_DE_RESPALDO  # exactamente uno, y no escribe
    for que in orden:
        paso = pasos[posicion(que)]
        assert "if" not in paso and "continue-on-error" not in paso
    matar = pasos[posicion("--filter label=abasto-respaldo")]
    assert matar["if"] == "always()" and "env" not in matar
    assert pasos[0]["id"] == "ref_exacta" and "GITHUB_STEP_SUMMARY" in corre[posicion("respaldo registrar-exito")]
    for que in ("respaldo registrar-falla", "gh issue create"):
        assert pasos[posicion(que)]["if"] == "(failure() || cancelled()) && steps.ref_exacta.outcome == 'success'"
    assert all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", p["uses"]) for p in pasos if "uses" in p)


CIFRADO, MANIFIESTO = "abasto_x.dump.cifrado", "abasto_x.dump.cifrado.manifiesto.json"


@pytest.mark.criterio("RF-OPS-007.CA5")
@pytest.mark.parametrize(
    ("archivos", "sube"),
    [
        ({CIFRADO: b"ABASTORESP2zzz", MANIFIESTO: b"{}"}, True),
        ({CIFRADO: b"PGDMP en claro", MANIFIESTO: b"{}"}, False),
        ({CIFRADO: b"ABASTORESP2zzz"}, False),
        ({CIFRADO: b"ABASTORESP2zzz", MANIFIESTO: b"{}", "volcado.dump": b"x"}, False),
        ({}, False),
    ],
)
def test_solo_se_sube_un_respaldo_cifrado(tmp_path: Path, archivos: dict[str, bytes], sube: bool) -> None:
    carpeta = tmp_path / "respaldo"
    carpeta.mkdir()
    for nombre, contenido in archivos.items():
        (carpeta / nombre).write_bytes(contenido)
    pasos = cargar_flujo("respaldo.yml")["jobs"]["respaldar"]["steps"]
    paso = next(p for p in pasos if p.get("name") == "Revisar lo que se va a subir")
    resultado, _, _ = _correr_paso(tmp_path, paso["run"], "", "", {"RESPALDO_DESTINO": carpeta.as_posix()})
    assert (resultado.returncode == 0) is sube, resultado.stdout + resultado.stderr


def test_respaldo_y_restauracion_corren_en_migraciones() -> None:
    pasos = cargar_flujo("verificaciones.yml")["jobs"]["migraciones"]["steps"]
    paso = next(p for p in pasos if "infra/respaldo/pruebas" in p.get("run", ""))
    assert "-m bd" in paso["run"] and "pg_docker" in paso["run"]


def _paso(job: str, nombre: str) -> dict[str, Any]:
    return next(p for p in cargar_flujo("principal.yml")["jobs"][job]["steps"] if p.get("name") == nombre)


def _bash() -> str | None:
    """Un `bash` de verdad: en Windows el de Git (no el `bash.exe` de WSL que está en `System32`)."""
    for candidato in (Path(r"C:\Program Files\Git\bin\bash.exe"), Path("/usr/bin/bash"), Path("/bin/bash")):
        if candidato.exists():
            return str(candidato)
    return shutil.which("bash") if sys.platform != "win32" else None


GH_DE_BASH = """#!/usr/bin/env bash
# Doble de `gh`: `run list` imprime las corridas de FALSO_CORRIDAS ("id sha evento") que pasan el filtro `--event`, y
# `api .../runs/<id>/jobs` imprime la conclusión de FALSO_JOBS ("id conclusión"). Cada llamada queda en FALSO_LOG.
echo "$*" >> "$FALSO_LOG"
if [ "$1 $2" = "run list" ]; then
  evento=""
  for ((i = 1; i <= $#; i++)); do [ "${!i}" = "--event" ] && j=$((i + 1)) && evento="${!j}"; done
  while read -r id sha ev; do
    { [ -z "$evento" ] || [ "$evento" = "$ev" ]; } && echo "$id $sha"
  done < "$FALSO_CORRIDAS"
elif [ "$1" = api ]; then
  id="$(basename "$(dirname "$2")")"
  while read -r otro conclusion; do [ "$otro" = "$id" ] && echo "$conclusion"; done < "$FALSO_JOBS"
fi
exit 0
"""
SHA_ROTO, SHA_VERDE = "1" * 40, "2" * 40


def _correr_paso(
    tmp_path: Path, run: str, corridas: str, jobs: str, entorno: dict[str, str]
) -> tuple[subprocess.CompletedProcess[str], str, str]:
    bash = _bash()
    if bash is None:
        pytest.skip("hace falta bash")
    (tmp_path / "bin").mkdir()
    gh = tmp_path / "bin" / "gh"
    gh.write_text(GH_DE_BASH, encoding="utf-8", newline="\n")
    gh.chmod(0o755)
    (tmp_path / "corridas").write_text(corridas, encoding="utf-8", newline="\n")
    (tmp_path / "jobs").write_text(jobs, encoding="utf-8", newline="\n")
    salida = tmp_path / "salida"
    salida.write_text("", encoding="utf-8")
    env = {
        **os.environ,
        "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}",
        "FALSO_CORRIDAS": str(tmp_path / "corridas"),
        "FALSO_JOBS": str(tmp_path / "jobs"),
        "FALSO_LOG": str(tmp_path / "log"),
        "GITHUB_OUTPUT": str(salida),
        "GH_REPO": "o/r",
        **entorno,
    }
    resultado = subprocess.run(
        [bash, "-e", "-c", run], env=env, capture_output=True, text=True, encoding="utf-8", check=False, stdin=subprocess.DEVNULL
    )
    log = (tmp_path / "log").read_text(encoding="utf-8") if (tmp_path / "log").exists() else ""
    return resultado, salida.read_text(encoding="utf-8"), log


@pytest.mark.criterio("RF-ARQ-012.CA7")
def test_el_ultimo_verde_solo_cuenta_empujes_con_el_despliegue_en_verde() -> None:
    anterior = _paso("desplegar_pruebas", "Buscar el último despliegue en verde")["run"]
    validacion = _paso("republicar", "Comprobar que ref es una corrida verde de principal.yml")["run"]
    for corre in (anterior, validacion):
        assert "--event push" in corre and "--branch main" in corre and "desplegar_pruebas" in corre and "= success" in corre


# La corrida 30 es una `republicar` verde sobre `main` con la punta rota (SHA_ROTO); la 20 es un empuje cuyo despliegue se omitió.
CORRIDAS = f"30 {SHA_ROTO} workflow_dispatch\n20 {'3' * 40} push\n10 {SHA_VERDE} push\n"
JOBS = "30 success\n20 skipped\n10 success\n"


@pytest.mark.criterio("RF-ARQ-012.CA7")
def test_una_republicar_verde_no_vuelve_al_commit_roto(tmp_path: Path) -> None:
    paso = _paso("desplegar_pruebas", "Buscar el último despliegue en verde")
    resultado, salida, log = _correr_paso(tmp_path, paso["run"], CORRIDAS, JOBS, {})
    assert resultado.returncode == 0, resultado.stderr
    assert salida.strip() == f"sha={SHA_VERDE}" and "--event push" in log


@pytest.mark.criterio("RF-ARQ-012.CA7")
def test_el_primer_despliegue_no_tiene_anterior(tmp_path: Path) -> None:
    paso = _paso("desplegar_pruebas", "Buscar el último despliegue en verde")
    resultado, salida, _ = _correr_paso(tmp_path, paso["run"], f"30 {SHA_ROTO} workflow_dispatch\n", "30 success\n", {})
    assert resultado.returncode == 0 and salida.strip() == "sha="


@pytest.mark.criterio("RF-ARQ-012.CA7")
@pytest.mark.parametrize(("ref", "acepta"), [(SHA_VERDE, True), (SHA_ROTO, False), ("3" * 40, False), ("4" * 40, False)])
def test_republicar_solo_acepta_un_empuje_con_el_despliegue_en_verde(tmp_path: Path, ref: str, acepta: bool) -> None:
    paso = _paso("republicar", "Comprobar que ref es una corrida verde de principal.yml")
    resultado, _, _ = _correr_paso(tmp_path, paso["run"], CORRIDAS, JOBS, {"REF": ref, "PIEZAS": "api"})
    assert (resultado.returncode == 0) is acepta, resultado.stdout + resultado.stderr


@pytest.mark.criterio("RNF-BD-001.CA3", "RF-SEG-008.CA3", "RF-BD-028.CA5")
def test_el_esquema_se_comprueba_contra_pruebas_entre_migrar_y_publicar() -> None:
    pasos = cargar_flujo("principal.yml")["jobs"]["desplegar_pruebas"]["steps"]
    nombres = [p.get("name") for p in pasos]
    assert nombres.index("Migrar pruebas") + 1 == nombres.index("Comprobar el esquema de pruebas")
    assert nombres.index("Comprobar el esquema de pruebas") + 1 == nombres.index("Publicar API")
    paso = pasos[nombres.index("Comprobar el esquema de pruebas")]
    corre = " ".join(paso["run"].split())
    assert paso["id"] == "esquema" and "continue-on-error" not in paso
    assert corre.startswith("uv run pytest -m esquema_vigente ")
    assert "apps/api/pruebas/aislamiento" in corre
    assert "apps/api/pruebas/migraciones/test_deriva.py::test_alembic_check_sin_diferencias" in corre
    assert paso["env"] == {"BD_OBJETIVO_URL": "${{ secrets.BD_MIGRACIONES_PRUEBAS_URL }}"}
    migrar = pasos[nombres.index("Migrar pruebas")]
    assert migrar["id"] == "migrar" and migrar["env"] == {"BD_MIGRACIONES_URL": "${{ secrets.BD_MIGRACIONES_PRUEBAS_URL }}"}
    # RF-BD-028.CA5: si migrar falla, ningún paso de publicación corre (sin `continue-on-error` ni `if` que los fuerce).
    publicacion = pasos[nombres.index("Publicar API") :]
    assert "continue-on-error" not in migrar and "if" not in migrar
    assert all(
        "if" not in p and "continue-on-error" not in p
        for p in publicacion
        if p.get("id") in {"publicar_api", "esperar_version", "publicar_web"}
    )


@pytest.mark.criterio("RF-ARQ-012.CA5", "RF-ARQ-012.CA6", "RF-BD-028.CA5")
def test_el_aviso_distingue_donde_fallo() -> None:
    paso = _paso("desplegar_pruebas", "Volver atrás")
    assert paso["env"]["RES_MIGRAR"] == "${{ steps.migrar.outcome }}"
    assert paso["env"]["RES_ESQUEMA"] == "${{ steps.esquema.outcome }}"
    corre = paso["run"]
    assert corre.index('"$RES_ESQUEMA" = failure') < corre.index('"$RES_MIGRAR" = failure') < corre.index("fallo=preparacion")
    assert "--estado-de-la-base" in corre and "revisión anterior" not in corre


@pytest.mark.criterio("RF-ARQ-012.CA5")
def test_el_despliegue_espera_una_vuelta_atras_en_curso() -> None:
    flujo = cargar_flujo("principal.yml")
    assert flujo["jobs"]["desplegar_pruebas"]["steps"][0]["id"] == "ref_exacta"
    primero = flujo["jobs"]["desplegar_pruebas"]["steps"][1]
    assert primero["name"] == "Esperar a que no haya una vuelta atrás en curso"
    assert "--event workflow_dispatch" in primero["run"] and 'select(.status != "completed")' in primero["run"]
    assert "exit 1" in primero["run"]
