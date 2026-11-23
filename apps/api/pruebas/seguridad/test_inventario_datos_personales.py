"""Inventario de datos personales (06 RF-SEG-025.CA3, adelantado; se cierra en B2)."""

import re
from typing import Any

import psycopg
import pytest
from utiles_especificacion import tabla_markdown

from infra.rutas import RAIZ_REPO

# Una columna es personal (o puede serlo) si alguno de los tokens de su nombre, separados por `_`, está en esta lista.
TOKENS_PERSONALES = frozenset(
    {"correo", "email", "telefono", "rut", "nombre", "contacto", "direccion", "ip", "valor", "etiqueta", "respuesta"}
)


def columnas_personales(con: psycopg.Connection[Any]) -> set[str]:
    """Columnas `tabla.columna` del esquema `abasto` con algún token personal en su nombre (la tabla no cuenta)."""
    filas = con.execute(
        "SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'abasto'"
        " AND table_name IN (SELECT tablename FROM pg_tables WHERE schemaname = 'abasto')"
    ).fetchall()
    return {f"{tabla}.{columna}" for tabla, columna in filas if TOKENS_PERSONALES & set(re.split(r"_", columna))}


@pytest.mark.bd
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-SEG-025.CA3")
def test_columnas_personales_en_inventario(conexion_migrada) -> None:
    inventario = {f["Columna"].strip("`") for f in tabla_markdown(RAIZ_REPO / "docs/privacidad/inventario.md", "Inventario")}
    assert columnas_personales(conexion_migrada) - inventario == set()
    assert "feriado.tipo" not in columnas_personales(conexion_migrada)  # "ip" se compara por token
