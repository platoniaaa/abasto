"""Ganchos locales de git (06 RF-PRU-006.CA3, RF-PRU-009.CA1, RF-SEG-014.CA3; D4 y D5).

Los envoltorios de sh de `.githooks/` solo llaman a esta CLI: `python -m infra.ci.ganchos previo-commit|previo-empuje`.

- `previo-commit`: gitleaks sobre lo preparado, `ruff format --check` y `ruff check`.
- `previo-empuje`: lee de la entrada estándar las líneas `<ref local> <sha local> <ref remota> <sha remoto>` que git entrega al
  gancho `pre-push`. Rechaza empujar a `main` (la unión pasa por `infra/ci/unir.py`), los empujes forzados y los flujos de GitHub
  Actions que reciben los secretos del repositorio desde otra rama. Sin reglas de rama en GitHub Free (D4), esto es disciplina
  local, no una imposición del sistema. Si git no puede decir qué flujos cambian, el gancho rechaza: nunca deja pasar sin revisar.

Cómo llegan los secretos del repositorio a una rama (D5). Hay tres vectores y el gancho cierra los tres:

- `push` (o `tags`) en una rama que no es `main`, y `pull_request_target`: GitHub corre el flujo de esa rama con los secretos.
- `pull_request` desde una rama del mismo repositorio (no desde un fork): GitHub también entrega los secretos del repositorio y
  usa el archivo de flujo de la rama, así que un flujo nuevo con `on: pull_request` que cite `secrets.VERCEL_TOKEN` los lee en el
  PR, antes de que `test_flujos.py` (Tarea 21) lo vea. Por eso solo `principal.yml` (que corre con `push` a `main`) y
  `respaldo.yml` (que corre con `schedule`, siempre en `main`, y solo con sus propios secretos) pueden citar secretos; en
  cualquier otro flujo solo se admiten `HASHES_PROHIBIDOS` (la Tarea 21 lo usa en `verificaciones.yml`; son huellas,
  no credenciales) y `GITHUB_TOKEN` (lo emite GitHub por ejecución y no es un secreto del repositorio).
- `principal.yml` cambiado en la rama: (a) con otro disparador (`pull_request`, `issue_comment`, `workflow_run`, ...) correría
  el archivo de la rama con los secretos, así que sus disparadores deben ser exactamente `push` con `branches: [main]` y
  `workflow_dispatch`; (b) `gh workflow run principal.yml --ref <rama>` corre el archivo de la rama, así que todo job suyo que
  cite secretos debe llevar `github.ref == 'refs/heads/main'` como operando de `&&` del nivel superior de su `if` (sin `||`), y
  ninguna parte fuera de `jobs` puede citar secretos (el `env` del flujo llega a todo job, también al que no lleva ese `if`).
  `respaldo.yml` cumple las mismas dos reglas, con `schedule` y `workflow_dispatch` como únicos disparadores.
"""

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any, TextIO

import yaml  # type: ignore[import-untyped]

from infra.local.bd_local import salida_en_utf8
from infra.local.binarios import destino_gitleaks
from infra.rutas import RAIZ_REPO

CERO = "0" * 40
REF_PRINCIPAL = "refs/heads/main"
CARPETA_DE_FLUJOS = PurePosixPath(".github/workflows")
EXTENSIONES_DE_FLUJO = (".yml", ".yaml")
PLAZO_GIT_SEGUNDOS = 60

MENSAJE_EMPUJE_A_MAIN = "No se empuja a main: abre un PR y únelo con infra/ci/unir.py"
MENSAJE_EMPUJE_FORZADO = "No se permiten empujes forzados"

# Con alguno de estos filtros, un `push` también se dispara fuera de `main`: `tags` y `tags-ignore` en cualquier etiqueta, que un
# agente puede poner sobre un commit de su rama (GitHub usa el flujo de ese commit), y `branches-ignore` en casi todas las ramas.
FILTROS_DE_PUSH_QUE_SALEN_DE_MAIN = frozenset({"branches-ignore", "tags", "tags-ignore"})

