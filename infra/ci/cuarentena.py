"""Cuarentena acotada de pruebas inestables (06 RF-PRU-006.CA5).

Una prueba inestable puede ir en cuarentena solo con un aviso abierto (un issue de GitHub visible para el fundador), por 7 días
corridos como máximo y nunca si está en `aislamiento`. En Python se marca con
`@pytest.mark.cuarentena(aviso=N, desde="AAAA-MM-DD", vence="AAAA-MM-DD")`; `desde` y `vence` son días incluidos (del 2026-11-01
al 2026-11-07 hay 7 días; hasta el 2026-11-08, 8, y se rechaza). Mientras está vigente corre como
`xfail(strict=False)` (`marcar_cuarentenas_vigentes`, desde el `conftest.py` de la API). En B0 las pruebas de TypeScript no
admiten `.skip` ni `.fixme`.

Uso: `uv run python -m infra.ci.cuarentena` (en `calidad`). Solo consulta GitHub si hay alguna prueba en cuarentena.
"""

import argparse
import ast
import json
import os
import re
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from infra.ci.unir import ErrorGh, correr_gh
from infra.local.bd_local import salida_en_utf8
from infra.rutas import RAIZ_REPO

# 06 RF-PRU-006.CA5: "por ≤ 7 días", contados con `desde` y `vence` incluidos. 00 §8 no tiene una clave para este límite de CI.
CUARENTENA_MAX_DIAS_CORRIDOS = 7
# Avisos abiertos que se leen de GitHub: con el valor por defecto de `gh` (30) un aviso abierto podría quedar fuera de la lista.
LIMITE_DE_AVISOS_LEIDOS = 1000
CARPETA_DE_AISLAMIENTO = "aislamiento"
CAMPOS_DE_LA_MARCA = ("aviso", "desde", "vence")
CARPETAS_AJENAS = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        ".local",
        ".next",
        "__pycache__",
        ".mypy_cache",
        ".ruff_cache",
        ".pytest_cache",
        ".hypothesis",
        ".vercel",
        "build",
        "dist",
        "test-results",
        "playwright-report",
    }
)
PRUEBA_TYPESCRIPT = re.compile(r"\.(?:test|spec|test-d)\.[cm]?[jt]sx?$")
# `test.skip(`, `it.skip(`, `describe.skip(`, `test.describe.fixme(`, `it.skipIf(...)(` y los alias `xit`, `xtest` y `xdescribe`.
OMISION_EN_TYPESCRIPT = re.compile(
    r"\b(?:test|it|describe)(?:\.[A-Za-z]+)*\.(?:skip|fixme|skipIf)\b|\bx(?:it|test|describe)\s*\("
)

MARCA_MAL_ESCRITA = "la marca cuarentena necesita aviso (entero), desde y vence (AAAA-MM-DD) tal cual"


@dataclass(frozen=True)
class DatosCuarentena:
    aviso: int
    desde: date
    vence: date


def _fecha(valor: Any) -> date:
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        return date.fromisoformat(valor)
    raise ValueError(f"No es una fecha: {valor!r}")


def datos_de_marca(args: Sequence[Any], kwargs: Mapping[str, Any]) -> DatosCuarentena | None:
    """Los datos de `cuarentena(aviso, desde, vence)`, o `None` si la marca está mal escrita."""
    if len(args) > len(CAMPOS_DE_LA_MARCA) or not set(kwargs) <= set(CAMPOS_DE_LA_MARCA):
        return None
    por_posicion = dict(zip(CAMPOS_DE_LA_MARCA, args, strict=False))
    if por_posicion.keys() & kwargs.keys():
        return None
    valores = por_posicion | dict(kwargs)
    if set(valores) != set(CAMPOS_DE_LA_MARCA):
        return None
    aviso = valores["aviso"]
    if not isinstance(aviso, int) or isinstance(aviso, bool):
        return None
    try:
        return DatosCuarentena(aviso, _fecha(valores["desde"]), _fecha(valores["vence"]))
    except ValueError:
        return None


