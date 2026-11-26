"""Mide la subida de una planilla de ventas grande: escribir el .xlsx, leerlo (`lector.analizar`) y guardarlo (`servicio.cargar`).

Uso: `py -m infra.escala.medir_carga 3 --meses 12 [--guardar]`. Arma el .xlsx con las ventas sintéticas de la empresa (las
mismas de `generar.py`), con encabezados distintos a la plantilla para ejercer los alias, y lo pasa por las mismas funciones
que `POST /api/v1/cargas/ventas`, con el rol `abasto_api` y la RLS de la empresa. Sin `--guardar` deshace al final (la carga
reemplaza el período con las mismas filas, así que tampoco cambiaría nada).
"""

import argparse
import asyncio
import io
import json
import os
import time
from datetime import timedelta
from typing import Any

import polars as pl
from openpyxl import Workbook
from sqlalchemy.ext.asyncio import create_async_engine

from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, fabrica_de_bucle, sesion_de_empresa
from abasto_api.url_conexion import url_sqlalchemy
from infra.escala.flota import FECHA_FIN, armar_flota
from infra.escala.generar import pares, tablas_de_maestros, ventas_de_sucursal
from infra.escala.medir_motor import memoria_mb
from infra.escala.resguardo import exigir_base_propia


def planilla(numero: int, meses: int) -> tuple[bytes, int]:
    e = next(x for x in armar_flota() if x.numero == numero)
    maestros = tablas_de_maestros(e)
    todos = pares(e, maestros["producto"])
    codigos = maestros["producto"].select(pl.col("id").alias("producto_id"), "codigo")
    desde = FECHA_FIN - timedelta(days=round(meses * 365 / 12) - 1)
    ventas = (
        ventas_de_sucursal(e, todos.filter(pl.col("k") == 0))
        .filter(pl.col("fecha") >= desde)
        .join(codigos, on="producto_id")
        .sort("fecha", "codigo")
    )
    libro = Workbook(write_only=True)
    hoja = libro.create_sheet("Ventas")
    hoja.append(["SKU", "Local", "Fecha documento", "Unidades"])
    for codigo, fecha, cantidad in ventas.select("codigo", "fecha", "cantidad").iter_rows():
        hoja.append([codigo, "Sucursal 00", fecha, cantidad])
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue(), ventas.height


async def guardar(empresa_id: Any, lectura: Any, confirmar: bool) -> dict[str, Any]:
    from abasto_api.compras import servicio  # noqa: PLC0415

    motor = create_async_engine(url_sqlalchemy(os.environ["BD_API_URL"]), pool_size=1, max_overflow=0)
    contexto = ContextoC7(
        empresa_id=empresa_id,
        usuario_id=None,
        rol=RolContexto.SISTEMA,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
        actor_tipo=ActorTipo.SISTEMA,
        solicitud_id="escala-carga",
    )
    try:
        inicio = time.perf_counter()
        async with sesion_de_empresa(motor, contexto) as sesion:
            # La medición vuelve a subir la planilla sobre una base sembrada: reemplaza el período sin preguntar.
            resultado = await servicio.cargar(sesion, "ventas", lectura, servicio.PoliticaReemplazo("periodo"))
            segundos = time.perf_counter() - inicio
            if not confirmar:
                await sesion.rollback()
    finally:
        await motor.dispose()
    return {"guardar_s": round(segundos, 1), "filas_guardadas": resultado.filas_guardadas, "errores": len(resultado.errores)}


def principal() -> None:
    from abasto_api.compras import lector  # noqa: PLC0415

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("numero", type=int)
    parser.add_argument("--meses", type=int, default=12)
    parser.add_argument("--guardar", action="store_true")
    argumentos = parser.parse_args()
    exigir_base_propia()
    e = next(x for x in armar_flota() if x.numero == argumentos.numero)
    inicio = time.perf_counter()
    contenido, filas = planilla(argumentos.numero, argumentos.meses)
    escribir = time.perf_counter() - inicio
    inicio = time.perf_counter()
    analisis = lector.analizar("ventas", contenido, "ventas.xlsx", hoy=FECHA_FIN + timedelta(days=1))
    leer = time.perf_counter() - inicio
    _, pico_lectura = memoria_mb()
    resultado = asyncio.run(guardar(e.id, analisis.lectura, argumentos.guardar), loop_factory=fabrica_de_bucle)
    _, pico = memoria_mb()
    salida = {
        "numero": e.numero,
        "tramo": e.tramo,
        "filas": filas,
        "xlsx_mb": round(len(contenido) / 2**20, 1),
        "escribir_xlsx_s": round(escribir, 1),
        "leer_s": round(leer, 1),
        "filas_leidas": len(analisis.lectura.filas),
        "errores_lectura": len(analisis.lectura.errores),
        "memoria_pico_lectura_mb": round(pico_lectura),
        "memoria_pico_mb": round(pico),
    } | resultado
    print(json.dumps(salida, ensure_ascii=False))


if __name__ == "__main__":
    principal()
