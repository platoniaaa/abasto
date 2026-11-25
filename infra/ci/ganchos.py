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
  `respaldo.yml` (que corre con `schedule`, siempre en `main`, y solo con su propio secreto) pueden citar secretos; en
  cualquier otro flujo solo se admiten `HASHES_PROHIBIDOS` (la Tarea 21 lo usa en `verificaciones.yml`; son huellas,
  no credenciales) y `GITHUB_TOKEN` (lo emite GitHub por ejecución y no es un secreto del repositorio).
- `principal.yml` cambiado en la rama: (a) con otro disparador (`pull_request`, `issue_comment`, `workflow_run`, ...) correría
  el archivo de la rama con los secretos, así que sus disparadores deben ser exactamente `push` con `branches: [main]` y
  `workflow_dispatch`; (b) `gh workflow run principal.yml --ref <rama>` corre el archivo de la rama, así que el `if` de todo job
  que cite secretos debe ser, letra por letra y como escalar plano, uno de `CONDICIONES_PERMITIDAS`, y ninguna parte fuera de sus
  pasos puede citar secretos. (c) `==` de GitHub no distingue mayúsculas: una rama `Main` cumple ese `if`; por eso no se empujan
  ramas que solo difieran de `main` en mayúsculas y el primer paso del job compara `$GITHUB_REF` en bash antes de recibir ninguno.
  `respaldo.yml` cumple las mismas reglas, con `schedule` y `workflow_dispatch` como únicos disparadores.

Lo que este gancho NO puede impedir. Es disciplina local: quien tenga permiso de escritura en el repositorio puede empujar sin
él (`--no-verify`, otro equipo, la web), cambiar un flujo en su rama, quitarle estas condiciones y correrlo con
`workflow_dispatch`, y GitHub le entrega los secretos del repositorio. En un repositorio privado con GitHub Free no hay código que
lo evite: las reglas de rama y los conjuntos de reglas responden 403 («Upgrade to GitHub Pro»). La única defensa real hoy es
quién tiene acceso de escritura.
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
# El respaldo diario (docs/operacion/respaldos.md): mismas reglas, y solo puede citar este secreto.
FLUJO_DE_RESPALDO = ".github/workflows/respaldo.yml"
SECRETOS_DE_RESPALDO = frozenset({"BD_RESPALDO_PRODUCCION_URL"})
REF_DE_MAIN_EN_IF = "github.ref == 'refs/heads/main'"
# Los únicos `if` de un job con secretos, por flujo. Son textos exactos y no expresiones que se razonen: sin `${{ }}`, porque con
# cualquier texto alrededor el resultado es una cadena y siempre es verdadero.
CONDICIONES_PERMITIDAS: Mapping[str, frozenset[str]] = {
    FLUJO_CON_SECRETOS_DE_DESPLIEGUE: frozenset(
        {
            REF_DE_MAIN_EN_IF,
            f"{REF_DE_MAIN_EN_IF} && needs.ya_verificado.outputs.resultado != 'si'",
            f"{REF_DE_MAIN_EN_IF} && always() && vars.DESPLIEGUE_PRUEBAS_ACTIVO == 'si' && needs.origen.result == 'success' && "
            "(needs.verificaciones.result == 'success' || needs.ya_verificado.outputs.resultado == 'si')",
            f"{REF_DE_MAIN_EN_IF} && github.event_name == 'workflow_dispatch'",
        }
    ),
    FLUJO_DE_RESPALDO: frozenset({REF_DE_MAIN_EN_IF}),
}
# El primer paso de todo job con secretos: compara en bash, que sí distingue mayúsculas, antes de que ningún paso reciba uno.
PASO_REF_EXACTA = {
    "id": "ref_exacta",
    "name": "Exigir main exacto",
    "run": '[ "$GITHUB_REF" = "refs/heads/main" ] || { echo "Este flujo solo corre en main."; exit 1; }\n',
}
# Un paso con secretos corre solo si los anteriores salieron bien; con un `if` propio, solo con este.
SI_DE_PASO_CON_SECRETOS = "(failure() || cancelled()) && steps.ref_exacta.outcome == 'success'"
# El job que llama a un flujo reutilizable no tiene pasos: depende de este, cuyo primer paso es `ref_exacta`.
JOB_QUE_EXIGE_LA_REF = "origen"
# Variables que cambian lo que corre antes del primer paso.
VARIABLES_QUE_CAMBIAN_BASH = frozenset({"BASH_ENV", "ENV", "PATH", "SHELLOPTS", "BASHOPTS", "LD_PRELOAD", "LD_LIBRARY_PATH"})
_ETIQUETAS_YAML = frozenset(
    f"tag:yaml.org,2002:{tipo}" for tipo in ("str", "int", "float", "bool", "null", "map", "seq", "timestamp")
)
# Los demás flujos solo pueden citar estos (en mayúsculas: GitHub no distingue mayúsculas en los nombres de secretos).
SECRETOS_PERMITIDOS_EN_CUALQUIER_FLUJO = frozenset({"HASHES_PROHIBIDOS", "GITHUB_TOKEN"})
SECRETOS_SIN_NOMBRE = "secrets sin nombre"
# Una cadena entre comillas simples no cierra la expresión aunque traiga `}}`; una sin cerrar llega hasta el final del texto.
_EXPRESION = re.compile(r"\$\{\{((?:'(?:[^']|'')*'|(?!\}\})[^'])*)", re.DOTALL)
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


