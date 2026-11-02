"""El catálogo de errores de la API es el de 07 RF-API-003 (RF-API-003.CA8)."""

import pytest
from utiles_especificacion import codigos_citados, codigos_del_catalogo_07

from abasto_api.errores.catalogo import EXCLUIDOS_C3, CodigoError
from infra.ci.importaciones import llamadas_a_error_sin_enum
from infra.rutas import RAIZ_REPO, RUTA_07, RUTAS_CAPITULOS

_ERROR_DE_CARGA = (
    "código de error o advertencia de una fila o de un archivo (catálogo de 02, `carga_error.codigo` de 07): "
    "vive en la carga y no es un código de la API (07 RF-API-003, descripción)"
)
_ERROR_DE_PANTALLA_DE_02 = (
    "código de validación de 02 que la pantalla o la fila reciben: es de 02 y no está en el catálogo de 07; "
    "queda para el editor jefe decidir qué código de la API lo lleva (informe de la Tarea 10)"
)

MOTIVO_DE_NO_CODIGO: dict[str, str] = {
    "POST": "método HTTP",
    "BYPASSRLS": "atributo de rol de PostgreSQL (06 RF-SEG-001)",
    "CLIENTE_REF_CLAVE_HMAC": "nombre de un secreto del ambiente (06 RF-SEG-014)",
    "OTRO": "valor del catálogo de `motivo_codigo` de 04 §3.0",
    "COMPROMETIDO_SIN_DATO": "bandera del motor (03)",
    "MEMBRESIA_INACTIVA": "motivo de rechazo de una carga por correo (06 RF-SEG-005.CA1): estado de la carga",
    "REMITENTE_NUEVO": "motivo de retención de una carga por correo (02): estado de la carga, no una respuesta de la API",
    "ARCHIVO_ILEGIBLE": _ERROR_DE_CARGA,
    "ARCHIVO_SIN_FILAS": _ERROR_DE_CARGA,
    "ARCHIVO_SOSPECHOSO": _ERROR_DE_CARGA,
    "ARCHIVO_CON_MACROS": _ERROR_DE_CARGA,
    "ARCHIVO_CON_VINCULOS": _ERROR_DE_CARGA,
    "TIPO_ARCHIVO_NO_PERMITIDO": _ERROR_DE_CARGA,
    "ERROR_PROCESAMIENTO": _ERROR_DE_CARGA,
    "COSTO_NO_VALIDO": _ERROR_DE_CARGA,
    "VALOR_FUERA_DE_RANGO": _ERROR_DE_CARGA,
    "FECHA_FUTURA": _ERROR_DE_PANTALLA_DE_02,
    "EQUIVALENCIA_CICLO": _ERROR_DE_PANTALLA_DE_02,
    "EQUIVALENCIA_DOBLE": _ERROR_DE_PANTALLA_DE_02,
    "EQUIVALENCIA_MISMO_PRODUCTO": _ERROR_DE_PANTALLA_DE_02,
    "SUCESOR_DESCONOCIDO": _ERROR_DE_PANTALLA_DE_02,
}
NO_SON_CODIGOS: frozenset[str] = frozenset(MOTIVO_DE_NO_CODIGO)
"""Tokens con forma de código que las líneas revisadas citan y que no son códigos de la API; cada uno con su motivo arriba."""


@pytest.mark.criterio("RF-API-003.CA8")
def test_catalogo_igual_a_07() -> None:
    assert {c.value for c in CodigoError} == codigos_del_catalogo_07(RUTA_07) - EXCLUIDOS_C3


@pytest.mark.criterio("RF-API-003.CA8")
def test_codigos_citados_existen() -> None:
    citados = codigos_citados([RUTAS_CAPITULOS[n] for n in ("01", "02", "03", "04", "05", "06")])
    assert citados - EXCLUIDOS_C3 - NO_SON_CODIGOS - {c.value for c in CodigoError} == set()


@pytest.mark.criterio("RF-API-003.CA8")
def test_errores_se_emiten_solo_con_el_enum() -> None:
    assert llamadas_a_error_sin_enum(RAIZ_REPO / "apps/api/src/abasto_api") == []


@pytest.mark.criterio("RF-API-003.CA8")
def test_la_lista_de_excepciones_no_guarda_entradas_muertas() -> None:
    citados = codigos_citados([RUTAS_CAPITULOS[n] for n in ("01", "02", "03", "04", "05", "06")])
    assert NO_SON_CODIGOS <= citados
    assert all(MOTIVO_DE_NO_CODIGO.values())
