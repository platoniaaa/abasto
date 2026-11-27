"""Medición a escala de las vistas Stock, Ventas y Compras (especificación del 26-11-2026, sección 8). Datos sintéticos.

No es parte de la suite: corre solo con `ABASTO_MEDIR_VISTAS=1` (y `ABASTO_MEDIR_PRODUCTOS`, 5.000 por omisión), porque
carga millones de filas en la base desechable. Arma una empresa de 10 sucursales con el surtido de la flota de
`infra/escala` (la principal con todo el catálogo, las demás con el 70 %), 12 meses de ventas diarias, una foto reciente por
par, un par con una foto de hace casi dos años, órdenes recibidas a lo largo del año y un Encargado de las 10 sucursales.
Mide cada ruta varias veces y deja los tiempos (y el plan de la sentencia más lenta de cada ruta) en
`ABASTO_MEDIR_SALIDA` (JSON), o los imprime.
"""

import json
import os
import statistics
import time
from datetime import date
from pathlib import Path
from typing import Any

import psycopg
import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from abasto_api.compras import servicio

pytestmark = pytest.mark.skipif(os.environ.get("ABASTO_MEDIR_VISTAS") != "1", reason="medición a escala: ABASTO_MEDIR_VISTAS=1")

HOY = date(2026, 11, 23)
SUCURSALES = 10
VUELTAS = 3

_DATOS = (
    # Productos: unos 5.000, con unidades variadas.
    "INSERT INTO abasto.producto (empresa_id, codigo, descripcion, unidad_base) "
    "SELECT %(e)s, 'P' || lpad(g::text, 5, '0'), 'Producto sintético ' || g, "
    "CASE WHEN g %% 10 = 0 THEN 'kg' ELSE 'unidad' END FROM generate_series(1, %(n)s) g",
    # Pares: la principal con todo; las demás con el 70 % (por un hash fijo del código).
    "CREATE TEMP TABLE par_escala AS SELECT p.id AS producto_id, s.id AS sucursal_id, "
    "abs(hashtext(p.codigo || s.codigo)) %% 100 AS h FROM abasto.producto p JOIN abasto.sucursal s USING (empresa_id) "
    "WHERE p.empresa_id = %(e)s AND (s.codigo = 'principal' OR abs(hashtext(p.codigo || s.codigo)) %% 100 < 70)",
    # Una foto reciente por par.
    "INSERT INTO abasto.foto_stock (empresa_id, sucursal_id, producto_id, fecha_datos, stock_fisico) "
    "SELECT %(e)s, sucursal_id, producto_id, DATE '2026-11-20', h %% 40 - 3 FROM par_escala",
    # Ventas de 12 meses: un 15 % de los días de cada par, de lunes a sábado.
    "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad, creado_en) "
    "SELECT %(e)s, x.sucursal_id, x.producto_id, d::date, 1 + (x.h + extract(doy FROM d)::int) %% 5, "
    "TIMESTAMPTZ '2026-11-21 09:00-03' FROM par_escala x "
    "CROSS JOIN generate_series(DATE '2025-11-21', DATE '2026-11-20', INTERVAL '1 day') d "
    "WHERE x.h < 60 AND extract(isodow FROM d) < 7 AND (x.h * 7 + extract(doy FROM d)::int) %% 4 = 0",
    # Órdenes: 25 por sucursal, una cada dos semanas, de 40 líneas, todas recibidas la semana siguiente.
    "INSERT INTO abasto.orden_compra (empresa_id, numero, proveedor_id, sucursal_destino_id, estado, medio_envio, "
    "fecha_envio, enviada_en) SELECT %(e)s, row_number() OVER (), %(v)s, s.id, 'enviada', 'pdf', "
    "DATE '2025-11-25' + 14 * g, now() FROM abasto.sucursal s CROSS JOIN generate_series(0, 24) g WHERE s.empresa_id = %(e)s",
    "INSERT INTO abasto.orden_compra_linea (empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp) "
    "SELECT o.empresa_id, o.id, x.producto_id, 10, 100 FROM abasto.orden_compra o "
    "JOIN LATERAL (SELECT producto_id FROM par_escala x WHERE x.sucursal_id = o.sucursal_destino_id "
    "ORDER BY hashtext(x.producto_id::text || o.numero) LIMIT 40) x ON true WHERE o.empresa_id = %(e)s",
    "INSERT INTO abasto.recepcion (empresa_id, orden_compra_id, sucursal_id, fecha_recepcion, origen) "
    "SELECT empresa_id, id, sucursal_destino_id, fecha_envio + 7, 'marcada' FROM abasto.orden_compra WHERE empresa_id = %(e)s",
    "INSERT INTO abasto.recepcion_linea (empresa_id, recepcion_id, orden_compra_linea_id, producto_id, cantidad) "
    "SELECT r.empresa_id, r.id, l.id, l.producto_id, l.cantidad FROM abasto.recepcion r "
    "JOIN abasto.orden_compra_linea l USING (empresa_id, orden_compra_id) WHERE r.empresa_id = %(e)s",
    # Un par con una foto de hace casi dos años: adelanta el piso de los movimientos.
    "UPDATE abasto.foto_stock SET fecha_datos = DATE '2025-01-02' WHERE (sucursal_id, producto_id) = "
    "(SELECT sucursal_id, producto_id FROM par_escala ORDER BY producto_id, sucursal_id LIMIT 1)",
    "ANALYZE",
)


