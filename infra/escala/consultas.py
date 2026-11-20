"""EXPLAIN ANALYZE de las consultas del cálculo y de Inicio para una empresa, con la RLS (rol `abasto_worker`) y sin ella.

Uso: `py -m infra.escala.consultas 296 [--sin-rls]`. Las consultas se toman del código (no se copian a mano) cuando son
constantes de módulo; las que están escritas dentro de una función se repiten aquí con la misma forma. Cada una corre en una
transacción que se deshace. Con `--sin-rls` además corre las de lectura masiva como `postgres` (salta la RLS) con el filtro
`empresa_id` explícito, para medir lo que cuesta la RLS.
"""

import argparse
import json
import os
import re
import time
from typing import Any

import psycopg

from abasto_api.bd.adaptador import ContextoC7
from infra.escala.flota import armar_flota
from infra.escala.resguardo import exigir_base_propia

LIMITES = (
    "SELECT (SELECT max(fecha_datos) FROM abasto.foto_stock) AS foto, (SELECT max(fecha) FROM abasto.venta) AS venta, "
    "(SELECT min(fecha) FROM abasto.venta) AS inicio"
)
VENTAS = """
    SELECT producto_id, sucursal_id, fecha,
           sum(cantidad) FILTER (WHERE cantidad > 0 AND NOT es_venta_especial) AS base,
           sum(-cantidad) FILTER (WHERE cantidad < 0) AS devolucion,
           sum(cantidad) FILTER (WHERE cantidad > 0 AND es_venta_especial) AS especial,
           bool_or(granularidad = 'mes') AS mensual
      FROM abasto.venta WHERE fecha BETWEEN %(desde)s AND %(hasta)s GROUP BY 1, 2, 3
"""
FOTOS = "SELECT producto_id, sucursal_id, fecha_datos, stock_fisico FROM abasto.foto_stock WHERE fecha_datos >= %(desde)s"
RESUMEN = """
    SELECT (SELECT count(*) FROM abasto.proveedor WHERE eliminado_en IS NULL) AS proveedores,
           (SELECT count(*) FROM abasto.producto WHERE eliminado_en IS NULL) AS productos,
           (SELECT count(*) FROM abasto.venta) AS ventas,
           (SELECT min(fecha) FROM abasto.venta) AS ventas_desde,
           (SELECT max(fecha) FROM abasto.venta) AS ventas_hasta,
           (SELECT count(*) FROM abasto.foto_stock) AS stock,
           (SELECT max(fecha_datos) FROM abasto.foto_stock) AS stock_fecha
"""


def _a_psycopg(sql: str) -> str:
    """`:nombre` de SQLAlchemy → `%(nombre)s` de psycopg (sin tocar los `::tipo`)."""
    return re.sub(r"(?<![:\w]):(\w+)", r"%(\1)s", sql.replace("%", "%%"))


def consultas() -> dict[str, str]:
    from abasto_api.compras import indicadores, servicio  # noqa: PLC0415

    return {
        "limites": LIMITES,
        "items": _a_psycopg(servicio._ITEMS.text),
        "ventas": VENTAS,
        "fotos": FOTOS,
        "resumen_de_datos": RESUMEN,
        "semaforo": _a_psycopg(indicadores._SEMAFORO.text),
        "venta_a_costo": _a_psycopg(indicadores._VENTA_A_COSTO.text),
        "sin_movimiento": _a_psycopg(indicadores._SIN_MOVIMIENTO.text),
        "sugerencias": _a_psycopg(servicio._SUGERENCIAS.text),
    }


def _resumen_plan(plan: dict[str, Any]) -> list[str]:
    """Los nodos que leen tablas, con su índice y filas, para el informe."""
    salida = []

    def recorrer(n: dict[str, Any]) -> None:
        if "Relation Name" in n:
            salida.append(
                f"{n['Node Type']} {n['Relation Name']}{' (' + n['Index Name'] + ')' if 'Index Name' in n else ''}"
                f" filas={n.get('Actual Rows')} bucles={n.get('Actual Loops')} ms={round(n.get('Actual Total Time', 0))}"
            )
        for hijo in n.get("Plans", []):
            recorrer(hijo)

    recorrer(plan)
    return salida


def explicar(con: psycopg.Connection[Any], sql: str, parametros: dict[str, Any]) -> dict[str, Any]:
    inicio = time.perf_counter()
    fila = con.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}", parametros).fetchone()
    assert fila is not None
    plan = fila[0][0]
    return {
        "ms": round(plan["Execution Time"]),
        "total_ms": round((time.perf_counter() - inicio) * 1000),
        "nodos": _resumen_plan(plan["Plan"]),
    }


def con_rls(url: str, empresa_id: Any) -> psycopg.Connection[Any]:
    con = psycopg.connect(url)
    contexto = ContextoC7.de_trabajo(empresa_id, "escala-consultas", None)
    con.execute(
        "SELECT app.fijar_contexto(%(empresa_id)s::uuid, %(usuario_id)s::uuid, %(rol)s, %(sucursal_ids)s, "
        "%(acceso_soporte_id)s::uuid, %(es_plataforma)s, %(actor_tipo)s, %(solicitud_id)s)",
        contexto.parametros(),
    )
    return con


def principal() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("numero", type=int)
    parser.add_argument("--sin-rls", action="store_true")
    parser.add_argument("--solo", help="nombres de consulta separados por coma")
    argumentos = parser.parse_args()
    exigir_base_propia()
    e = next(x for x in armar_flota() if x.numero == argumentos.numero)
    salida: dict[str, Any] = {"numero": e.numero, "tramo": e.tramo}
    elegidas = consultas()
    if argumentos.solo:
        elegidas = {k: v for k, v in elegidas.items() if k in argumentos.solo.split(",")}
    with con_rls(os.environ["BD_TRABAJADOR_URL"], e.id) as con:
        hasta = con.execute(LIMITES).fetchone()
        assert hasta is not None and hasta[1] is not None
        corrida = con.execute("SELECT id, fecha_corte, dias_ventana FROM abasto.corrida_motor ORDER BY creado_en DESC LIMIT 1")
        vigente = corrida.fetchone()
        parametros: dict[str, Any] = {"desde": hasta[1].replace(year=hasta[1].year - 2), "hasta": hasta[1], "dias": 180}
        if vigente is not None:
            parametros |= {"corrida": vigente[0], "corte": vigente[1]}
        for nombre, sql in elegidas.items():
            if "%(corrida)s" in sql and vigente is None:
                continue
            salida[nombre] = explicar(con, sql, parametros)
            con.rollback()
            con.close()
            con = con_rls(os.environ["BD_TRABAJADOR_URL"], e.id)
    if argumentos.sin_rls:
        filtro = {"empresa": e.id, **parametros}
        with psycopg.connect(os.environ["BD_ADMIN_URL"]) as admin:
            salida["sin_rls_ventas"] = explicar(
                admin, VENTAS.replace("WHERE fecha", "WHERE empresa_id = %(empresa)s AND fecha"), filtro
            )
            salida["sin_rls_limites"] = explicar(
                admin, LIMITES.replace(" FROM abasto.foto_stock", " FROM abasto.foto_stock WHERE empresa_id = %(empresa)s")
                .replace(" FROM abasto.venta)", " FROM abasto.venta WHERE empresa_id = %(empresa)s)"), filtro
            )  # fmt: skip
    print(json.dumps(salida, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    principal()
