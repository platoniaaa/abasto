"""Corre en local el equivalente de los 9 jobs de `verificaciones.yml` (Tarea 21, D13).

Uso: `uv run python -m infra.ci.verificar_local [--recorridos] [--base main] [--solo calidad,motor]`.

Es la lista que cada unión a `main` exige en la Fase A, sobre la rama al día. Las mismas órdenes que el flujo, con tres
diferencias que se deben a que corre en el equipo del fundador y no en un runner nuevo:

- La base de datos es el PostgreSQL local del worktree (`infra.local.levantar`); se levanta aquí si no estaba y se detiene al
  terminar.
- No se hace `npm ci` (borraría `node_modules`) ni `uv sync --no-dev` en el `.venv` (desinstalaría pytest): `construccion` instala
  la API sin dependencias de desarrollo en un entorno aparte, `.local/venv-construccion`.
- `recorridos` (tres navegadores, unos 2 min, puertos 3000 y 8000) solo corre con `--recorridos`; sin la bandera se salta y
  se dice.

Termina con `Verificaciones locales en verde` solo si corrieron las 9 y ninguna falló.
"""

import argparse
import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import psycopg

from abasto_api.bd.revision import cabeza_esperada
from infra.ci.ganchos import ruta_gitleaks
from infra.ci.verificaciones import VERIFICACIONES
from infra.local.bd_local import ErrorBdLocal, salida_en_utf8
from infra.pruebas_comunes import cargar_env
from infra.rutas import RAIZ_REPO

MENSAJE_EN_VERDE = "Verificaciones locales en verde"
NECESITAN_BASE: frozenset[str] = frozenset({"api", "migraciones", "aislamiento", "web", "recorridos", "seguridad"})
ENTORNO_DE_CI: dict[str, str] = {"ABASTO_AMBIENTE": "ci"}
CARPETA_DE_TRABAJO = Path(".local") / "verificar_local"
CARPETA_DE_CONSTRUCCION = Path(".local") / "venv-construccion"
PLAZO_CONEXION_SEGUNDOS = 3


@dataclass(frozen=True)
class Orden:
    """Una orden de un job: lo que se muestra, el comando, el entorno que se le suma al del proceso y, si se pide, a qué
    archivo va su salida estándar y si una falla suya se tolera (el flujo escribe `|| true` y deja decidir al paso siguiente)."""

    titulo: str
    comando: tuple[str, ...]
    entorno: Mapping[str, str] = field(default_factory=dict)
    salida_a: Path | None = None
    tolera_falla: bool = False


Correr = Callable[[Orden, Path], int]


def _uv(*argumentos: str) -> tuple[str, ...]:
    return ("uv", "run", "--frozen", *argumentos)


def _npm(*argumentos: str) -> tuple[str, ...]:
    return ("npm", *argumentos)


def _python(*argumentos: str) -> tuple[str, ...]:
    return _uv("python", *argumentos)


def _uv_exportar() -> tuple[str, ...]:
    return ("uv", "export", "--frozen", "--no-dev", "--no-emit-workspace", "--no-hashes", "--format", "requirements.txt")


