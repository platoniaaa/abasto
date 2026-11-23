"""RUT chileno: dígito verificador por módulo 11 y forma normalizada (01 RF-PLAT-011.CA2 y CA3)."""

import re
from typing import Final

SERIE_DEL_MODULO: Final = (2, 3, 4, 5, 6, 7)
"""Los factores por los que se multiplican los dígitos del cuerpo, de derecha a izquierda, y que se repiten."""

MODULO: Final = 11
RESTO_PARA_CERO: Final = 11
RESTO_PARA_K: Final = 10

_FORMA = re.compile(r"(\d{1,2}(?:\.\d{3}){2}|\d{7,8})-?([0-9kK])")
"""Un cuerpo de 7 u 8 dígitos con todos sus puntos o con ninguno, un guion opcional y el dígito verificador."""


class RutInvalido(ValueError):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 11
    """El texto no tiene la forma de un RUT o su dígito verificador no corresponde."""


def digito_verificador(cuerpo: str) -> str:
    """El dígito verificador (`0` a `9` o `K`) del cuerpo del RUT, por módulo 11."""
    suma = sum(
        int(digito) * SERIE_DEL_MODULO[posicion % len(SERIE_DEL_MODULO)] for posicion, digito in enumerate(reversed(cuerpo))
    )
    resto = MODULO - suma % MODULO
    if resto == RESTO_PARA_CERO:
        return "0"
    if resto == RESTO_PARA_K:
        return "K"
    return str(resto)


def normalizar_rut(texto: str) -> str:
    """El RUT en su forma `76123451-K`: acepta puntos y guion opcionales y `k` en minúscula; `RutInvalido` si no sirve."""
    coincidencia = _FORMA.fullmatch(texto.strip())
    if coincidencia is None:
        raise RutInvalido(texto)
    cuerpo = coincidencia.group(1).replace(".", "")
    digito = coincidencia.group(2).upper()
    if digito != digito_verificador(cuerpo):
        raise RutInvalido(texto)
    return f"{cuerpo}-{digito}"


def rut_valido(texto: str) -> bool:
    try:
        normalizar_rut(texto)
    except RutInvalido:
        return False
    return True
