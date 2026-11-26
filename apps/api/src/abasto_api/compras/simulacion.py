"""Prueba con el pasado (confianza T5): «Si hubieras seguido a Abasto los últimos 3 meses».

`correr_simulacion` lee la foto de entrada del motor con la historia completa (las mismas ventas, fotos, recepciones y OC que
el cálculo, más 3 meses para que el motor de hace 3 meses también vea 24) y corre `abasto_motor.simulacion.simular` en un hilo.
Abasto calcula: todos los números salen del motor. No guarda nada en la base:

- Lee el límite de productos del plan sin dejar el aviso de cupo (pasa los parámetros vigentes explícitos a `leer_entrada`).
- El resultado queda en una caché en memoria por (empresa, sucursales que ve la persona, corrida vigente, versión de la
  configuración, meses) mientras vive el proceso (elegido por Claude; se puede persistir después). Las sucursales van en la
  clave porque ventas, fotos y OC se filtran por sucursal (RLS): un Encargado nunca recibe lo que simuló un Administrador, ni
  al revés. La versión de la configuración, porque los parámetros `simulacion_*` no generan corrida nueva. Si ya hay una
  simulación corriendo con esa clave, la segunda llamada espera la misma; si la primera se cancela, la calcula de nuevo.
- Una sola simulación a la vez por proceso (además del tope de motores de `hilos`): tarda y usa CPU.
"""

import asyncio
import weakref
from dataclasses import dataclass
from typing import Any, Final
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras import hilos, motor_entrada, servicio
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_motor.reposicion import Parametros
from abasto_motor.simulacion import (
    TEXTO_NO_EVALUABLE,
    ResultadoProducto,
    ResultadoSimulacion,
    entrada_simulacion,
    simular,
)

MESES_PERMITIDOS: Final = (3,)
"""Con Premium se permitirán 6 y 12 en una versión futura."""
NOTA: Final = (
    "Es una simulación con tus ventas reales. Los días que no tuviste stock estimo lo que habrías vendido, salvo que hayas "
    "estado sin stock casi todo el tiempo: ahí cuento solo lo que vendiste, y eso me favorece. No sabe de ofertas ni de "
    "problemas del proveedor, así que tómala como referencia."
)
TEXTO_SIN_PEDIDOS: Final = "No sé cuántos pedidos hiciste: no los registraste en Abasto."
TITULO: Final = "Si hubieras seguido a Abasto los últimos {meses} meses"
DESTACADOS: Final = 10
_DIAS_EXTRA_POR_MES: Final = 31

type Clave = tuple[str, str, str | None, int | None, int]
"""(empresa, sucursales que ve la persona, corrida vigente, versión de la configuración, meses)."""


@dataclass
class _Estado:
    en_curso: dict[Clave, asyncio.Future[ResultadoSimulacion]]
    candado: asyncio.Lock


_CACHE: dict[Clave, ResultadoSimulacion] = {}
# Un candado y un registro de las que corren por bucle: un asyncio.Lock queda atado al primer bucle que lo usa.
_por_bucle: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, _Estado] = weakref.WeakKeyDictionary()


def _estado() -> _Estado:
    bucle = asyncio.get_running_loop()
    if bucle not in _por_bucle:
        _por_bucle[bucle] = _Estado({}, asyncio.Lock())
    return _por_bucle[bucle]


def vaciar_cache() -> None:
    _CACHE.clear()


def olvidar_empresa(empresa_id: UUID | str) -> None:
    """Saca de la caché lo de una empresa: el trabajador calcula la del lunes y no la guarda (no la vuelve a pedir)."""
    for clave in [k for k in _CACHE if k[0] == str(empresa_id)]:
        del _CACHE[clave]


