"""Mide el cálculo de una empresa como lo corre el trabajador: rol `abasto_worker`, contexto de sistema y RLS.

Uso: `py -m infra.escala.medir_motor 296 [--revision] [--sin-guardar] [--huella salida.json]`.

Cada empresa se mide en su propio proceso (la memoria pico es la del proceso entero: Python, Polars y el resultado). Reporta
el tiempo por fase (lectura de pares, foto de entrada, motor, red de traslados, guardado) y la huella de la corrida: un
SHA-256 de todas las columnas de cada fila del resultado y de los traslados (ordenados), para comparar el motor antes y
después de un arreglo sin mirar los ids.

Con `--revision` corre `comprador.revisar` (lo mismo que `abastin.revision_diaria`) en vez de solo `servicio.correr_calculo`.
"""

import argparse
import asyncio
import ctypes
import ctypes.wintypes
import hashlib
import json
import os
import sys
import time
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from abasto_api.bd.adaptador import ESPERA_EN_TRANSACCION, _con_tiempos, fabrica_de_bucle, sesion_de_empresa
from abasto_api.trabajos.contexto import contexto_de_trabajo
from abasto_api.url_conexion import url_sqlalchemy
from infra.escala.flota import SEMILLA_DEFECTO, armar_flota
from infra.escala.resguardo import exigir_base_propia

_SIN_HUELLA = frozenset({"id", "empresa_id", "corrida_id", "creado_en", "actualizado_en", "revision"})
"""Ids y columnas de auditoría: cambian en cada corrida. Las llaves a producto, sucursal y proveedor entran por su código."""


def columnas_de_huella(tabla: Any) -> list[str]:
    """Todas las columnas de `tabla` (un `Table` de SQLAlchemy) salvo las de `_SIN_HUELLA` y las llaves `*_id`.

    Sale del modelo y no de una lista a mano: una columna nueva del resultado entra sola en la huella.
    """
    return [c.name for c in tabla.columns if c.name not in _SIN_HUELLA and not c.name.endswith("_id")]


class _Memoria(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.wintypes.DWORD),
        ("PageFaultCount", ctypes.wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def memoria_mb() -> tuple[float, float]:
    """(actual, pico) del conjunto de trabajo del proceso en MB; en otros sistemas, el pico de `resource`."""
    if sys.platform != "win32":
        import resource  # noqa: PLC0415

        pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        return pico, pico
    datos = _Memoria()
    datos.cb = ctypes.sizeof(_Memoria)
    kernel32 = ctypes.WinDLL("kernel32")
    psapi = ctypes.WinDLL("psapi")
    kernel32.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.wintypes.HANDLE, ctypes.POINTER(_Memoria), ctypes.wintypes.DWORD]
    psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(datos), datos.cb)
    return datos.WorkingSetSize / 2**20, datos.PeakWorkingSetSize / 2**20


class Cronometro:
    """Tiempo acumulado por fase y por sentencia SQL (los primeros 60 caracteres sin espacios repetidos)."""

    def __init__(self) -> None:
        self.fases: dict[str, float] = defaultdict(float)
        self.sql: dict[str, float] = defaultdict(float)

    @contextmanager
    def fase(self, nombre: str) -> Iterator[None]:
        inicio = time.perf_counter()
        try:
            yield
        finally:
            self.fases[nombre] += time.perf_counter() - inicio

    def escuchar(self, motor: AsyncEngine) -> None:
        @event.listens_for(motor.sync_engine, "before_cursor_execute")
        def _antes(conn: Any, cursor: Any, sentencia: str, parametros: Any, contexto: Any, varios: bool) -> None:
            conn.info.setdefault("inicio", []).append(time.perf_counter())

        @event.listens_for(motor.sync_engine, "after_cursor_execute")
        def _despues(conn: Any, cursor: Any, sentencia: str, parametros: Any, contexto: Any, varios: bool) -> None:
            clave = " ".join(sentencia.split())[:70]
            self.sql[clave] += time.perf_counter() - conn.info["inicio"].pop()


def _instrumentar(cronometro: Cronometro) -> None:
    """Envuelve las fases de `servicio.correr_calculo` sin cambiar su código."""
    from abasto_api.compras import motor_entrada, servicio, traslados  # noqa: PLC0415

    def envolver_async(modulo: Any, nombre: str, fase: str) -> None:
        original = getattr(modulo, nombre)

        async def envuelta(*args: Any, **kwargs: Any) -> Any:
            with cronometro.fase(fase):
                return await original(*args, **kwargs)

        setattr(modulo, nombre, envuelta)

    def envolver(modulo: Any, nombre: str, fase: str) -> None:
        original = getattr(modulo, nombre)

        def envuelta(*args: Any, **kwargs: Any) -> Any:
            with cronometro.fase(fase):
                return original(*args, **kwargs)

        setattr(modulo, nombre, envuelta)

    envolver_async(motor_entrada, "leer_entrada", "foto_de_entrada")
    envolver(servicio, "calcular_motor", "motor")
    envolver_async(traslados, "aplicar_red", "red_de_traslados")
    envolver_async(traslados, "guardar_traslados", "guardar_traslados")


