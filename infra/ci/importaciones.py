"""Regla de importación de CI: qué paquetes no puede importar cada parte del código.

Cubre la pureza del motor (06 RF-ARQ-002.CA2), el aislamiento de `anthropic` en su adaptador (06 RF-ARQ-011.CA4) y las llamadas
que el código de producción no puede hacer (`create_all`, `upgrade`; 07 RF-BD-027.CA4 y CA6).
"""

import ast
from collections.abc import Sequence
from pathlib import Path

MODULOS_PROHIBIDOS_EN_MOTOR: tuple[str, ...] = (
    "sqlalchemy",
    "psycopg",
    "fastapi",
    "httpx",
    "anthropic",
    "boto3",
    "procrastinate",
    "abasto_api",
)


def importaciones_prohibidas(raiz: Path, prohibidos: Sequence[str], excluir: Sequence[str] = ()) -> list[tuple[str, str]]:
    """Busca importaciones prohibidas en cada `.py` bajo `raiz`.

    Devuelve pares (ruta relativa a `raiz`, en POSIX; módulo de primer nivel), sin repetir y ordenados.
    Se ignoran las importaciones relativas y las rutas que contienen alguno de los textos de `excluir`.
    Lanza `FileNotFoundError` si `raiz` no es un directorio existente: una ruta mal escrita o un paquete movido
    no debe contar como "sin importaciones prohibidas".
    """
    if not raiz.is_dir():
        raise FileNotFoundError(f"La raíz a revisar no existe o no es un directorio: {raiz}")
    encontradas: set[tuple[str, str]] = set()
    for archivo in raiz.rglob("*.py"):
        ruta = archivo.relative_to(raiz).as_posix()
        if any(texto in ruta for texto in excluir):
            continue
        # Se analizan los bytes para respetar la codificación declarada del archivo.
        for nodo in ast.walk(ast.parse(archivo.read_bytes(), filename=ruta)):
            modulos: list[str] = []
            if isinstance(nodo, ast.Import):
                modulos = [alias.name for alias in nodo.names]
            elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module is not None:
                modulos = [nodo.module]
            for modulo in modulos:
                primer_nivel = modulo.split(".")[0]
                if primer_nivel in prohibidos:
                    encontradas.add((ruta, primer_nivel))
    return sorted(encontradas)


def llamadas_a(raiz: Path, nombres: Sequence[str]) -> list[tuple[str, str]]:
    """Busca llamadas `<algo>.<nombre>(` a alguno de `nombres` en cada `.py` bajo `raiz` (por ejemplo `metadata.create_all(`).

    Devuelve pares (ruta relativa a `raiz`, en POSIX; nombre llamado), sin repetir y ordenados. Una llamada a un nombre suelto
    (`create_all()` sin objeto) no cuenta: solo se buscan las llamadas a un método o a una función de un módulo.
    Lanza `FileNotFoundError` si `raiz` no es un directorio existente, por la misma razón que `importaciones_prohibidas`.
    """
    if not raiz.is_dir():
        raise FileNotFoundError(f"La raíz a revisar no existe o no es un directorio: {raiz}")
    encontradas: set[tuple[str, str]] = set()
    for archivo in raiz.rglob("*.py"):
        ruta = archivo.relative_to(raiz).as_posix()
        for nodo in ast.walk(ast.parse(archivo.read_bytes(), filename=ruta)):
            if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute) and nodo.func.attr in nombres:
                encontradas.add((ruta, nodo.func.attr))
    return sorted(encontradas)
