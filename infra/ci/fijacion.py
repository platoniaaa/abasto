"""Corte de la regla de 14 días y elección de la versión más nueva que la cumple (06 RF-ARQ-003.CA2, T1-b del plan de B1).

El corte es la fecha de fijación menos `dependencia_antiguedad_min_dias_corridos` (14). `docs/operacion/versiones.md` guarda la
línea `Segunda fijación: <F> · corte <corte>` y las pruebas comparan contra ella `exclude-newer` y `before=`.

Uso, siempre con la fecha de fijación en formato ISO:
- `uv run python -m infra.ci.fijacion corte --fecha 2026-11-02` imprime el corte.
- `... npm --fecha 2026-11-02` lista cada dependencia directa de npm con su versión elegible y marca `CAMBIA` las que difieren;
  sale con 1 si alguna cambia.
- `... tabla --fecha 2026-11-02` imprime la fila de `versiones.md` de cada dependencia directa.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from abasto_api.semilla import valores_configuracion_semilla
from infra.rutas import RAIZ_REPO

CLAVE_ANTIGUEDAD = "dependencia_antiguedad_min_dias_corridos"
PLAZO_NPM_SEGUNDOS = 120
_NOMBRE_PEP508 = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_SOLO_NUMEROS = re.compile(r"\d+(\.\d+)*")


def antiguedad_min_dias() -> int:
    """Los días corridos mínimos de publicada que exige la regla, de la semilla de configuración (00 §8)."""
    valor = valores_configuracion_semilla()[CLAVE_ANTIGUEDAD]
    assert isinstance(valor, int) and not isinstance(valor, bool)
    return valor


def corte_de(fecha_fijacion: date, antiguedad_dias: int | None = None) -> date:
    """La fecha de fijación menos la antigüedad mínima (por defecto, la de la semilla)."""
    return fecha_fijacion - timedelta(days=antiguedad_dias or antiguedad_min_dias())


def _componentes(version: str) -> tuple[int, ...] | None:
    """La versión como tupla numérica, o `None` si es una prerelease o trae algo que no es un número."""
    limpia = version.split("+", 1)[0]
    if "-" in limpia or not _SOLO_NUMEROS.fullmatch(limpia):
        return None
    return tuple(int(parte) for parte in limpia.split("."))


def mas_nueva_elegible(tiempos: Mapping[str, str], corte: date, mayor: int | None = None) -> str | None:
    """La mayor versión publicada estrictamente antes de las 00:00 UTC del `corte` (y de la serie `mayor`, si se pide).

    `tiempos` es el objeto `time` de `npm view <paquete> time --json`: versión a instante ISO. Se ignoran `created`, `modified`
    y las versiones con `-` (prereleases). Devuelve `None` si ninguna cumple.
    """
    limite = datetime(corte.year, corte.month, corte.day, tzinfo=UTC)
    mejor: tuple[tuple[int, ...], str] | None = None
    for version, instante in tiempos.items():
        componentes = _componentes(version)
        if componentes is None or (mayor is not None and componentes[0] != mayor):
            continue
        if datetime.fromisoformat(instante) >= limite:
            continue
        if mejor is None or componentes > mejor[0]:
            mejor = (componentes, version)
    return None if mejor is None else mejor[1]


def version_en_package_lock(ruta: Path, paquete: str) -> str:
    """La versión de `<paquete>` en el `package-lock.json` de `ruta`. Lanza `LookupError` si no está.

    Busca `node_modules/<paquete>` y, si npm no lo subió a la raíz (por un conflicto de pares), la copia propia de un workspace
    (`apps/web/node_modules/<paquete>`); nunca las copias anidadas dentro de otro paquete
    (`node_modules/x/node_modules/<paquete>`).
    """
    paquetes: dict[str, dict[str, object]] = json.loads(ruta.read_text(encoding="utf-8")).get("packages", {})
    sufijo = f"node_modules/{paquete}"
    claves = sorted(
        (
            clave
            for clave in paquetes
            if clave == sufijo or (clave.endswith(f"/{sufijo}") and "node_modules" not in clave[: -len(sufijo)])
        ),
        key=lambda clave: (clave != sufijo, clave),
    )
    for clave in claves:
        if "version" in paquetes[clave]:
            return str(paquetes[clave]["version"])
    raise LookupError(f"{paquete} no está en {ruta.name}")


def _normalizado(nombre: str) -> str:
    return re.sub(r"[-_.]+", "-", nombre).lower()


def _nombre_de_requisito(requisito: str) -> str:
    coincidencia = _NOMBRE_PEP508.match(requisito)
    if coincidencia is None:
        raise ValueError(f"requisito de Python ilegible: {requisito!r}")
    return _normalizado(coincidencia.group(1))


def _bloqueo_de_uv(raiz: Path) -> dict[str, dict[str, object]]:
    bloqueo = tomllib.loads((raiz / "uv.lock").read_text(encoding="utf-8"))
    return {_normalizado(str(entrada["name"])): entrada for entrada in bloqueo.get("package", [])}


def dependencias_directas(raiz: Path) -> dict[tuple[str, str], str]:
    """Las dependencias directas de Python y de npm, con la versión fijada.

    Python: los nombres de `[dependency-groups]` de la raíz y de `dependencies` de cada miembro del workspace de uv (sin extras ni
    condiciones, normalizados, sin los miembros mismos), con la versión de `uv.lock`. npm: `dependencies` y `devDependencies` de
    la raíz y de cada carpeta de `workspaces`, con la versión exacta de su `package.json`.
    """
    resultado: dict[tuple[str, str], str] = {}

    raiz_py = tomllib.loads((raiz / "pyproject.toml").read_text(encoding="utf-8"))
    miembros = [str(m) for m in raiz_py.get("tool", {}).get("uv", {}).get("workspace", {}).get("members", [])]
    requisitos: list[str] = []
    for grupo in raiz_py.get("dependency-groups", {}).values():
        requisitos.extend(r for r in grupo if isinstance(r, str))
    nombres_de_miembros: set[str] = set()
    for carpeta in miembros:
        proyecto = tomllib.loads((raiz / carpeta / "pyproject.toml").read_text(encoding="utf-8")).get("project", {})
        nombres_de_miembros.add(_normalizado(str(proyecto["name"])))
        requisitos.extend(proyecto.get("dependencies", []))
    bloqueo = _bloqueo_de_uv(raiz)
    for requisito in requisitos:
        nombre = _nombre_de_requisito(requisito)
        if nombre not in nombres_de_miembros:
            resultado[("pypi", nombre)] = str(bloqueo[nombre]["version"])

    raiz_npm = json.loads((raiz / "package.json").read_text(encoding="utf-8"))
    paquetes_json = [
        raiz_npm,
        *(json.loads((raiz / c / "package.json").read_text(encoding="utf-8")) for c in raiz_npm.get("workspaces", [])),
    ]
    for paquete in paquetes_json:
        for clave in ("dependencies", "devDependencies"):
            for nombre, version in paquete.get(clave, {}).items():
                resultado[("npm", nombre)] = str(version)
    return resultado


def fila_de_tabla(nombre: str, version: str, publicada: datetime, fecha_fijacion: date, nota: str = "") -> str:
    """La fila de la tabla de `versiones.md`: `| next | 16.4.2 | 15-10-2026 | 18 | |`."""
    dias = (fecha_fijacion - publicada.astimezone(UTC).date()).days
    return f"| {nombre} | {version} | {publicada.astimezone(UTC):%d-%m-%Y} | {dias} | {nota}".rstrip() + " |"


def _tiempos_npm(nombre: str) -> dict[str, str]:
    npm = shutil.which("npm")
    if npm is None:
        raise RuntimeError("npm no está en el PATH")
    resultado = subprocess.run(
        [npm, "view", nombre, "time", "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        stdin=subprocess.DEVNULL,
        timeout=PLAZO_NPM_SEGUNDOS,
        check=True,
    )
    return dict(json.loads(resultado.stdout))


def _publicacion_en_uv(bloqueo: Mapping[str, Mapping[str, object]], nombre: str) -> datetime:
    """La primera subida de la versión fijada: el menor `upload-time` de su sdist y sus wheels en `uv.lock`."""
    entrada = bloqueo[nombre]
    archivos: list[Mapping[str, object]] = []
    sdist = entrada.get("sdist")
    if isinstance(sdist, dict):
        archivos.append(sdist)
    wheels = entrada.get("wheels")
    if isinstance(wheels, list):
        archivos.extend(w for w in wheels if isinstance(w, dict))
    instantes = [a["upload-time"] for a in archivos if "upload-time" in a]
    if not instantes:
        raise LookupError(f"uv.lock no trae upload-time de {nombre}")
    return min(i if isinstance(i, datetime) else datetime.fromisoformat(str(i)) for i in instantes)


def _comando_corte(fecha: date) -> int:
    print(corte_de(fecha).isoformat())
    return 0


def _comando_npm(fecha: date) -> int:
    corte = corte_de(fecha)
    cambia = False
    for (ecosistema, nombre), actual in sorted(dependencias_directas(RAIZ_REPO).items()):
        if ecosistema != "npm":
            continue
        componentes = _componentes(actual)
        elegible = mas_nueva_elegible(_tiempos_npm(nombre), corte, None if componentes is None else componentes[0])
        distinta = elegible != actual
        cambia = cambia or distinta
        print(f"{nombre} {actual} {elegible or '-'}{' CAMBIA' if distinta else ''}")
    return 1 if cambia else 0


def _comando_tabla(fecha: date) -> int:
    bloqueo = _bloqueo_de_uv(RAIZ_REPO)
    for (ecosistema, nombre), version in sorted(dependencias_directas(RAIZ_REPO).items()):
        if ecosistema == "pypi":
            publicada = _publicacion_en_uv(bloqueo, nombre)
        else:
            publicada = datetime.fromisoformat(_tiempos_npm(nombre)[version])
        print(fila_de_tabla(nombre, version, publicada, fecha))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(prog="infra.ci.fijacion", description=__doc__)
    subcomandos = analizador.add_subparsers(dest="comando", required=True)
    for nombre in ("corte", "npm", "tabla"):
        sub = subcomandos.add_parser(nombre)
        sub.add_argument("--fecha", required=True, type=date.fromisoformat, help="fecha de fijación, AAAA-MM-DD")
    args = analizador.parse_args(argv)
    if args.comando == "corte":
        return _comando_corte(args.fecha)
    if args.comando == "npm":
        return _comando_npm(args.fecha)
    return _comando_tabla(args.fecha)


if __name__ == "__main__":
    sys.exit(main())
