"""Textos que van a una planilla sin que la planilla los lea como fórmula (06 RF-SEG-016.CA1).

Es la misma regla que `empresas.exportacion.texto_sin_formula` aplica en SQL, pasada a Python para los archivos que se arman
en la API (el CSV del portal, el Excel de la OC y las OC «para tu sistema»):

- un texto que empieza con `= + - @` (o sus variantes de ancho completo `＝ ＋ － ＠`), aunque antes haya espacios o comillas;
- un texto que empieza con TAB, CR o LF;
- un operador justo después de `; , TAB CR LF` dentro del texto, por si la planilla parte mal la celda.

Donde empezaría una fórmula se antepone un apóstrofo. Solo se aplica a celdas de texto: los números y las fechas se escriben
aparte, así que un `-5` numérico no se toca.
"""

import re
from typing import Final

_OPERADORES: Final = r"[=+\-@＝＋－＠]"
_INICIO: Final = re.compile(rf"^[\t\r\n]|^[\s\"]*{_OPERADORES}")
_INCRUSTADA: Final = re.compile(rf"([;,\t\r\n][\s\"]*)({_OPERADORES})")


def parece_formula(valor: str) -> bool:
    """Si una planilla podría leer `valor` (o un pedazo de él) como fórmula."""
    return _INICIO.search(valor) is not None or _INCRUSTADA.search(valor) is not None


def texto_seguro(valor: str) -> str:
    """`valor` con un apóstrofo donde empezaría una fórmula; un texto normal sale igual."""
    limpio = _INCRUSTADA.sub(r"\1'\2", valor)
    return "'" + limpio if _INICIO.search(valor) else limpio
