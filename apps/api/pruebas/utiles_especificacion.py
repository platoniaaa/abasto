"""Ayudantes de las pruebas que leen documentos del repositorio."""

from pathlib import Path


def _celdas(linea: str) -> list[str]:
    return [celda.strip() for celda in linea.strip().strip("|").split("|")]


def tabla_markdown(ruta: Path, titulo: str) -> list[dict[str, str]]:
    """La primera tabla Markdown bajo el encabezado `titulo`, como una lista de filas `{columna: celda}`.

    El encabezado es una línea que empieza con `#` y cuyo texto es exactamente `titulo`. La tabla termina en la primera línea
    que no empieza con `|`. Lanza `ValueError` si no hay encabezado o no hay tabla bajo él.
    """
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    inicio = next(
        (i for i, linea in enumerate(lineas) if linea.startswith("#") and linea.lstrip("#").strip() == titulo),
        None,
    )
    if inicio is None:
        raise ValueError(f"No hay un encabezado «{titulo}» en {ruta.name}")
    filas = iter(lineas[inicio + 1 :])
    for linea in filas:
        if linea.startswith("|"):
            break
        if linea.startswith("#"):
            raise ValueError(f"No hay una tabla bajo «{titulo}» en {ruta.name}")
    else:
        raise ValueError(f"No hay una tabla bajo «{titulo}» en {ruta.name}")
    columnas = _celdas(linea)
    resultado: list[dict[str, str]] = []
    next(filas)  # la línea de guiones
    for linea in filas:
        if not linea.startswith("|"):
            break
        celdas = _celdas(linea)
        resultado.append(dict(zip(columnas, celdas, strict=False)))
    return resultado