# Único flujo que puede citar los secretos de despliegue: se dispara solo con `push` a `main` y `workflow_dispatch`, y todo job
# suyo que cite secretos lleva en su `if` esta condición, para que `gh workflow run principal.yml --ref <rama>` no corra nada.
FLUJO_CON_SECRETOS_DE_DESPLIEGUE = ".github/workflows/principal.yml"
# El respaldo diario (docs/operacion/respaldos.md): mismas reglas, y solo puede citar estos secretos.
FLUJO_DE_RESPALDO = ".github/workflows/respaldo.yml"
SECRETOS_DE_RESPALDO = frozenset({"BD_RESPALDO_PRODUCCION_URL", "BD_RESPALDO_REGISTRO_PRODUCCION_URL"})
REF_DE_MAIN_EN_IF = "github.ref == 'refs/heads/main'"
# Los demás flujos solo pueden citar estos (en mayúsculas: GitHub no distingue mayúsculas en los nombres de secretos).
SECRETOS_PERMITIDOS_EN_CUALQUIER_FLUJO = frozenset({"HASHES_PROHIBIDOS", "GITHUB_TOKEN"})
SECRETOS_SIN_NOMBRE = "secrets sin nombre"
_EXPRESION = re.compile(r"\$\{\{(.*?)\}\}", re.DOTALL)
_SECRETO_POR_PUNTO = re.compile(r"(?<![\w.-])secrets\s*\.\s*([A-Za-z_]\w*)", re.IGNORECASE)
_SECRETO_POR_CORCHETES = re.compile(r"""(?<![\w.-])secrets\s*\[\s*(?:'([^']*)'|"([^"]*)")\s*\]""", re.IGNORECASE)
_CADENA_ENTRE_COMILLAS = re.compile(r"'(?:[^']|'')*'")
_SECRETO_SIN_NOMBRE = re.compile(r"(?<![\w.-])secrets(?![\w-])", re.IGNORECASE)
_SECRETS_INHERIT = re.compile(r"^[ \t]*secrets[ \t]*:[ \t]*inherit\b", re.IGNORECASE | re.MULTILINE)


class ErrorAlRevisarFlujos(Exception):  # noqa: N818 -- los errores del proyecto llevan el prefijo `Error`, como `ErrorGh`
    """git no pudo decir qué flujos cambia el empuje: el gancho rechaza en vez de dejar pasar sin revisar."""


def _nombres_de_disparadores(disparadores: Any) -> set[str]:
    """`on: push`, `on: [push, pull_request]` y `on: {push: ...}` nombran sus disparadores de tres maneras."""
    if isinstance(disparadores, str):
        return {disparadores}
    if isinstance(disparadores, list | dict):
        return {str(nombre) for nombre in disparadores}
    return set()


def _push_fuera_de_main(disparadores: Any) -> bool:
    if "push" not in _nombres_de_disparadores(disparadores):
        return False
    if not isinstance(disparadores, dict):
        return True  # `on: push` o `on: [push, ...]`: todas las ramas
    filtros = disparadores["push"]
    if not isinstance(filtros, dict):
        return True  # `push:` sin filtros: todas las ramas
    if FILTROS_DE_PUSH_QUE_SALEN_DE_MAIN & filtros.keys():
        return True
    ramas = filtros.get("branches")
    if isinstance(ramas, str):
        ramas = [ramas]
    return bool(ramas != ["main"])