def _textos_de(nodo: yaml.Node) -> Iterable[str]:
    """Cada escalar (claves y valores) ya decodificado: sin escapes, dobleces ni comillas, como lo lee GitHub."""
    if isinstance(nodo, yaml.ScalarNode):
        yield str(nodo.value)
    elif isinstance(nodo, yaml.SequenceNode):
        for hijo in nodo.value:
            yield from _textos_de(hijo)
    elif isinstance(nodo, yaml.MappingNode):
        for clave, valor in nodo.value:
            yield from _textos_de(clave)
            yield from _textos_de(valor)
            if isinstance(clave, yaml.ScalarNode) and isinstance(valor, yaml.ScalarNode):
                yield f"{clave.value}: {valor.value}"  # `secrets: inherit`


def _componer(texto: str) -> yaml.Node | None:
    nodo: yaml.Node | None = yaml.compose(texto, Loader=yaml.SafeLoader)
    return nodo


def _secretos_en(texto: str) -> set[str]:
    citados = {nombre.upper() for nombre in _SECRETO_POR_PUNTO.findall(texto)}
    citados.update((simples or dobles).upper() for simples, dobles in _SECRETO_POR_CORCHETES.findall(texto))
    for expresion in _EXPRESION.findall(texto):
        sin_nombrar = _SECRETO_POR_CORCHETES.sub("", _SECRETO_POR_PUNTO.sub("", expresion))
        if _SECRETO_SIN_NOMBRE.search(_CADENA_ENTRE_COMILLAS.sub("''", sin_nombrar)):
            citados.add(SECRETOS_SIN_NOMBRE)
    if _SECRETS_INHERIT.search(texto):
        citados.add(SECRETOS_SIN_NOMBRE)
    return citados


def _secretos_del_nodo(nodo: yaml.Node | None) -> set[str]:
    return set() if nodo is None else set().union(*(_secretos_en(t) for t in _textos_de(nodo)), set())


def secretos_citados(texto: str) -> set[str]:
    """Los secretos del repositorio que cita un flujo, en mayúsculas; `SECRETOS_SIN_NOMBRE` si cita `secrets` sin nombrar uno.

    Se buscan en el texto tal cual y en el YAML ya decodificado (`"secr\\u0065ts"` es `secrets` para GitHub). Cuentan
    `secrets.NOMBRE` y `secrets['NOMBRE']` en cualquier parte, y `secrets` suelto dentro de una expresión `${{ ... }}`
    (`toJSON(secrets)`, `secrets[format(...)]`) o como `secrets: inherit`, que pasan todos a la vez. Un texto entre comillas
    dentro de una expresión (`contains(titulo, 'secrets')`) no cuenta.
    """
    citados = _secretos_en(texto)
    try:
        citados |= _secretos_del_nodo(_componer(texto))
    except yaml.YAMLError:
        pass  # quien revisa el flujo ya lo rechaza por no ser YAML válido
    return citados