async def _clave(sesion: AsyncSession, meses: int) -> Clave:
    fila = (
        await sesion.execute(
            text(
                "SELECT CAST(app.empresa_actual() AS text) AS empresa, "
                "coalesce(current_setting('app.sucursal_ids', true), '') AS sucursales, "
                "(SELECT max(version) FROM abasto.configuracion_motor) AS version"
            )
        )
    ).one()
    corrida = await servicio.corrida_vigente(sesion)
    version = None if fila.version is None else int(fila.version)
    return str(fila.empresa), str(fila.sucursales), None if corrida is None else str(corrida.id), version, meses


async def en_cache(sesion: AsyncSession, meses: int = 3) -> ResultadoSimulacion | None:
    """La simulación ya calculada para la corrida vigente, sin calcular (el tablero no dispara la simulación)."""
    return _CACHE.get(await _clave(sesion, meses))


async def _calcular(sesion: AsyncSession, meses: int) -> ResultadoSimulacion:
    ultima = await servicio.corrida_vigente(sesion)
    nivel = float(ultima.nivel_servicio) if ultima is not None else Parametros().nivel_servicio
    base = (await sesion.execute(servicio._ITEMS)).all()  # noqa: SLF001 -- la misma foto de entrada que el cálculo
    vigente = await motor_entrada.configuracion_vigente(sesion)
    await servicio.ampliar_espera_del_calculo(sesion)
    # Con los parámetros vigentes explícitos, `leer_entrada` solo lee el límite de productos: no deja el aviso de cupo.
    entrada = await motor_entrada.leer_entrada(
        sesion,
        list(base),
        nivel,
        {} if vigente is None else vigente[1],
        dias_historia=motor_entrada._DIAS_HISTORIA + _DIAS_EXTRA_POR_MES * meses,  # noqa: SLF001
    )
    e = entrada_simulacion(entrada, meses)
    return await hilos.en_hilo("motor", simular, e, entrada.configuracion)


async def correr_simulacion(sesion: AsyncSession, meses: int = 3) -> ResultadoSimulacion:
    if meses not in MESES_PERMITIDOS:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Por ahora la prueba con el pasado es de los últimos 3 meses.")
    hay_ventas = (await sesion.execute(text("SELECT EXISTS (SELECT 1 FROM abasto.venta)"))).scalar_one()
    if not hay_ventas:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Sube la planilla de ventas para probar con el pasado.")
    clave = await _clave(sesion, meses)
    estado = _estado()
    while (otro := estado.en_curso.get(clave)) is not None and clave not in _CACHE:
        try:
            return await asyncio.shield(otro)
        except asyncio.CancelledError:
            tarea = asyncio.current_task()
            if not otro.cancelled() or (tarea is not None and tarea.cancelling()):
                raise  # la cancelada es esta llamada
            # Se canceló la llamada que calculaba (el cliente se fue): esta la calcula de nuevo.
    if clave in _CACHE:
        return _CACHE[clave]
    futuro: asyncio.Future[ResultadoSimulacion] = asyncio.get_running_loop().create_future()
    futuro.add_done_callback(lambda f: None if f.cancelled() else f.exception())
    estado.en_curso[clave] = futuro
    try:
        async with estado.candado:
            resultado = await _calcular(sesion, meses)
        for vieja in [k for k in _CACHE if k[0] == clave[0] and k[2:4] != clave[2:4]]:
            del _CACHE[vieja]  # de cada empresa, solo las de la corrida y la configuración vigentes
        _CACHE[clave] = resultado
        futuro.set_result(resultado)
        return resultado
    except asyncio.CancelledError:
        futuro.cancel()
        raise
    except Exception as error:
        futuro.set_exception(error)
        raise
    finally:
        if estado.en_curso.get(clave) is futuro:
            del estado.en_curso[clave]


def _diferencia(p: ResultadoProducto) -> tuple[float, float]:
    quiebre = 0 if p.dias_quiebre_real is None else abs(p.dias_quiebre_real - p.dias_quiebre_abasto)
    inm = (
        0.0
        if p.inmovilizado_promedio_real_clp is None
        else abs(p.inmovilizado_promedio_real_clp - p.inmovilizado_promedio_abasto_clp)
    )
    return quiebre, inm