def secretos_citados(texto: str) -> set[str]:
    """Los secretos del repositorio que cita un flujo, en mayúsculas; `SECRETOS_SIN_NOMBRE` si cita `secrets` sin nombrar uno.

    Cuentan `secrets.NOMBRE` y `secrets['NOMBRE']` en cualquier parte del texto, y `secrets` suelto dentro de una expresión
    `${{ ... }}` (`toJSON(secrets)`, `secrets[format(...)]`) o como `secrets: inherit`, que pasan todos a la vez. Un texto entre
    comillas dentro de una expresión (`contains(titulo, 'secrets')`) no cuenta.
    """
    citados = {nombre.upper() for nombre in _SECRETO_POR_PUNTO.findall(texto)}
    citados.update((simples or dobles).upper() for simples, dobles in _SECRETO_POR_CORCHETES.findall(texto))
    for expresion in _EXPRESION.findall(texto):
        sin_nombrar = _SECRETO_POR_CORCHETES.sub("", _SECRETO_POR_PUNTO.sub("", expresion))
        if _SECRETO_SIN_NOMBRE.search(_CADENA_ENTRE_COMILLAS.sub("''", sin_nombrar)):
            citados.add(SECRETOS_SIN_NOMBRE)
    if _SECRETS_INHERIT.search(texto):
        citados.add(SECRETOS_SIN_NOMBRE)
    return citados


def _disparadores_de_principal_validos(disparadores: Any) -> bool:
    """`principal.yml` se dispara exactamente con `push` a `main` (sin otros filtros) y con `workflow_dispatch`."""
    if not isinstance(disparadores, dict) or set(map(str, disparadores)) != {"push", "workflow_dispatch"}:
        return False
    filtros = disparadores["push"]
    if not isinstance(filtros, dict) or set(filtros) != {"branches"}:
        return False
    ramas = filtros["branches"]
    return bool(ramas in ("main", ["main"]))


def _disparadores_de_respaldo_validos(disparadores: Any) -> bool:
    """`respaldo.yml` se dispara exactamente con `schedule` y con `workflow_dispatch`."""
    return isinstance(disparadores, dict) and set(map(str, disparadores)) == {"schedule", "workflow_dispatch"}


def _operandos_de_y(expresion: str) -> list[str] | None:
    """Los operandos de `&&` del nivel superior de una expresión; `None` si en ese nivel hay un `||` (saltaría la condición).

    Las cadenas entre comillas simples (las únicas de las expresiones de GitHub) no cuentan al buscar operadores ni paréntesis.
    """
    operandos: list[str] = []
    actual: list[str] = []
    profundidad = 0
    en_cadena = False
    i = 0
    while i < len(expresion):
        caracter = expresion[i]
        if en_cadena:
            en_cadena = caracter != "'"
        elif caracter == "'":
            en_cadena = True
        elif caracter == "(":
            profundidad += 1
        elif caracter == ")":
            profundidad -= 1
        elif profundidad == 0 and expresion.startswith("||", i):
            return None
        elif profundidad == 0 and expresion.startswith("&&", i):
            operandos.append("".join(actual))
            actual = []
            i += 2
            continue
        actual.append(caracter)
        i += 1
    operandos.append("".join(actual))
    return operandos


def _exige_ref_de_main(condicion: Any) -> bool:
    """Si el `if` de un job solo deja correrlo con `github.ref == 'refs/heads/main'` (un operando de `&&` del nivel superior)."""
    if not isinstance(condicion, str):
        return False
    expresion = condicion.strip()
    if expresion.startswith("${{") and expresion.endswith("}}") and expresion.count("${{") == 1:
        expresion = expresion[3:-2]
    operandos = _operandos_de_y(expresion)
    if operandos is None:
        return False
    return any(re.sub(r"\s*==\s*", " == ", operando.strip()) == REF_DE_MAIN_EN_IF for operando in operandos)