async def huella(sesion: Any, corrida_id: UUID) -> tuple[str, int, int]:
    """SHA-256 de la corrida entera: cada columna de `resultado_motor` y de `resultado_traslado`, con producto, sucursales y
    proveedor por código (no por id) y en orden fijo. Devuelve (huella, filas del resultado, traslados)."""
    from abasto_api.modelos.compras import ResultadoMotor  # noqa: PLC0415
    from abasto_api.modelos.panel_y_red import ResultadoTraslado  # noqa: PLC0415

    resumen = hashlib.sha256()
    columnas = ", ".join(f"r.{c}" for c in columnas_de_huella(ResultadoMotor.__table__))
    filas = await sesion.execute(
        text(
            f"SELECT p.codigo, s.codigo AS sucursal, pr.codigo AS proveedor, {columnas} "  # noqa: S608 -- columnas del modelo
            "FROM abasto.resultado_motor r JOIN abasto.producto p ON p.id = r.producto_id "
            "JOIN abasto.sucursal s ON s.id = r.sucursal_id LEFT JOIN abasto.proveedor pr ON pr.id = r.proveedor_id "
            "WHERE r.corrida_id = :c ORDER BY p.codigo, s.codigo"
        ),
        {"c": corrida_id},
    )
    n = 0
    for fila in filas:
        resumen.update(json.dumps([str(v) for v in fila], ensure_ascii=False).encode())
        n += 1
    resumen.update(b"traslados")
    columnas = ", ".join(f"t.{c}" for c in columnas_de_huella(ResultadoTraslado.__table__))
    traslados = await sesion.execute(
        text(
            f"SELECT p.codigo, o.codigo AS origen, d.codigo AS destino, {columnas} "  # noqa: S608 -- columnas del modelo
            "FROM abasto.resultado_traslado t JOIN abasto.producto p ON p.id = t.producto_id "
            "JOIN abasto.sucursal o ON o.id = t.sucursal_origen_id JOIN abasto.sucursal d ON d.id = t.sucursal_destino_id "
            "WHERE t.corrida_id = :c ORDER BY p.codigo, o.codigo, d.codigo, t.tipo"
        ),
        {"c": corrida_id},
    )
    m = 0
    for fila in traslados:
        resumen.update(json.dumps([str(v) for v in fila], ensure_ascii=False).encode())
        m += 1
    return resumen.hexdigest(), n, m


async def medir(empresa_id: UUID, revision: bool, guardar: bool) -> dict[str, Any]:
    from abasto_api.compras import comprador, servicio  # noqa: PLC0415
    from abasto_motor.reposicion import Parametros  # noqa: PLC0415

    cronometro = Cronometro()
    _instrumentar(cronometro)
    motor = create_async_engine(url_sqlalchemy(os.environ["BD_TRABAJADOR_URL"]), pool_size=2, max_overflow=0)
    # Los mismos tiempos de espera que el motor del trabajador en producción (`crear_motores`).
    motor = _con_tiempos(motor, [f"SET idle_in_transaction_session_timeout = '{ESPERA_EN_TRANSACCION}'"])
    cronometro.escuchar(motor)
    inicio = time.perf_counter()
    contexto = contexto_de_trabajo(empresa_id, f"escala-{os.getpid()}", None)
    try:
        async with sesion_de_empresa(motor, contexto) as sesion:
            if revision:
                corrida_id = (await comprador.revisar(sesion, "automatica")).corrida_id
            else:
                # Como el trabajador: la espera larga del motor, no la de una ruta.
                parametros = Parametros(0.95, 90, 14)
                corrida_id = await servicio.correr_calculo(sesion, parametros, espera=servicio.ESPERA_DURANTE_EL_MOTOR)
            total = time.perf_counter() - inicio
            assert corrida_id is not None
            firma, filas, traslados = await huella(sesion, corrida_id)
            if not guardar:
                await sesion.rollback()
    finally:
        await motor.dispose()
    actual, pico = memoria_mb()
    return {
        "empresa_id": str(empresa_id),
        "segundos": round(total, 2),
        "filas": filas,
        "traslados": traslados,
        "memoria_pico_mb": round(pico),
        "memoria_final_mb": round(actual),
        "fases": {k: round(v, 2) for k, v in cronometro.fases.items()},
        "sql_mas_lento": dict(sorted(((k, round(v, 2)) for k, v in cronometro.sql.items()), key=lambda x: -x[1])[:6]),
        "huella": firma,
    }


def principal() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("numero", type=int, help="número de empresa de la flota (1 a 300)")
    parser.add_argument("--revision", action="store_true")
    parser.add_argument("--sin-guardar", action="store_true")
    parser.add_argument("--semilla", type=int, default=SEMILLA_DEFECTO)
    argumentos = parser.parse_args()
    exigir_base_propia()
    empresa = next(e for e in armar_flota(300, argumentos.semilla) if e.numero == argumentos.numero)
    resultado = asyncio.run(medir(empresa.id, argumentos.revision, not argumentos.sin_guardar), loop_factory=fabrica_de_bucle)
    resultado |= {"numero": empresa.numero, "tramo": empresa.tramo, "sucursales": len(empresa.sucursales)}
    print(json.dumps(resultado, ensure_ascii=False))


if __name__ == "__main__":
    principal()
