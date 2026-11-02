"""El catálogo de errores no se desvía de 07 en el estado HTTP ni en los mensajes por defecto."""

import re

import pytest
from utiles_especificacion import _celdas, _lineas_de

from abasto_api.errores.catalogo import ESTADO_HTTP, EXCLUIDOS_C3, MENSAJE_POR_DEFECTO, CodigoError
from infra.rutas import RUTA_07


@pytest.mark.criterio("RF-API-003.CA8")
def test_estado_http_igual_a_07() -> None:
    lineas = _lineas_de(RUTA_07)
    inicio = next(i for i, linea in enumerate(lineas) if linea.startswith("#### RF-API-003"))
    fin = next(i for i in range(inicio + 1, len(lineas)) if lineas[i].startswith("#### RF-API-004"))
    de_07: dict[str, int] = {}
    for linea in lineas[inicio:fin]:
        if linea.startswith("| `"):
            celdas = _celdas(linea)
            de_07.update({codigo: int(celdas[1]) for codigo in re.findall(r"`([^`]+)`", celdas[0])})
    assert {c.value: ESTADO_HTTP[c] for c in CodigoError} == {c: h for c, h in de_07.items() if c not in EXCLUIDOS_C3}


@pytest.mark.criterio("RF-API-003.CA8")
def test_los_mensajes_por_defecto_son_de_codigos_del_catalogo() -> None:
    assert set(MENSAJE_POR_DEFECTO) <= set(CodigoError)
