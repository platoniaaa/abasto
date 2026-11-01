"""Regla de importación de CI: qué paquetes no puede importar cada parte del código.

Cubre la pureza del motor (06 RF-ARQ-002.CA2) y el aislamiento de `anthropic` en su adaptador (06 RF-ARQ-011.CA4).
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