def _problemas_de_forma(nodo: yaml.Node | None) -> list[str]:
    """Lo que PyYAML y GitHub podrían leer distinto: claves repetidas, etiquetas (`!!binary`) y alias."""
    problemas: set[str] = set()
    vistos: set[int] = set()

    def recorrer(actual: yaml.Node) -> None:
        if id(actual) in vistos:
            problemas.add("usa alias de YAML")
            return
        vistos.add(id(actual))
        if actual.tag not in _ETIQUETAS_YAML:
            problemas.add(f"usa la etiqueta de YAML {actual.tag}")
        if isinstance(actual, yaml.SequenceNode):
            for hijo in actual.value:
                recorrer(hijo)
        elif isinstance(actual, yaml.MappingNode):
            claves = [c.value for c, _ in actual.value if isinstance(c, yaml.ScalarNode)]
            for repetida in sorted({c for c in claves if claves.count(c) > 1}):
                problemas.add(f"repite la clave {repetida}")
            for clave, valor in actual.value:
                recorrer(clave)
                recorrer(valor)

    if nodo is not None:
        recorrer(nodo)
    return sorted(problemas)


def _hijo(nodo: yaml.Node | None, clave: str) -> yaml.Node | None:
    if not isinstance(nodo, yaml.MappingNode):
        return None
    return next((v for c, v in nodo.value if isinstance(c, yaml.ScalarNode) and c.value == clave), None)


def _sin_clave(nodo: yaml.Node, *claves: str) -> set[str]:
    """Los secretos de un mapa, sin contar los de `claves`."""
    if not isinstance(nodo, yaml.MappingNode):
        return _secretos_del_nodo(nodo)
    resto = [(c, v) for c, v in nodo.value if not (isinstance(c, yaml.ScalarNode) and c.value in claves)]
    return _secretos_del_nodo(yaml.MappingNode(nodo.tag, resto))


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


def _si_permitido(nodo: yaml.Node | None, permitidas: Iterable[str]) -> bool:
    """El `if` como escalar plano (sin comillas ni bloque) e igual, letra por letra, a uno de `permitidas`."""
    return isinstance(nodo, yaml.ScalarNode) and nodo.style is None and nodo.value in set(permitidas)


def _es_paso_ref_exacta(nodo: yaml.Node | None) -> bool:
    """El paso exacto de `PASO_REF_EXACTA`, sin ninguna otra clave (`if`, `shell`, `continue-on-error`, ...)."""
    if not isinstance(nodo, yaml.MappingNode):
        return False
    claves = {c.value: v.value for c, v in nodo.value if isinstance(c, yaml.ScalarNode) and isinstance(v, yaml.ScalarNode)}
    return len(claves) == len(nodo.value) and claves == PASO_REF_EXACTA


def _pasos(job: yaml.Node | None) -> list[yaml.Node]:
    pasos = _hijo(job, "steps")
    return list(pasos.value) if isinstance(pasos, yaml.SequenceNode) else []


def _cambia_bash(nodo: yaml.Node | None) -> bool:
    entorno = _hijo(nodo, "env")
    if entorno is not None and not isinstance(entorno, yaml.MappingNode):
        return True  # `env: ${{ fromJSON(...) }}`: no se sabe qué variables trae
    claves = {str(c.value).upper() for c, _ in entorno.value} if isinstance(entorno, yaml.MappingNode) else set()
    # Una función exportada (`BASH_FUNC_echo%%`) reemplaza a cualquier orden del paso.
    funciones = any(clave.startswith("BASH_FUNC_") for clave in claves)
    return bool(claves & VARIABLES_QUE_CAMBIAN_BASH) or funciones or _hijo(nodo, "defaults") is not None