def _medir(cuentas: Any, ruta: str, parametros: dict[str, str], cab: dict[str, str]) -> dict[str, Any]:
    tiempos: list[float] = []
    sentencias: dict[str, tuple[float, str, Any]] = {}
    abiertas: dict[int, tuple[float, str, Any]] = {}

    def anotar(clave_cursor: int, fin: float) -> None:
        inicio, sql, valores = abiertas.pop(clave_cursor)
        clave = " ".join(sql.split())[:160]
        if fin - inicio > sentencias.get(clave, (0.0, "", None))[0]:
            sentencias[clave] = (fin - inicio, sql, valores)

    def antes(_con: Any, cursor: Any, sql: str, valores: Any, *_: Any) -> None:
        abiertas[id(cursor)] = (time.perf_counter(), sql, valores)

    def despues(_con: Any, cursor: Any, *_: Any) -> None:
        if id(cursor) in abiertas:
            anotar(id(cursor), time.perf_counter())

    estados: list[int] = []
    event.listen(Engine, "before_cursor_execute", antes)
    event.listen(Engine, "after_cursor_execute", despues)
    try:
        for _ in range(VUELTAS):
            inicio = time.perf_counter()
            r = cuentas.cliente.get(ruta, params=parametros, headers=cab)
            tiempos.append(time.perf_counter() - inicio)
            estados.append(r.status_code)
            for clave_cursor in list(abiertas):  # las canceladas por tiempo no llegan a `after_cursor_execute`
                anotar(clave_cursor, time.perf_counter())
    finally:
        event.remove(Engine, "before_cursor_execute", antes)
        event.remove(Engine, "after_cursor_execute", despues)
    lentas = sorted(sentencias.values(), key=lambda s: -s[0])[:3]
    return {
        "ruta": ruta,
        "parametros": parametros,
        "estados": estados,
        "mediana_s": round(statistics.median(tiempos), 2),
        "max_s": round(max(tiempos), 2),
        "sentencias_lentas": [(round(t, 2), " ".join(s.split())[:160]) for t, s, _ in lentas],
        "_mas_lenta": lentas[0][1:] if lentas else None,
    }


def _explicar(cuentas: Any, empresa: Any, usuario: Any, sucursales: str, rol: str, sql: str, valores: Any) -> list[str]:
    """El plan ejecutado de `sql`, con la RLS del rol y sin tiempo límite: deja ver dónde se va el tiempo."""
    with psycopg.connect(cuentas.base.api) as con:
        con.execute(
            "SELECT app.fijar_contexto(%s::uuid, %s::uuid, %s, %s, NULL, false, 'usuario', 'medir')",
            (empresa, usuario, rol, sucursales),
        )
        con.execute("SET LOCAL statement_timeout = 0")
        if "enable_sort" in str(valores) or "grupos AS" in sql:
            con.execute("SELECT set_config('enable_sort', 'off', true), set_config('work_mem', '32MB', true)")
        filas = [f[0] for f in con.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, valores).fetchall()]
        # Variantes de parámetros del planificador (`a=b,c=d;e=f`): solo el tiempo de ejecución de cada una.
        for variante in filter(None, os.environ.get("ABASTO_MEDIR_VARIANTES", "").split(";")):
            for par in variante.split(","):
                nombre, _, valor = par.partition("=")
                con.execute("SELECT set_config(%s, %s, true)", (nombre, valor))
            fila = con.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + sql, valores).fetchone()
            assert fila is not None
            plan = fila[0][0]
            filas.append(f"VARIANTE {variante}: {round(plan['Execution Time'])} ms")
            for nombre in (
                "enable_sort",
                "enable_indexscan",
                "enable_bitmapscan",
                "enable_seqscan",
                "work_mem",
                "enable_hashagg",
                "max_parallel_workers_per_gather",
            ):
                con.execute(f"RESET {nombre}")
            con.execute("SELECT set_config('enable_sort', 'off', true), set_config('work_mem', '32MB', true)")
        con.rollback()
    return filas


