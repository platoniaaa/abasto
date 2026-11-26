"""Las columnas y la cobertura de la exportación completa (06 RF-SEG-032.CA4). Las celdas se prueban en `aislamiento`."""

import pytest

from abasto_api.empresas.exportacion import (
    TABLAS_EXPORTADAS,
    TABLAS_FUERA,
    Columna,
    TablaExportada,
    columnas_que_salen,
    expresion_de_celda,
)


@pytest.mark.criterio("RF-SEG-032.CA4")
def test_las_columnas_reservadas_no_salen_aunque_nadie_las_nombre() -> None:
    nombres = (
        "id token_hash aprobacion_token_hash proveedor_enlace_hash credenciales_pista clave_idempotencia clave_auth "
        "clave_p256dh endpoint codigo_hash contrasena secreto_cliente huella nombre notas"
    ).split()
    columnas = [Columna(n, "text", "S") for n in nombres] + [Columna("contenido", "bytea", "U")]
    salen = columnas_que_salen(columnas, TablaExportada("x", frozenset({"notas"})))
    assert [c.nombre for c in salen] == ["id", "nombre"]


def test_un_nombre_de_columna_no_rompe_la_consulta() -> None:
    assert expresion_de_celda(Columna('a"b', "int4", "N")) == """replace(t."a""b"::text, '.', ',')"""


def test_ninguna_tabla_esta_en_las_dos_listas() -> None:
    nombres = [t.tabla for t in TABLAS_EXPORTADAS]
    assert len(nombres) == len(set(nombres)) and set(nombres).isdisjoint(TABLAS_FUERA)
    assert len({t.nombre for t in TABLAS_EXPORTADAS}) == len(nombres)
    assert all(m.strip() for m in TABLAS_FUERA.values())