def _problemas_de_flujo_con_secretos(ruta: str, flujo: Any, disparadores: Any) -> list[str]:
    """`principal.yml` y `respaldo.yml` sí citan secretos: se revisa que no corran fuera de `main` (vectores a y b)."""
    problemas: list[str] = []
    if ruta == FLUJO_DE_RESPALDO:
        if not _disparadores_de_respaldo_validos(disparadores):
            problemas.append(f"El flujo {ruta} solo puede dispararse con schedule y workflow_dispatch")
    elif not _disparadores_de_principal_validos(disparadores):
        problemas.append(f"El flujo {ruta} solo puede dispararse con push a main y workflow_dispatch")
    # El `env` del flujo (y lo demás fuera de `jobs`) llega a todo job, también al que no tiene el `if` de `main`.
    fuera_de_jobs = {clave: valor for clave, valor in flujo.items() if clave != "jobs"} if isinstance(flujo, dict) else {}
    citados_fuera = secretos_citados(yaml.safe_dump(fuera_de_jobs, allow_unicode=True)) - {"GITHUB_TOKEN"}
    if citados_fuera:
        lista = ", ".join(sorted(citados_fuera))
        problemas.append(
            f"El flujo {ruta} cita secretos fuera de sus jobs ({lista}): solo pueden citarse dentro de un job con su if"
        )
    jobs = flujo.get("jobs") if isinstance(flujo, dict) else None
    for nombre, job in (jobs or {}).items() if isinstance(jobs, dict) else ():
        if not isinstance(job, dict):
            continue
        if secretos_citados(yaml.safe_dump(job, allow_unicode=True)) - {"GITHUB_TOKEN"} and not _exige_ref_de_main(job.get("if")):
            problemas.append(f"El job {nombre} de {ruta} cita secretos y su if no exige {REF_DE_MAIN_EN_IF}")
    return problemas


def _problemas_de_flujos(flujos: Mapping[str, str]) -> list[str]:
    problemas: list[str] = []
    for ruta in sorted(flujos):
        try:
            flujo = yaml.safe_load(flujos[ruta])
        except yaml.YAMLError:
            problemas.append(f"El flujo {ruta} no es un YAML válido")
            continue
        # PyYAML (YAML 1.1) lee la clave `on` como el booleano `True`.
        disparadores = flujo.get("on", flujo.get(True)) if isinstance(flujo, dict) else None
        if _push_fuera_de_main(disparadores):
            problemas.append(f"El flujo {ruta} se dispara con push fuera de main")
        if "pull_request_target" in _nombres_de_disparadores(disparadores):
            problemas.append(f"El flujo {ruta} usa pull_request_target")
        if ruta == FLUJO_CON_SECRETOS_DE_DESPLIEGUE:
            problemas.extend(_problemas_de_flujo_con_secretos(ruta, flujo, disparadores))
            continue
        if ruta == FLUJO_DE_RESPALDO:
            problemas.extend(_problemas_de_flujo_con_secretos(ruta, flujo, disparadores))
            ajenos = secretos_citados(flujos[ruta]) - SECRETOS_DE_RESPALDO - {"GITHUB_TOKEN"}
            if ajenos:
                problemas.append(f"El flujo {ruta} cita secretos que no son suyos ({', '.join(sorted(ajenos))})")
            continue
        # Ningún otro flujo puede citar secretos; ver el vector de `pull_request` en el módulo.
        prohibidos = secretos_citados(flujos[ruta]) - SECRETOS_PERMITIDOS_EN_CUALQUIER_FLUJO
        if prohibidos:
            lista = ", ".join(sorted(prohibidos))
            problemas.append(f"El flujo {ruta} usa secretos del repositorio ({lista}): solo principal.yml puede citarlos")
    return problemas