@pytest.mark.bd
def test_medir_vistas_a_escala(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(servicio, "hoy", lambda: HOY)
    admin = cuentas.persona("escala.admin@abasto.test")
    empresa = cuentas.empresa(admin, "Escala Vistas", plan="pago")
    sucursales = [cuentas.sucursal_principal(empresa)]
    sucursales += [cuentas.sucursal(empresa, f"s{k:02d}", f"Sucursal {k:02d}") for k in range(1, SUCURSALES)]
    proveedor = cuentas.valor(
        "INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
        "VALUES (%(e)s, 'PV', 'Proveedor sintético', 5) RETURNING id",
        e=empresa,
    )
    productos = int(os.environ.get("ABASTO_MEDIR_PRODUCTOS", "5000"))
    inicio = time.perf_counter()
    sin_estadisticas = os.environ.get("ABASTO_MEDIR_SIN_ANALYZE") == "1"  # como recién cargadas
    if sin_estadisticas:
        cuentas.ejecutar("ALTER SYSTEM SET autovacuum = off")
        cuentas.ejecutar("SELECT pg_reload_conf()")
    for sql in _DATOS:
        if sin_estadisticas and sql == "ANALYZE":
            continue
        cuentas.ejecutar(sql, e=empresa, n=productos, v=proveedor)
    carga = round(time.perf_counter() - inicio, 1)
    conteos = {
        t: cuentas.valor(f"SELECT count(*) FROM abasto.{t} WHERE empresa_id = %(e)s", e=empresa)  # noqa: S608 -- nombres fijos
        for t in ("producto", "foto_stock", "venta", "recepcion_linea")
    }
    encargado = cuentas.persona("escala.encargado@abasto.test")
    cuentas.miembro(empresa, encargado, "encargado_sucursal", sucursales)
    cab_admin = cuentas.cabeceras(admin, empresa)
    cab_enc = cuentas.cabeceras(encargado, empresa)
    una = str(sucursales[0])
    casos = [
        ("stock admin 10", "/api/v1/stock", {}, cab_admin),
        ("stock encargado 10", "/api/v1/stock", {}, cab_enc),
        ("stock admin 1", "/api/v1/stock", {"sucursal_id": una}, cab_admin),
        ("stock encargado 1", "/api/v1/stock", {"sucursal_id": una}, cab_enc),
        (
            "ventas 1 suc 3 meses",
            "/api/v1/ventas",
            {"sucursal_id": una, "mes_desde": "2026-09", "mes_hasta": "2026-11"},
            cab_admin,
        ),
        (
            "ventas 1 suc 12 meses",
            "/api/v1/ventas",
            {"sucursal_id": una, "mes_desde": "2025-12", "mes_hasta": "2026-11"},
            cab_admin,
        ),
        ("ventas 10 suc 12 meses admin", "/api/v1/ventas", {"mes_desde": "2025-12", "mes_hasta": "2026-11"}, cab_admin),
        ("ventas 10 suc 12 meses enc", "/api/v1/ventas", {"mes_desde": "2025-12", "mes_hasta": "2026-11"}, cab_enc),
        ("recepciones", "/api/v1/recepciones", {}, cab_admin),
        ("recepciones q", "/api/v1/recepciones", {"q": "P0012"}, cab_admin),
        ("recepciones q enc", "/api/v1/recepciones", {"q": "sintético 77"}, cab_enc),
        ("compras", "/api/v1/compras", {}, cab_admin),
        ("lineas q", "/api/v1/compras/lineas", {"q": "P0012"}, cab_admin),
    ]
    solo = os.environ.get("ABASTO_MEDIR_SOLO")
    resultado: dict[str, Any] = {"carga_s": carga, "conteos": conteos, "medidas": {}}
    for nombre, ruta, parametros, cab in casos:
        if solo and not any(s in nombre for s in solo.split(",")):
            continue
        medida = _medir(cuentas, ruta, parametros, cab)
        mas_lenta = medida.pop("_mas_lenta")
        if os.environ.get("ABASTO_MEDIR_EXPLICAR") == "1" and mas_lenta is not None:
            enc = cab is cab_enc
            alcance = "{" + ",".join(str(s) for s in sucursales) + "}" if enc else "todas"
            rol = "encargado_sucursal" if enc else "administrador"
            medida["plan"] = _explicar(cuentas, empresa, (encargado if enc else admin).usuario_id, alcance, rol, *mas_lenta)
        resultado["medidas"][nombre] = medida
    if sin_estadisticas:
        cuentas.ejecutar("ALTER SYSTEM RESET autovacuum")
        cuentas.ejecutar("SELECT pg_reload_conf()")
    texto = json.dumps(resultado, ensure_ascii=False, indent=1, default=str)
    salida = os.environ.get("ABASTO_MEDIR_SALIDA")
    if salida:
        Path(salida).write_text(texto, encoding="utf-8")
    print(texto)  # noqa: T201 -- es una medición
