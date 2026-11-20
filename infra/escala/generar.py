"""Carga la flota sintética de `flota.py` en la base local, con COPY y en paralelo por empresa.

Uso: `py -m infra.escala.generar [--empresas 300] [--semilla N] [--procesos 4] [--solo 1-10]`. Solo corre con
`ABASTO_AMBIENTE=local` y con la base de `.env` (nunca la del fundador: se niega a usar los puertos 20870 o 8010).

- Reanudable: una empresa que ya está (mismo id) se salta; cada empresa se guarda en su propia transacción.
- Conecta como `postgres` (preparación de datos, como `infra/seeds`) y, para lo masivo (maestros, ventas y stock),
  `session_replication_role = replica`: no corren los disparadores de llaves foráneas ni de auditoría, así que esos datos se
  arman ya consistentes aquí. La empresa, su plan y sus sucursales sí pasan por sus disparadores (espejo en Better Auth).
- Ventas: una fila por producto × sucursal × día con venta; los días sin venta no se guardan, como en una carga real.
"""

import argparse
import io
import multiprocessing
import os
import random
import sys
import time
from datetime import timedelta
from typing import Any

import polars as pl
import psycopg

from infra.escala.flota import (
    CLASES,
    FECHA_FIN,
    SEMILLA_DEFECTO,
    SURTIDO_POR_SUCURSAL,
    EmpresaSintetica,
    _uuid,
    armar_flota,
    azar_entero,
    uniforme,
)

PUERTOS_PROHIBIDOS = ("20870", "8010", "3010")
"""Los de la app del fundador: esta carga nunca los toca."""

DIAS_DE_ATENCION = "{1,2,3,4,5,6}"
COBERTURAS = (0, 3, 8, 15, 30, 90)


def _exigir_base_propia(url: str) -> None:
    if os.environ.get("ABASTO_AMBIENTE") != "local":
        sys.exit("La carga de escala solo corre con ABASTO_AMBIENTE=local.")
    if any(f":{p}/" in url for p in PUERTOS_PROHIBIDOS):
        sys.exit("Esa base es la de la app del fundador: la prueba de escala usa su propio PostgreSQL.")


def tablas_de_maestros(e: EmpresaSintetica) -> dict[str, pl.DataFrame]:
    """Proveedores, productos y su proveedor principal de la empresa (deterministas por `e.semilla`)."""
    azar = random.Random(e.semilla)
    proveedores = pl.DataFrame(
        {
            "id": [str(_uuid(azar)) for _ in range(e.proveedores)],
            "codigo": [f"PR{j:04d}" for j in range(e.proveedores)],
            "nombre": [f"Proveedor {j:04d} de Prueba Ltda" for j in range(e.proveedores)],
            "plazo_declarado_dias_corridos": [azar.choice((2, 3, 5, 7, 10, 15, 30)) for _ in range(e.proveedores)],
            "moq_defecto": [azar.choice((0, 0, 6, 12, 24)) for _ in range(e.proveedores)],
            "multiplo_defecto": [azar.choice((1, 1, 1, 6, 12)) for _ in range(e.proveedores)],
        }
    )
    ids = [str(_uuid(azar)) for _ in range(e.productos)]
    costos = [azar.randrange(300, 60_000, 10) for _ in range(e.productos)]
    proveedor_de = [azar.randrange(e.proveedores) for _ in range(e.productos)]
    productos = pl.DataFrame(
        {
            "i": list(range(e.productos)),
            "id": ids,
            "codigo": [f"E{e.numero:03d}-{i:05d}" for i in range(e.productos)],
            "descripcion": [f"Producto sintético {i:05d}" for i in range(e.productos)],
            "costo_unitario_clp": costos,
            "proveedor": proveedor_de,
        }
    ).with_columns(_clases(e.semilla))
    producto_proveedor = productos.select(
        pl.col("id").alias("producto_id"),
        pl.col("proveedor").map_elements(lambda j: proveedores["id"][j], return_dtype=pl.String).alias("proveedor_id"),
    ).with_columns(id=pl.Series([str(_uuid(azar)) for _ in range(e.productos)]))
    return {"proveedor": proveedores, "producto": productos, "producto_proveedor": producto_proveedor}