def _problemas_del_job(ruta: str, nombre: str, job: yaml.Node, flujo: yaml.Node, jobs: Mapping[str, yaml.Node]) -> list[str]:
    if not _si_permitido(_hijo(job, "if"), CONDICIONES_PERMITIDAS[ruta]):
        return [f"El job {nombre} de {ruta} cita secretos y su if no exige {REF_DE_MAIN_EN_IF}"]
    exige = f"El job {nombre} de {ruta} cita secretos y"
    if _cambia_bash(flujo) or _cambia_bash(job) or _hijo(job, "container") is not None:
        return [f"{exige} cambia el entorno en que corre su primer paso (ref_exacta)"]
    if _hijo(job, "uses") is not None:
        necesita = _hijo(job, "needs")
        textos = set(_textos_de(necesita)) if necesita is not None else set()
        primero = _pasos(jobs.get(JOB_QUE_EXIGE_LA_REF))[:1]
        if JOB_QUE_EXIGE_LA_REF in textos and primero and _es_paso_ref_exacta(primero[0]):
            return []
        return [f"{exige} no depende de {JOB_QUE_EXIGE_LA_REF}, que debe partir con el paso ref_exacta"]
    problemas: list[str] = []
    pasos = _pasos(job)
    if not pasos or not _es_paso_ref_exacta(pasos[0]):
        problemas.append(f"{exige} su primer paso no es ref_exacta tal como está en infra/ci/ganchos.py")
    if _sin_clave(job, "steps") - {"GITHUB_TOKEN"}:
        problemas.append(f"{exige} los recibe fuera de sus pasos, antes de ref_exacta")
    for paso in pasos:
        condicion = _hijo(paso, "if")
        if _secretos_del_nodo(paso) - {"GITHUB_TOKEN"} and condicion is not None:
            if not _si_permitido(condicion, {SI_DE_PASO_CON_SECRETOS}):
                problemas.append(f"{exige} un paso que los recibe tiene un if que no exige ref_exacta")
    return problemas


def _problemas_de_flujo_con_secretos(ruta: str, raiz: yaml.Node | None, disparadores: Any) -> list[str]:
    """`principal.yml` y `respaldo.yml` sí citan secretos: se revisa que no corran fuera de `main` (vectores a y b)."""
    problemas: list[str] = []
    if ruta == FLUJO_DE_RESPALDO:
        if not _disparadores_de_respaldo_validos(disparadores):
            problemas.append(f"El flujo {ruta} solo puede dispararse con schedule y workflow_dispatch")
    elif not _disparadores_de_principal_validos(disparadores):
        problemas.append(f"El flujo {ruta} solo puede dispararse con push a main y workflow_dispatch")
    # El `env` del flujo (y lo demás fuera de `jobs`) llega a todo job, también al que no tiene el `if` de `main`.
    citados_fuera = _sin_clave(raiz, "jobs") - {"GITHUB_TOKEN"} if raiz is not None else set()
    if citados_fuera:
        lista = ", ".join(sorted(citados_fuera))
        problemas.append(
            f"El flujo {ruta} cita secretos fuera de sus jobs ({lista}): solo pueden citarse dentro de un job con su if"
        )
    nodo_jobs = _hijo(raiz, "jobs")
    jobs = {str(c.value): v for c, v in nodo_jobs.value} if isinstance(nodo_jobs, yaml.MappingNode) else {}
    for nombre, job in jobs.items():
        if raiz is not None and _secretos_del_nodo(job) - {"GITHUB_TOKEN"}:
            problemas.extend(_problemas_del_job(ruta, nombre, job, raiz, jobs))
    return problemas


def _problemas_de_flujos(flujos: Mapping[str, str]) -> list[str]:
    problemas: list[str] = []
    for ruta in sorted(flujos):
        try:
            raiz = _componer(flujos[ruta])
            forma = _problemas_de_forma(raiz)
            flujo = yaml.safe_load(flujos[ruta]) if not forma else None
        except yaml.YAMLError:
            problemas.append(f"El flujo {ruta} no es un YAML válido")
            continue
        if forma:
            problemas.append(f"El flujo {ruta} {'; '.join(forma)}: GitHub podría leerlo distinto que este gancho")
            continue
        # PyYAML (YAML 1.1) lee la clave `on` como el booleano `True`.
        disparadores = flujo.get("on", flujo.get(True)) if isinstance(flujo, dict) else None
        if _push_fuera_de_main(disparadores):
            problemas.append(f"El flujo {ruta} se dispara con push fuera de main")
        if "pull_request_target" in _nombres_de_disparadores(disparadores):
            problemas.append(f"El flujo {ruta} usa pull_request_target")
        if ruta == FLUJO_CON_SECRETOS_DE_DESPLIEGUE:
            problemas.extend(_problemas_de_flujo_con_secretos(ruta, raiz, disparadores))
            continue
        if ruta == FLUJO_DE_RESPALDO:
            problemas.extend(_problemas_de_flujo_con_secretos(ruta, raiz, disparadores))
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
        if ref_remota != REF_PRINCIPAL and ref_remota.casefold() == REF_PRINCIPAL:
            problemas.append(
                f"La rama {ref_remota} solo difiere de main en mayúsculas: cumpliría el if de los flujos con secretos"
            )
            continue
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