def ordenes_de(
    verificacion: str, *, base: str, raiz: Path = RAIZ_REPO, entorno: Mapping[str, str] | None = None, sha: str = ""
) -> list[Orden]:
    """Las órdenes del job `verificacion`; las que dependen de la base, de gitleaks o de `HASHES_PROHIBIDOS` se arman aquí."""
    entorno = os.environ if entorno is None else entorno
    trabajo = raiz / CARPETA_DE_TRABAJO  # dentro del worktree: otro worktree corriendo a la vez no pisa estos archivos
    if verificacion == "calidad":
        contrato_base = trabajo / "openapi_base.json"
        return [
            Orden("ruff format --check", _uv("ruff", "format", "--check", ".")),
            Orden("ruff check", _uv("ruff", "check", ".")),
            Orden("mypy", _uv("mypy")),
            Orden(
                "pruebas de calidad",
                _uv(
                    "pytest",
                    "-m",
                    "not bd",
                    "packages/engine/pruebas/test_pureza.py",
                    "apps/api/pruebas/calidad",
                    "infra/ci/pruebas",
                    "infra/seeds/pruebas",
                    "infra/local/pruebas",
                    "infra/escala/pruebas",
                    "infra/respaldo/pruebas",
                    "infra/whatsapp/pruebas",
                    "--ignore=infra/ci/pruebas/seguridad",
                ),
            ),
            Orden("eslint", _npm("run", "lint", "-w", "apps/web")),
            Orden("tsc", _npm("run", "tipos", "-w", "apps/web")),
            Orden("contrato al día", _python("-m", "abasto_api.contrato", "verificar")),
            Orden("contrato de la base", ("git", "show", f"{base}:apps/api/openapi.json"), salida_a=contrato_base),
            Orden(
                "contrato compatible", _python("-m", "infra.ci.contrato_compatible", str(contrato_base), "apps/api/openapi.json")
            ),
            Orden("cuarentenas", _python("-m", "infra.ci.cuarentena")),
        ]
    if verificacion == "motor":
        return [Orden("pruebas del motor", _uv("pytest", "packages/engine/pruebas"))]
    if verificacion == "api":
        return [
            Orden(
                "pruebas de la API y del trabajador",
                _uv(
                    "pytest",
                    "apps/api/pruebas",
                    "-m",
                    "not objetos_rotos",
                    "--ignore=apps/api/pruebas/aislamiento",
                    "--ignore=apps/api/pruebas/migraciones",
                    "--ignore=apps/api/pruebas/calidad",
                    "--ignore=apps/api/pruebas/seguridad",
                ),
            )
        ]
    if verificacion == "migraciones":
        return [
            Orden(
                "pruebas de migraciones",
                _uv("pytest", "apps/api/pruebas/migraciones", "infra/ci/pruebas/test_compatibilidad_anterior.py"),
            ),
            Orden("respaldo y restauración", _uv("pytest", "-m", "bd", "infra/respaldo/pruebas")),
            Orden("compatibilidad con la versión anterior", _python("-m", "infra.ci.compatibilidad_anterior", "--base", base)),
        ]
    if verificacion == "aislamiento":
        return [Orden("pruebas de aislamiento", _uv("pytest", "apps/api/pruebas/aislamiento"))]
    if verificacion == "web":
        return [
            Orden("vitest", _npm("run", "prueba", "-w", "apps/web")),
            Orden("vitest con base", _npm("run", "prueba:bd", "-w", "apps/web")),
            Orden("tipos de la API", _npm("run", "tipos:api", "-w", "apps/web")),
            Orden("tipos de la API sin cambios", ("git", "diff", "--exit-code", "apps/web/src/api/esquema.d.ts")),
        ]
    if verificacion == "recorridos":
        return [
            Orden("build de la web", _npm("run", "build", "-w", "apps/web"), ENTORNO_DE_CI | {"ABASTO_VERSION": sha or "local"}),
            Orden(
                "recorridos en tres navegadores",
                ("npx", "--no-install", "playwright", "test", "-c", "pruebas_e2e"),
                ENTORNO_DE_CI
                | {
                    "ABASTO_VERSION": sha or "local",
                    "ABASTO_ESQUEMA_ESPERADO": cabeza_esperada(),
                    "API_URL": "http://127.0.0.1:8000",
                },
            ),
        ]
    if verificacion == "seguridad":
        exige_hashes = bool(entorno.get("HASHES_PROHIBIDOS"))
        gitleaks = ruta_gitleaks(entorno, sys.platform)
        requisitos, pip, npm, avisos = (trabajo / nombre for nombre in ("requisitos.txt", "pip.json", "npm.json", "avisos.md"))
        return [
            Orden("gitleaks", (str(gitleaks), "git", f"--log-opts={base}..HEAD", "--redact", "--no-banner", "-v")),
            Orden("exportar requisitos de Python", _uv_exportar(), salida_a=requisitos),
            Orden(
                "pip-audit",
                _uv("pip-audit", "-r", str(requisitos), "--no-deps", "--disable-pip", "--format", "json"),
                salida_a=pip,
                tolera_falla=True,
            ),
            Orden("npm audit", _npm("audit", "--omit=dev", "--json"), salida_a=npm, tolera_falla=True),
            Orden("auditar", _python("-m", "infra.ci.auditar", "--npm", str(npm), "--pip", str(pip), "--avisos", str(avisos))),
            Orden("antigüedad de las dependencias", _python("-m", "infra.ci.antiguedad", "--base", base)),
            Orden(
                "pruebas de seguridad" + ("" if exige_hashes else " (sin HASHES_PROHIBIDOS: la prueba de nombres se salta)"),
                _uv(
                    "pytest",
                    "apps/api/pruebas/seguridad",
                    "infra/ci/pruebas/seguridad",
                    "infra/ci/pruebas/test_sin_datos_prototipo.py",
                ),
                {"ABASTO_EXIGIR_HASHES": "si"} if exige_hashes else {},
            ),
        ]
    if verificacion == "construccion":
        entorno_aparte = {"UV_PROJECT_ENVIRONMENT": str(raiz / CARPETA_DE_CONSTRUCCION)}
        python_aparte = raiz / CARPETA_DE_CONSTRUCCION / ("Scripts" if sys.platform == "win32" else "bin") / "python"
        return [
            Orden("build de la web", _npm("run", "build", "-w", "apps/web"), ENTORNO_DE_CI),
            Orden(
                "uv sync sin dependencias de desarrollo",
                ("uv", "sync", "--frozen", "--no-dev", "--package", "abasto-api"),
                entorno_aparte,
            ),
            Orden(
                "los dos puntos de entrada cargan",
                (str(python_aparte), "-c", "from abasto_api.principal import iniciar_api, iniciar_trabajador"),
            ),
        ]
    raise ValueError(f"No hay una verificación llamada {verificacion!r}")


