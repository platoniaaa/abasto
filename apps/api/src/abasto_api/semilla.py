"""Valores iniciales de `configuracion_plataforma` que viven en los datos de las migraciones (07 RF-BD-029).

Cada carpeta de `apps/api/migraciones/datos/` puede traer un `configuracion_plataforma.json` con la forma
`{"<clave>": {"valor": <json>, "motivo": "<texto>"}}`. Las migraciones y las pruebas leen los valores de aquí, y no de un número
suelto en el código (00 §0, regla 3).
"""

import json
from pathlib import Path

from abasto_api.ubicaciones import RUTA_DATOS_MIGRACIONES

NOMBRE_DEL_ARCHIVO = "configuracion_plataforma.json"


def _leer(archivo: Path) -> dict[str, object]:
    contenido = json.loads(archivo.read_text(encoding="utf-8"))
    if not isinstance(contenido, dict):
        raise ValueError(f"{archivo}: debe ser un objeto JSON con una entrada por clave.")
    valores: dict[str, object] = {}
    for clave, entrada in contenido.items():
        if not isinstance(entrada, dict) or "valor" not in entrada or not isinstance(entrada.get("motivo"), str):
            raise ValueError(f'{archivo}: la clave {clave!r} debe ser {{"valor": <json>, "motivo": "<texto>"}}.')
        valores[clave] = entrada["valor"]
    return valores


def valores_configuracion_semilla(raiz: Path = RUTA_DATOS_MIGRACIONES) -> dict[str, object]:
    """Clave → valor de todos los `datos/*/configuracion_plataforma.json`, unidos en el orden de las carpetas.

    Si una clave se repite, gana la de la última carpeta. Una entrada sin `valor` o sin `motivo` en texto lanza `ValueError`.
    """
    valores: dict[str, object] = {}
    for carpeta in sorted(p for p in raiz.iterdir() if p.is_dir()):
        archivo = carpeta / NOMBRE_DEL_ARCHIVO
        if archivo.is_file():
            valores.update(_leer(archivo))
    return valores
