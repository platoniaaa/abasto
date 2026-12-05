"""Textos que van a una planilla sin que la planilla los lea como fórmula (06 RF-SEG-016.CA1).

Es la misma regla que `empresas.exportacion.texto_sin_formula` aplica en SQL, pasada a Python para los archivos que se arman
en la API (el CSV del portal, el Excel de la OC y las OC «para tu sistema»):

- un texto que empieza con `= + - @` (o sus variantes de ancho completo `＝ ＋ － ＠`), aunque antes haya espacios o comillas;
- un texto que empieza con TAB, CR o LF;
- un operador justo después de `; , TAB CR LF` dentro del texto, por si la planilla parte mal la celda.

Donde empezaría una fórmula se antepone un apóstrofo. Solo se aplica a celdas de texto: los números y las fechas se escriben
aparte, así que un `-5` numérico no se toca.

Las OC «para tu sistema» usan una versión más acotada (`texto_seguro_al_inicio`): solo el comienzo de la celda, como pidió la
decisión del fundador, porque ese CSV pone entre comillas toda celda con `; , TAB CR LF` (la planilla no la parte) y el Excel
marca la celda como texto, así que no hace falta tocar el valor. Así una descripción como «Manguera 3/4, -10C a 60C» sale igual.
"""

import re
from typing import Final

_OPERADORES: Final = r"[=+\-@＝＋－＠]"
_INICIO: Final = re.compile(rf"^[\t\r\n]|^[\s\"]*{_OPERADORES}")
_INCRUSTADA: Final = re.compile(rf"([;,\t\r\n][\s\"]*)({_OPERADORES})")


def parece_formula(valor: str) -> bool:
    """Si una planilla podría leer `valor` (o un pedazo de él) como fórmula."""
    return _INICIO.search(valor) is not None or _INCRUSTADA.search(valor) is not None


def empieza_como_formula(valor: str) -> bool:
    """Si una planilla leería como fórmula `valor` entero (por cómo empieza)."""
    return _INICIO.search(valor) is not None


def texto_seguro_al_inicio(valor: str) -> str:
    """`valor` con un apóstrofo delante solo si empieza como fórmula; el resto del texto no cambia."""
    return "'" + valor if empieza_como_formula(valor) else valor


# Los caracteres de control que el XML de un Excel no admite (los mismos que rechaza openpyxl); TAB, CR y LF sí van.
_CONTROL: Final = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def tiene_caracteres_de_control(valor: str) -> bool:
    return _CONTROL.search(valor) is not None


def sin_caracteres_de_control(valor: str) -> str:
    """`valor` sin los caracteres invisibles que rompen un Excel (como un tabulador vertical pegado desde otro sistema)."""
    return _CONTROL.sub("", valor)


def texto_seguro(valor: str) -> str:
    """`valor` con un apóstrofo donde empezaría una fórmula; un texto normal sale igual."""
    limpio = _INCRUSTADA.sub(r"\1'\2", valor)
    return "'" + limpio if _INICIO.search(valor) else limpio