def previo_al_empuje(
    lineas: Iterable[str],
    es_ancestro: Callable[[str, str], bool],
    flujos_de: Callable[[str, str], Mapping[str, str]],
) -> tuple[int, str]:
    """Devuelve `(0, "")` si se puede empujar, o `(1, motivos)` con un motivo por línea de texto.

    `es_ancestro(remoto, local)` dice si el sha remoto es ancestro del local (un avance normal). `flujos_de(remoto, local)`
    devuelve el contenido de cada `.github/workflows/*.yml` que cambia entre los dos commits; con un remoto en cero (rama nueva),
    el que comparte el empuje respecto de lo que ya hay en `main`. Si no puede decirlo, lanza `ErrorAlRevisarFlujos` y el empuje
    se rechaza con "No se pudieron revisar los flujos: ...".
    """
    problemas: list[str] = []
    for linea in lineas:
        if not linea.strip():
            continue
        partes = linea.split()
        if len(partes) != 4:
            problemas.append(f"Línea de empuje no válida: {linea.strip()}")
            continue
        _ref_local, sha_local, ref_remota, sha_remoto = partes
        if ref_remota == REF_PRINCIPAL and sha_remoto != CERO:
            problemas.append(MENSAJE_EMPUJE_A_MAIN)  # solo el primer empuje de main (remoto en cero) pasa
            continue
        if sha_local == CERO:
            continue  # borrar una rama: no hay nada que revisar
        if sha_remoto != CERO and not es_ancestro(sha_remoto, sha_local):
            problemas.append(MENSAJE_EMPUJE_FORZADO)
        try:
            flujos = flujos_de(sha_remoto, sha_local)
        except ErrorAlRevisarFlujos as error:
            problemas.append(f"No se pudieron revisar los flujos: {error}")  # sin revisar no se deja pasar
            continue
        problemas.extend(_problemas_de_flujos(flujos))
    sin_repetir = list(dict.fromkeys(problemas))
    return (1, "\n".join(sin_repetir)) if sin_repetir else (0, "")


def _git(args: Sequence[str], raiz: Path | None = None) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], cwd=raiz, input=b"", capture_output=True, timeout=PLAZO_GIT_SEGUNDOS, check=False)


def es_ancestro_git(base: str, cabeza: str, raiz: Path | None = None) -> bool:
    """`git merge-base --is-ancestor`; un commit que no se conoce cuenta como "no es ancestro" (empuje forzado)."""
    return _git(["merge-base", "--is-ancestor", base, cabeza], raiz).returncode == 0


def _git_para_flujos(args: Sequence[str], raiz: Path | None) -> subprocess.CompletedProcess[bytes]:
    """`_git`, pero un git que no arranca o no responde es un error de la revisión y no una respuesta vacía."""
    try:
        return _git(args, raiz)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ErrorAlRevisarFlujos(f"git {args[0]} no se pudo correr: {error}") from error


def _salida_de_git(args: Sequence[str], raiz: Path | None) -> bytes:
    """La salida estándar de `git <args>`; con un código distinto de 0 lanza `ErrorAlRevisarFlujos` con lo que dijo git."""
    proceso = _git_para_flujos(args, raiz)
    if proceso.returncode != 0:
        detalle = " ".join(proceso.stderr.decode("utf-8", errors="replace").split())
        raise ErrorAlRevisarFlujos(f"git {args[0]} falló ({proceso.returncode})" + (f": {detalle}" if detalle else ""))
    return proceso.stdout


def _base_de_comparacion(remoto: str, local: str, raiz: Path | None) -> str:
    if remoto != CERO and _git_para_flujos(["cat-file", "-e", f"{remoto}^{{commit}}"], raiz).returncode == 0:
        return remoto
    # Rama nueva (o remoto que no se conoce): se compara con lo que ya está en main; sin `origin/main`, todo es nuevo.
    base = _git_para_flujos(["merge-base", local, "origin/main"], raiz)
    if base.returncode == 0 and base.stdout.strip():
        return base.stdout.decode("utf-8").strip()
    arbol_vacio = _salida_de_git(["hash-object", "-t", "tree", "--stdin"], raiz).decode("utf-8").strip()
    if not arbol_vacio:
        raise ErrorAlRevisarFlujos("git hash-object no entregó el árbol vacío")
    return arbol_vacio


