"""Quién baja las OC «para tu sistema» y cuánto (bloque 5): 00 §9 y 06 RF-SEG-016.CA7, sin base de datos."""

from typing import Any

import pytest
from fastapi.routing import APIRoute

from abasto_api.permisos import MATRIZ, Accion, Actor
from abasto_api.rutas.compras import enrutador

_RUTAS = ("/ordenes/sistema", "/ordenes/{orden_id}/sistema")


def _ruta(camino: str) -> APIRoute:
    for ruta in enrutador.routes:
        if isinstance(ruta, APIRoute) and ruta.path.endswith(camino) and "GET" in (ruta.methods or set()):
            return ruta
    raise AssertionError(f"No está la ruta {camino}")


def _capturado(ruta: APIRoute) -> list[Any]:
    """Lo que capturan las dependencias de la ruta (la acción del permiso, la clave de la tasa)."""
    valores: list[Any] = []
    for dependencia in ruta.dependant.dependencies:
        for celda in getattr(dependencia.call, "__closure__", None) or ():
            valores.append(celda.cell_contents)
    return valores


def test_el_soporte_no_baja_las_oc_para_tu_sistema() -> None:
    """00 §9: «Descargar OC para su sistema (una o varias)» es No para el super-admin, aunque tenga acceso de soporte."""
    assert MATRIZ[Accion.ORDENES_COMPRA_DESCARGAR_SISTEMA] == frozenset({Actor.ADMINISTRADOR, Actor.COMPRADOR, Actor.ENCARGADO})


@pytest.mark.parametrize("camino", _RUTAS)
def test_las_dos_descargas_piden_su_permiso_y_cuentan_en_la_tasa_de_exportaciones(camino: str) -> None:
    capturado = _capturado(_ruta(camino))
    assert Accion.ORDENES_COMPRA_DESCARGAR_SISTEMA in capturado
    assert Accion.PRODUCTOS_VER not in capturado
    assert "tasa_exportaciones_por_hora" in capturado