def dias_de_cuarentena(datos: DatosCuarentena) -> int:
    """Días corridos en que corre como `xfail`: `desde` y `vence` están incluidos (del 1 al 7 son 7 días, no 6)."""
    return (datos.vence - datos.desde).days + 1


def esta_vigente(datos: DatosCuarentena, hoy: date) -> bool:
    return datos.desde <= hoy <= datos.vence


def marcar_cuarentenas_vigentes(items: Iterable[pytest.Item], hoy: date) -> None:
    """Corre como `xfail(strict=False)` toda prueba con una marca `cuarentena` vigente hoy; vencida, corre y falla de verdad."""
    for item in items:
        for marca in item.iter_markers("cuarentena"):
            datos = datos_de_marca(marca.args, marca.kwargs)
            if datos is not None and esta_vigente(datos, hoy):
                razon = f"En cuarentena por el aviso #{datos.aviso} hasta el {datos.vence.isoformat()}"
                item.add_marker(pytest.mark.xfail(strict=False, reason=razon))
                break


def _archivos(raiz: Path) -> Iterator[Path]:
    for carpeta, subcarpetas, nombres in os.walk(raiz):
        subcarpetas[:] = sorted(nombre for nombre in subcarpetas if nombre not in CARPETAS_AJENAS)
        for nombre in sorted(nombres):
            yield Path(carpeta) / nombre


def _es_prueba_python(nombre: str) -> bool:
    return nombre == "conftest.py" or (nombre.endswith(".py") and (nombre.startswith("test_") or nombre.endswith("_test.py")))


def _es_marca_cuarentena(nodo: ast.expr) -> bool:
    """`pytest.mark.cuarentena` o `mark.cuarentena`."""
    if not (isinstance(nodo, ast.Attribute) and nodo.attr == "cuarentena"):
        return False
    return (isinstance(nodo.value, ast.Attribute) and nodo.value.attr == "mark") or (
        isinstance(nodo.value, ast.Name) and nodo.value.id == "mark"
    )


def _datos_escritos_tal_cual(llamada: ast.Call) -> DatosCuarentena | None:
    try:
        args = [ast.literal_eval(argumento) for argumento in llamada.args]
        if any(clave.arg is None for clave in llamada.keywords):
            return None
        kwargs = {str(clave.arg): ast.literal_eval(clave.value) for clave in llamada.keywords}
    except ValueError:
        return None
    return datos_de_marca(args, kwargs)


def _marcas_de(arbol: ast.AST) -> list[tuple[int, int, DatosCuarentena | None]]:
    """Cada marca `cuarentena` del archivo, en orden de aparición, como (línea, columna, datos o `None` si está mal escrita)."""
    llamadas = [nodo for nodo in ast.walk(arbol) if isinstance(nodo, ast.Call) and _es_marca_cuarentena(nodo.func)]
    funciones_llamadas = {id(llamada.func) for llamada in llamadas}
    marcas: list[tuple[int, int, DatosCuarentena | None]] = [
        (llamada.lineno, llamada.col_offset, _datos_escritos_tal_cual(llamada)) for llamada in llamadas
    ]
    # `@pytest.mark.cuarentena` sin paréntesis: una marca sin aviso ni fechas.
    marcas.extend(
        (nodo.lineno, nodo.col_offset, None)
        for nodo in ast.walk(arbol)
        if isinstance(nodo, ast.Attribute) and _es_marca_cuarentena(nodo) and id(nodo) not in funciones_llamadas
    )
    return sorted(marcas, key=lambda marca: marca[:2])


def _leer_marcas(archivo: Path, ruta: str) -> tuple[list[tuple[int, int, DatosCuarentena | None]], str | None]:
    contenido = archivo.read_bytes()
    if b"cuarentena" not in contenido:
        return [], None
    try:
        return _marcas_de(ast.parse(contenido, filename=ruta)), None
    except (SyntaxError, ValueError) as error:
        return [], f"no se pudo analizar: {error}"