def correr_orden(orden: Orden, raiz: Path) -> int:
    """Corre la orden en `raiz` con el entorno del proceso más el suyo; devuelve su código de salida (0 si se tolera su falla)."""
    comando = list(orden.comando)
    ejecutable = shutil.which(comando[0])
    if ejecutable is not None:
        comando[0] = ejecutable
    entorno = {**os.environ, **orden.entorno}
    try:
        if orden.salida_a is None:
            codigo = subprocess.run(comando, cwd=raiz, env=entorno, stdin=subprocess.DEVNULL, check=False).returncode
        else:
            orden.salida_a.parent.mkdir(parents=True, exist_ok=True)
            with orden.salida_a.open("wb") as archivo:
                codigo = subprocess.run(
                    comando, cwd=raiz, env=entorno, stdin=subprocess.DEVNULL, stdout=archivo, check=False
                ).returncode
    except OSError as error:
        print(f"No se pudo correr {comando[0]}: {error}", file=sys.stderr)
        return 127
    return 0 if orden.tolera_falla else codigo


def _base_responde(entorno: Mapping[str, str]) -> bool:
    url = entorno.get("BD_ADMIN_URL")
    if not url:
        return False
    try:
        psycopg.connect(url, connect_timeout=PLAZO_CONEXION_SEGUNDOS).close()
    except psycopg.Error:
        return False
    return True


def verificar(
    verificaciones: Sequence[str],
    *,
    base: str,
    con_recorridos: bool,
    correr: Correr = correr_orden,
    raiz: Path = RAIZ_REPO,
    entorno: Mapping[str, str] | None = None,
    levantar_base: Callable[[Path], None] | None = None,
    sha: str = "",
) -> list[str]:
    """Corre las verificaciones y devuelve las que fallaron, con la orden que cortó cada una. `recorridos` exige la bandera."""
    entorno = os.environ if entorno is None else entorno
    fallas: list[str] = []
    if levantar_base is not None and any(v in NECESITAN_BASE for v in verificaciones):
        levantar_base(raiz)
    for verificacion in verificaciones:
        if verificacion == "recorridos" and not con_recorridos:
            print("== recorridos: se salta (corre con --recorridos)", flush=True)
            continue
        for orden in ordenes_de(verificacion, base=base, raiz=raiz, entorno=entorno, sha=sha):
            print(f"== {verificacion}: {orden.titulo}", flush=True)
            codigo = correr(orden, raiz)
            if codigo != 0:
                fallas.append(f"{verificacion}: {orden.titulo} (código {codigo})")
                break
    return fallas


def _sha_de_head(raiz: Path) -> str:
    resultado = subprocess.run(["git", "rev-parse", "HEAD"], cwd=raiz, capture_output=True, text=True, check=False)
    return resultado.stdout.strip() if resultado.returncode == 0 else ""


def main(argv: Sequence[str] | None = None) -> int:
    salida_en_utf8()
    analizador = argparse.ArgumentParser(description="Corre en local el equivalente de las 9 verificaciones de CI.")
    analizador.add_argument("--recorridos", action="store_true", help="incluye los recorridos en tres navegadores")
    analizador.add_argument("--base", default="main", help="referencia con la que se comparan los cambios (por omisión main)")
    analizador.add_argument(
        "--solo", default="", help="solo estas verificaciones, separadas por comas (si nombras recorridos, corren)"
    )
    datos = analizador.parse_args(argv)
    elegidas = tuple(v.strip() for v in datos.solo.split(",") if v.strip()) or VERIFICACIONES
    desconocidas = [v for v in elegidas if v not in VERIFICACIONES]
    if desconocidas:
        print(f"No hay verificaciones llamadas {', '.join(desconocidas)}. Las hay: {', '.join(VERIFICACIONES)}.", file=sys.stderr)
        return 2
    con_recorridos = datos.recorridos or "recorridos" in elegidas if datos.solo else datos.recorridos
    cargar_env()
    arrancada_aqui = False

    def levantar_base(raiz: Path) -> None:
        nonlocal arrancada_aqui
        from infra.local.levantar import levantar

        if not _base_responde(os.environ):
            arrancada_aqui = True
        print("== base: levantando el PostgreSQL local", flush=True)
        levantar(raiz)
        cargar_env()

    try:
        fallas = verificar(
            elegidas,
            base=datos.base,
            con_recorridos=con_recorridos,
            levantar_base=levantar_base,
            sha=_sha_de_head(RAIZ_REPO),
        )
    except ErrorBdLocal as error:
        print(f"No se pudo levantar la base local: {error}", file=sys.stderr)
        fallas = ["base: no se pudo levantar"]
    finally:
        if arrancada_aqui:
            from infra.local.levantar import detener

            detener(RAIZ_REPO)
    if fallas:
        print("\nVerificaciones locales en rojo:", file=sys.stderr)
        for falla in fallas:
            print(f"  - {falla}", file=sys.stderr)
        return 1
    if elegidas != VERIFICACIONES:
        print(f"\nSolo corrieron: {', '.join(elegidas)}.")
    elif not con_recorridos:
        print("\nLos recorridos no corrieron (usa --recorridos).")
    print(MENSAJE_EN_VERDE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
