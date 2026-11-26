"""La revisión `e4a6c8e0f2b3` (ficha del proveedor, T3 de confianza): columnas nuevas, sus CHECK, el comentario y la bajada."""

from typing import Any
from uuid import uuid4

import psycopg
import pytest

from infra.local.bd_local import aplicar_migraciones, bajar_migraciones

REVISION = "e4a6c8e0f2b3"
ANTERIOR = "d3f5b7c9e1a2"
_COLUMNAS = (
    "SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = 'abasto' AND table_name = 'proveedor' "
    "AND column_name IN ('contacto_nombre', 'contacto_telefono', 'dias_despacho', 'forma_envio', 'monto_minimo_respondido') "
    "ORDER BY column_name"
)
_COMENTARIO = "SELECT col_description('abasto.proveedor'::regclass, attnum) FROM pg_attribute WHERE attrelid = 'abasto.proveedor'::regclass AND attname = 'costo_flete_clp'"  # noqa: E501
_EMPRESA = "00000000-0000-0000-0000-0000000000e1"


def _proveedor(con: psycopg.Connection[Any], codigo: str, **columnas: object) -> None:
    nombres = "".join(f", {c}" for c in columnas)
    valores = "".join(f", %({c})s" for c in columnas)
    con.execute(
        f"INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos{nombres}) "
        f"VALUES (%(e)s, %(codigo)s, 'Proveedor Uno', 7{valores})",
        {"e": _EMPRESA, "codigo": codigo, **columnas},
    )


@pytest.mark.bd
def test_ficha_de_proveedor_sube_valida_y_baja(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones, REVISION)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(_COLUMNAS).fetchall() == [
            ("contacto_nombre", "text"),
            ("contacto_telefono", "text"),
            ("dias_despacho", "ARRAY"),
            ("forma_envio", "text"),
            ("monto_minimo_respondido", "boolean"),
        ]
        assert con.execute(_COMENTARIO).fetchone() == (
            "Costo de pedir: flete o costo de ir a buscar, por pedido. Lo ingresa la persona.",
        )
        with con.transaction(force_rollback=True):
            con.execute(
                "SELECT app.fijar_contexto(%s::uuid, NULL, 'sistema', 'todas', NULL, false, 'sistema', %s)",
                (_EMPRESA, str(uuid4())),
            )
            con.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, 'Ferretería Demo')", (_EMPRESA,))
            _proveedor(con, "P1")  # todas nulas: lo que hace main
            fila = con.execute("SELECT monto_minimo_respondido FROM abasto.proveedor WHERE codigo = 'P1'").fetchone()
            assert fila == (False,)  # el 0 de partida no es una respuesta
            _proveedor(
                con, "P2", contacto_nombre="Ana Demo", contacto_telefono="+56 9 1234 5678", dias_despacho=[2, 4],
                forma_envio="retiro",
            )  # fmt: skip
            malos: list[dict[str, object]] = [
                {"contacto_nombre": "x" * 121},
                {"contacto_telefono": "1" * 31},
                {"dias_despacho": [0]},
                {"dias_despacho": [8]},
                {"forma_envio": "avion"},
            ]
            for i, malo in enumerate(malos):
                with pytest.raises(psycopg.errors.CheckViolation), con.transaction():
                    _proveedor(con, f"M{i}", **malo)
    bajar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert con.execute(_COLUMNAS).fetchall() == []
        assert con.execute(_COMENTARIO).fetchone() == (None,)
    aplicar_migraciones(base_vacia.migraciones, REVISION)