def _clases(semilla: int) -> list[pl.Expr]:
    """Clase de rotación, probabilidad diaria y unidades medias de cada producto, y si es estacional (20 %)."""
    u = uniforme(pl.col("i"), semilla, 1)
    clase: Any = pl.when(u < CLASES[0][1]).then(0)
    acumulado = CLASES[0][1]
    for numero, (_, fraccion, _, _) in enumerate(CLASES[1:], start=1):
        acumulado += fraccion
        clase = clase.when(u < acumulado).then(numero)
    clase_expr = clase.otherwise(len(CLASES) - 1).alias("clase")
    return [
        clase_expr,
        clase_expr.replace_strict({n: c[2] for n, c in enumerate(CLASES)}, return_dtype=pl.Float64).alias("p"),
        clase_expr.replace_strict({n: c[3] for n, c in enumerate(CLASES)}, return_dtype=pl.Float64).alias("media"),
        (uniforme(pl.col("i"), semilla, 2) < 0.2).alias("estacional"),
    ]


def pares(e: EmpresaSintetica, productos: pl.DataFrame) -> pl.DataFrame:
    """Producto × sucursal que la empresa trabaja: la principal, todo el catálogo; las demás, el 70 %."""
    partes = []
    for k, sucursal in enumerate(e.sucursales):
        df = productos.select("i", "id", "p", "media", "estacional").with_columns(k=pl.lit(k), sucursal_id=pl.lit(str(sucursal)))
        if k > 0:
            df = df.filter(uniforme(pl.col("i"), k, e.semilla, 3) < SURTIDO_POR_SUCURSAL)
        partes.append(df)
    return pl.concat(partes)


def ventas_de_sucursal(e: EmpresaSintetica, pares_suc: pl.DataFrame) -> pl.DataFrame:
    """Las ventas diarias de una sucursal: de lunes a sábado, más los sábados, con estacionalidad en el 20 % del catálogo."""
    dias = pl.DataFrame({"d": list(range(e.dias))}).with_columns(
        fecha=pl.lit(e.fecha_inicio) + pl.duration(days=pl.col("d")),
    )
    dias = dias.with_columns(dow=pl.col("fecha").dt.weekday(), doy=pl.col("fecha").dt.ordinal_day()).filter(pl.col("dow") < 7)
    activos = pares_suc.filter(pl.col("p") > 0)
    cruce = activos.join(dias, how="cross")
    estacion = pl.when(pl.col("estacional")).then(1 + 0.5 * (2 * 3.141592653589793 * pl.col("doy") / 365).sin()).otherwise(1.0)
    sabado = pl.when(pl.col("dow") == 6).then(1.2).otherwise(1.0)
    prob = (pl.col("p") * estacion * sabado).clip(upper_bound=0.98)
    sorteo = azar_entero(pl.col("i"), pl.col("k"), pl.col("d"), e.semilla)
    cruce = cruce.with_columns(sorteo=sorteo).filter(pl.col("sorteo") / 2_147_483_647 < prob)
    cantidad = (pl.col("media") * estacion * (0.4 + 1.2 * ((pl.col("sorteo") * 16_807) % 2_147_483_647) / 2_147_483_647)).round(0)
    return cruce.select(
        pl.lit(str(e.id)).alias("empresa_id"),
        "sucursal_id",
        pl.col("id").alias("producto_id"),
        "fecha",
        cantidad.clip(lower_bound=1).cast(pl.Int64).alias("cantidad"),
    )


def stock(e: EmpresaSintetica, todos: pl.DataFrame) -> pl.DataFrame:
    """La foto de stock del último día: cobertura variada (quiebres, justo, holgura, sobrestock); los muertos, algo."""
    eleccion = azar_entero(pl.col("i"), pl.col("k"), e.semilla, 4) % len(COBERTURAS)
    cobertura = eleccion.replace_strict(dict(enumerate(COBERTURAS)), return_dtype=pl.Float64)
    muerto = (azar_entero(pl.col("i"), pl.col("k"), e.semilla, 5) % 7).cast(pl.Float64)
    valor = pl.when(pl.col("p") > 0).then((pl.col("p") * pl.col("media") * cobertura).round(0)).otherwise(muerto)
    return todos.select(
        pl.lit(str(e.id)).alias("empresa_id"),
        "sucursal_id",
        pl.col("id").alias("producto_id"),
        pl.lit(FECHA_FIN).alias("fecha_datos"),
        valor.alias("stock_fisico"),
    )


def _copiar(cur: psycopg.Cursor[Any], tabla: str, df: pl.DataFrame) -> int:
    if df.height == 0:
        return 0
    buffer = io.BytesIO()
    df.write_csv(buffer, include_header=False)
    columnas = ", ".join(df.columns)
    with cur.copy(f"COPY abasto.{tabla} ({columnas}) FROM STDIN WITH (FORMAT csv)") as copia:
        copia.write(buffer.getvalue())
    return df.height


