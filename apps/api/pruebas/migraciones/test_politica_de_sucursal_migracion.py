"""La revisión `c8e1a3f5b7d9` (política de sucursal optimizada, T12 de ver ventas, stock y compras).

Cambia las 10 políticas `<tabla>_sucursal` de `app.sucursal_permitida(col)` (una llamada por fila) a dos funciones sin
argumentos en subconsultas escalares, que PostgreSQL evalúa una vez por consulta. Comprueba: el texto nuevo de cada política,
que ninguna sigue llamando a la función por fila, que cada rol ve lo mismo antes y después, que un contexto vacío o mal formado
no ve nada, y la bajada. Datos sintéticos.
"""

from typing import Any
from uuid import uuid4

import psycopg
import pytest

from infra.local.bd_local import aplicar_migraciones, bajar_migraciones

REVISION = "c8e1a3f5b7d9"
ANTERIOR = "e4a6c8e0f2b3"
_EMPRESA = "00000000-0000-0000-0000-0000000000e1"
_S1 = "00000000-0000-0000-0000-0000000000a1"
_S2 = "00000000-0000-0000-0000-0000000000a2"
_S3 = "00000000-0000-0000-0000-0000000000a3"
_TABLAS = (
    "comprometido",
    "foto_stock",
    "membresia_sucursal",
    "orden_compra",
    "politica_asignada",
    "recepcion",
    "resultado_motor",
    "resultado_traslado",
    "traslado",
    "venta",
)
_POLITICAS = (
    "SELECT tablename, qual, with_check FROM pg_policies WHERE schemaname = 'abasto' AND policyname = tablename || '_sucursal' "
    "ORDER BY tablename"
)
# (rol, sucursal_ids de fijar_contexto) → sucursales de las ventas que ve.
_CASOS = (
    ("administrador", "todas"),
    ("encargado_sucursal", f"{{{_S1}}}"),
    ("encargado_sucursal", f"{{{_S1},{_S3}}}"),
    ("encargado_sucursal", "{}"),
)


def _contexto(con: psycopg.Connection[Any], rol: str, sucursales: str) -> None:
    con.execute(
        "SELECT app.fijar_contexto(%s::uuid, %s::uuid, %s, %s, NULL, false, 'usuario', %s)",
        (_EMPRESA, str(uuid4()), rol, sucursales, str(uuid4())),
    )


def _sembrar(con: psycopg.Connection[Any]) -> None:
    con.execute(
        "SELECT app.fijar_contexto(%s::uuid, NULL, 'sistema', 'todas', NULL, false, 'sistema', %s)", (_EMPRESA, str(uuid4()))
    )
    con.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, 'Ferretería Demo')", (_EMPRESA,))
    for i, s in enumerate((_S1, _S2, _S3), 1):
        con.execute(
            "INSERT INTO abasto.sucursal (id, empresa_id, codigo, nombre) VALUES (%s, %s, %s, %s)",
            (s, _EMPRESA, f"S{i}", f"Sucursal {i}"),
        )
    producto = con.execute(
        "INSERT INTO abasto.producto (empresa_id, codigo, descripcion) VALUES (%s, 'P1', 'Producto Uno') RETURNING id",
        (_EMPRESA,),
    ).fetchone()
    assert producto is not None
    for i, s in enumerate((_S1, _S2, _S3, _S1), 1):
        con.execute(
            "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) "
            "VALUES (%s, %s, %s, DATE '2026-11-01' + %s, 1)",
            (_EMPRESA, s, producto[0], i),
        )


def _visibles(url: str) -> dict[tuple[str, str], list[str]]:
    vistos: dict[tuple[str, str], list[str]] = {}
    with psycopg.connect(url) as con:
        for rol, sucursales in _CASOS:
            with con.transaction(force_rollback=True):
                con.execute("SET LOCAL ROLE abasto_api")
                _contexto(con, rol, sucursales)
                filas = con.execute("SELECT sucursal_id::text FROM abasto.venta ORDER BY sucursal_id, fecha").fetchall()
                vistos[(rol, sucursales)] = [f[0] for f in filas]
    return vistos


def _sin_contexto_ve(url: str, valor: str | None) -> int:
    """Filas de `venta` que ve `abasto_api` con la empresa fijada y `app.sucursal_ids` vacío o mal formado."""
    with psycopg.connect(url) as con, con.transaction(force_rollback=True):
        con.execute("SET LOCAL ROLE abasto_api")
        con.execute("SELECT set_config('app.empresa_id', %s, true)", (_EMPRESA,))
        if valor is not None:
            con.execute("SELECT set_config('app.sucursal_ids', %s, true)", (valor,))
        fila = con.execute("SELECT count(*) FROM abasto.venta").fetchone()
        assert fila is not None
        return int(fila[0])


@pytest.mark.bd
def test_politica_de_sucursal_optimizada_ve_lo_mismo_y_baja(base_vacia) -> None:
    aplicar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        _sembrar(con)
    antes = _visibles(base_vacia.admin)
    assert antes[("administrador", "todas")] == [_S1, _S1, _S2, _S3]
    assert antes[("encargado_sucursal", f"{{{_S1}}}")] == [_S1, _S1]
    assert antes[("encargado_sucursal", "{}")] == []

    aplicar_migraciones(base_vacia.migraciones, REVISION)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        politicas = con.execute(_POLITICAS).fetchall()
    assert [t for t, _, _ in politicas] == list(_TABLAS)
    for tabla, qual, chequeo in politicas:
        assert qual == chequeo, tabla
        assert "sucursal_permitida" not in qual, tabla
        assert "( SELECT app.todas_las_sucursales() AS todas_las_sucursales)" in qual, tabla
        assert "( SELECT app.sucursales_del_contexto() AS sucursales_del_contexto)" in qual, tabla
    assert _visibles(base_vacia.admin) == antes
    for valor in (None, "", "{}"):
        assert _sin_contexto_ve(base_vacia.admin, valor) == 0, valor
    with pytest.raises(psycopg.errors.InvalidTextRepresentation):
        _sin_contexto_ve(base_vacia.admin, "no-es-una-lista")

    bajar_migraciones(base_vacia.migraciones, ANTERIOR)
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        politicas = con.execute(_POLITICAS).fetchall()
        assert all("app.sucursal_permitida(" in q for _, q, _ in politicas)
        assert con.execute(
            "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'app' "
            "AND p.proname IN ('todas_las_sucursales', 'sucursales_del_contexto')"
        ).fetchone() == (0,)
    assert _visibles(base_vacia.admin) == antes