def flujos_de_git(remoto: str, local: str, raiz: Path | None = None) -> dict[str, str]:
    """Contenido, en `local`, de cada `.github/workflows/*.yml|yaml` que cambia entre `remoto` y `local` (sin los borrados).

    Si git no puede decirlo (un sha que no existe, un blob que no se lee, git que no responde), lanza `ErrorAlRevisarFlujos`:
    esta revisión es la única barrera previa de D5, así que nunca devuelve un `{}` que parezca "no cambió ningún flujo".
    """
    base = _base_de_comparacion(remoto, local, raiz)
    cambiados = _salida_de_git(
        ["diff", "--name-only", "-z", "--no-renames", "--diff-filter=d", base, local, "--", CARPETA_DE_FLUJOS.as_posix()], raiz
    )
    flujos: dict[str, str] = {}
    for crudo in cambiados.split(b"\0"):
        if not crudo:
            continue
        ruta = PurePosixPath(crudo.decode("utf-8"))
        if ruta.parent != CARPETA_DE_FLUJOS or ruta.suffix not in EXTENSIONES_DE_FLUJO:
            continue
        contenido = _salida_de_git(["cat-file", "blob", f"{local}:{ruta.as_posix()}"], raiz)
        flujos[ruta.as_posix()] = contenido.decode("utf-8", errors="replace")
    return flujos


def ruta_gitleaks(entorno: Mapping[str, str], sistema: str) -> Path:
    """`ABASTO_GITLEAKS` si está definida; si no, el destino de `[gitleaks.<sistema>]` en `binarios.toml`."""
    declarada = entorno.get("ABASTO_GITLEAKS")
    return Path(declarada) if declarada else destino_gitleaks(sistema)


def ordenes_previas_al_commit(gitleaks: Path) -> list[list[str]]:
    return [
        # `-v` hace que al bloquear diga archivo y línea del hallazgo; con `--redact` no repite el valor.
        [str(gitleaks), "git", "--pre-commit", "--staged", "--redact", "--no-banner", "-v"],
        [sys.executable, "-m", "ruff", "format", "--check", "."],
        [sys.executable, "-m", "ruff", "check", "."],
    ]


def _correr(orden: Sequence[str], raiz: Path) -> int:
    try:
        return subprocess.run(list(orden), cwd=raiz, stdin=subprocess.DEVNULL, check=False).returncode
    except OSError as error:
        print(f"No se pudo correr {orden[0]}: {error}", file=sys.stderr)
        return 1


def previo_al_commit(
    *,
    raiz: Path = RAIZ_REPO,
    gitleaks: Path | None = None,
    correr: Callable[[Sequence[str], Path], int] = _correr,
) -> int:
    """Corre gitleaks sobre lo preparado, `ruff format --check` y `ruff check`; devuelve 0 solo si los tres pasan.

    Sin gitleaks el gancho falla en vez de saltarse el análisis de secretos (06 RF-PRU-009.CA1).
    """
    gitleaks = gitleaks or ruta_gitleaks(os.environ, sys.platform)
    if not gitleaks.is_file():
        print(
            f"No se encontró gitleaks en {gitleaks}. Instálalo como dice infra/local/binarios.toml o define ABASTO_GITLEAKS.",
            file=sys.stderr,
        )
        return 1
    codigos = [correr(orden, raiz) for orden in ordenes_previas_al_commit(gitleaks)]
    return 0 if all(codigo == 0 for codigo in codigos) else 1


def main(argv: Sequence[str] | None = None, entrada: TextIO | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m infra.ci.ganchos", description="Ganchos locales de git de Abasto.")
    parser.add_argument("gancho", choices=("previo-commit", "previo-empuje"), help="gancho que se corre")
    args = parser.parse_args(argv)
    if args.gancho == "previo-commit":
        return previo_al_commit()
    codigo, mensaje = previo_al_empuje((entrada or sys.stdin).read().splitlines(), es_ancestro_git, flujos_de_git)
    if mensaje:
        print(mensaje, file=sys.stderr)
    return codigo


if __name__ == "__main__":
    salida_en_utf8()
    raise SystemExit(main())