def _revisar_marcas(ruta: str, marcas: list[tuple[int, int, DatosCuarentena | None]], hoy: date, avisos: set[int]) -> list[str]:
    mensajes: list[str] = []
    for _linea, _columna, datos in marcas:
        if CARPETA_DE_AISLAMIENTO in Path(ruta).parts[:-1]:
            mensajes.append(f"la verificación {CARPETA_DE_AISLAMIENTO} no admite cuarentena (RF-PRU-006.CA5)")
        if datos is None:
            mensajes.append(MARCA_MAL_ESCRITA)
            continue
        if datos.vence < datos.desde:
            mensajes.append("la cuarentena vence antes de empezar")
        elif dias_de_cuarentena(datos) > CUARENTENA_MAX_DIAS_CORRIDOS:
            mensajes.append(f"la cuarentena dura más de {CUARENTENA_MAX_DIAS_CORRIDOS} días")
        if hoy > datos.vence:
            mensajes.append(f"la cuarentena venció el {datos.vence.isoformat()}")
        if datos.aviso not in avisos:
            mensajes.append(f"el aviso #{datos.aviso} no está abierto")
    return mensajes


def avisos_citados(raiz: Path) -> set[int]:
    """Los avisos que nombran las marcas `cuarentena` bien escritas de las pruebas de Python bajo `raiz`."""
    citados: set[int] = set()
    for archivo in _archivos(raiz):
        if _es_prueba_python(archivo.name):
            marcas, _error = _leer_marcas(archivo, archivo.relative_to(raiz).as_posix())
            citados.update(datos.aviso for _linea, _columna, datos in marcas if datos is not None)
    return citados


def revisar_cuarentenas(raiz: Path, hoy: date, avisos_abiertos: set[int]) -> list[str]:
    """Problemas de cuarentena bajo `raiz`, ordenados por archivo y escritos `<ruta>: <problema>`; vacío si todo está en regla."""
    problemas: dict[str, list[str]] = {}
    for archivo in _archivos(raiz):
        ruta = archivo.relative_to(raiz).as_posix()
        mensajes: list[str] = []
        if _es_prueba_python(archivo.name):
            marcas, error = _leer_marcas(archivo, ruta)
            mensajes = [error] if error else _revisar_marcas(ruta, marcas, hoy, avisos_abiertos)
        elif PRUEBA_TYPESCRIPT.search(archivo.name) and OMISION_EN_TYPESCRIPT.search(
            archivo.read_text(encoding="utf-8", errors="replace")
        ):
            mensajes = ["en B0 no se admite .skip ni .fixme en pruebas TypeScript"]
        if mensajes:
            problemas[ruta] = list(dict.fromkeys(mensajes))
    return [f"{ruta}: {mensaje}" for ruta in sorted(problemas) for mensaje in problemas[ruta]]


def _avisos_abiertos(gh: Callable[[Sequence[str]], str]) -> set[int]:
    lista = json.loads(gh(["issue", "list", "--state", "open", "--json", "number", "--limit", str(LIMITE_DE_AVISOS_LEIDOS)]))
    return {int(aviso["number"]) for aviso in lista}


def main(
    argv: Sequence[str] | None = None,
    *,
    gh: Callable[[Sequence[str]], str] = correr_gh,
    hoy: date | None = None,
    raiz: Path = RAIZ_REPO,
) -> int:
    argparse.ArgumentParser(prog="python -m infra.ci.cuarentena", description="Revisa las cuarentenas de pruebas.").parse_args(
        argv
    )
    citados = avisos_citados(raiz)
    try:
        abiertos = _avisos_abiertos(gh) if citados else set()
    except (ErrorGh, ValueError) as error:
        print(f"No se pudieron leer los avisos abiertos de GitHub: {error}", file=sys.stderr)
        return 1
    problemas = revisar_cuarentenas(raiz, hoy or date.today(), abiertos)
    for problema in problemas:
        print(problema, file=sys.stderr)
    if problemas:
        return 1
    print("Cuarentenas en regla." if citados else "Sin cuarentenas.")
    return 0


if __name__ == "__main__":
    salida_en_utf8()
    raise SystemExit(main())
