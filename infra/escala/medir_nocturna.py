"""Mide la revisión diaria de Abastín (la corrida nocturna) sobre un grupo de empresas de la flota.

Uso: `py -m infra.escala.medir_nocturna --empresas 2-21 [--procesos 1]`.

- Con `--procesos 1` corre `abastin.revisar_empresas` tal cual (el trabajo `abastin.revision_diaria`): revisa las empresas
  pendientes una tras otra en un solo bucle. Antes deja pendientes solo las elegidas (hora 0, todos los días, sin revisión hoy)
  y marca las demás como revisadas hoy.
- Con `--procesos K` reparte las empresas en K procesos que corren `comprador.revisar` por empresa: es lo que daría un trabajo
  por empresa con K trabajadores, para ver cuánto acorta la noche.

Usa el rol `abasto_worker` con los tiempos de espera de producción. Las propuestas que deja son borradores de Abastín sobre
datos sintéticos.
"""

import argparse
import asyncio
import json
import multiprocessing
import os
import time
from typing import Any
from uuid import UUID

import psycopg
from sqlalchemy.ext.asyncio import create_async_engine

from abasto_api.bd.adaptador import ESPERA_EN_TRANSACCION, _con_tiempos, fabrica_de_bucle, sesion_de_empresa
from abasto_api.trabajos.contexto import contexto_de_trabajo
from abasto_api.url_conexion import url_sqlalchemy
from infra.escala.flota import armar_flota
from infra.escala.generar import _rango
from infra.escala.medir_motor import memoria_mb
from infra.escala.resguardo import exigir_base_propia


def _motor() -> Any:
    motor = create_async_engine(url_sqlalchemy(os.environ["BD_TRABAJADOR_URL"]), pool_size=2, max_overflow=0)
    return _con_tiempos(motor, [f"SET idle_in_transaction_session_timeout = '{ESPERA_EN_TRANSACCION}'"])


def dejar_pendientes(ids: list[UUID]) -> None:
    with psycopg.connect(os.environ["BD_ADMIN_URL"], autocommit=True) as con:
        con.execute(
            "UPDATE abasto.empresa SET abastin_revision_ultima_en = now() WHERE NOT (id = ANY(%s)) "
            "AND (abastin_revision_ultima_en IS NULL OR abastin_revision_ultima_en < now() - interval '12 hours')",
            (ids,),
        )
        con.execute(
            "UPDATE abasto.empresa SET abastin_revision_hora = 0, abastin_dias_revision = '{1,2,3,4,5,6,7}', "
            "abastin_revision_ultima_en = NULL WHERE id = ANY(%s)",
            (ids,),
        )


async def _pasada_real() -> dict[str, int]:
    from abasto_api.trabajos.abastin import revisar_empresas  # noqa: PLC0415

    motor = _motor()
    try:
        return await revisar_empresas(motor, "escala-nocturna")
    finally:
        await motor.dispose()


async def _revisar_grupo(ids: list[str]) -> list[dict[str, Any]]:
    from abasto_api.compras import comprador  # noqa: PLC0415

    motor = _motor()
    salida = []
    try:
        for empresa_id in ids:
            inicio = time.perf_counter()
            try:
                async with sesion_de_empresa(motor, contexto_de_trabajo(UUID(empresa_id), "escala-nocturna", None)) as sesion:
                    await comprador.revisar(sesion, "automatica")
                estado = "ok"
            except Exception as error:  # noqa: BLE001 -- se informa y se sigue, como el trabajo real
                estado = f"{type(error).__name__}: {str(error)[:120]}"
            salida.append({"empresa_id": empresa_id, "segundos": round(time.perf_counter() - inicio, 1), "estado": estado})
    finally:
        await motor.dispose()
    return salida


def _proceso(ids: list[str]) -> dict[str, Any]:
    resultado = asyncio.run(_revisar_grupo(ids), loop_factory=fabrica_de_bucle)
    return {"empresas": resultado, "memoria_pico_mb": round(memoria_mb()[1])}


def principal() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--empresas", required=True, help="números de la flota, por ejemplo 2-21,296")
    parser.add_argument("--procesos", type=int, default=1)
    argumentos = parser.parse_args()
    exigir_base_propia()
    elegidas = [e for e in armar_flota() if e.numero in _rango(argumentos.empresas, 300)]
    ids = [e.id for e in elegidas]
    dejar_pendientes(ids)
    inicio = time.perf_counter()
    if argumentos.procesos == 1:
        salida: dict[str, Any] = {
            "modo": "revisar_empresas (un bucle)",
            **asyncio.run(_pasada_real(), loop_factory=fabrica_de_bucle),
        }
    else:
        grupos: list[list[str]] = [[] for _ in range(argumentos.procesos)]
        for i, e in enumerate(sorted(elegidas, key=lambda x: -x.productos * len(x.sucursales))):
            grupos[i % argumentos.procesos].append(str(e.id))
        with multiprocessing.get_context("spawn").Pool(argumentos.procesos) as pool:
            partes = pool.map(_proceso, grupos)
        filas = [f for p in partes for f in p["empresas"]]
        salida = {
            "modo": f"{argumentos.procesos} procesos",
            "revisadas": sum(f["estado"] == "ok" for f in filas),
            "fallidas": [f for f in filas if f["estado"] != "ok"],
            "memoria_pico_mb_por_proceso": [p["memoria_pico_mb"] for p in partes],
            "suma_segundos": round(sum(f["segundos"] for f in filas), 1),
        }
    salida |= {"empresas": len(ids), "segundos": round(time.perf_counter() - inicio, 1)}
    print(json.dumps(salida, ensure_ascii=False))


if __name__ == "__main__":
    principal()
