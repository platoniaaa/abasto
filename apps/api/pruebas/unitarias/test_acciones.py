"""El catálogo de acciones auditadas es el de la especificación (07 RF-BD-021.CA2; 06 RF-SEG-023.CA6; 01 RF-PLAT-100.CA1)."""

import re

import pytest
from utiles_especificacion import (
    ACCIONES_EXCLUIDAS_C3,
    acciones_de_la_especificacion,
    acciones_de_seguridad_de_06,
)

from abasto_api.auditoria.acciones import ACCIONES_DE_SEGURIDAD, TEXTOS, Accion, texto_de
from infra.rutas import RUTA_01, RUTA_06, RUTA_07


@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-021.CA2", "RF-SEG-023.CA6", "RF-PLAT-100.CA1")
def test_catalogo_igual_a_la_especificacion() -> None:
    valores = {a.value for a in Accion}
    assert valores == acciones_de_la_especificacion(RUTA_01, RUTA_06, RUTA_07) - ACCIONES_EXCLUIDAS_C3
    assert {"empresa.creada", "usuario.sesiones_revocadas", "mantencion.migracion_datos", "super_admin.inicio_sesion"} <= valores
    assert "sesiones.revocadas" not in valores and not valores & ACCIONES_EXCLUIDAS_C3


@pytest.mark.criterio("RF-BD-021.CA2")
def test_formato_y_nombre_de_cada_accion() -> None:
    for accion in Accion:
        assert re.fullmatch(r"[a-z][a-z0-9_]*\.[a-z0-9_]+", accion.value), accion.value
        assert accion.name == accion.value.upper().replace(".", "_")


@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-SEG-023.CA6")
def test_acciones_de_seguridad_son_las_de_06() -> None:
    assert {a.value for a in ACCIONES_DE_SEGURIDAD} == acciones_de_seguridad_de_06(RUTA_06) - ACCIONES_EXCLUIDAS_C3
    assert len(ACCIONES_DE_SEGURIDAD) == 17


def test_texto_de_cada_accion() -> None:
    assert set(TEXTOS) == set(Accion)
    assert texto_de("empresa.creada") == "Creó la empresa"
    assert texto_de("accion.desconocida") == "accion.desconocida"