def destacados(r: ResultadoSimulacion, n: int = DESTACADOS) -> list[ResultadoProducto]:
    """Los productos con más diferencia entre lo que pasó y lo que habría pasado con Abasto: días sin stock, luego plata."""
    evaluables = [p for p in r.productos if p.evaluable]
    evaluables.sort(key=lambda p: (-_diferencia(p)[0], -_diferencia(p)[1], p.codigo, p.sucursal_id))
    return [p for p in evaluables if _diferencia(p) != (0, 0.0)][:n]


async def nombres(sesion: AsyncSession, r: ResultadoSimulacion) -> tuple[dict[str, str], dict[str, str]]:
    productos = {p.producto_id for p in r.productos}
    filas = await sesion.execute(
        text("SELECT CAST(id AS text) AS id, descripcion FROM abasto.producto WHERE id = ANY(CAST(:ids AS uuid[]))"),
        {"ids": sorted(productos)},
    )
    sucursales = await sesion.execute(text("SELECT CAST(id AS text) AS id, nombre FROM abasto.sucursal"))
    return {f.id: f.descripcion for f in filas}, {s.id: s.nombre for s in sucursales}


def _producto(p: ResultadoProducto, descripciones: dict[str, str], sucursales: dict[str, str]) -> dict[str, Any]:
    return {
        "producto_id": p.producto_id,
        "sucursal_id": p.sucursal_id,
        "codigo": p.codigo,
        "descripcion": descripciones.get(p.producto_id),
        "sucursal": sucursales.get(p.sucursal_id),
        "dias_quiebre_real": p.dias_quiebre_real,
        "dias_quiebre_abasto": p.dias_quiebre_abasto,
        "venta_perdida_abasto_unidades": round(p.venta_perdida_abasto_unidades, 2),
        "inmovilizado_real_clp": None if p.inmovilizado_promedio_real_clp is None else round(p.inmovilizado_promedio_real_clp),
        "inmovilizado_abasto_clp": round(p.inmovilizado_promedio_abasto_clp),
        "pedidos_abasto": p.pedidos_abasto,
        "pedidos_reales": p.pedidos_reales,
        "evaluable": p.evaluable,
        "motivo_no_evaluable": p.motivo_no_evaluable,
        "texto_no_evaluable": None if p.motivo_no_evaluable is None else TEXTO_NO_EVALUABLE[p.motivo_no_evaluable],
    }


async def salida(sesion: AsyncSession, r: ResultadoSimulacion, meses: int = 3) -> dict[str, Any]:
    """El resultado listo para la pantalla y para Abastín: los totales y los productos con más diferencia."""
    descripciones, sucursales = await nombres(sesion, r)
    return {
        "titulo": TITULO.format(meses=meses),
        "meses": meses,
        "desde": r.desde,
        "hasta": r.hasta,
        "suficiente": r.suficiente,
        "texto_insuficiente": r.texto_insuficiente,
        "dias_quiebre_real": r.dias_quiebre_real,
        "dias_quiebre_abasto": r.dias_quiebre_abasto,
        "inmovilizado_real_clp": round(r.inmovilizado_real_clp),
        "inmovilizado_abasto_clp": round(r.inmovilizado_abasto_clp),
        "pedidos_reales": r.pedidos_reales,
        "pedidos_abasto": r.pedidos_abasto,
        "texto_sin_pedidos": TEXTO_SIN_PEDIDOS if r.suficiente and r.pedidos_reales is None else None,
        "n_evaluables": r.n_evaluables,
        "n_total": r.n_total,
        "n_comparables_quiebre": r.n_comparables_quiebre,
        "n_comparables_inmovilizado": r.n_comparables_inmovilizado,
        "destacados": [_producto(p, descripciones, sucursales) for p in destacados(r)],
        "no_evaluables": [_producto(p, descripciones, sucursales) for p in r.productos if not p.evaluable],
        "nota": NOTA,
    }