def cargar_empresa(url: str, e: EmpresaSintetica) -> dict[str, Any]:
    """Guarda una empresa completa en su transacción; si ya existe, no hace nada."""
    inicio = time.perf_counter()
    with psycopg.connect(url) as con, con.cursor() as cur:
        cur.execute("SET synchronous_commit = off")
        if cur.execute("SELECT 1 FROM abasto.empresa WHERE id = %s", (e.id,)).fetchone():
            return {"numero": e.numero, "saltada": True}
        cur.execute(
            "INSERT INTO abasto.empresa (id, nombre_fantasia, estado, origen_alta, ultima_actividad_en) "
            "VALUES (%s, %s, 'activa', 'asistida', now())",
            (e.id, e.nombre),
        )
        cur.execute(
            "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde) SELECT %s, id, now() FROM app.plan_vigente('gratis')",
            (e.id,),
        )
        for k, sucursal in enumerate(e.sucursales):
            cur.execute(
                "INSERT INTO abasto.sucursal (id, empresa_id, codigo, nombre, region_codigo, dias_semana_atencion) "
                "VALUES (%s, %s, %s, %s, 'CL-RM', %s)",
                (sucursal, e.id, "principal" if k == 0 else f"s{k:02d}", f"Sucursal {k:02d}", DIAS_DE_ATENCION),
            )
        # Empresa, plan y sucursales pasan por sus disparadores (espejo en Better Auth, auditoría); lo masivo, no.
        cur.execute("SET session_replication_role = replica")
        maestros = tablas_de_maestros(e)
        empresa = pl.lit(str(e.id)).alias("empresa_id")
        _copiar(cur, "proveedor", maestros["proveedor"].with_columns(empresa))
        productos = maestros["producto"]
        _copiar(cur, "producto", productos.select(empresa, "id", "codigo", "descripcion", "costo_unitario_clp"))
        _copiar(cur, "producto_proveedor", maestros["producto_proveedor"].with_columns(empresa))
        todos = pares(e, productos)
        filas_venta = 0
        for k in range(len(e.sucursales)):
            filas_venta += _copiar(cur, "venta", ventas_de_sucursal(e, todos.filter(pl.col("k") == k)))
        filas_stock = _copiar(cur, "foto_stock", stock(e, todos))
    return {
        "numero": e.numero,
        "tramo": e.tramo,
        "pares": todos.height,
        "ventas": filas_venta,
        "stock": filas_stock,
        "segundos": round(time.perf_counter() - inicio, 1),
    }


def _trabajo(argumentos: tuple[str, EmpresaSintetica]) -> dict[str, Any]:
    return cargar_empresa(*argumentos)


def _rango(texto: str | None, total: int) -> set[int]:
    """`1-10,296,298` → esos números de empresa; sin texto, toda la flota."""
    if not texto:
        return set(range(1, total + 1))
    numeros: set[int] = set()
    for tramo in texto.split(","):
        desde, _, hasta = tramo.partition("-")
        numeros.update(range(int(desde), int(hasta or desde) + 1))
    return numeros


def principal() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--empresas", type=int, default=300)
    parser.add_argument("--semilla", type=int, default=SEMILLA_DEFECTO)
    parser.add_argument("--procesos", type=int, default=4)
    parser.add_argument("--solo", help="números de empresa, por ejemplo 1-10,296")
    argumentos = parser.parse_args()
    url = os.environ["BD_ADMIN_URL"]
    _exigir_base_propia(url)
    flota = armar_flota(argumentos.empresas, argumentos.semilla)
    elegidas = [e for e in flota if e.numero in _rango(argumentos.solo, len(flota))]
    elegidas.sort(key=lambda e: -e.productos * len(e.sucursales))  # las grandes primero: reparte mejor la carga
    inicio = time.perf_counter()
    totales = {"ventas": 0, "stock": 0, "pares": 0}
    with multiprocessing.get_context("spawn").Pool(argumentos.procesos) as pool:
        for hecho in pool.imap_unordered(_trabajo, [(url, e) for e in elegidas]):
            for clave in totales:
                totales[clave] += hecho.get(clave, 0)
            print(hecho, flush=True)
    segundos = time.perf_counter() - inicio
    print(f"Listo: {len(elegidas)} empresas, {totales} en {timedelta(seconds=round(segundos))}.", flush=True)


if __name__ == "__main__":
    principal()
